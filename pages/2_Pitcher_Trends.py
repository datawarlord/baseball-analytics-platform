import altair as alt
import calendar

import pandas as pd
import streamlit as st

from src.dashboard_data import (
    get_pitcher_options,
    add_pitch_names,
)

from src.monthly_dashboard_data import (
    load_monthly_overall,
    load_monthly_summary,
    available_periods,
    filter_period,
    aggregate_overall,
)

st.set_page_config(
    page_title="Pitcher Trends",
    page_icon="📈",
    layout="wide",
)

st.title("📈 Pitcher Trends")
st.caption(
    "Track monthly pitching performance and pitch selection "
    "| MLB Statcast"
)

# Load monthly datasets.
try:
    monthly_overall = load_monthly_overall()
    monthly_summary = load_monthly_summary()
except FileNotFoundError:
    st.error(
        "Monthly datasets not found. "
        "Run build_monthly_aggregates.py."
    )
    st.stop()

monthly_overall["pitcher_id"] = (
    monthly_overall["pitcher_id"].astype(int)
)
monthly_summary["pitcher_id"] = (
    monthly_summary["pitcher_id"].astype(int)
)

# Select reporting periods.
periods = available_periods(monthly_overall)

period_labels = {
    (year, month): f"{calendar.month_abbr[month]} {year}"
    for year, month in periods
}

selected_periods = st.sidebar.multiselect(
    "Reporting Periods",
    options=periods,
    default=periods,
    format_func=lambda p: period_labels[p],
    key="trends_periods",
)

if not selected_periods:
    st.warning("Select at least one reporting period.")
    st.stop()

overall = filter_period(
    monthly_overall,
    selected_periods,
)
summary = filter_period(
    monthly_summary,
    selected_periods,
)

# Build pitcher options from available months.
pitcher_options = get_pitcher_options(
    aggregate_overall(overall)
)

available_ids = list(pitcher_options.keys())

if not available_ids:
    st.warning("No pitchers available.")
    st.stop()

st.sidebar.header("Pitcher Selection")

if (
    "trends_pitcher_id" in st.session_state
    and st.session_state["trends_pitcher_id"]
    not in available_ids
):
    del st.session_state["trends_pitcher_id"]

selected_id = st.sidebar.selectbox(
    "Select a pitcher",
    options=available_ids,
    format_func=lambda pid: pitcher_options[pid],
    key="trends_pitcher_id",
)

# Keep monthly records separate.
pitcher_overall = overall[
    overall["pitcher_id"] == selected_id
].copy()

pitcher_summary = summary[
    summary["pitcher_id"] == selected_id
].copy()

if pitcher_overall.empty:
    st.warning("No monthly records found for this pitcher.")
    st.stop()

pitcher_overall = pitcher_overall.sort_values(
    ["reporting_year", "reporting_month"]
)

pitcher_summary = pitcher_summary.sort_values(
    ["reporting_year", "reporting_month", "pitch_type"]
)

def add_month_labels(df):
    result = df.copy()
    result["Month"] = pd.to_datetime(
        dict(
            year=result["reporting_year"],
            month=result["reporting_month"],
            day=1,
        )
    )
    return result


pitcher_overall = add_month_labels(pitcher_overall)
pitcher_summary = add_month_labels(pitcher_summary)

pitcher_name = pitcher_overall.iloc[0]["player_name"]

st.header(pitcher_name)

st.caption(
    "Reporting periods: "
    + ", ".join(period_labels[p] for p in selected_periods)
)

# -------------------------------------------------
# Monthly overall performance
# -------------------------------------------------

st.subheader("Monthly Performance")

metric_options = {
    "Average Velocity (mph)": "avg_velocity",
    "Average Spin (rpm)": "avg_spin",
    "Whiff Rate (%)": "whiff_pct",
    "CSW (%)": "csw_pct",
    "Swing Rate (%)": "swing_pct",
    "Total Pitches": "total_pitches",
}

