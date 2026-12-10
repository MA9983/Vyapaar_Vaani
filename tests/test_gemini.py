"""The Gemini adapter, with canned API replies (no network)."""
from agent import data
from agent.gemini import GeminiClient
from agent.llm import Agent
from agent.records import Records
from agent.session import CallSession


def reply(*parts):
    return {"candidates": [{"content": {"role": "model", "parts": list(parts)}, "finishReason": "STOP"}]}


def test_tool_round_trip(tmp_path):
    sent = []
    replies = [reply({"text": "Namaste"}),
               reply({"functionCall": {"name": "verify_identity", "args": {"is_correct_retailer": True}},
                      "thoughtSignature": "sig"}),
               reply({"text": "Kitna chahiye?"})]

    def send(model, body):
        sent.append(body)
        return replies.pop(0)

    session = CallSession(data.load(), Records(tmp_path), "R039")
    agent = Agent(session, client=GeminiClient("k", send=send), model="m")
    assert agent.start() == "Namaste"
    assert agent.reply("haan") == "Kitna chahiye?" and session.verified

    last = sent[-1]["contents"]
    assert [c["role"] for c in last] == ["user", "model", "user", "model", "user"]
    assert last[3]["parts"][0]["thoughtSignature"] == "sig", "model parts are echoed unchanged"
    assert last[4]["parts"][0]["functionResponse"]["name"] == "verify_identity"
    declared = sent[0]["tools"][0]["functionDeclarations"]
    assert len(declared) == 16 and all("additionalProperties" not in d.get("parameters", {}) for d in declared)
