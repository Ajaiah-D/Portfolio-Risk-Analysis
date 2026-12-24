"""Rule-based plain-English findings about a portfolio.

Each insight is {"level": good|warn|risk|info, "tag": short label, "text": html}.
Pure function of computed data — no Streamlit imports — so it can be tested
and reasoned about independently of the UI.
"""
import numpy as np
import pandas as pd

_FUNDS = "Other / ETF"      # no sector known, so never reported as one
_LEVEL_ORDER = {"risk": 0, "warn": 1, "info": 2, "good": 3}


def _fmt_month(ts):
    return ts.strftime("%B %Y")


def generate_insights(
    *,
    corr,
    weights_map,
    sector_map,
    returns_wide,
    port_r,
    div_score,
    max_items=7,
):
    out = []
    held = [t for t, w in weights_map.items() if w > 0 and t in returns_wide.columns]
    if not held:
        return out
    w_arr = np.array([weights_map[t] for t in held])
    w_arr = w_arr / w_arr.sum()

    # 1 ── Most correlated pair
    if len(held) >= 2:
        sub = corr.loc[held, held]
        best_pair, best_val = None, -np.inf
        for i, a in enumerate(held):
            for b in held[i + 1:]:
                v = float(sub.loc[a, b])
                if v > best_val:
                    best_pair, best_val = (a, b), v
        if best_pair and best_val >= 0.85:
            out.append({
                "level": "risk", "tag": "Correlation",
                "text": (f"<b>{best_pair[0]}</b> and <b>{best_pair[1]}</b> moved almost "
                         f"identically (correlation {best_val:.2f}). They effectively act as "
                         f"one position, so you have less diversification than the holding count suggests."),
            })
        elif best_pair and best_val >= 0.70:
            out.append({
                "level": "warn", "tag": "Correlation",
                "text": (f"<b>{best_pair[0]}</b> and <b>{best_pair[1]}</b> are strongly linked "
                         f"(correlation {best_val:.2f}). Expect them to fall together in a downturn."),
            })

    # 2 ── Sector concentration
    buckets = {}
    for t, wt in zip(held, w_arr):
        s = sector_map.get(t)
        s = s if (s and not pd.isna(s)) else _FUNDS
        buckets[s] = buckets.get(s, 0.0) + float(wt)
    sectors = {s: v for s, v in buckets.items() if s != _FUNDS}
    if sectors:
        top_sector, top_w = max(sectors.items(), key=lambda kv: kv[1])
        if top_w >= 0.50 and len(buckets) > 1:
            out.append({
                "level": "risk", "tag": "Sector",
                "text": (f"<b>{top_sector}</b> makes up <b>{top_w*100:.0f}%</b> of your portfolio. "
                         f"A downturn in one sector would hit most of your money at once."),
            })
        elif top_w >= 0.35 and len(buckets) > 1:
            out.append({
                "level": "warn", "tag": "Sector",
                "text": (f"<b>{top_sector}</b> is your largest sector at <b>{top_w*100:.0f}%</b> "
                         f"of the portfolio. That is meaningful concentration worth watching."),
            })
        elif len(sectors) >= 4:
            out.append({
                "level": "good", "tag": "Sector",
                "text": (f"Your money is spread across <b>{len(sectors)}</b> sectors with no single "
                         f"sector above {top_w*100:.0f}%. A balanced footprint."),
            })

    # 3 ── Weight concentration (effective positions)
    n_eff = 1.0 / float((w_arr ** 2).sum())
    if len(held) >= 3 and n_eff < 0.6 * len(held):
        out.append({
            "level": "warn", "tag": "Weights",
            "text": (f"You hold {len(held)} tickers, but your weights concentrate into roughly "
                     f"<b>{n_eff:.1f} effective positions</b>. A few large holdings carry most of the risk."),
        })

    # 4 ── Worst month
    if isinstance(port_r.index, pd.DatetimeIndex) and len(port_r) > 40:
        monthly = port_r.resample("ME").apply(lambda x: float((1 + x).prod() - 1))
        monthly = monthly.dropna()
        if len(monthly) >= 3:
            worst_val = float(monthly.min())
            worst_month = monthly.idxmin()
            if worst_val < -0.03:
                out.append({
                    "level": "info", "tag": "History",
                    "text": (f"Your portfolio's worst month was <b>{_fmt_month(worst_month)}</b> "
                             f"(<b>{worst_val*100:.1f}%</b>). If a repeat of that month would make you "
                             f"sell in a panic, the portfolio may be too aggressive for you."),
                })

    # 5 ── Diversification tip
    if div_score < 40 and len(held) >= 2:
        out.append({
            "level": "info", "tag": "Diversify",
            "text": ("Most of your holdings move together. Assets from other classes, like bond ETFs "
                     "(AGG, BND), gold (GLD), or international funds, tend to move independently "
                     "of US stocks and would raise your diversification score."),
        })

    out.sort(key=lambda d: _LEVEL_ORDER.get(d["level"], 9))
    return out[:max_items]