selected_metric = st.selectbox(
    "Performance metric",
    options=list(metric_options.keys()),
)

metric_column = metric_options[selected_metric]

performance = pitcher_overall[
    ["Month", metric_column]
].copy()

performance["Month"] = (
    performance["Month"].dt.strftime("%b %Y")
)

performance = performance.set_index("Month")

values = performance[metric_column].dropna()

if not values.empty:
    minimum = float(values.min())
    maximum = float(values.max())

    spread = maximum - minimum

    # Add padding around the observed values.
    padding = max(spread * 0.2, 0.5)

    y_min = minimum - padding
    y_max = maximum + padding

    # Keep percentage metrics within valid bounds.
    if metric_column in ("whiff_pct", "csw_pct", "swing_pct"):
        y_min = max(0, y_min)
        y_max = min(100, y_max)

    # Keep counts and physical measurements nonnegative.
    y_min = max(0, y_min)

chart_data = performance.reset_index()

chart = (
    alt.Chart(chart_data)
    .mark_line(point=True)
    .encode(
        x=alt.X(
            "Month:N",
            title="Month",
            sort=None,
        ),
        y=alt.Y(
            f"{metric_column}:Q",
            title=selected_metric,
            scale=alt.Scale(
                domain=[y_min, y_max],
                zero=False,
            ),
        ),
        tooltip=[
            alt.Tooltip("Month:N", title="Month"),
            alt.Tooltip(
                f"{metric_column}:Q",
                title=selected_metric,
                format=".1f",
            ),
        ],
    )
    .properties(height=350)
)

st.altair_chart(chart, width="stretch")
st.subheader("Monthly Performance Details")

monthly_details = pitcher_overall[
    [
        "Month",
        "total_pitches",
        "games",
        "avg_velocity",
        "avg_spin",
        "swing_pct",
        "whiff_pct",
        "csw_pct",
    ]
].copy()

monthly_details.columns = [
    "Month",
    "Pitches",
    "Games",
    "Avg Velocity",
    "Avg Spin",
    "Swing %",
    "Whiff %",
    "CSW %",
]

monthly_details["Month"] = (
    monthly_details["Month"].dt.strftime("%b %Y")
)

st.dataframe(
    monthly_details,
    hide_index=True,
    width="stretch",
)

st.divider()

# -------------------------------------------------
# Pitch mix evolution
# -------------------------------------------------

st.subheader("Pitch Mix Evolution")

pitcher_summary = add_pitch_names(pitcher_summary)

# Prepare monthly pitch usage data.
pitch_mix = pitcher_summary[
    ["Month", "pitch_name", "usage_pct"]
].copy()

# Convert dates into readable month labels.
pitch_mix["Month"] = (
    pitch_mix["Month"].dt.strftime("%b %Y")
)

# Preserve chronological order.
month_order = [
    pd.Timestamp(year=y, month=m, day=1).strftime("%b %Y")
    for y, m in sorted(selected_periods)
]

# Display the pitch mix as horizontal stacked bars.
pitch_mix_chart = (
    alt.Chart(pitch_mix)
    .mark_bar()
    .encode(
        y=alt.Y(
            "Month:N",
            title=None,
            sort=month_order,
        ),
        x=alt.X(
            "sum(usage_pct):Q",
            title="Pitch Usage (%)",
            scale=alt.Scale(domain=[0, 100]),
            stack="zero",
        ),
        color=alt.Color(
            "pitch_name:N",
            title="Pitch Type",
        ),
        tooltip=[
            alt.Tooltip("Month:N"),
            alt.Tooltip(
                "pitch_name:N",
                title="Pitch Type",
            ),
            alt.Tooltip(
                "usage_pct:Q",
                title="Usage",
                format=".1f",
            ),
        ],
    )
    .properties(
        height=max(180, len(month_order) * 55)
    )
)

