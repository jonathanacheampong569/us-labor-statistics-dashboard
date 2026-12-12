"""ECON 8320 | Display the CSV maintained by GitHub Actions."""
from base64 import b64encode
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="U.S. Labor Market Dashboard", page_icon="📊", layout="wide")
CSV = Path(__file__).resolve().parent / "data" / "labor_market.csv"
REPO = "https://github.com/jonathanacheampong569/us-labor-statistics-dashboard"

# BLS series ID, short display name, unit type and line icon.
SERIES = {
    "CES0000000001": ("Nonfarm payroll employment", "jobs", "M3 7h18v14H3z M8 7V3h8v4 M3 12h18 M12 11v3"),
    "LNS14000000": ("Unemployment rate", "rate", "M8 16l8-8 M8 8h.1 M16 16h.1 M12 2a10 10 0 1 1 0 20a10 10 0 1 1 0-20"),
    "LNS11300000": ("Labor force participation", "rate", "M4 20V10 M10 20V4 M16 20V8 M22 20V13"),
    "LNS12300000": ("Employment-population ratio", "rate", "M12 3a4 4 0 1 1 0 8a4 4 0 1 1 0-8 M4 21v-2a8 6 0 0 1 16 0v2"),
    "CES0500000003": ("Average hourly earnings", "pay", "M12 2v20 M18 6Q16 4 12 4C4 4 4 12 12 12S20 20 12 20Q8 20 6 18"),
    "CES0500000002": ("Average weekly hours", "hours", "M12 2a10 10 0 1 1 0 20a10 10 0 1 1 0-20 M12 6v6l4 2"),
}
WINDOWS = {"6M": 6, "12M": 12, "24M": 24, "All history": None}


def load_data():
    raw = pd.read_csv(CSV, parse_dates=["date"])
    raw["value"] = pd.to_numeric(raw["value"], errors="coerce")
    table = raw.pivot(index="date", columns="series_id", values="value")
    # Keep absent months as gaps, so comparisons always use actual calendar dates.
    dates = pd.date_range(table.index.min(), table.index.max(), freq="MS")
    return table.reindex(index=dates, columns=list(SERIES))


def display_value(value, kind, change=False):
    if pd.isna(value):
        return "Unavailable"
    sign = "+" if change and value > 0 else ""
    if kind == "jobs":
        # Payrolls are stored in thousands of jobs.
        return f"{sign}{value*1000:,.0f} jobs" if change else f"{value/1000:.3f}M jobs"
    if kind == "pay":
        return ("−" if value < 0 else sign) + f"${abs(value):.2f}"
    if kind == "rate":
        return f"{sign}{value:.1f}" + (" pp" if change else "%")
    return f"{sign}{value:.1f} hrs"


def graphic(path, css_class, view_box):
    # Render as a self-contained image so the card needs no inline SVG elements.
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view_box}">'
           f'<path d="{path}" fill="none" stroke="#2563eb" stroke-width="2" '
           'stroke-linecap="round" stroke-linejoin="round"/></svg>')
    encoded = b64encode(svg.encode()).decode()
    return f'<img class="{css_class}" alt="" src="data:image/svg+xml;base64,{encoded}">'


def sparkline(values):
    """Draw separate segments wherever the CSV has missing observations."""
    tail = values.tail(12)
    low, high = tail.min(), tail.max()
    path, command = "", "M"
    for i, value in enumerate(tail):
        if pd.isna(value):
            command = "M"
            continue
        x = i * 100 / max(len(tail) - 1, 1)
        y = 16 if high == low else 29 - 26 * (value - low) / (high - low)
        path += f"{command}{x:.2f},{y:.2f} "
        command = "L"
    return graphic(path, "spark", "-2 0 104 32")


