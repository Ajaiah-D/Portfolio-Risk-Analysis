"""Restoring a backup file."""
import streamlit as st

from streamlit_app import portfolio as pf
from streamlit_app import storage

MAX_BYTES = 100_000


def uploader(replacing):
    """`replacing` is the number of holdings that would be lost, 0 if none."""
    file = st.file_uploader("Restore from a backup file", type="json", max_upload_size=1)
    if file is None:
        return
    try:
        if file.size > MAX_BYTES:
            raise pf.PortfolioError("This isn't a portfolio backup file.")
        p = pf.loads(file.getvalue().decode("utf-8", errors="replace"))
    except pf.PortfolioError as e:
        st.error(str(e))
        return
    if replacing:
        st.warning(f"This replaces your {replacing} current holdings with the {len(p.shares)} in the file.")
    st.button(f"Restore {len(p.shares)} holdings", type="primary",
              on_click=storage.open_new, args=(p,))
