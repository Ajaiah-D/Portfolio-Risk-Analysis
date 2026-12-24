"""Holdings: the new app. Run with `streamlit run streamlit_app/holdings_app.py`.

Portfolio_Analyzer.py stays the live app until the switch over.
"""
import sys

import streamlit as st

sys.path.insert(0, ".")
from streamlit_app import data_access, market, storage, ui
from streamlit_app.views import home

NAME = "Holdings"

st.set_page_config(page_title=NAME, page_icon="📊", layout="wide", initial_sidebar_state="collapsed")

try:
    market.ensure_database()
except data_access.DataUnavailable as e:
    st.error(f"Price data couldn't be downloaded: {e}")
    st.stop()

pages = [
    st.Page(home.page, title="Home", url_path="home", default=True),
    st.Page("pages/Glossary.py", title="Glossary", url_path="glossary"),
]
current = st.navigation(pages, position="hidden")
ui.inject_css()
ready = storage.connect()

with st.container(horizontal=True, vertical_alignment="center", key="nav"):
    st.html(f'<span class="brand">{NAME}</span>', width="content")
    for p in pages:
        st.page_link(p, width="content")

if ready:
    current.run()
else:
    st.caption("Opening your portfolio…")
    st.button("Continue without waiting", on_click=storage.skip)
