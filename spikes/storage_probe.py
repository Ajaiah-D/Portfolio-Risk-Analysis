"""Throwaway: can a Streamlit component save to the visitor's browser and read
it back after the browser is closed? Deploy separately, never from main."""
import json

import streamlit as st

JS = """
export default function({ data, setStateValue }) {
  const KEY = "storage-probe";
  let result;
  try {
    if (data.write !== null) localStorage.setItem(KEY, data.write);
    if (data.clear) localStorage.removeItem(KEY);
    result = { ok: true, stored: localStorage.getItem(KEY), id: data.id };
  } catch (e) {
    result = { ok: false, stored: null, id: data.id, error: String(e) };
  }
  setStateValue("result", result);
}
"""
probe = st.components.v2.component("storage_probe", js=JS)

st.title("Browser saving test")
st.session_state.setdefault("job", {"id": 0, "write": None, "clear": False})


def queue(write=None, clear=False):
    st.session_state.job = {"id": st.session_state.job["id"] + 1, "write": write, "clear": clear}


st.text_input("Made-up text to save", "hello", key="note")
st.button("Save", on_click=lambda: queue(json.dumps({"note": st.session_state.note, "v": 1})))
st.button("Clear", on_click=lambda: queue(clear=True))

result = probe(data=st.session_state.job, key="probe", on_result_change=lambda: None).result
if result is None:
    st.info("Reading from your browser…")
else:
    st.json(dict(result))
