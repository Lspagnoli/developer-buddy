import streamlit as st

import agent
from ui import content
from ui.case_viewer import render_case_viewer
from ui.header import render_header
from ui.render import render_result
from ui.replays import list_replays, load_replay, replay_label
from ui.runner import run_live
from ui.state import clear_result, init_state, reset_all

st.set_page_config(page_title=f"{content.APP_TITLE}: Bug Detective", layout="centered")
init_state()


def sidebar():
    with st.sidebar:
        st.header("About")
        st.markdown(content.NAME_STORY)
        st.markdown(
            "**How it works**\n1. Reads the case's requirements and code.\n2. Runs the supplied tests.\n"
            "3. Explains the most important result.\n\n"
            f"Limits: {agent.MAX_TOOL_CALLS} tool runs and {agent.MAX_MODEL_CALLS} model calls per investigation."
        )
        st.header("Words to know")
        for term, meaning in content.GLOSSARY.items():
            with st.expander(term):
                st.write(meaning)


def investigate_tab():
    st.selectbox("Choose a classroom case", list(content.CASES), format_func=content.CASES.get,
                 key="case", on_change=clear_result)
    render_case_viewer(st.session_state.case)
    st.text_area("What should SHELLgrammite do?", key="task", max_chars=500, height=90, help=content.TASK_HELP)
    st.checkbox("Force a fresh live run (skip the cache)", key="force_fresh")
    run_col, reset_col, _ = st.columns([1.3, 1, 2])
    run_clicked = run_col.button("🔎 Run my buddy", type="primary", use_container_width=True)
    reset_col.button("↺ Reset", on_click=reset_all, use_container_width=True)
    if run_clicked:
        with st.spinner(content.SPINNER):
            result, source = run_live(st.session_state.case, st.session_state.task,
                                      st.session_state.get("force_fresh", False))
        st.session_state.result, st.session_state.source = result, source
    if st.session_state.result is not None:
        st.divider()
        render_result(st.session_state.result, st.session_state.source)


def replay_tab():
    st.markdown(
        "Saved runs are kept for times when the model service is unavailable. "
        "**A replay shows an earlier result. It is never a fresh run.**"
    )
    replays = list_replays()
    if not replays:
        st.info("No saved runs yet.")
        return
    choice = st.selectbox("Choose a saved run", replays, format_func=replay_label)
    if st.button("📼 Show this saved run"):
        st.session_state.replay = load_replay(choice)
        st.session_state.replay_name = choice.name
    if st.session_state.replay is not None:
        st.divider()
        render_result(st.session_state.replay, "replay", st.session_state.replay_name)


sidebar()
render_header()
investigate, replay = st.tabs(["🔎 Investigate", "📼 Replay a saved run"])
with investigate:
    investigate_tab()
with replay:
    replay_tab()