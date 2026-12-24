"""Changes being tried in the Workbench, kept apart from the saved portfolio.

A mix is {ticker: shares}. Changing one weight rescales the others, so the
total value stays the same. Nothing here saves; the page does that on request.
"""
import streamlit as st

from streamlit_app import portfolio as pf


def _covered(p, prices):
    return {t: n for t, n in (p.shares if p else {}).items() if t in prices}


def _begin(p, prices, shares):
    ss = st.session_state
    ss["mix_of"] = dict(p.shares) if p else {}      # which portfolio this is a copy of
    ss["mix_base"] = _covered(p, prices)
    ss["mix"] = shares
    ss["mix_history"] = []


def open(p, prices):
    """Start from the saved portfolio, or carry on if changes are in progress."""
    ss = st.session_state
    if "mix" not in ss or ss["mix_of"] != (p.shares if p else {}):
        _begin(p, prices, _covered(p, prices))


def propose_weights(p, weights, prices):
    """Put a suggested set of weights in as an unsaved change."""
    base = _covered(p, prices)
    value = pf.total_value(base, prices) or pf.TEMPLATE_VALUE
    known = {t: w for t, w in weights.items() if t in prices}
    total = sum(known.values())
    _begin(p, prices, pf.shares_for({t: w / total for t, w in known.items()}, value, prices))


def get():
    return st.session_state["mix"]


def base():
    return st.session_state["mix_base"]


def changed():
    a, b = get(), base()
    return a.keys() != b.keys() or any(abs(a[t] - b[t]) > 1e-9 * max(a[t], b[t]) for t in a)


def can_undo():
    return bool(st.session_state["mix_history"])


def set_weights(weights, prices):
    st.session_state["mix_history"].append(get())
    st.session_state["mix"] = pf.shares_for(weights, pf.total_value(get(), prices), prices)


def set_weight(ticker, new, prices):
    """0 removes a holding. The last one can't be removed."""
    if new <= 0 and set(get()) <= {ticker}:
        return
    set_weights(pf.shift_weight(pf.weights(get(), prices), ticker, new), prices)


def undo():
    if can_undo():
        st.session_state["mix"] = st.session_state["mix_history"].pop()


def reset():
    st.session_state["mix"] = dict(base())
    st.session_state["mix_history"] = []


def to_save(p):
    """Share counts to save, keeping holdings the app has no prices for."""
    rounded = {t: round(n, 6) or n for t, n in get().items()}
    return {**rounded, **{t: n for t, n in (p.shares if p else {}).items() if t not in base() and t not in rounded}}