def trend(values, kind):
    # Plot relative to a nearby baseline to avoid compressing small changes.
    unit, fmt = {"jobs": ("Millions of jobs", ",.3f"), "rate": ("Percent", ".1f"),
                 "pay": ("Dollars per hour", ".2f"), "hours": ("Hours per week", ".1f")}[kind]
    y = values / 1000 if kind == "jobs" else values
    lo, hi = y.min(), y.max()
    pad = max((hi - lo) * 0.18, 0.01 if kind in ("jobs", "pay") else 0.1)
    fig = go.Figure()
    # Shade each continuous stretch separately to preserve gaps in the survey.
    for _, segment in y.groupby(y.isna().cumsum()):
        segment = segment.dropna()
        if len(segment) < 2:
            continue
        xs = segment.index.tolist()
        fig.add_scatter(x=[xs[0], *xs, xs[-1]], y=[lo-pad, *segment, lo-pad],
                        fill="toself", fillcolor="rgba(37,99,235,.10)",
                        mode="none", hoverinfo="skip")
    fig.add_scatter(x=y.index, y=y.tolist(), mode="lines+markers", connectgaps=False,
                    line=dict(color="#2563eb", width=3),
                    marker=dict(size=7, color="white", line=dict(width=2, color="#2563eb")),
                    text=[display_value(v, kind) for v in values],
                    hovertemplate="%{x|%B %Y}<br><b>%{text}</b><extra></extra>")
    if pd.notna(y.iloc[-1]):
        fig.add_annotation(x=y.index[-1], y=y.iloc[-1], text=display_value(values.iloc[-1], kind),
                           showarrow=False, xanchor="right", yshift=20, bgcolor="#2563eb",
                           font=dict(color="white"), borderpad=4)
    fig.update_layout(height=325, showlegend=False, template="plotly_white",
                      margin=dict(l=10, r=32, t=22, b=12), font=dict(color="#475569", size=13),
                      dragmode=False, hovermode="closest",
                      xaxis=dict(showgrid=False, tickformat="%b '%y", dtick="M1" if len(y)<=12 else "M3" if len(y)<=36 else None),
                      yaxis=dict(title=unit, range=[lo-pad, hi+pad], tickformat=fmt,
                                 gridcolor="#e2e8f0", zeroline=False))
    return fig


try:
    data = load_data()
    if data.empty or data.isna().all().all():
        raise ValueError("No monthly observations found.")
except (OSError, KeyError, ValueError) as error:
    st.error(f"Check data/labor_market.csv — {error}")
    st.stop()

latest = data.index[-1]
st.html("""
<style>
.stApp, [data-testid="stHeader"] {background:#f1f5f9;color:#0f172a}
.block-container {max-width:1540px;padding:4rem 3% 2rem}
.st-key-banner {background:#0f1d37;border-radius:15px;padding:20px 24px}
.brand {font:750 clamp(23px,2.4vw,37px)/1.15 sans-serif;color:white;letter-spacing:-1px}
.sub {color:#dce8fa;margin-top:6px;font-size:15px}
.cards {display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}
.kpi,.st-key-explorer {background:white;border:1px solid #dae3ef;border-radius:14px;
box-shadow:0 3px 8px #1234560b;color:#10203c}
.kpi {display:flex;align-items:center;padding:20px 20px;gap:12px;position:relative}
.kpi:before {content:"";position:absolute;left:5px;top:13%;bottom:13%;width:4px;background:#2563eb;border-radius:6px}
.chosen {border-color:#2563eb;box-shadow:0 0 0 1px #2563eb}
.kpi img {display:block;height:auto;box-sizing:border-box}
.st-key-explorer button[aria-checked="true"],.st-key-explorer button[aria-pressed="true"],.st-key-explorer button[data-testid*="Active"] {background:#2563eb!important;color:white!important;border-color:#2563eb!important}
.symbol {width:44px;padding:10px;background:#eaf2ff;border-radius:10px;flex:none}
.spark {width:24%;margin-left:auto;max-width:112px}
.kpi .label {font-size:14px;color:#394c67}
.kpi .big {font-size:clamp(21px,1.9vw,31px);font-weight:750;line-height:1.35;letter-spacing:-.7px}
.st-key-explorer {padding:20px}
.st-key-explorer .heading {font-size:25px;font-weight:750;letter-spacing:-.6px}
.changes {display:flex;flex-wrap:wrap;gap:16px 36px;color:#475569;font-size:14px}
.changes b {display:block;font-size:23px;line-height:1.35}
.history {width:100%;border-collapse:collapse}
.history th,.history td {padding:7px;text-align:left;border-bottom:1px solid #dae3ef}
.insight {background:#eaf2ff;color:#153367;padding:14px 18px;border-radius:10px}
@media(max-width:1080px){.kpi .spark{display:none}.cards{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media(max-width:620px){.cards{grid-template-columns:1fr;gap:8px}.kpi{padding:10px 14px}.kpi .spark{display:block}.st-key-explorer{padding:12px}}
</style>
""")
with st.container(key="banner"):
    st.html(f'<div class="brand">U.S. Labor Market Dashboard</div><div class="sub">Bureau of Labor Statistics &nbsp; / &nbsp; Employment Situation &nbsp; · &nbsp; {latest:%B %Y}</div>')
