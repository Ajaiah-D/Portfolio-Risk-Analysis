"""The app end to end, run headlessly. Needs the local price database, so these
are skipped on a fresh clone."""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import json

import pytest
import streamlit
from streamlit.testing.v1 import AppTest

from streamlit_app import metric_catalog as mc
from streamlit_app import portfolio as pf

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
APP = os.path.join(ROOT, "streamlit_app", "Portfolio_Analyzer.py")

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
    assert "ZZZZ (not in the price data)" in page_html(at)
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


# ── Workbench ────────────────────────────────────────────────────────────────
PF = pf.Portfolio({"AAPL": 5.0, "VTI": 10.0, "GLD": 4.0})


def open_workbench(portfolio=PF):
    """The page on its own: AppTest returns to Home after every st.switch_page."""
    at = AppTest.from_string("""
        import sys
        sys.path.insert(0, ".")
        from streamlit_app.views import workbench
        workbench.page()
    """, default_timeout=60)
    at.session_state["portfolio"] = portfolio
    at.run()
    assert not at.exception, at.exception
    return at


def press(at, key):
    at.button(key=key).click().run()
    assert not at.exception, at.exception
    return at


def view(at, name):
    at.segmented_control(key="wb_view").set_value(name).run()
    assert not at.exception, at.exception
    return at


def test_home_number_opens_its_metric():
    at = press(run(PF), "card_home_volatility")
    assert '<p class="m">Volatility</p>' in page_html(at)


def test_try_trimming_opens_half_the_size_unsaved():
    heavy = pf.Portfolio({"NVDA": 40.0, "GLD": 20.0, "JNJ": 20.0})
    at = run(heavy)
    before = pf.weights(heavy.shares, at.session_state["portfolio"].last_prices)["NVDA"]
    click(at, "Try trimming NVDA")
    assert at.slider(key="w_NVDA").value == pytest.approx(before * 50, abs=.1)
    assert at.session_state["portfolio"].shares == heavy.shares


def newest_holding():
    """A mix whose history is cut short by the most recently listed stock."""
    from data import helpers
    con = helpers.sqlite3.connect(helpers.DB_PATH)
    ticker = con.execute("SELECT ticker FROM daily_prices GROUP BY ticker "
                         "HAVING COUNT(*) > 60 ORDER BY MIN(date) DESC LIMIT 1").fetchone()[0]
    con.close()
    return ticker


def test_every_metric_opens_with_a_short_history():
    ticker = newest_holding()
    portfolio = pf.Portfolio({"AAPL": 5.0, ticker: 5.0})
    assert any("less than the 5Y selected" in c.value for c in open_workbench(portfolio).caption)
    test_every_metric_opens(portfolio)


@pytest.mark.parametrize("portfolio", [PF, pf.Portfolio({"AAPL": 1.0})], ids=["mix", "one holding"])
def test_every_metric_opens(portfolio):
    at = open_workbench(portfolio)
    for card in mc.CARDS.values():
        press(at, f"card_{card}")
        rows = [b.key for b in at.button if str(b.key).startswith("row_")]
        for row in rows:
            press(at, row)
            assert "nan" not in page_html(at)
            press(at, f"card_{card}")


def test_every_view_opens():
    at = open_workbench()
    for name in ("Asset metrics", "Optimizer", "Monte Carlo"):
        view(at, name)
    assert "of the simulations reached" in page_html(at)


def test_a_slider_changes_the_mix_but_not_the_portfolio():
    at = open_workbench()
    at.slider(key="w_AAPL").set_value(80.0).run()
    assert not at.exception
    assert "saved mix is" in page_html(at)
    assert at.session_state["portfolio"].shares == PF.shares
    click(at, "Undo")
    assert "saved mix is" not in page_html(at)


def test_saving_a_mix():
    at = open_workbench()
    press(at, "wb_rm_GLD")
    click(at, "Save this mix")
    assert set(saved(at)["shares"]) == {"AAPL", "VTI"}


def test_adding_a_holding():
    at = open_workbench()
    at.selectbox(key="wb_add").set_value("KO").run()
    assert not at.exception, at.exception
    assert at.slider(key="w_KO").value == 5.0


