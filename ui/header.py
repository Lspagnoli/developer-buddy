import html
from pathlib import Path

import streamlit as st

from ui import content

LOGO_PATH = Path(__file__).resolve().parent / "assets" / "dobsonfly.txt"

HEADER_CSS = """
<style>
.sg-logo {display: flex; justify-content: center; overflow-x: auto; margin-bottom: 0.25rem;}
.sg-logo pre {
    background: transparent; border: none; margin: 0; padding: 0;
    font-family: Menlo, Consolas, "DejaVu Sans Mono", monospace;
    font-size: clamp(5px, 2.1vw, 9px); line-height: 1.0; color: #3E7C59;
}
.sg-title {text-align: center; margin: 0.25rem 0 0 0; padding: 0;}
.sg-tagline {text-align: center; color: #4A5A50; font-size: 1.1rem; margin: 0 0 1rem 0;}
</style>
"""


def render_header():
    logo = html.escape(LOGO_PATH.read_text()) if LOGO_PATH.exists() else ""
    logo_block = f'<div class="sg-logo"><pre>{logo}</pre></div>' if logo else ""
    st.html(
        HEADER_CSS
        + logo_block
        + f'<h1 class="sg-title">{content.APP_TITLE}</h1>'
        + f'<p class="sg-tagline">{content.TAGLINE}</p>'
    )
    st.markdown(content.DESCRIPTION)
    st.markdown(f"*{content.HOOK}*")