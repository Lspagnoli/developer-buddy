<p align="center">
  <img src="docs/assets/shellgrammite-logo.png" alt="SHELLgrammite dobsonfly logo" width="420">
</p>

<h1 align="center">SHELLgrammite</h1>

<p align="center"><b>A Bug Detective for beginner programmers</b><br>
<a href="https://shellgrammite.streamlit.app">Live app</a> · <a href="docs/DESIGN.md">Design note</a> · <a href="docs/evaluation">Evaluation</a></p>

**What it is:** SHELLgrammite is a tool-using AI agent that investigates a small Python program: it reads the written requirements, runs the real pytest tests, and explains the most important result in plain language, backed by the actual test output.

**Live app:** [shellgrammite.streamlit.app](https://shellgrammite.streamlit.app). Choose a classroom case and click **Run my buddy**. The **Replay a saved run** tab shows a clearly labeled earlier run if the model service is unavailable.

![Case report for the calculator case](docs/evaluation/1c%20calculator%20finding%20and%20suggestion.jpg)

The name joins *shell*, the terminal where tests run, with *hellgrammite*, the dobsonfly larva: a real bug that hunts other bugs.

## How it works

1. The user picks a case and a request.
2. The model (Gemini) replies with one JSON action: `inspect_case`, `run_checks`, or `final_answer`.
3. The controller validates the action, runs the real tool, records it in the activity trace, and sends the observation back to the model.
4. This repeats until the model gives its final report, with at most 4 tool runs and 5 model calls.
5. The app shows the report next to a verdict taken from pytest's exit code, not from the model.

```
app.py ──► ui/ (state, runner, render, replays, case_viewer, header, content)
              │
              ▼
          agent.py ──reads──► system_prompt.txt
            │   │
            │   └──asks──► llm.py ──► Gemini (gemini-3.5-flash-lite, fallback gemini-3.1-flash-lite)
            │
            └──runs──► tools.py ──► sample_code/ + tests/ (supplied, unchanged)
```

## Design decisions

- **The verdict comes from pytest, not the AI.** Exit code 0 means the supplied checks passed, 1 means a test failed, and anything else (or a timeout) means the test tool failed, which is not evidence of a bug.
- **The model cannot finish early.** A final answer is rejected until both tools have run, and every rejection appears in the trace.
- **Every model action is validated.** Malformed JSON, unknown tools, and requests for a different case are rejected with feedback, without crashing or looping.
- **Evidence and suggestions are kept apart.** Suggested fixes are labeled as behavior changes for the developer to decide; the agent never edits code.
- **Honest failure handling.** Transient model errors are retried, then sent to a fallback model. Quota or outage errors are shown plainly, and saved replays are always labeled as replays.
- **Proof that observations reach the model.** Every run records the exact conversation with the model, viewable in the app.

The full design note is in [docs/DESIGN.md](docs/DESIGN.md), and the agent's instructions are in [system_prompt.txt](system_prompt.txt).

## Run it locally

Requires Python 3.11 or newer (tested on 3.13.7) and a Gemini API key.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Create `.streamlit/secrets.toml` (it is ignored by Git):

```toml
GEMINI_API_KEY = "your-key"
GEMINI_MODEL = "gemini-3.5-flash-lite"
GEMINI_FALLBACK_MODEL = "gemini-3.1-flash-lite"
```

Then start the app, or run one investigation from the terminal:

```bash
python -m streamlit run app.py
python run_once.py calculator
```

## Tests

```bash
python -m pytest -q agent_tests
```

21 offline tests cover the agent loop and the model wrapper with a scripted fake model, so they use no API quota. The supplied tests in `tests/` are the classroom cases the agent investigates; some of them fail on purpose.

Evaluation screenshots for the five required scenarios are in [docs/evaluation](docs/evaluation).

## Project structure

| Path | Purpose |
|---|---|
| `app.py` | Streamlit entry point |
| `ui/` | Page layout, session state, live runs and cache, rendering, replays, read-only case viewer |
| `agent.py` | Bounded agent loop, action validation, exit-code verdict |
| `llm.py` | Gemini wrapper with retry, fallback, and readable errors |
| `system_prompt.txt` | The agent's instructions and evidence rules |
| `run_once.py` | Run one investigation from the terminal |
| `agent_tests/` | Offline tests for the agent and model wrapper |
| `replays/` | Saved runs shown in the Replay tab |
| `tools.py`, `sample_code/`, `tests/`, `case_requirements.json` | Supplied course starter files (unchanged) |
| `docs/` | Design note, evaluation screenshots, logo, and the original starter README |

Built for SSW 625 (Fall 2026). The original course starter instructions are in [docs/STARTER_README.md](docs/STARTER_README.md).