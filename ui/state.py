import streamlit as st

import agent

DEFAULT_CASE = "calculator"


def init_state():
    defaults = {
        "case": DEFAULT_CASE,
        "task": agent.DEFAULT_TASK,
        "result": None,
        "source": None,
        "replay": None,
        "replay_name": None,
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def clear_result():
    st.session_state.result = None
    st.session_state.source = None


def reset_all():
    clear_result()
    st.session_state.case = DEFAULT_CASE
    st.session_state.task = agent.DEFAULT_TASK
    st.session_state.force_fresh = False
    st.session_state.replay = None
    st.session_state.replay_name = None