"""Entering holdings. Used on the first visit and in Home's edit window."""
import streamlit as st

from streamlit_app import market
from streamlit_app import portfolio as pf


def _label(t):
    return f"{t}, {market.name(t)}"


def _remove(key, ticker):
    st.session_state[key].pop(ticker, None)


def holdings(key):
    """Edit the {ticker: shares} dict in st.session_state[key]."""
    draft = st.session_state.setdefault(key, {})
    if len(draft) < pf.MAX_HOLDINGS:
        with st.form(f"{key}_add", clear_on_submit=True, border=False):
            ticker = st.selectbox("Stock or fund", market.tradable(), index=None, format_func=_label,
                                  placeholder="Type a ticker or company name")
            count = st.number_input("Shares", min_value=0.0, value=None, format="%.10g",
                                    placeholder="How many you own")
            if st.form_submit_button("Add holding"):
                if not ticker or not count:
                    st.warning("Pick a stock or fund and enter how many shares you own.")
                else:
                    draft[ticker] = draft.get(ticker, 0.0) + count
                    st.session_state[f"{key}_{ticker}"] = draft[ticker]
    else:
        st.caption(f"A portfolio can have up to {pf.MAX_HOLDINGS} holdings.")

    for t in list(draft):
        st.session_state.setdefault(f"{key}_{t}", draft[t])
        with st.container(horizontal=True, vertical_alignment="bottom"):
            n = st.number_input(f"{_label(t)} shares", min_value=0.0001, step=1.0,
                                format="%.10g", key=f"{key}_{t}")
            st.button("Remove", key=f"{key}_rm_{t}", on_click=_remove, args=(key, t))
        draft[t] = float(n)
    return draft


def clear(key):
    for k in [k for k in st.session_state if str(k) == key or str(k).startswith(f"{key}_")]:
        del st.session_state[k]


def finished(shares, base=None):
    """A portfolio with these shares, stamped with today's prices."""
    p = pf.with_shares(base or pf.Portfolio(), shares)
    return pf.stamp(p, market.latest_date(), market.prices_now(shares))
