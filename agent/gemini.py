"""Free-tier alternative to Claude: Google Gemini over REST, shaped like the client llm.Agent already uses."""
import json
import time
import urllib.error
import urllib.request
from types import SimpleNamespace as NS

URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
DEFAULT_MODEL = "gemini-3.1-flash-lite"


FALLBACK_MODELS = ("gemini-3-flash-preview", "gemini-flash-lite-latest")   # each model has its own free daily quota


class ModelError(RuntimeError):
    daily_quota = False   # the model's free daily limit is gone
    overloaded = False    # temporary 5xx / timeout after retries; another model may answer


class Blocks(list):
    """Reply blocks that also keep Gemini's own parts, which must be sent back unchanged."""
    raw: list


def to_declarations(tools: list[dict]) -> list[dict]:
    out = []
    for t in tools:
        schema = {k: v for k, v in t["input_schema"].items() if k != "additionalProperties"}
        decl = {"name": t["name"], "description": t["description"]}
        if schema["properties"]:
            decl["parameters"] = schema
        out.append(decl)
    return out


def to_contents(messages: list[dict]) -> list[dict]:
    contents, names = [], {}
    for m in messages:
        if m["role"] == "assistant":
            names.update({b.id: (b.name, b.gemini_id) for b in m["content"] if b.type == "tool_use"})
            role, parts = "model", m["content"].raw
        elif isinstance(m["content"], str):
            role, parts = "user", [{"text": m["content"]}]
        else:   # tool results
            role, parts = "user", []
            for r in m["content"]:
                name, call_id = names[r["tool_use_id"]]
                reply = {"name": name, "response": json.loads(r["content"])}
                if call_id:
                    reply["id"] = call_id
                parts.append({"functionResponse": reply})
        if contents and contents[-1]["role"] == role:
            contents[-1]["parts"] = contents[-1]["parts"] + parts
        else:
            contents.append({"role": role, "parts": list(parts)})
    return contents


class GeminiClient:
    def __init__(self, api_key: str, send=None):
        self.api_key = api_key
        self.messages = self
        self._send = send or self._post
        self._count = 0
        self.sticky = False
        self.active = None   # model currently in use (changes only after a daily-quota failure)

    def _post(self, model: str, body: dict) -> dict:
        request = urllib.request.Request(
            URL.format(model=model), data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "x-goog-api-key": self.api_key})
        for attempt in range(4):
            try:
                with urllib.request.urlopen(request, timeout=30) as response:
                    return json.load(response)
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode(errors="replace")
                if exc.code == 429 and "PerDay" in detail:   # waiting a minute cannot help
                    err = ModelError("Gemini daily free quota is used up for this model. It resets about "
                                     "13:30 IST; meanwhile use another Google project's key or VAANI_MODEL.")
                    err.daily_quota = True
                    raise err from exc
                if exc.code in (429, 500, 503) and attempt < 3:
                    time.sleep((20 if exc.code == 429 else 4) * (attempt + 1))
                    continue
                hint = {429: "Free-tier limit reached. Wait a minute, or until tomorrow if the daily quota is used up.",
                        404: "Model not found. Set VAANI_MODEL to a model listed in Google AI Studio."}.get(exc.code, "")
                try:
                    detail = json.loads(detail)["error"]["message"]
                except (ValueError, KeyError):
                    pass
                err = ModelError(f"Gemini error {exc.code}. {hint} {detail[:300]}")
                err.overloaded = exc.code in (429, 500, 503)
                raise err from exc
            except (urllib.error.URLError, TimeoutError) as exc:
                if attempt == 3:
                    err = ModelError(f"Could not reach Gemini: {exc}")
                    err.overloaded = True
                    raise err from exc

    def _send_with_fallback(self, model: str, body: dict) -> dict:
        order = [self.active or model] + [m for m in FALLBACK_MODELS if m != (self.active or model)]
        for i, m in enumerate(order):
            try:
                out = self._send(m, body)
                if self.sticky:
                    self.active = m
                return out
            except ModelError as exc:
                if not (exc.daily_quota or exc.overloaded) or i == len(order) - 1:
                    raise
                self.sticky = exc.daily_quota   # stay on the fallback only if the main model's day is used up

    def create(self, *, model: str, system: str, tools: list, messages: list, **_) -> NS:
        body = {"systemInstruction": {"parts": [{"text": system}]}, "contents": to_contents(messages),
                "tools": [{"functionDeclarations": to_declarations(tools)}]}
        for _attempt in range(2):   # the model occasionally returns an empty or malformed call
            candidate = (self._send_with_fallback(model, body).get("candidates") or [{}])[0]
            parts = candidate.get("content", {}).get("parts", [])
            if parts:
                break
        blocks = Blocks()
        blocks.raw = parts
        for part in parts:
            if "functionCall" in part:
                call = part["functionCall"]
                self._count += 1
                blocks.append(NS(type="tool_use", id=f"g{self._count}", gemini_id=call.get("id"),
                                 name=call["name"], input=call.get("args", {})))
            elif part.get("text") and not part.get("thought"):
                blocks.append(NS(type="text", text=part["text"]))
        reason = candidate.get("finishReason")
        stop = ("max_tokens" if reason == "MAX_TOKENS" else "refusal" if not parts else
                "tool_use" if any(b.type == "tool_use" for b in blocks) else "end_turn")
        return NS(content=blocks, stop_reason=stop)