st.altair_chart(
    pitch_mix_chart,
    width="stretch",
)

st.caption(
    "Pitch usage is calculated as the percentage of "
    "a pitcher's eligible pitches thrown in each month. "
    "Pitch types below the minimum threshold are omitted."
)

st.divider()

# -------------------------------------------------
# Pitch-specific performance trends
# -------------------------------------------------

st.subheader("Pitch-Specific Trends")

min_pitches = st.slider(
    "Minimum pitches per pitch type per month",
    min_value=1,
    max_value=150,
    value=20,
    help=(
        "Exclude pitch types with fewer than this many "
        "pitches in a given month from performance trends."
    ),
)

filtered_summary = pitcher_summary[
    pitcher_summary["pitches"] >= min_pitches
].copy()

if filtered_summary.empty:
    st.info(
        "No pitch types meet the selected threshold. "
        "Try lowering the minimum."
    )
    st.stop()

pitch_names = sorted(
    filtered_summary["pitch_name"].unique()
)

selected_pitch_names = st.multiselect(
    "Pitch types",
    options=pitch_names,
    default=pitch_names,
)

pitch_metric_options = {
    "Average Velocity (mph)": "avg_velocity",
    "Average Spin (rpm)": "avg_spin",
    "Whiff Rate (%)": "whiff_pct",
    "CSW (%)": "csw_pct",
    "Usage (%)": "usage_pct",
}

selected_pitch_metric = st.selectbox(
    "Pitch-specific metric",
    options=list(pitch_metric_options.keys()),
)

if not selected_pitch_names:
    st.info("Select at least one pitch type.")
else:
    pitch_metric_column = pitch_metric_options[
        selected_pitch_metric
    ]

    pitch_trends = filtered_summary[
        filtered_summary["pitch_name"].isin(
            selected_pitch_names
        )
    ].pivot_table(
        index="Month",
        columns="pitch_name",
        values=pitch_metric_column,
        aggfunc="mean",
    ).sort_index()

values = pitch_trends.stack().dropna()

if not values.empty:
    minimum = float(values.min())
    maximum = float(values.max())

    spread = maximum - minimum

    if selected_pitch_metric == "Average Velocity (mph)":
        minimum_padding = 0.5
    elif selected_pitch_metric == "Average Spin (rpm)":
        minimum_padding = 25
    else:
        minimum_padding = 1.0

    padding = max(spread * 0.2, minimum_padding)

    y_min = max(0, minimum - padding)
    y_max = maximum + padding

    if selected_pitch_metric in (
        "Whiff Rate (%)",
        "CSW (%)",
        "Usage (%)",
    ):
        y_max = min(100, y_max)

chart_data = (
    pitch_trends
    .reset_index()
    .melt(
        id_vars="Month",
        var_name="Pitch Type",
        value_name="Value",
    )
)

chart_data["Month"] = (
    pd.to_datetime(chart_data["Month"])
    .dt.strftime("%b %Y")
)

chart = (
    alt.Chart(chart_data)
    .mark_line(point=True)
    .encode(
        x=alt.X(
            "Month:N",
            title="Month",
            sort=None,
        ),
        y=alt.Y(
            "Value:Q",
            title=selected_pitch_metric,
            scale=alt.Scale(
                domain=[y_min, y_max],
                zero=False,
            ),
        ),
        color=alt.Color(
            "Pitch Type:N",
            title="Pitch Type",
        ),
        tooltip=[
            alt.Tooltip("Month:N"),
            alt.Tooltip("Pitch Type:N"),
            alt.Tooltip(
                "Value:Q",
                title=selected_pitch_metric,
                format=".1f",
            ),
        ],
    )
    .properties(height=350)
)

st.altair_chart(chart, width="stretch")

st.caption(
    "Source: MLB Statcast via Baseball Savant. "
    "Whiff% = misses / swings; "
    "CSW% = called strikes + misses / eligible pitches."
)
