"""Offline tests for the controller. A scripted fake LLM stands in for Gemini,
so these run without a key and spend no quota:  python -m pytest -q agent_tests
"""
import json

import pytest

import agent
from llm import LLMError


class FakeLLM:
    """Returns scripted replies in order; records what the model was sent."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.seen = []

    def complete(self, system, messages):
        self.seen.append([m["text"] for m in messages])
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return (reply if isinstance(reply, str) else json.dumps(reply)), "fake-model"


def act(name, case="calculator", reason="r"):
    return {"action": name, "case_id": case, "reason": reason}


REPORT = {"requirement": "divide(7, 2) must return 3.5", "finding": "divide uses floor division",
          "explanation": "test_fractional_division expected 3.5 but got 3.",
          "next_step": "Add a test for divide(-7, 2).", "limitation": "Only supplied tests were run."}
FINAL = {"action": "final_answer", "reason": "done", "report": REPORT}


def test_happy_path_calculator_real_tools():
    llm = FakeLLM([act("inspect_case"), act("run_checks"), FINAL])
    r = agent.run_agent("calculator", "", llm)
    assert r["status"] == "completed"
    assert r["model_calls"] == 3 and r["tool_calls"] == 2
    assert r["checks"]["verdict"] == "failed" and r["checks"]["exit_code"] == 1
    assert "assert 3 == 3.5" in r["checks"]["excerpt"]
    # the real observation reached the model before its final answer
    assert "assert 3 == 3.5" in llm.seen[2][-1]
    assert r["warnings"] == []


def test_working_case_verdict_passed():
    final = {**FINAL, "report": {**REPORT, "finding": "The supplied checks passed."}}
    llm = FakeLLM([act("inspect_case", "task_counter"), act("run_checks", "task_counter"), final])
    r = agent.run_agent("task_counter", "", llm)
    assert r["checks"]["verdict"] == "passed" and r["checks"]["exit_code"] == 0


def test_final_answer_before_evidence_is_rejected():
    llm = FakeLLM([FINAL, act("inspect_case"), act("run_checks"), FINAL])
    r = agent.run_agent("calculator", "", llm)
    assert r["trace"][0]["action"] == "final_answer (rejected)"
    assert r["status"] == "completed" and r["model_calls"] == 4


def test_malformed_and_wrong_case_are_rejected():
    llm = FakeLLM(["not json at all", act("inspect_case", "../../etc"), act("inspect_case"),
                   act("run_checks"), FINAL])
    r = agent.run_agent("calculator", "", llm)
    assert r["trace"][0]["action"] == "malformed reply"
    assert "(rejected)" in r["trace"][1]["action"]
    assert r["status"] == "completed" and r["model_calls"] == 5 and r["tool_calls"] == 2


def test_budget_exhaustion_stops_without_conclusion():
    llm = FakeLLM([act("inspect_case")] * 10)
    r = agent.run_agent("calculator", "", llm)
    assert r["status"] == "budget_exhausted"
    assert r["model_calls"] == agent.MAX_MODEL_CALLS
    assert r["tool_calls"] <= agent.MAX_TOOL_CALLS
    assert r["report"] is None


def test_model_outage_is_reported_not_faked():
    llm = FakeLLM([LLMError("quota", "429")])
    r = agent.run_agent("calculator", "", llm)
    assert r["status"] == "model_error" and r["error"]["kind"] == "quota"
    assert r["report"] is None and r["model_calls"] == 0


def test_tool_timeout_is_not_a_bug():
    fake_tools = {"inspect_case": agent.TOOLS["inspect_case"],
                  "run_checks": lambda c: {"case_id": c, "status": "timeout", "output": "Test run timed out."}}
    llm = FakeLLM([act("inspect_case"), act("run_checks"), FINAL])
    r = agent.run_agent("calculator", "", llm, tools=fake_tools)
    assert r["checks"]["verdict"] == "tool_error"
    assert "NOT evidence" in r["checks"]["meaning"]


def test_tool_exception_is_recorded():
    def boom(c):
        raise RuntimeError("pytest missing")
    fake_tools = {"inspect_case": agent.TOOLS["inspect_case"], "run_checks": boom}
    llm = FakeLLM([act("inspect_case"), act("run_checks"), FINAL])
    r = agent.run_agent("calculator", "", llm, tools=fake_tools)
    assert r["checks"]["verdict"] == "tool_error" and "pytest missing" in r["checks"]["excerpt"]


def test_unsupported_case_never_calls_model():
    llm = FakeLLM([])
    r = agent.run_agent("evil", "", llm)
    assert r["status"] == "error" and llm.seen == []


def test_consistency_warning_when_model_contradicts_pytest():
    final = {**FINAL, "report": {**REPORT, "finding": "All tests passed, nothing to fix."}}
    llm = FakeLLM([act("inspect_case"), act("run_checks"), final])
    r = agent.run_agent("calculator", "", llm)
    assert r["warnings"]


def test_result_is_json_serialisable():
    llm = FakeLLM([act("inspect_case"), act("run_checks"), FINAL])
    json.dumps(agent.run_agent("calculator", "", llm))


@pytest.mark.parametrize("code,verdict", [(0, "passed"), (1, "failed"), (2, "tool_error"), (5, "tool_error")])
def test_exit_code_mapping(code, verdict):
    assert agent.classify_checks({"status": "x", "exit_code": code})["verdict"] == verdict


def test_transcript_records_observations_sent_to_model():
    llm = FakeLLM([act("inspect_case"), act("run_checks"), FINAL])
    r = agent.run_agent("calculator", "", llm)
    roles = [m["role"] for m in r["transcript"]]
    assert roles == ["user", "model", "user", "model", "user", "model"]
    assert "Observation from run_checks" in r["transcript"][4]["text"]
    assert "assert 3 == 3.5" in r["transcript"][4]["text"]
    assert len(r["system_prompt_version"]) == 10