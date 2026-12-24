"""Look and wording shared by the Holdings pages.

Colours come from the text colour Streamlit's active theme sets, so light and
dark both work without knowing which is on. Our own HTML goes through st.html,
which leaves dollar signs alone.
"""
import html

import streamlit as st

from streamlit_app import figures

_CSS = """
<style>
:root:root {
  --accent: #fc88e5; --accent-dim: rgba(252,136,229,.16);
  --mute: color-mix(in srgb, currentColor 64%, transparent);
  --line: color-mix(in srgb, currentColor 14%, transparent);
  --up: #0b7a4b; --down: #c02643;
}
@supports (color: light-dark(#000, #fff)) {
  :root:root { --up: light-dark(#0b7a4b, #4fd19a); --down: light-dark(#c02643, #ff8093); }
}
.block-container.block-container { max-width: none; padding: 3.5rem clamp(16px, 2.2vw, 48px) 3rem; }
.hd { font-variant-numeric: tabular-nums; line-height: 1.5; }
.hd p, .hd h1, .hd h2 { margin: 0; padding: 0; }
.hd .m { color: var(--mute); font-size: 14px; }
.hd .up { color: var(--up); } .hd .down { color: var(--down); }
.hd h1.val { font-size: clamp(40px, 5vw, 60px); line-height: 1.05; letter-spacing: -.03em; font-weight: 600; margin: 4px 0 8px; }
.hd h1.say { font-size: clamp(32px, 4.4vw, 52px); line-height: 1.12; letter-spacing: -.03em; font-weight: 600; margin: 20px 0 10px; }
.hd h2 { font-size: 18px; font-weight: 600; line-height: 1.4; }
.hd .lead { font-size: 18px; max-width: 80ch; }
/* The menu shares the top strip with Streamlit's own buttons, which stay clickable on
   the right. The negative margin undoes the page's top padding and one 1rem gap. */
.brand { display: flex; align-items: center; gap: 12px; font-size: 30px; font-weight: 700; letter-spacing: -.03em; line-height: 1.2; margin-right: 28px; }
/* The logo: an H with a rising line for a crossbar. It is drawn here because st.html removes
   inline drawings. The bars follow the text colour. assets/icon.svg is the same mark on a pink tile. */
.brand::before { content: ""; width: 28px; height: 28px; flex: none; background:
  url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='4 4 24 24'%3E%3Cpath d='M10 20 22 11v6.5L10 26.5z' fill='%23fc88e5'/%3E%3C/svg%3E") center / 100% no-repeat,
  linear-gradient(currentColor, currentColor) left bottom / 25% 70.8% no-repeat,
  linear-gradient(currentColor, currentColor) right / 25% 100% no-repeat; }
.st-key-nav { min-height: 80px; margin: -4.5rem 0 16px; padding-right: 150px; gap: 8px; border-bottom: 1px solid var(--line); }
.st-key-nav a { color: inherit; height: 80px; padding: 3px 16px 0; border-radius: 0; background: none !important; border-bottom: 3px solid transparent; }
.st-key-nav a:hover { border-color: var(--line); }
.st-key-nav a p { font-size: 18px; font-weight: 500; }
.st-key-nav .st-key-nav_here a { border-color: var(--accent); }
.st-key-nav .st-key-nav_here a p { font-weight: 700; }
[data-testid="stHeader"], [data-testid="stToolbar"] { height: 80px; background: none; pointer-events: none; }
[data-testid="stToolbar"] :is(a, button, [role="button"]) { pointer-events: auto; }
.note { padding: 12px 0; border-top: 1px solid var(--line); } .note > b { display: block; }
.hd table { width: 100%; border-collapse: collapse; border: 0; margin: 0; }
.hd th, .hd td { padding: 10px 8px; border: 0; border-bottom: 1px solid var(--line); text-align: right; white-space: nowrap; }
.hd th { color: var(--mute); font-weight: 500; font-size: 14px; }
.hd th:first-child, .hd td:first-child { text-align: left; padding-left: 0; white-space: normal; }
.bar { display: grid; grid-template-columns: 60px minmax(0,1fr) 84px; gap: 12px; align-items: center; padding: 6px 0; }
.bar > span:last-child { text-align: right; }
.tr { position: relative; height: 16px; } .tr i { position: absolute; top: 0; bottom: 0; border-radius: 1px; }
.terms { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 380px), 1fr)); gap: 0 40px; }
.term { padding: 16px 0 20px; border-top: 1px solid var(--line); }
.term h3 { font-size: 17px; font-weight: 600; margin: 0 0 4px; padding: 0; } .term .m { margin-top: 6px; }
.term code { display: block; margin-top: 10px; padding: 8px 10px; font-size: 13px; color: inherit; white-space: pre-wrap;
  background: color-mix(in srgb, currentColor 6%, transparent); border-radius: 2px; }
.scroll { overflow-x: auto; }
.hd table.heat th, .hd table.heat td { padding: 7px 6px; font-size: 14px; text-align: center; border: 1px solid transparent; }
.bar.wide { grid-template-columns: minmax(0,190px) minmax(0,1fr) 48px; }
.pair { padding: 8px 0; display: grid; grid-template-columns: 60px minmax(0,1fr) 48px; gap: 4px 12px; align-items: center; font-size: 14px; }
.pair b { grid-row: span 2; font-size: 16px; } .pair i { display: block; height: 10px; border-radius: 1px; } .pair span { text-align: right; }
.hd .big { font-size: clamp(40px, 5vw, 64px); font-weight: 600; letter-spacing: -.03em; line-height: 1.05; margin: 2px 0; }
.hd .sum { font-size: clamp(22px, 2.4vw, 30px); font-weight: 600; letter-spacing: -.02em; line-height: 1.25; }

/* Metric buttons: name, value, note. Cards stack them, rows put the value on the right. */
[class*="st-key-card_"] button, [class*="st-key-row_"] button { justify-content: flex-start; text-align: left; height: 100%; }
[class*="st-key-card_"] button *, [class*="st-key-row_"] button * { text-align: left; }
[class*="st-key-card_"] button div, [class*="st-key-row_"] button div,
[class*="st-key-card_"] button > div > span, [class*="st-key-row_"] button > div > span { width: 100%; justify-content: flex-start; }
[class*="st-key-card_"] button { padding: 12px 16px; }
[class*="st-key-card_"] button p { font-size: 14px; font-weight: 400; }
[class*="st-key-card_"] button p strong { display: block; font-size: 28px; font-weight: 600; letter-spacing: -.02em; line-height: 1.3; }
[class*="st-key-row_"] button { border-width: 0 0 1px; padding: 8px 0; background: none; }
[class*="st-key-row_"] button p { display: grid; grid-template-columns: minmax(0,1fr) auto; gap: 0 12px; font-size: 15px; }
[class*="st-key-row_"] button p strong { text-align: right; font-weight: 600; }
[class*="st-key-row_"] button p > :last-child { grid-column: 1 / -1; opacity: .7; }

/* The Workbench's four views read as tabs, not as another filter. */
.st-key-wb_view [role="radiogroup"] { gap: 24px; border-bottom: 1px solid var(--line); width: 100%; }
.st-key-wb_view button[role="radio"] { border: 0; border-bottom: 3px solid transparent; background: none !important; padding: 8px 0; }
.st-key-wb_view button[role="radio"][aria-checked="true"] { background: none !important; color: inherit !important; border-color: var(--accent); }
.st-key-wb_view button[role="radio"][aria-checked="true"] p { font-weight: 600; }
/* On a phone the results come first and the sliders below. */
@media (max-width: 640px) {
  [data-testid="stColumn"]:has(.st-key-wb_mix) { order: 2; }
  [data-testid="stColumn"]:has([class*="st-key-card_"]):not(:has([data-testid="stColumn"])) { min-width: calc(50% - 8px); flex: 1 1 calc(50% - 8px); }
  [class*="st-key-card_"] button { padding: 10px 12px; }
  /* The name sits beside Streamlit's buttons, with the pages on their own row. */
  .st-key-nav { padding-right: 0; gap: 0 4px; }
  .st-key-nav > :first-child { flex: 1 0 100%; height: 60px; display: flex; align-items: center; }
  .st-key-nav a { height: 48px; padding: 3px 12px 0; } .st-key-nav > :nth-child(2) a { padding-left: 0; }
  [data-testid="stHeader"], [data-testid="stToolbar"] { height: 60px; }
}
/* Notices use the accent, not Streamlit's blue. */
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]) { background: none; color: inherit; border: 1px solid var(--line); border-left: 3px solid var(--accent); }

/* White on pink, or pink on white, is too faint to read. Streamlit has no
   setting for either, so these two rules name its buttons by their role. */
button[kind="primary"], button[kind="primaryFormSubmit"] { color: #131315 !important; font-weight: 600; }
button[role="radio"][aria-checked="true"] { background: var(--accent) !important; color: #131315 !important; }
.hero-title.hero-title span, .gcard-tag.gcard-tag { color: inherit; }
@media (max-width: 760px) { .hd .o { display: none; } }
</style>
"""