cards = st.empty()
with st.container(key="explorer"):
    title, picker, period = st.columns([1.1, 2, 1.8], vertical_alignment="center")
    title.html('<div class="heading">Explore trends</div>')
    names = {code: name + (", private sector" if kind in ("pay", "hours") else "")
             for code, (name, kind, _) in SERIES.items()}
    selected = picker.selectbox("Indicator", list(SERIES), index=4, format_func=names.get,
                                label_visibility="collapsed")
    window = period.segmented_control("Time period", list(WINDOWS), default="12M",
                                      label_visibility="collapsed") or "12M"
    items = []
    for code, (name, kind, icon) in SERIES.items():
        active = "chosen" if selected == code else ""
        items.append(f"""<div class="kpi {active}">
        {graphic(icon, "symbol", "0 0 24 24")}
        <div><div class="label">{name}</div><div class="big">{display_value(data[code].iloc[-1],kind)}</div></div>
        {sparkline(data[code])}</div>""")
    cards.html('<div class="cards">' + "".join(items) + '</div>')

    series = data[selected]
    kind = SERIES[selected][1]
    current = series.iloc[-1]
    visible = series.tail(WINDOWS[window]) if WINDOWS[window] else series
    # Look up comparison months before filtering the chart.
    stats, sentences = [], []
    for months, label in [(1, "Month over month"), (12, "Year over year")]:
        prior = latest - pd.DateOffset(months=months)
        delta = round(current - series.get(prior, float("nan")), 6)
        color = "#10203c"
        if pd.isna(delta):
            sentence = f"Comparison with {prior:%B %Y} unavailable."
        elif delta == 0:
            sentence = f"Unchanged from {prior:%B %Y}."
        else:
            color = "#047857" if delta > 0 else "#b45309"
            amount = display_value(abs(delta), kind).replace(" pp", " percentage points")
            sentence = f"{'Up' if delta > 0 else 'Down'} {amount} from {prior:%B %Y}."
        sentences.append(sentence)
        stats.append(f'<div><b style="color:{color}">{display_value(delta,kind,True)}</b>{label}</div>')
    st.html('<div class="changes">' + "".join(stats) + '</div>')
    if visible.notna().any():
        st.plotly_chart(trend(visible, kind), theme=None, width="stretch",
                        config={"displayModeBar":False, "scrollZoom":False},
                        key=f"{selected}-{window}")
    else:
        st.info("No reported values in this period.")
    if visible.isna().any():
        st.caption("Gaps indicate missing observations. Missing values are never treated as zero.")
    st.html(f'<div class="insight"><b>{names[selected]} · {latest:%B %Y}</b> &nbsp; {" ".join(sentences)}</div>')
    if kind == "rate":
        st.caption("pp = percentage points")
    with st.expander("View historical data"):
        history = pd.DataFrame({"Month": visible.index.strftime("%B %Y"),
                                names[selected]: [display_value(v,kind) for v in visible]})
        st.html(history.iloc[::-1].to_html(index=False, border=0, classes="history"))
st.markdown(f"Jonathan Acheampong &nbsp; · &nbsp; ECON 8320 &nbsp; · &nbsp; [GitHub]({REPO}) &nbsp; · &nbsp; [BLS Employment Situation](https://www.bls.gov/news.release/empsit.htm)")
