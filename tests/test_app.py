"""Streamlit AppTest smoke tests — run the real app end-to-end headlessly.

These need the local price database, so they are skipped when it is absent
(e.g. on a fresh clone before ingestion).
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pytest
from streamlit.testing.v1 import AppTest

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
# Absolute paths: Streamlit >=1.64 resolves relative AppTest paths against the
# calling test file, not the working directory.
APP = os.path.join(ROOT, "streamlit_app", "Portfolio_Analyzer.py")
GLOSSARY = os.path.join(ROOT, "streamlit_app", "pages", "Glossary.py")
DB = "data/portfolio_data.db"

pytestmark = pytest.mark.skipif(
    not os.path.exists(DB), reason="price database not present"
)


def make_app():
    return AppTest.from_file(APP, default_timeout=60)


def test_empty_state_renders():
    at = make_app().run()
    assert not at.exception
    # onboarding: example button present, no analysis yet
    assert any("example" in b.label.lower() for b in at.button)
    assert len(at.tabs) == 0


def test_example_portfolio_full_run():
    at = make_app().run()
    example_btn = next(b for b in at.button if "example" in b.label.lower())
    example_btn.click().run()
    assert not at.exception
    assert len(at.tabs) == 6
    # metric cards + insights are markdown blocks; sanity check content exists
    all_md = " ".join(str(m.value) for m in at.markdown)
    assert "Sharpe" in all_md
    assert "mcard" in all_md
    assert "insight" in all_md


def test_run_with_manual_selection():
    at = make_app()
    at.session_state["holdings_sel"] = []
    at.run()
    # pick a stock and an ETF from the unified picker (labels match universe format)
    opts = at.multiselect(key="holdings_sel").options
    labels = [o for o in opts if o.startswith("AAPL")][:1] + [o for o in opts if o.startswith("QQQ")][:1]
    assert len(labels) == 2, "unified picker should offer both stocks and ETFs"
    at.multiselect(key="holdings_sel").set_value(labels)
    run_btn = next(b for b in at.button if "Run Analysis" in b.label)
    run_btn.click().run()
    assert not at.exception
    assert len(at.tabs) == 6


def test_url_prefill_autoruns():
    at = make_app()
    at.query_params["t"] = "AAPL,MSFT,JNJ"
    at.query_params["h"] = "3"
    at.query_params["r"] = "4"
    at.run()
    assert not at.exception
    assert len(at.tabs) == 6
    assert at.session_state["horizon"] == "3Y"
    assert at.session_state["rfr_pct"] == 4.0


def test_glossary_page_renders():
    at = AppTest.from_file(GLOSSARY, default_timeout=30).run()
    assert not at.exception
    all_md = " ".join(str(m.value) for m in at.markdown)
    for term in ("Sharpe Ratio", "Monte Carlo", "Diversification Score", "Rolling Beta"):
        assert term in all_md


def test_custom_amounts_mode():
    at = make_app()
    at.query_params["t"] = "AAPL,MSFT"
    at.query_params["a"] = "3000,1000"
    at.run()
    assert not at.exception
    assert at.session_state["wmode"] == "Custom amounts ($)"
    assert len(at.tabs) == 6
    # custom mode derives portfolio value -> Planning tab should have MC inputs
    all_md = " ".join(str(m.value) for m in at.markdown)
    assert "Dollar Context" in all_md


def _planning_info_bar(at):
    """The Monte Carlo results info bar ('% probability of reaching ...')."""
    return next(str(m.value) for m in at.markdown if "of reaching" in str(m.value))


def test_planning_recalculates_on_input_change():
    at = make_app()
    at.query_params["t"] = "AAPL,MSFT,JNJ"
    at.query_params["v"] = "10000"
    at.run()
    assert not at.exception
    before = _planning_info_bar(at)

    # Change the Monte Carlo years slider -> results must recompute
    years = next(s for s in at.slider if "years" in s.label.lower())
    years.set_value(25).run()
    assert not at.exception
    after_years = _planning_info_bar(at)
    assert after_years != before, "MC results did not change when years changed"

    # Change the sidebar time horizon -> return series changes -> recompute
    at.session_state["horizon"] = "1Y"
    at.run()
    assert not at.exception
    after_horizon = _planning_info_bar(at)
    assert after_horizon != after_years, "MC results did not change when horizon changed"


def test_budget_mode_equal_start(monkeypatch=None):
    # Custom mode + portfolio value: amounts should start as an equal split
    at = make_app()
    at.query_params["t"] = "AAPL,MSFT,JNJ,XOM"
    at.run()
    at.session_state["wmode"] = "Custom amounts ($)"
    at.session_state["pv"] = 5
    at.run()
    assert not at.exception
    amounts = at.session_state["amounts"]
    assert set(amounts) == {"AAPL", "MSFT", "JNJ", "XOM"}
    assert sum(amounts.values()) == pytest.approx(5.0, abs=0.01)
    assert all(abs(v - 1.25) < 0.011 for v in amounts.values())


def test_delisted_holding_blocks_analysis_with_explanation():
    at = make_app()
    at.query_params["t"] = "AAPL,WBA"
    at.run()
    assert not at.exception
    assert len(at.tabs) == 0, "analysis must not run with a delisted holding"
    message = " ".join(str(e.value) for e in at.error)
    assert "can't be analysed" in message
    assert "WBA" in message and "delisted" in message
    # the picker labels it too, so the user is warned before running
    labels = at.multiselect(key="holdings_sel").options
    assert any(o.startswith("WBA") and "delisted" in o for o in labels)


def _db_has(ticker):
    import sqlite3
    if not os.path.exists(DB):
        return False
    conn = sqlite3.connect(DB)
    try:
        return conn.execute(
            "SELECT 1 FROM daily_prices WHERE ticker = ? LIMIT 1", (ticker,)).fetchone() is not None
    finally:
        conn.close()


needs_funds = pytest.mark.skipif(
    not _db_has("FXAIX"),
    reason="price database has no mutual funds yet (the refresh backfills them)",
)


@needs_funds
def test_mutual_funds_are_searchable_and_labelled():
    at = make_app().run()
    assert not at.exception
    opts = at.multiselect(key="holdings_sel").options
    fxaix = [o for o in opts if o.startswith("FXAIX")]
    assert fxaix == ["FXAIX  —  Fidelity 500 Index Fund  (mutual fund)"]
    # ETFs keep their plain label
    assert any(o.startswith("SPY") and "mutual fund" not in o for o in opts)
    caption = " ".join(str(c.value) for c in at.caption)
    assert "mutual funds" in caption


@needs_funds
def test_portfolio_with_a_mutual_fund_analyses_without_errors():
    at = make_app()
    at.query_params["t"] = "FXAIX,VBTLX,AAPL"
    at.query_params["h"] = "5"
    at.run()
    assert not at.exception
    assert len(at.error) == 0
    assert len(at.tabs) == 6
    all_md = " ".join(str(m.value) for m in at.markdown)
    assert "Sharpe" in all_md


def test_new_holding_shortens_the_period_and_says_so():
    import sqlite3
    conn = sqlite3.connect(DB)
    row = conn.execute(
        "SELECT ticker FROM daily_prices GROUP BY ticker "
        "HAVING MIN(date) > '2023-01-01' AND MAX(date) = (SELECT MAX(date) FROM daily_prices)"
    ).fetchone()
    conn.close()
    if row is None:
        pytest.skip("no recently listed ticker in the database")
    at = make_app()
    at.query_params["t"] = f"AAPL,{row[0]}"
    at.query_params["h"] = "5"
    at.run()
    assert not at.exception
    assert any(row[0] in i.value and "less than" in i.value for i in at.info)
