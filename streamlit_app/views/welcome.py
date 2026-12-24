"""First visit: enter holdings, start from a template, or look around."""
import streamlit as st

from streamlit_app import market, storage, ui
from streamlit_app import portfolio as pf
from streamlit_app.views import editor, restore

DRAFT = "draft"


def _build():
    shares = dict(st.session_state[DRAFT])
    editor.clear(DRAFT)
    storage.open_new(editor.finished(shares))


def _template(mix):
    prices = market.prices_now(mix)
    shares = {t: round(n, 4) for t, n in pf.shares_for(mix, pf.TEMPLATE_VALUE, prices).items()}
    storage.open_new(editor.finished(shares))


def _demo():
    storage.open_new(editor.finished(pf.DEMO), demo=True)


def page():
    if storage.load_error():
        st.warning(f"The portfolio saved in this browser couldn't be opened. {storage.load_error()} "
                   "It stays where it is until you build or restore another.")
    ui.show('<h1 class="say">See what your portfolio is really doing.</h1>'
            '<p class="lead">Add what you own to see how it has done, how risky it is, and what would '
            "change if you moved things around. No account needed.</p>")
    own, template, look = st.columns([1.3, 1, 1], gap="large")
    with own:
        ui.heading("Add my holdings", "Pick a stock or fund and how many shares you have.")
        draft = editor.holdings(DRAFT)
        if draft:
            st.button("Build my portfolio", type="primary", on_click=_build)
    with template:
        ui.heading("Start from a template", f"${pf.TEMPLATE_VALUE:,} split for you, ready to adjust.")
        for name, (about, mix) in pf.TEMPLATES.items():
            st.button(name, key=f"tpl_{name}", width="stretch", on_click=_template, args=(mix,))
            st.caption(about)
    with look:
        ui.heading("Just look around", "Opens a sample portfolio. It is never saved.")
        st.button("See the demo", width="stretch", on_click=_demo)
        restore.uploader(replacing=0)
    st.caption("Your portfolio is saved in this browser only. You can download a backup from Home at any time."
               if storage.can_save() else
               "This browser isn't letting the app save. You can still use everything, "
               "and download a backup from Home to restore next time.")
