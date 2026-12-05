from pathlib import Path

import pandas as pd
import streamlit as st


st.set_page_config(page_title="U.S. Labor Market Dashboard", layout="wide")
st.title("U.S. Labor Market Dashboard")

# Read the CSV that GitHub Actions updates after each BLS release.
csv_path = Path(__file__).parent / "data" / "labor_market.csv"
data = pd.read_csv(csv_path, parse_dates=["date"])

# Use the latest month in the file so the cards update with each release.
latest_month = data["date"].max()
latest = data.loc[data["date"] == latest_month].set_index("series_id")
st.subheader(f"Labor market snapshot for {latest_month:%B %Y}")

payroll = latest["value"].get("CES0000000001")
unemployment = latest["value"].get("LNS14000000")

payroll_card, unemployment_card = st.columns(2)

payroll_card.metric(
    label="Total nonfarm payroll employment",
    value=f"{payroll / 1_000:,.3f} million jobs" if pd.notna(payroll) else "Unavailable",
)

unemployment_card.metric(
    label="Unemployment rate",
    value=f"{unemployment:.1f}%" if pd.notna(unemployment) else "Unavailable",
)

st.caption("Source: U.S. Bureau of Labor Statistics · Employment Situation")
st.subheader("Explore labor market trends")

indicator_col, period_col = st.columns(2)

selected_indicator = indicator_col.selectbox(
    "Indicator",
    options=sorted(data["indicator"].unique()),
    index=None,
    placeholder="Choose an indicator",
)

selected_period = period_col.radio(
    "Time period",
    options=["Last 12 months", "All available history"],
    horizontal=True,
)

if selected_indicator:
    trend = data.loc[data["indicator"] == selected_indicator].sort_values("date")
    unit = trend["unit"].iloc[0]
    values = trend.set_index("date")["value"]

    # Look up exact calendar months using the full history.
    current = values.get(latest_month)
    previous_month = latest_month - pd.DateOffset(months=1)
    previous_year = latest_month - pd.DateOffset(years=1)

    def format_change(comparison_date):
        previous = values.get(comparison_date)
        if pd.isna(current) or pd.isna(previous):
            return "Unavailable"

        change = round(current - previous, 3)

        if unit == "Percent":
            return f"{change:+.1f} percentage points"
        if unit == "Thousands of jobs":
            return f"{change * 1000:+,.0f} jobs"
        if unit == "Dollars per hour":
            return f"{change:+.2f} dollars per hour"
        return f"{change:+.1f} hours per week"

    st.subheader(f"{selected_indicator} · {latest_month:%B %Y}")

    month_card, year_card = st.columns(2)
    month_card.metric(
        f"Monthly change since {previous_month:%B %Y}",
        format_change(previous_month),
    )
    year_card.metric(
        f"Yearly change since {previous_year:%B %Y}",
        format_change(previous_year),
    )

    # The time-period control sets how much history the chart displays.
    if selected_period == "Last 12 months":
        start_month = latest_month - pd.DateOffset(months=11)
        trend = trend.loc[trend["date"] >= start_month]

    st.line_chart(
        trend,
        x="date",
        y="value",
        x_label="Month",
        y_label=unit,
    )
