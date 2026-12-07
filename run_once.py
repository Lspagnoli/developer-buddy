"""Run one live investigation from the terminal (no Streamlit).

    python run_once.py calculator
    python run_once.py task_counter "Suggest one next test."

Reads GEMINI_API_KEY / GEMINI_MODEL / GEMINI_FALLBACK_MODEL from .streamlit/secrets.toml.
Each run spends about 3 model requests of your daily free quota.
"""
import json
import sys
import tomllib
from pathlib import Path

from agent import DEFAULT_TASK, run_agent
from llm import GeminiLLM, LLMError, load_config

secrets_path = Path(__file__).parent / ".streamlit" / "secrets.toml"
secrets = tomllib.loads(secrets_path.read_text()) if secrets_path.exists() else {}

case_id = sys.argv[1] if len(sys.argv) > 1 else "calculator"
task = sys.argv[2] if len(sys.argv) > 2 else DEFAULT_TASK

try:
    llm = GeminiLLM(load_config(secrets))
except LLMError as err:
    sys.exit(err.user_message)

result = run_agent(case_id, task, llm)

print(f"\n=== {result['buddy']} | case: {case_id} | status: {result['status']} | "
      f"model calls: {result['model_calls']} | tool runs: {result['tool_calls']} | "
      f"models: {', '.join(result['models_used']) or '-'}")
for step in result["trace"]:
    print(f"\n[{step['step']}] {step['action']}\n    why:    {step['reason']}\n"
          f"    result: {step['result']}\n    next:   {step['next']}")
if result["checks"]:
    print(f"\n--- Verdict (from pytest exit code): {result['checks']['label']}\n{result['checks']['excerpt']}")
if result["report"]:
    print("\n--- Report")
    for key, value in result["report"].items():
        print(f"{key}: {value}")
for w in result["warnings"]:
    print(f"WARNING: {w}")
if result["error"]:
    print(f"\nERROR: {result['error']['message']}")

out = Path(__file__).parent / "replays" / f"{case_id}_latest.json"
out.parent.mkdir(exist_ok=True)
out.write_text(json.dumps(result, indent=2))
print(f"\nSaved full run to {out.relative_to(Path(__file__).parent)}")
