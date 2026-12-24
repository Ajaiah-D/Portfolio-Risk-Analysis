"""The new app end to end. Needs the local price database, like test_app.py."""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import json

import pytest
import streamlit
from streamlit.testing.v1 import AppTest

from streamlit_app import portfolio as pf

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
APP = os.path.join(ROOT, "streamlit_app", "holdings_app.py")

pytestmark = [
    pytest.mark.skipif(not os.path.exists("data/portfolio_data.db"), reason="price database not present"),
    # Older test runners can't load browser components. requirements.txt pins 1.64.
    pytest.mark.skipif(tuple(map(int, streamlit.__version__.split(".")[:2])) < (1, 64),
                       reason="needs the pinned Streamlit version"),
]


def run(portfolio=None, **state):
    """The app as it is once the browser has answered."""
    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["_read"] = True
    at.session_state["_can_save"] = True
    if portfolio is not None:
        at.session_state["portfolio"] = portfolio
    for k, v in state.items():
        at.session_state[k] = v
    at.run()
    assert not at.exception, at.exception
    return at


def click(at, label):
    next(b for b in at.button if b.label == label).click().run()
    assert not at.exception, at.exception
    return at


def page_html(at):
    return " ".join(h.proto.body for h in at.get("html"))


def saved(at):
    job = at.session_state["_job"]
    return json.loads(job["text"]) if job["op"] == "write" else job["op"]


def test_waits_for_the_browser_but_never_gets_stuck():
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception
    click(at, "Continue without waiting")
    assert "See what your portfolio" in page_html(at)


def test_template_opens_home_and_is_saved():
    at = click(run(), "Broad market")
    assert "$10,000" in page_html(at)
    assert set(saved(at)["shares"]) == {"VTI", "GLD"}


def test_demo_is_never_saved():
    at = click(run(), "See the demo")
    assert "Sample portfolio" in page_html(at)
    assert at.session_state["_job"]["op"] == "read"
    click(at, "Build my own")
    assert "See what your portfolio" in page_html(at)
    assert at.session_state["_job"]["op"] == "read"


def test_adding_holdings_by_hand():
    at = run()
    at.selectbox[0].set_value("AAPL")
    at.number_input[0].set_value(2.5)
    click(at, "Add holding")
    click(at, "Build my portfolio")
    assert saved(at)["shares"] == {"AAPL": 2.5}


def test_a_visit_is_recorded_and_the_change_shown():
    from streamlit_app import market
    then = market.prices_on(("AAPL",), "2026-09-01")
    at = run(pf.Portfolio({"AAPL": 3.0}, last_visit="2026-09-01", last_prices=then))
    assert "Change since your last visit, Sep 1, 2026" in page_html(at)
    assert saved(at)["last_visit"] == market.latest_date()


def test_a_split_is_asked_about_before_anything_is_saved():
    from streamlit_app import market
    then = market.prices_on(("AAPL", "KO"), "2026-09-01")
    at = run(pf.Portfolio({"AAPL": 3.0, "KO": 1.0}, last_visit="2026-09-01",
                          last_prices={**then, "AAPL": then["AAPL"] * 10}))
    assert "10-for-1" in page_html(at)
    assert at.session_state["_job"]["op"] == "read"
    click(at, "Change to 30 shares")
    assert saved(at)["shares"]["AAPL"] == 30
    assert saved(at)["last_visit"] == market.latest_date()
    assert "10-for-1" not in page_html(at)


def test_an_unknown_ticker_is_kept_and_named():
    at = run(pf.Portfolio({"AAPL": 1.0, "ZZZZ": 5.0}))
    assert any("ZZZZ (not in the price data)" in w.value for w in at.warning)
    assert saved(at)["shares"]["ZZZZ"] == 5


def test_only_unknown_tickers():
    at = run(pf.Portfolio({"ZZZZ": 5.0}))
    assert "None of these holdings" in page_html(at)


def test_holdings_never_reach_the_address_bar():
    at = click(run(), "Tech heavy")
    assert not at.query_params


def test_editing_saves_new_share_counts_and_removals(monkeypatch):
    # AppTest closes a dialog on every rerun, so call what "Save changes" calls.
    from streamlit_app.views import home
    ss = {"portfolio": pf.Portfolio({"AAPL": 1.0, "KO": 2.0}, cost={"KO": 50.0}),
          home.EDIT: {"AAPL": 7.5}, "edit_AAPL": 7.5}
    monkeypatch.setattr(streamlit, "session_state", ss)
    home._save_edit()
    job = json.loads(ss["_job"]["text"])
    assert job["shares"] == {"AAPL": 7.5} and job["cost"] == {}
    assert home.EDIT not in ss and "edit_AAPL" not in ss


def test_restoring_a_backup():
    at = run()
    at.file_uploader[0].set_value(("b.json", pf.dumps(pf.Portfolio({"KO": 4.0})).encode(), "application/json")).run()
    click(at, "Restore 1 holdings")
    assert saved(at)["shares"] == {"KO": 4.0}


def test_a_bad_backup_is_refused():
    at = run()
    at.file_uploader[0].set_value(("b.json", b"{}", "application/json")).run()
    assert "isn't a portfolio backup" in at.error[0].value


def test_a_browser_that_cannot_save_says_so():
    at = run(pf.Portfolio({"AAPL": 1.0}), _can_save=False)
    assert any("isn't saving" in w.value for w in at.warning)
