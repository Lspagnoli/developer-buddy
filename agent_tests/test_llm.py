import pytest

import llm


class ScriptedGemini(llm.GeminiLLM):
    def __init__(self, outcomes, model="m1", fallback="m2"):
        super().__init__(llm.LLMConfig(api_key="fake", model=model, fallback_model=fallback))
        self.outcomes = list(outcomes)
        self.calls = []

    def _call(self, model, system, messages):
        self.calls.append(model)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


@pytest.fixture(autouse=True)
def no_sleep(monkeypatch):
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)


def test_transient_error_is_retried_on_same_model():
    g = ScriptedGemini([llm.LLMError("unavailable", "503"), "ok"])
    assert g.complete("s", [{"role": "user", "text": "hi"}]) == ("ok", "m1")
    assert g.calls == ["m1", "m1"]


def test_falls_back_after_two_transient_failures():
    g = ScriptedGemini([llm.LLMError("unavailable", "503"), llm.LLMError("timeout", "t"), "ok"])
    assert g.complete("s", [{"role": "user", "text": "hi"}]) == ("ok", "m2")
    assert g.calls == ["m1", "m1", "m2"]


def test_quota_skips_retry_and_uses_fallback():
    g = ScriptedGemini([llm.LLMError("quota", "429"), "ok"])
    assert g.complete("s", [{"role": "user", "text": "hi"}]) == ("ok", "m2")
    assert g.calls == ["m1", "m2"]


def test_auth_error_stops_immediately():
    g = ScriptedGemini([llm.LLMError("auth", "403")])
    with pytest.raises(llm.LLMError) as err:
        g.complete("s", [{"role": "user", "text": "hi"}])
    assert err.value.kind == "auth" and g.calls == ["m1"]


def test_everything_down_raises_after_four_attempts():
    g = ScriptedGemini([llm.LLMError("unavailable", "503")] * 4)
    with pytest.raises(llm.LLMError) as err:
        g.complete("s", [{"role": "user", "text": "hi"}])
    assert err.value.kind == "unavailable" and g.calls == ["m1", "m1", "m2", "m2"]