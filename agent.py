"""Bounded agent loop for the Developer Buddy.

The model chooses actions; this controller validates and executes them, feeds the real
observations back, and enforces the limits. Pass/fail is decided here from pytest's exit
code -- never by the model.

No Streamlit imports: this module can be run and tested from a plain script.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import tools as starter_tools
from llm import LLMError

ROOT = Path(__file__).resolve().parent
BUDDY_NAME = "SHELLgrammite"
MAX_TOOL_CALLS = 4
MAX_MODEL_CALLS = 5
SUPPORTED_CASES = ("calculator", "task_counter", "average")
REQUIRED_TOOLS = ("inspect_case", "run_checks")
DEFAULT_TASK = "Investigate this program and explain the most important result to a beginner."
REPORT_FIELDS = ("requirement", "finding", "explanation", "next_step", "limitation")

TOOLS = {
    "inspect_case": starter_tools.inspect_case,
    "run_checks": starter_tools.run_checks,
}


# --------------------------------------------------------------------------- verdict
def classify_checks(result: dict | None, error: str | None = None) -> dict:
    """Turn a run_checks result into a verdict the app can trust."""
    if error is not None or result is None:
        return {"verdict": "tool_error", "label": "Test tool failed to run",
                "meaning": "The test tool itself failed, so this is NOT evidence of a bug in the program."}
    if result.get("status") == "timeout":
        return {"verdict": "tool_error", "label": "Test run timed out",
                "meaning": "The tests did not finish, so this is NOT evidence of a bug in the program."}
    code = result.get("exit_code")
    if code == 0:
        return {"verdict": "passed", "label": "All supplied checks passed",
                "meaning": "Every supplied test passed. That does not prove the program is perfect."}
    if code == 1:
        return {"verdict": "failed", "label": "Some supplied checks failed",
                "meaning": "pytest ran and at least one test failed: a confirmed mismatch with a requirement."}
    return {"verdict": "tool_error", "label": f"pytest could not run the tests (exit code {code})",
            "meaning": "pytest stopped before judging the program, so this is NOT evidence of a bug."}


def output_excerpt(output: str, max_lines: int = 12) -> str:
    """The lines a beginner needs: failing test, assertion detail, summary."""
    lines = [ln.rstrip() for ln in (output or "").splitlines()]
    keep = [ln for ln in lines
            if ln.lstrip().startswith(("E ", "FAILED", "ERROR"))
            or re.match(r"^_{3,} test", ln) or re.search(r"\.py:\d+: in ", ln)]
    summary = [ln for ln in lines if re.search(r"\d+ (passed|failed|errors?)\b", ln)]
    picked = keep[:max_lines - 1] + summary[-1:]
    return "\n".join(dict.fromkeys(picked)) if picked else "\n".join(lines[-max_lines:])


# --------------------------------------------------------------------------- parsing
class ActionError(ValueError):
    pass


def parse_action(text: str) -> dict:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip())
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, re.S)
        if not match:
            raise ActionError("Reply was not JSON.")
        try:
            data = json.loads(match.group(0))
        except json.JSONDecodeError as exc:
            raise ActionError(f"Reply was not valid JSON ({exc.msg}).")
    if not isinstance(data, dict) or "action" not in data:
        raise ActionError('JSON must be an object with an "action" field.')
    return data


def _trim_for_model(tool: str, result: dict) -> dict:
    out = dict(result)
    if tool == "run_checks":
        out["output"] = (out.get("output") or "")[-4000:]
        out["controller_note"] = classify_checks(result)["meaning"]
    return out


def _short(tool: str, result: dict | None, error: str | None) -> str:
    if error:
        return f"Tool error: {error}"
    if tool == "inspect_case":
        return (f"Read {len(result['requirements'])} requirements, "
                f"{len(result['source_code'].splitlines())} source lines, "
                f"{result['test_code'].count('def test_')} tests.")
    v = classify_checks(result)
    return f"{v['label']} (exit code {result.get('exit_code', 'n/a')}). " + output_excerpt(result.get("output", ""), 3).replace("\n", " | ")


# --------------------------------------------------------------------------- loop
def load_system_prompt() -> str:
    return (ROOT / "system_prompt.txt").read_text().replace("{BUDDY_NAME}", BUDDY_NAME)


def run_agent(case_id: str, task: str, llm, tools: dict | None = None) -> dict:
    """Run one bounded investigation. Always returns a JSON-serialisable result dict."""
    tools = tools or TOOLS
    task = (task or "").strip() or DEFAULT_TASK
    result = {
        "mode": "live",
        "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "buddy": BUDDY_NAME, "case_id": case_id, "task": task,
        "trace": [], "evidence": {}, "model_calls": 0, "tool_calls": 0,
        "models_used": [], "status": "running", "error": None, "report": None,
    }
    trace = result["trace"]

    if case_id not in SUPPORTED_CASES:
        result.update(status="error", error=f"Unsupported case '{case_id}'. Choose one of {', '.join(SUPPORTED_CASES)}.")
        return result

    system = load_system_prompt()
    result["system_prompt_version"] = hashlib.sha256(system.encode()).hexdigest()[:10]
    messages = [{"role": "user", "text": (
        f"Selected case_id: {case_id}\nUser request: {task}\n"
        "Reply with one JSON action."
    )}]

    def feedback(text):
        messages.append({"role": "user", "text": text})

    while result["model_calls"] < MAX_MODEL_CALLS:
        step_no = len(trace) + 1
        try:
            raw, model_used = llm.complete(system, messages)
        except LLMError as err:
            result["error"] = {"kind": err.kind, "message": err.user_message}
            trace.append({"step": step_no, "action": "model call", "reason": "-",
                          "result": f"Model unavailable: {err.user_message}",
                          "next": "Stopping. No live conclusion will be shown."})
            result["status"] = "model_error"
            break
        result["model_calls"] += 1
        if model_used not in result["models_used"]:
            result["models_used"].append(model_used)
        messages.append({"role": "model", "text": raw})

        try:
            action = parse_action(raw)
        except ActionError as exc:
            trace.append({"step": step_no, "action": "malformed reply", "reason": "-",
                          "result": str(exc), "next": "Asked the model to reply with valid JSON."})
            feedback(f"Your last reply was rejected: {exc} Reply with exactly one JSON object.")
            continue

        name = action.get("action")
        reason = str(action.get("reason", ""))[:200]

        if name == "final_answer":
            missing = [t for t in REQUIRED_TOOLS if t not in result["evidence"]]
            report = action.get("report") if isinstance(action.get("report"), dict) else None
            if missing:
                trace.append({"step": step_no, "action": "final_answer (rejected)", "reason": reason,
                              "result": f"Not enough evidence yet: {', '.join(missing)} has not run.",
                              "next": f"Asked the model to request {missing[0]} first."})
                feedback(f"Rejected: you must request {' and '.join(missing)} before a final answer.")
                continue
            if not report or any(not str(report.get(f, "")).strip() for f in REPORT_FIELDS):
                trace.append({"step": step_no, "action": "final_answer (incomplete)", "reason": reason,
                              "result": "Report is missing required fields.",
                              "next": "Asked the model to complete every report field."})
                feedback(f"Rejected: the report must include non-empty {', '.join(REPORT_FIELDS)}.")
                continue
            trace.append({"step": step_no, "action": "final_answer", "reason": reason,
                          "result": "Report accepted.", "next": "Showing the evidence-based report."})
            result["report"] = {f: str(report[f]).strip() for f in REPORT_FIELDS}
            result["status"] = "completed"
            break

        if name not in tools:
            trace.append({"step": step_no, "action": f"{name!r} (rejected)", "reason": reason,
                          "result": "Unknown tool.", "next": "Reminded the model of the two available tools."})
            feedback('Rejected: unknown action. Use "inspect_case", "run_checks", or "final_answer".')
            continue
        if action.get("case_id") != case_id:
            trace.append({"step": step_no, "action": f"{name}({action.get('case_id')!r}) (rejected)", "reason": reason,
                          "result": f"Only the selected case '{case_id}' may be investigated.",
                          "next": "Asked the model to use the selected case."})
            feedback(f'Rejected: case_id must be "{case_id}".')
            continue
        if result["tool_calls"] >= MAX_TOOL_CALLS:
            trace.append({"step": step_no, "action": f"{name} (rejected)", "reason": reason,
                          "result": f"Tool limit of {MAX_TOOL_CALLS} reached.",
                          "next": "Asked the model for its final answer."})
            feedback("Rejected: tool limit reached. Give your final_answer now.")
            continue

        # Execute the real tool and record the actual observation.
        result["tool_calls"] += 1
        error = None
        try:
            observed = tools[name](case_id)
        except Exception as exc:  # a tool failure is evidence about the TOOL, not the program
            observed, error = None, f"{type(exc).__name__}: {exc}"
        result["evidence"][name] = {"result": observed, "error": error}
        next_text = ("Sending this observation back to the model."
                     if result["model_calls"] < MAX_MODEL_CALLS else "Model call limit reached.")
        trace.append({"step": step_no, "action": f"{name}('{case_id}')", "reason": reason,
                      "result": _short(name, observed, error), "next": next_text})
        payload = {"error": error} if error else _trim_for_model(name, observed)
        feedback(f"Observation from {name}:\n{json.dumps(payload, indent=1)}\n"
                 "Reply with your next JSON action.")

    if result["status"] == "running":
        result["status"] = "budget_exhausted"
        trace.append({"step": len(trace) + 1, "action": "stop", "reason": "-",
                      "result": f"Limit reached ({result['model_calls']} model calls, {result['tool_calls']} tool runs).",
                      "next": "Showing the raw evidence collected so far, without an AI conclusion."})

    result["checks"] = _checks_summary(result["evidence"].get("run_checks"))
    result["requirements"] = ((result["evidence"].get("inspect_case") or {}).get("result") or {}).get("requirements")
    result["warnings"] = _consistency_warnings(result)
    # Exact conversation with the model: proves each tool observation was sent back to it.
    result["transcript"] = [dict(m) for m in messages]
    result["finished_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return result


def _checks_summary(ev: dict | None) -> dict | None:
    if ev is None:
        return None
    res, err = ev.get("result"), ev.get("error")
    summary = classify_checks(res, err)
    summary["command"] = (res or {}).get("command")
    summary["exit_code"] = (res or {}).get("exit_code")
    summary["excerpt"] = err or output_excerpt((res or {}).get("output", ""))
    return summary


def _consistency_warnings(result: dict) -> list[str]:
    """Cheap cross-check of the model's words against the controller's verdict."""
    report, checks = result.get("report"), result.get("checks")
    if not report or not checks:
        return []
    finding = (report["finding"] + " " + report["explanation"]).lower()
    warnings = []
    if checks["verdict"] == "failed" and re.search(r"\ball (supplied |the )?(tests|checks) pass", finding):
        warnings.append("The model's wording suggests all tests passed, but pytest reported a failure.")
    if checks["verdict"] == "passed" and re.search(r"\b(test|check)s? failed\b|\bfailing test", finding):
        warnings.append("The model's wording mentions a failing test, but every supplied test passed.")
    if checks["verdict"] == "tool_error" and re.search(r"\bbug\b|\bdefect\b", finding):
        warnings.append("The test tool did not run properly, so a bug has not been confirmed.")
    return warnings