"""Hand-checked values for the metrics added for the Workbench."""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import numpy as np
import pandas as pd
import pytest

from metrics import core

R = pd.Series([0.02, -0.01, 0.03, -0.02])
M = pd.Series([0.01, -0.02, 0.02, -0.01])


def test_total_return_and_cagr():
    assert core.total_return(pd.Series([0.1, 0.1])) == pytest.approx(0.21)
    one_year = pd.Series([0.0] * 251 + [0.10])
    assert core.cagr(one_year) == pytest.approx(0.10)


def test_win_rate():
    assert core.win_rate(R) == 0.5


def test_capture_ratios():
    assert core.up_capture(R, M) == pytest.approx(0.025 / 0.015)
    assert core.down_capture(R, M) == pytest.approx(1.0)


def test_portfolio_equal_to_market():
    assert core.alpha_jensen(M, M, 0.05) == pytest.approx(0.0)
    assert core.r_squared(M, M) == pytest.approx(1.0)
    assert core.tracking_error(M, M) == pytest.approx(0.0)
    assert np.isnan(core.information_ratio(M, M))


def test_alpha_of_market_plus_a_constant():
    assert core.alpha_jensen(M + 0.001, M) == pytest.approx(0.252)


def test_information_ratio():
    d = R - M                       # 0.01, 0.01, 0.01, -0.01
    assert core.information_ratio(R, M) == pytest.approx(0.005 * 252 / (d.std() * np.sqrt(252)))


def test_shape_of_returns():
    assert core.skewness(pd.Series([-1.0, 0.0, 1.0])) == pytest.approx(0.0)
    assert core.excess_kurtosis(pd.Series([0.0] * 50 + [1.0, -1.0])) > 1


def test_calmar():
    r = pd.Series([0.10, -0.05] + [0.0] * 250)
    assert core.calmar_ratio(r) == pytest.approx((1.10 * 0.95 - 1) / 0.05)


def test_recovery_months():
    assert core.recovery_months(-0.5, 1.0) == pytest.approx(12)      # doubles in a year
    assert np.isnan(core.recovery_months(-0.5, -0.1))
    assert np.isnan(core.recovery_months(0.0, 0.1))


def test_sharpe_range_brackets_sharpe_and_narrows_with_data():
    long = pd.concat([R] * 100, ignore_index=True)
    lo, hi = core.sharpe_range(R)
    lo2, hi2 = core.sharpe_range(long)
    assert lo < core.sharpe_ratio(R) < hi
    assert hi2 - lo2 < hi - lo


def test_average_correlation_is_weighted():
    names = ["A", "B", "C"]
    corr = pd.DataFrame([[1, .9, .1], [.9, 1, .1], [.1, .1, 1]], index=names, columns=names)
    assert core.average_correlation(corr, {"A": .5, "B": .5, "C": 0}) == pytest.approx(0.9)
    equal = core.average_correlation(corr, {t: 1 / 3 for t in names})
    assert equal == pytest.approx((0.9 + 0.1 + 0.1) / 3)
    assert np.isnan(core.average_correlation(corr, {"A": 1.0}))
