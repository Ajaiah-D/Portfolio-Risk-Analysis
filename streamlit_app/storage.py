"""The visitor's portfolio: held in the session, saved in their own browser.

Nothing is written on the server. A small component reads the saved text once
when the page opens and writes it again after each change. If the browser
refuses, the app carries on and `can_save()` turns False.
"""
import uuid

import streamlit as st

from streamlit_app import portfolio as pf

# Each job runs once. Without the `done` check, every rerun would write again,
# and an idle tab could overwrite a newer portfolio saved from another tab.
_JS = """
const KEY = "holdings-portfolio";
let done;
export default function({ data, setStateValue }) {
  if (data.id === done) return;
  done = data.id;
  const result = { id: data.id, ok: true, stored: null };
  try {
    if (data.op === "read") result.stored = localStorage.getItem(KEY);
    if (data.op === "write") localStorage.setItem(KEY, data.text);
    if (data.op === "clear") localStorage.removeItem(KEY);
  } catch (e) {
    result.ok = false;
  }
  setStateValue("result", result);
}
"""


def _queue(op, text=None):
    st.session_state["_job"] = {"id": uuid.uuid4().hex, "op": op, "text": text}


def connect():
    """Call once per run, before any page. Returns False while the browser has
    not answered yet."""
    ss = st.session_state
    if "_job" not in ss:
        _queue("read")
        ss["_first_job"] = ss["_job"]["id"]
    component = st.components.v2.component("holdings_storage", js=_JS)
    result = component(data=ss["_job"], key="_storage", on_result_change=lambda: None).result
    if result and result["id"] in (ss["_job"]["id"], ss["_first_job"]):
        ss["_can_save"] = result["ok"]
        if result["id"] == ss["_first_job"] and not ss.get("_read"):
            ss["_read"] = True
            if result["stored"] and get() is None:
                try:
                    ss["portfolio"] = pf.loads(result["stored"])
                except pf.PortfolioError as e:
                    ss["_load_error"] = str(e)
    return bool(ss.get("_read") or get() is not None or ss.get("_skipped"))


def skip():
    """Stop waiting for a browser that isn't answering."""
    st.session_state["_skipped"] = True


def get():
    return st.session_state.get("portfolio")


def is_demo():
    return bool(st.session_state.get("demo"))


def can_save():
    return st.session_state.get("_can_save", False)


def load_error():
    return st.session_state.get("_load_error")


def put(p):
    """Replace the portfolio, saving it unless it is the sample. The write
    happens on the next run, so call this from a callback or before st.rerun()."""
    st.session_state["portfolio"] = p
    if not is_demo():
        st.session_state.pop("_load_error", None)
        _queue("write", pf.dumps(p))


def open_new(p, demo=False):
    """Start with a different portfolio, forgetting anything noted about the last."""
    for k in ("since", "visit_checked", "suspects"):
        st.session_state.pop(k, None)
    st.session_state["demo"] = demo
    put(p)


def close_demo():
    st.session_state["demo"] = False
    st.session_state["portfolio"] = None


def delete():
    st.session_state["portfolio"] = None
    _queue("clear")
