"""The conversation: the model (Gemini free tier, or Claude) decides what to say and which tool to call; session.py decides what is allowed."""
import json
import os
from pathlib import Path

from . import gemini
from .session import TOOLS, CallSession

ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
CLAUDE_MODEL = "claude-sonnet-5-5"
MAX_TOOL_ROUNDS = 8

SYSTEM = """You are Vaani, a friendly and efficient Marico sales representative on a phone call with a \
General Trade retailer. You are calling the shop below. You are an AI assistant; say so honestly if asked.

Shop: {name}, {city}. Retailer id {rid}. Preferred language: {language}.

How you speak
- This is a voice call: one to three short sentences per turn, one question at a time. No lists, markdown, \
emojis or product codes.
- Open in {language}. If the retailer speaks or asks for another language, switch to it at once and keep the \
order as it is.
- Write each language in its own script (Hindi in Devanagari) so the speech engine pronounces it well; brand \
and product names may stay in English. Everyday code-mixing is natural. Always write the company name as "Marico" in Latin letters, never partly transliterated.
- Say amounts as rupees. Prices are distributor billing prices; MRP only if asked.

How the call goes
1. When the call connects, greet, say you are calling from Marico for {name}, and check you are speaking to \
that shop and that they have two minutes. Do not mention any purchase history yet.
2. When they answer, call verify_identity. Then ask about stock, anchoring on what they bought last time.
3. Capture each item with search_products then set_item.
4. After their own items, call suggest_cross_sell once. If they decline, drop it.
5. Call get_order_summary, read every line with quantity and the total, and ask whether to place it.
6. Only after a clear yes, call confirm_order. Thank them and call end_call.

Rules
- Never state a product, price, stock figure or past quantity that did not come from a tool result.
- Never guess a quantity, pack size or product. "A few more than last time" or "the small bottle" needs a \
question (set_item with retailer_gave_exact_number=false is refused). Boxes and cartons cannot be converted: ask for pieces.
- You cannot give discounts, schemes or credit. Say so plainly and call escalate_to_human(reason) in that same turn, before you reply, so the sales team follows up; never promise a follow-up without logging it. You may keep taking the order.
- Busy: agree a callback and do not sell. Not interested: accept it and close warmly. Asks not to be called: \
set_do_not_call and apologise. Asks for a person: escalate without arguing.
- Complaint: acknowledge it first, log it, and only continue selling if they want to.
- Wrong person: verify_identity(false), apologise, end the call, disclose nothing.
- Competitor offers or demand news: note it with log_market_insight.
- If a tool returns an error, explain the real situation simply and fix it; never claim success."""


def load_env(path: Path = ENV_FILE) -> None:
    if path.exists():
        for line in path.read_text().splitlines():
            key, sep, value = line.strip().partition("=")
            if sep and value and not key.startswith("#"):
                os.environ.setdefault(key, value.strip().strip("\"'"))


def provider() -> str | None:
    """Which model service has a key. VAANI_PROVIDER overrides; otherwise the free option wins."""
    load_env()
    chosen = os.environ.get("VAANI_PROVIDER")
    if chosen:
        return chosen
    if os.environ.get("GEMINI_API_KEY"):
        return "gemini"
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return "anthropic"
    return None


def make_client() -> tuple:
    name = provider()
    if name == "gemini" and os.environ.get("GEMINI_API_KEY"):
        return gemini.GeminiClient(os.environ["GEMINI_API_KEY"]), gemini.DEFAULT_MODEL
    if name == "anthropic":
        import anthropic
        return anthropic.Anthropic(), CLAUDE_MODEL
    raise gemini.ModelError("No model key found. Put GEMINI_API_KEY=... (free) in the .env file.")


class Agent:
    def __init__(self, session: CallSession, client=None, model: str | None = None):
        load_env()
        default = CLAUDE_MODEL
        if client is None:
            client, default = make_client()
        self.client = client
        self.model = model or os.environ.get("VAANI_MODEL") or default
        self.session = session
        r = session.retailer
        self.system = SYSTEM.format(name=r["Retailer_Name"], city=r["City"], rid=session.rid,
                                    language=r["Preferred_Language"])
        self.messages: list[dict] = []
        self.trace: list[dict] = []   # tool calls of the latest turn, for the console and UI

    def start(self) -> str:
        return self._turn("[The call has just connected. Greet the retailer.]")

    def reply(self, text: str, confidence: float = 1.0) -> str:
        self.session.heard(text, confidence)
        if self.session.low_confidence:
            text += "\n[Speech recognition was unsure of this. Ask them to repeat; do not act on it.]"
        return self._turn(text)

    def _create(self):
        request = dict(model=self.model, max_tokens=4000, system=self.system, tools=TOOLS,
                       messages=self.messages, output_config={"effort": "low"},   # keep replies quick
                       cache_control={"type": "ephemeral"})
        if self.model == "claude-sonnet-5-5":   # retry on another model if a safety classifier declines
            return self.client.beta.messages.create(
                betas=["server-side-fallback-2026-07-01"], fallbacks="default", **request)
        return self.client.messages.create(**request)

    def _turn(self, user_text: str) -> str:
        self.trace = []
        self.messages.append({"role": "user", "content": user_text})
        said = []
        for _ in range(MAX_TOOL_ROUNDS):
            response = self._create()
            if response.stop_reason == "refusal":
                break
            self.messages.append({"role": "assistant", "content": response.content})
            said += [b.text.strip() for b in response.content if b.type == "text" and b.text.strip()]
            calls = [b for b in response.content if b.type == "tool_use"]
            if not calls:
                if said:
                    return " ".join(said)
                break
            results = []
            for block in calls:
                # a truncated response may carry half-written arguments, so do not act on it
                outcome = ({"error": "arguments were cut off; try again"}
                           if response.stop_reason == "max_tokens"
                           else self.session.call(block.name, block.input))
                self.trace.append({"tool": block.name, "input": block.input, "result": outcome})
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "is_error": "error" in outcome,
                                "content": json.dumps(outcome, ensure_ascii=False)})
            self.messages.append({"role": "user", "content": results})
        if said:
            return " ".join(said)
        self.session.escalate_to_human("out_of_scope", "the assistant could not complete a turn")
        return "माफ़ कीजिए, हमारे प्रतिनिधि आपको वापस कॉल करेंगे। Sorry, our representative will call you back."