def test_optimized_mix_is_only_tried():
    at = view(open_workbench(), "Optimizer")
    press(at, "use_ms")
    assert at.session_state["portfolio"].shares == PF.shares
    assert any(b.label == "Save this mix" and not b.disabled for b in at.button)


def from_link(portfolio=None, **params):
    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["_read"] = True
    at.session_state["_can_save"] = True
    if portfolio:
        at.session_state["portfolio"] = portfolio
    for k, v in params.items():
        at.query_params[k] = v
    at.run()
    assert not at.exception, at.exception
    return at


def test_a_shared_link_opens_unsaved():
    at = from_link(t="AAPL,VTI", w="25,75")
    assert at.slider(key="w_AAPL").value == 25.0
    assert at.session_state["_job"]["op"] == "read"
    assert "portfolio" not in at.session_state
    assert not at.query_params


def test_an_old_link_leaves_the_saved_portfolio_alone():
    at = from_link(PF, t="AAPL,ZZZZ,KO", a="1000,5,3000", h="1")
    assert at.slider(key="w_KO").value == 75.0
    assert at.session_state["portfolio"].shares == PF.shares
    assert any("ZZZZ" in w.value for w in at.warning)
    assert at.segmented_control(key="wb_period").value == "1Y"


def test_a_useless_link_just_opens_home():
    assert "See what your portfolio" in page_html(from_link(t="ZZZZ"))


def test_an_old_link_keeps_its_risk_free_rate():
    at = from_link(t="AAPL,MSFT,JNJ", h="3", r="4", v="10000")
    assert at.number_input(key="wb_rf").value == 4.0
    assert at.segmented_control(key="wb_period").value == "3Y"
    assert [round(at.slider(key=f"w_{t}").value, 1) for t in ("AAPL", "MSFT", "JNJ")] == [33.3] * 3


def test_equal_weights():
    at = click(open_workbench(), "Equal weights")
    assert at.slider(key="w_GLD").value == pytest.approx(33.3)
    assert at.session_state["portfolio"].shares == PF.shares


def test_a_stopped_ticker_is_left_out_explained_and_removable():
    at = run(pf.Portfolio({"AAPL": 5.0, "WBA": 10.0}))
    assert "WBA (prices stopped Jul 18, 2025)" in page_html(at)
    click(at, "Remove WBA")
    assert set(saved(at)["shares"]) == {"AAPL"}
    assert "WBA" not in page_html(at)
    assert "WBA (prices stopped" in page_html(open_workbench(pf.Portfolio({"AAPL": 5.0, "WBA": 10.0})))


def test_pickers_can_be_searched_by_sector():
    options = open_workbench().selectbox(key="wb_add").options
    assert "XOM, ExxonMobil (Energy)" in options
    assert not [o for o in options if o.startswith("WBA")]


def test_a_metric_opens_its_glossary_entry():
    at = open_workbench()
    press(at, "card_sharpe")
    assert at.button(key="to_glossary").label == "Sharpe ratio in the Glossary"


def test_glossary_search():
    at = AppTest.from_string("""
        import sys
        sys.path.insert(0, ".")
        from streamlit_app.views import glossary
        glossary.show("Beta")
        glossary.page()
    """, default_timeout=30).run()
    assert not at.exception, at.exception
    assert "<h3>Rolling beta</h3>" in page_html(at) and "<h3>Skew</h3>" not in page_html(at)


def _db_has(ticker):
    import sqlite3
    if not os.path.exists("data/portfolio_data.db"):
        return False
    con = sqlite3.connect("data/portfolio_data.db")
    try:
        return con.execute("SELECT 1 FROM daily_prices WHERE ticker = ? LIMIT 1", (ticker,)).fetchone() is not None
    finally:
        con.close()


@pytest.mark.skipif(not _db_has("FXAIX"), reason="the refresh has not added mutual funds to this database yet")
def test_mutual_funds_are_labelled_and_can_be_analysed():
    at = open_workbench(pf.Portfolio({"FXAIX": 5.0, "VBTLX": 50.0}))
    assert "This mix" in page_html(at)
    assert "FSKAX, Fidelity Total Market Index Fund (mutual fund)" in at.selectbox(key="wb_add").options
