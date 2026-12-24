"""Glossary: every term in the app, searchable."""
import html

import streamlit as st

from streamlit_app import glossary, ui


def show(name):
    """Have the page open on one term."""
    ui.keep_set("gl_search", name)
    ui.keep_set("gl_section", "All")


def _term(t):
    example = f'<p class="m">{html.escape(t.example)}</p>' if t.example else ""
    formula = f"<code>{html.escape(t.formula)}</code>" if t.formula else ""
    return f'<div class="term"><h3>{html.escape(t.name)}</h3><p>{html.escape(t.text)}</p>{example}{formula}</div>'


def page():
    ui.show('<h1 class="say">Glossary</h1>')
    with st.container(horizontal=True, vertical_alignment="bottom", gap="medium"):
        ui.keep("gl_search", "")
        text = st.text_input("Search", placeholder="Try volatility or drawdown", key="gl_search", width=360)
        ui.keep("gl_section", "All")
        section = st.segmented_control("Section", ["All", *glossary.SECTIONS], key="gl_section") or "All"
    found = glossary.search(text, None if section == "All" else section)
    if not found:
        st.info("Nothing matches that. Try a shorter word, or choose All.")
    for name, terms in found.items():
        ui.heading(name)
        ui.show(f'<div class="terms">{"".join(_term(t) for t in terms)}</div>')
