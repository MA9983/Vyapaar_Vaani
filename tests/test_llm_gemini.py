"""Model plumbing: provider choice, .env loading, the tool loop's failure handling, the Gemini adapter."""
import urllib.error
from types import SimpleNamespace as NS

import pytest

from agent import data, gemini, llm
from agent.records import Records
from agent.session import TOOLS, CallSession
from tests.test_agent import Scripted, text, use


def agent_for(tmp_path, model, rid="R039"):
    return llm.Agent(CallSession(data.load(), Records(tmp_path), rid), client=model)


# ------------------------------------------------------------------ env and provider
def test_load_env_sets_missing_only(tmp_path, monkeypatch):
    f = tmp_path / ".env"
    f.write_text('# c\nGEMINI_API_KEY="abc"\nKEEP=new\nEMPTY=\n')
    monkeypatch.setenv("KEEP", "old")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    llm.load_env(f)
    import os
    assert os.environ["GEMINI_API_KEY"] == "abc" and os.environ["KEEP"] == "old" and "EMPTY" not in os.environ


def test_provider_choice(monkeypatch):
    monkeypatch.setattr(llm, "load_env", lambda *a: None)
    for k in ("VAANI_PROVIDER", "GEMINI_API_KEY", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"):
        monkeypatch.delenv(k, raising=False)
    assert llm.provider() is None
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    assert llm.provider() == "anthropic"
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    assert llm.provider() == "gemini"                  # the free option wins
    monkeypatch.setenv("VAANI_PROVIDER", "anthropic")
    assert llm.provider() == "anthropic"


def test_make_client_without_key_gives_readable_error(monkeypatch):
    monkeypatch.setattr(llm, "load_env", lambda *a: None)
    for k in ("VAANI_PROVIDER", "GEMINI_API_KEY", "ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN"):
        monkeypatch.delenv(k, raising=False)
    with pytest.raises(gemini.ModelError, match="GEMINI_API_KEY"):
        llm.make_client()


def test_system_prompt_names_the_shop_and_language(tmp_path):
    a = agent_for(tmp_path, Scripted())
    assert "Anand Stores" in a.system and "Hindi" in a.system and "R039" in a.system


# ------------------------------------------------------------------ tool loop
def test_tool_error_is_returned_to_the_model_not_raised(tmp_path):
    a = agent_for(tmp_path, Scripted([use("set_item", sku_id="P010", quantity=1, unit="piece")], [text("pehle pehchaan")]))
    assert a.reply("10") == "pehle pehchaan"
    assert a.trace[0]["result"]["error"] and a.session.cart == {}


def test_truncated_response_does_not_act_on_tool_calls(tmp_path):
    class Cut(Scripted):
        def create(self, **kw):
            r = super().create(**kw)
            r.stop_reason = "max_tokens" if any(b.type == "tool_use" for b in r.content) else r.stop_reason
            return r
    a = agent_for(tmp_path, Cut([use("verify_identity", is_correct_retailer=True)], [text("dobara")]))
    a.reply("haan")
    assert not a.session.verified and "cut off" in a.trace[0]["result"]["error"]


def test_empty_model_reply_escalates_instead_of_going_silent(tmp_path):
    a = agent_for(tmp_path, Scripted(*[[use("get_order_summary")] for _ in range(llm.MAX_TOOL_ROUNDS)]))
    out = a.reply("haan")
    assert "representative" in out
    assert a.session.events[-1]["type"] == "escalation"


def test_refusal_escalates(tmp_path):
    class Refuse(Scripted):
        def create(self, **kw):
            return NS(content=[], stop_reason="refusal")
    a = agent_for(tmp_path, Refuse())
    assert "representative" in a.reply("haan") and a.session.events[-1]["type"] == "escalation"


def test_low_confidence_marks_the_turn_for_the_model(tmp_path):
    model = Scripted([text("phir se bolein")])
    a = agent_for(tmp_path, model)
    a.reply("sa.. oa..", confidence=0.3)
    assert a.session.low_confidence
    assert "unsure" in a.messages[0]["content"]


# ------------------------------------------------------------------ gemini adapter
def test_declarations_drop_additional_properties_and_empty_params():
    d = gemini.to_declarations(TOOLS)
    assert len(d) == 16
    assert all("additionalProperties" not in x.get("parameters", {}) for x in d)
    assert "parameters" not in next(x for x in d if x["name"] == "get_order_summary")


def test_consecutive_same_role_contents_merge():
    m = [{"role": "user", "content": "a"}, {"role": "user", "content": "b"}]
    c = gemini.to_contents(m)
    assert len(c) == 1 and [p["text"] for p in c[0]["parts"]] == ["a", "b"]


def _client(replies):
    seq = list(replies)
    def send(model, body):
        r = seq.pop(0)
        if isinstance(r, Exception):
            raise r
        return r
    return gemini.GeminiClient("k", send=send)


def _call(client, text="hi"):
    return client.messages.create(model="m", system="s", tools=TOOLS, messages=[{"role": "user", "content": text}])


def test_text_reply_and_stop_reasons():
    ok = {"candidates": [{"content": {"role": "model", "parts": [{"text": "namaste"}]}, "finishReason": "STOP"}]}
    r = _call(_client([ok]))
    assert r.content[0].text == "namaste" and r.stop_reason == "end_turn"
    cut = {"candidates": [{"content": {"role": "model", "parts": [{"text": "x"}]}, "finishReason": "MAX_TOKENS"}]}
    assert _call(_client([cut])).stop_reason == "max_tokens"


def test_malformed_reply_is_retried_once():
    bad = {"candidates": [{"content": {"role": "model", "parts": []}, "finishReason": "STOP"}]}
    ok = {"candidates": [{"content": {"role": "model", "parts": [{"text": "ok"}]}, "finishReason": "STOP"}]}
    assert _call(_client([bad, ok])).content[0].text == "ok"


def _http_error(code):
    import io, json
    return urllib.error.HTTPError("u", code, "m", {}, io.BytesIO(json.dumps({"error": {"message": "boom"}}).encode()))


def test_http_errors_become_readable_model_errors(monkeypatch):
    monkeypatch.setattr(gemini.time, "sleep", lambda s: None)
    calls = []

    def fake_open(req, timeout):
        calls.append(1)
        raise _http_error(429)
    monkeypatch.setattr(gemini.urllib.request, "urlopen", fake_open)
    with pytest.raises(gemini.ModelError, match="429.*Free-tier"):
        gemini.GeminiClient("k")._post("m", {})
    assert len(calls) == 4                              # bounded retries
    monkeypatch.setattr(gemini.urllib.request, "urlopen", lambda r, timeout: (_ for _ in ()).throw(_http_error(404)))
    with pytest.raises(gemini.ModelError, match="VAANI_MODEL"):
        gemini.GeminiClient("k")._post("m", {})


def test_api_key_is_sent_in_header_not_url(monkeypatch):
    seen = {}

    class R:
        def __enter__(s): return s
        def __exit__(s, *a): pass
        def read(s): return b'{"candidates": []}'

    def fake_open(req, timeout):
        seen["url"], seen["headers"] = req.full_url, dict(req.header_items())
        return R()
    monkeypatch.setattr(gemini.urllib.request, "urlopen", fake_open)
    gemini.GeminiClient("SECRET")._post("m", {})
    assert "SECRET" not in seen["url"] and seen["headers"]["X-goog-api-key"] == "SECRET"


def test_daily_quota_switches_to_fallback_model_without_waiting(monkeypatch):
    seen = []

    def send(model, body):
        seen.append(model)
        if model == "main":
            err = gemini.ModelError("daily")
            err.daily_quota = True
            raise err
        return {"candidates": [{"content": {"role": "model", "parts": [{"text": "ok"}]}, "finishReason": "STOP"}]}
    c = gemini.GeminiClient("k", send=send)
    assert _call_model(c, "main").content[0].text == "ok"
    _call_model(c, "main")
    assert seen == ["main", gemini.FALLBACK_MODELS[0], gemini.FALLBACK_MODELS[0]]   # sticky after the switch


def _call_model(client, model):
    return client.messages.create(model=model, system="s", tools=TOOLS, messages=[{"role": "user", "content": "hi"}])


def test_daily_quota_error_is_not_retried(monkeypatch):
    import io, json
    calls = []

    def fake_open(req, timeout):
        calls.append(1)
        body = {"error": {"message": "x", "details": [{"violations": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}]}]}}
        raise urllib.error.HTTPError("u", 429, "m", {}, io.BytesIO(json.dumps(body).encode()))
    monkeypatch.setattr(gemini.urllib.request, "urlopen", fake_open)
    with pytest.raises(gemini.ModelError) as e:
        gemini.GeminiClient("k")._post("m", {})
    assert len(calls) == 1 and e.value.daily_quota


def test_temporary_overload_uses_fallback_for_that_request_only():
    seen = []

    def send(model, body):
        seen.append(model)
        if model == "main" and len(seen) == 1:
            err = gemini.ModelError("503")
            err.overloaded = True
            raise err
        return {"candidates": [{"content": {"role": "model", "parts": [{"text": "ok"}]}, "finishReason": "STOP"}]}
    c = gemini.GeminiClient("k", send=send)
    _call_model(c, "main")
    _call_model(c, "main")
    assert seen == ["main", gemini.FALLBACK_MODELS[0], "main"]      # main model is tried again next turn


def test_other_errors_do_not_fall_back():
    def send(model, body):
        raise gemini.ModelError("bad request")
    with pytest.raises(gemini.ModelError, match="bad request"):
        _call_model(gemini.GeminiClient("k", send=send), "main")
