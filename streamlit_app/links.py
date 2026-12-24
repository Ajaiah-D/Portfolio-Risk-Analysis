"""Moving between pages, and share links that carry tickers and percentages
but never share counts or dollar amounts."""
from urllib.parse import urlencode, urlsplit, urlunsplit

import streamlit as st

from streamlit_app import market, mix
from streamlit_app import portfolio as pf

_PERIODS = {"1": "1Y", "3": "3Y", "5": "5Y", "10": "10Y"}


def register(**pages):
    st.session_state["_pages"] = pages


def go(name):
    st.switch_page(st.session_state["_pages"][name])


def share_url(weights, page_url):
    """The app's front page with this mix in the address."""
    parts = urlsplit(page_url or "")
    path = parts.path.rstrip("/")
    for name in ("workbench", "home", "Glossary"):
        path = path.removesuffix(f"/{name}")
    return urlunsplit((parts.scheme, parts.netloc, path + "/", urlencode(pf.share_params(weights)), ""))


def _rate(text):
    """The risk-free rate, in percent, that the first version put in its links."""
    try:
        rate = float(text)
    except (TypeError, ValueError):
        return None
    return round(rate, 1) if 0 <= rate <= 10 else None


def capture():
    """Remember a mix from the address, then clear the address. Returns True
    when there is one waiting to be opened."""
    ss = st.session_state
    if "t" in st.query_params:
        ss["_incoming"] = (pf.weights_from_params(st.query_params.to_dict()),
                           _PERIODS.get(st.query_params.get("h", "")), _rate(st.query_params.get("r")))
        st.query_params.clear()
    return "_incoming" in ss


def open_captured(p):
    """Open the captured mix as an unsaved change. Returns False if none of it
    is usable. Call once the visitor's own portfolio has been read."""
    from streamlit_app import ui
    ss = st.session_state
    weights, period, rate = ss.pop("_incoming")
    prices = market.prices_now({*weights, *(p.shares if p else {})})
    known = {t: w for t, w in weights.items() if t in prices}
    ss["_dropped"] = sorted(weights.keys() - known.keys())
    if not known:
        return False
    if period:
        ui.keep_set("wb_period", period)
    if rate is not None and p is None:      # never over the visitor's own saved rate
        ui.keep_set("wb_rf", rate)
    mix.propose_weights(p, known, prices)
    ss["mix_is_shared"] = True
    return True
