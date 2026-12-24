"""Holdings: the new app. Run with `streamlit run streamlit_app/holdings_app.py`.

Portfolio_Analyzer.py stays the live app until the switch over.
"""
import sys

import streamlit as st

sys.path.insert(0, ".")
from streamlit_app import data_access, links, market, storage, ui
from streamlit_app.views import home, workbench

NAME = "Holdings"

st.set_page_config(page_title=NAME, page_icon="📊", layout="wide", initial_sidebar_state="collapsed")

try:
    market.ensure_database()
except data_access.DataUnavailable as e:
    st.error(f"Price data couldn't be downloaded: {e}")
    st.stop()

pages = {
    "home": st.Page(home.page, title="Home", url_path="home", default=True),
    "workbench": st.Page(workbench.page, title="Workbench", url_path="workbench"),
    "glossary": st.Page("pages/Glossary.py", title="Glossary", url_path="glossary"),
}
current = st.navigation(list(pages.values()), position="hidden")
links.register(**pages)
shared = links.capture()
ui.inject_css()
ready = storage.connect()

with st.container(horizontal=True, vertical_alignment="center", key="nav"):
    st.html(f'<span class="brand">{NAME}</span>', width="content")
    for p in pages.values():
        st.page_link(p, width="content")

if ready and shared and links.open_captured(storage.get()):
    links.go("workbench")
elif ready:
    current.run()
else:
    st.caption("Opening your portfolio…")
    st.button("Continue without waiting", on_click=storage.skip)
