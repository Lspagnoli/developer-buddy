import json
from pathlib import Path

import streamlit as st

import tools

CASES_FILE = Path(tools.__file__).resolve().parent / "case_requirements.json"


@st.cache_data(show_spinner=False)
def case_files(case_id: str) -> tuple[dict, dict]:
    case = tools.inspect_case(case_id)
    paths = json.loads(CASES_FILE.read_text())[case_id]
    return case, paths


def render_case_viewer(case_id: str):
    case, paths = case_files(case_id)
    with st.expander("📂 See the code for this case (read-only)"):
        st.caption(
            "These are the exact files SHELLgrammite will investigate. "
            "You can read them here, but nothing can be edited, uploaded, or run from this panel."
        )
        rules_tab, source_tab, tests_tab = st.tabs(
            ["Requirements", Path(paths["source"]).name, Path(paths["tests"]).name]
        )
        with rules_tab:
            st.caption("From case_requirements.json: the written rules that define correct behavior.")
            for number, rule in enumerate(case["requirements"], 1):
                st.markdown(f"{number}. {rule}")
        with source_tab:
            st.caption(f"{paths['source']}: the program being investigated.")
            st.code(case["source_code"], language="python", line_numbers=True)
        with tests_tab:
            st.caption(f"{paths['tests']}: the supplied tests that run_checks executes.")
            st.code(case["test_code"], language="python", line_numbers=True)