def inject_css():
    st.html(_CSS)


def show(markup):
    st.html(f'<div class="hd">{markup}</div>')


def heading(title, note=""):
    show(f"<h2>{html.escape(title)}</h2>" + (f'<p class="m">{html.escape(note)}</p>' if note else ""))


def usd(v, signed=False):
    sign = "−" if round(v) < 0 else "+" if signed and round(v) > 0 else ""
    return f"{sign}${abs(v):,.0f}"


def pct(v, digits=1):
    text = f"{abs(v) * 100:.{digits}f}%"
    return f"−{text}" if v < 0 and float(text[:-1]) else text


def count(n):
    """A share count: up to four decimals, more only for tiny fractions."""
    text = f"{n:,.4f}" if n >= 0.0001 else f"{n:.8f}"
    return text.rstrip("0").rstrip(".")


def move(v, text):
    """A gain or loss: arrow plus colour, so colour is never the only signal."""
    if float(f"{v:.6f}") == 0:
        return text
    return f'<span class="{"up" if v > 0 else "down"}">{"▲" if v > 0 else "▼"} {text}</span>'


def holdings_html(rows, names):
    body = "".join(
        f'<tr><td><b>{html.escape(r.ticker)}</b> <span class="m o">{html.escape(names[r.ticker])}</span></td>'
        f'<td class="o">{count(r.shares)}</td><td>{usd(r.value)}</td><td>{pct(r.weight, 0)}</td>'
        f'<td class="o">{pct(r.risk, 0)}</td><td>{move(r.day, pct(abs(r.day)))}</td></tr>' for r in rows)
    return ('<table><thead><tr><th>Holding</th><th class="o">Shares</th><th>Value</th><th>Weight</th>'
            f'<th class="o">Risk</th><th>Today</th></tr></thead><tbody>{body}</tbody></table>')


