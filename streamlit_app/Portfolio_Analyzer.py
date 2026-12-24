"""Holdings: the app's entry point and menu. The pages live in views/.

The file keeps its original name because the deployed site points at it.
Run with `python -m streamlit run streamlit_app/Portfolio_Analyzer.py`.
"""
import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, ".")
from streamlit_app import data_access, links, market, storage, ui
from streamlit_app.views import glossary, home, workbench

NAME = "Holdings"
ICON = Path(__file__).parent / "assets" / "icon.svg"

st.set_page_config(page_title=NAME, page_icon=str(ICON), layout="wide", initial_sidebar_state="collapsed")

try:
    market.ensure_database()
except data_access.DataUnavailable as e:
    st.error(f"Price data couldn't be downloaded: {e}")
    st.stop()

pages = {
    "home": st.Page(home.page, title="Home", url_path="home", default=True),
    "workbench": st.Page(workbench.page, title="Workbench", url_path="workbench"),
    "glossary": st.Page(glossary.page, title="Glossary", url_path="Glossary"),
}
current = st.navigation(list(pages.values()), position="hidden")
links.register(**pages)
shared = links.capture()
ui.inject_css()
ready = storage.connect()

with st.container(horizontal=True, vertical_alignment="center", key="nav"):
    st.html(f'<span class="brand">{NAME}</span>', width="content")
    for p in pages.values():
        here = p.url_path == current.url_path
        with st.container(key="nav_here" if here else f"nav_{p.title}", width="content"):
            st.page_link(p, width="content")

if ready and shared and links.open_captured(storage.get()):
    links.go("workbench")
elif ready:
    current.run()
else:
    st.caption("Opening your portfolio…")
    st.button("Continue without waiting", on_click=storage.skip)
