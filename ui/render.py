import streamlit as st

import agent

VERDICT_BOX = {"failed": st.error, "passed": st.success}


def md(text) -> str:
    return str(text).replace("$", "\\$")


def render_banner(result: dict, source: str, replay_name: str | None = None):
    when = (result.get("started_at") or "").replace("T", " ").replace("+00:00", " UTC")
    if source == "replay":
        st.warning(
            f"📼 **SAVED REPLAY, not a fresh run.** Recorded {when} from `{replay_name}`. "
            "Use the Investigate tab for a live run."
        )
    elif source == "cached":
        st.info(
            f"♻️ **Cached result of a live run from {when}.** Someone sent this exact request "
            "recently, so no model quota was spent. Tick *Force a fresh live run* to run it again."
        )
    elif result.get("status") != "model_error":
        st.success(f"🟢 **Live run** started {when}.")


def render_trace(result: dict):
    st.subheader("🔎 Activity trace")
    st.caption("Each step: what the buddy asked for, why, what the real tool returned, and what happened next.")
    for step in result.get("trace", []):
        with st.container(border=True):
            st.markdown(f"**{step['step']}. {md(step['action'])}**")
            st.markdown(
                f"**Why:** {md(step['reason'])}  \n"
                f"**Result:** {md(step['result'])}  \n"
                f"**Next:** {md(step['next'])}"
            )
    models = ", ".join(result.get("models_used") or []) or "none"
    st.caption(
        f"Model calls: {result.get('model_calls', 0)} of {agent.MAX_MODEL_CALLS} · "
        f"Tool runs: {result.get('tool_calls', 0)} of {agent.MAX_TOOL_CALLS} · Model: {models}"
    )


def render_evidence(result: dict):
    checks, report = result.get("checks"), result.get("report")
    st.markdown("#### Observed evidence")
    st.caption("Facts from the tools. The pass/fail verdict comes from pytest's exit code, not from the AI.")
    st.markdown(f"**Case:** `{result['case_id']}`")
    if report:
        st.markdown(f"**Relevant requirement:** {md(report['requirement'])}")
    if result.get("requirements"):
        with st.expander("All written requirements for this case"):
            for rule in result["requirements"]:
                st.markdown(f"- {md(rule)}")
    if checks:
        box = VERDICT_BOX.get(checks["verdict"], st.warning)
        box(f"**Test status: {checks['label']}.** {checks['meaning']}")
        st.caption(f"Command: `{checks.get('command') or 'n/a'}` · Exit code: {checks.get('exit_code', 'n/a')}")
        st.code(checks["excerpt"], language="text")
    else:
        st.warning("**Test status: not run.** The tests never ran in this investigation, so nothing was confirmed.")
    if report:
        st.markdown(f"**Most important finding:** {md(report['finding'])}")
        st.markdown(f"**SHELLgrammite's explanation:** {md(report['explanation'])}")
    for warning in result.get("warnings", []):
        st.warning(f"⚠️ **Consistency check:** {warning} Trust the test status above.")


def render_suggestions(result: dict):
    report = result.get("report")
    if report:
        st.markdown("#### Suggestions (not verified)")
        st.caption("Ideas for you, the developer, to judge. SHELLgrammite never changes the bundled code.")
        st.markdown(f"**Suggested next step:** {md(report['next_step'])}")
        st.markdown(f"**Limitation:** {md(report['limitation'])}")
    elif result.get("status") == "budget_exhausted":
        st.warning(
            "The buddy reached its step limit before writing a report. The evidence above is real, "
            "but there is no AI conclusion for this run."
        )


def render_transcript(result: dict):
    transcript = result.get("transcript")
    if not transcript:
        return
    with st.expander("🧾 Exact conversation with the model (proof that tool results reached it)"):
        st.caption(
            f"Prompt version {result.get('system_prompt_version', 'n/a')}. "
            "'user' messages are sent by this app; 'model' messages are Gemini's replies."
        )
        for i, message in enumerate(transcript, 1):
            st.markdown(f"**{i}. {message['role']}**")
            st.code(message["text"], language="json" if message["role"] == "model" else "text")


def render_result(result: dict, source: str, replay_name: str | None = None):
    render_banner(result, source, replay_name)
    if result.get("status") == "error":
        st.error(result.get("error"))
        return
    if result.get("status") == "model_error":
        st.error(
            f"**The model is unavailable right now:** {result['error']['message']} "
            "No live conclusion was made, and nothing below is invented."
        )
        st.info("You can still see an earlier, clearly labeled run in the **Replay a saved run** tab.")
    if result.get("trace"):
        render_trace(result)
    if result.get("checks") or result.get("report"):
        st.subheader("📋 Case report")
        render_evidence(result)
        render_suggestions(result)
    render_transcript(result)