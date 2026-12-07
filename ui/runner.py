import hashlib
import time

import streamlit as st

import agent
import llm as llm_mod

CACHE_SECONDS = 6 * 60 * 60


@st.cache_resource(show_spinner=False)
def shared_cache() -> dict:
    return {}


@st.cache_resource(show_spinner=False)
def get_llm(api_key: str, model: str, fallback: str):
    return llm_mod.GeminiLLM(llm_mod.LLMConfig(api_key=api_key, model=model, fallback_model=fallback))


def prompt_version() -> str:
    return hashlib.sha256(agent.load_system_prompt().encode()).hexdigest()[:10]


def error_result(case_id: str, task: str, err: llm_mod.LLMError) -> dict:
    return {
        "mode": "live",
        "case_id": case_id,
        "task": task,
        "status": "model_error",
        "error": {"kind": err.kind, "message": err.user_message},
        "trace": [],
        "model_calls": 0,
        "tool_calls": 0,
        "models_used": [],
        "report": None,
        "checks": None,
        "requirements": None,
        "warnings": [],
        "started_at": None,
    }


def run_live(case_id: str, task: str, force: bool) -> tuple[dict, str]:
    config = llm_mod.load_config(st.secrets)
    task = task.strip() or agent.DEFAULT_TASK
    key = (case_id, task, config.model, prompt_version())
    cache = shared_cache()
    hit = cache.get(key)
    if hit and not force and time.time() - hit["saved"] < CACHE_SECONDS:
        return hit["result"], "cached"
    try:
        model = get_llm(config.api_key, config.model, config.fallback_model)
    except llm_mod.LLMError as err:
        return error_result(case_id, task, err), "live"
    result = agent.run_agent(case_id, task, model)
    if result["status"] == "completed":
        cache[key] = {"saved": time.time(), "result": result}
    return result, "live"