def changes_html(changes):
    biggest = max((abs(x) for _, x in changes), default=0) or 1
    out = ""
    for t, x in changes:
        w = abs(x) / biggest * 50
        out += (f'<div class="bar"><b>{html.escape(t)}</b><div class="tr"><i style="left:{50 - w if x < 0 else 50:.2f}%;'
                f'width:{w:.2f}%;background:var(--{"down" if x < 0 else "up"})"></i></div>'
                f"<span>{usd(x, signed=True)}</span></div>")
    return out


def value_chart(mine, spy):
    """Portfolio value against the same starting money in SPY."""
    return figures.lines([figures.you(mine), figures.market(spy, "Same in SPY")], "$,.0f", height=360)


def plot(fig, key):
    st.plotly_chart(fig, key=key, config={"displayModeBar": False})


# ── Tables and bars ──────────────────────────────────────────────────────────
def table_html(head, rows):
    """rows are lists of trusted HTML cells. The first column is left-aligned."""
    return ('<div class="scroll"><table><thead><tr>' + "".join(f"<th>{h}</th>" for h in head)
            + "</tr></thead><tbody>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
            + "</tbody></table></div>")


def heat_html(head, rows):
    """rows: (label, [(text, css colour, strength 0-1)])."""
    return ('<div class="scroll"><table class="heat"><tr><th></th>' + "".join(f"<th>{h}</th>" for h in head) + "</tr>"
            + "".join(f"<tr><th>{label}</th>" + "".join(
                f'<td style="background:color-mix(in srgb, {color} {s * 100:.0f}%, transparent)">{text}</td>'
                for text, color, s in cells) + "</tr>" for label, cells in rows) + "</table></div>")


def monthly_html(table):
    months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    return heat_html(months, [
        (year, [("", "transparent", 0) if v != v else
                (pct(v), "var(--up)" if v >= 0 else "var(--down)", min(abs(v) / .08, 1) * .6) for v in row])
        for year, row in zip(table.index, table.to_numpy())])


def correlation_html(corr):
    return heat_html(corr.columns, [
        (a, [("", "transparent", 0) if a == b else (f"{corr.loc[a, b]:.2f}".replace("-", "−"), "var(--accent)",
                                                      max(corr.loc[a, b], 0) * .85) for b in corr.columns])
        for a in corr.index])


def shares_html(items):
    """Plain bars for (name, share of the whole)."""
    top = max(v for _, v in items) or 1
    return "".join(f'<div class="bar wide"><span>{html.escape(k)}</span><div class="tr"><i style="left:0;width:{v / top * 100:.1f}%;'
                   f'background:currentColor"></i></div><span>{pct(v, 0)}</span></div>' for k, v in items)


def risk_html(weights, risk):
    """Two bars per holding: share of the money, then share of the risk."""
    top = max([*weights.values(), *risk.values()])
    return "".join(
        f'<div class="pair"><b>{html.escape(t)}</b><i style="width:{weights[t] / top * 100:.1f}%;background:currentColor"></i>'
        f'<span>{pct(weights[t], 0)}</span><i style="width:{max(risk[t], 0) / top * 100:.1f}%;background:var(--accent)"></i>'
        f"<span>{pct(risk[t], 0)}</span></div>" for t in sorted(risk, key=lambda t: -risk[t]))


# ── Controls ─────────────────────────────────────────────────────────────────
def metric_button(name, value, note, key, selected=False, on_click=None, args=()):
    """A whole card or list row as one button. The CSS lays out its three parts."""
    return st.button(f"{name} **{value}** :small[{note}]", key=key, width="stretch",
                     type="primary" if selected else "secondary", on_click=on_click, args=args)


def keep(key, default):
    """Streamlit forgets a widget's value when its page isn't showing. Call this
    just before the widget to bring the value back."""
    ss = st.session_state
    store = ss.setdefault("_kept", {})
    if ss.get(key) is None:
        ss[key] = store.get(key, default)
    store[key] = ss[key]


def keep_set(key, value):
    st.session_state.setdefault("_kept", {})[key] = value
    st.session_state.pop(key, None)
