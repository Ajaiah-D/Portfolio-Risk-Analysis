import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from streamlit_app import overview, ui


def test_money_and_percentages():
    assert ui.usd(-1234.4) == "−$1,234"
    assert ui.usd(-0.2, signed=True) == "$0"
    assert ui.usd(5, signed=True) == "+$5"
    assert ui.pct(-0.0849) == "−8.5%"
    assert ui.pct(-0.00001) == "0.0%"


def test_share_counts_stay_readable():
    assert ui.count(12345) == "12,345"
    assert ui.count(12.34567) == "12.3457"
    assert ui.count(20.0) == "20"
    assert ui.count(0.5) == "0.5"
    assert ui.count(0.00001) == "0.00001"


def test_names_are_escaped():
    row = overview.Row("A", 1, 1, 1, 1, 0)
    assert "<script>" not in ui.holdings_html([row], {"A": "<script>"})


def test_stylesheet_has_no_tags_inside():
    # st.html silently drops the whole <style> block if anything in it, even a
    # comment, looks like a tag. The page then loses all its styling.
    import re
    body = ui._CSS.strip().removeprefix("<style>").removesuffix("</style>")
    assert not re.search(r"<[/!\w]", body)
