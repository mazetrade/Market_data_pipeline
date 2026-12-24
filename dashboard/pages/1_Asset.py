"""Dashboard page: one asset in detail (action 8.2)."""
import sys
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

# pages/ -> dashboard/ -> project root
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from market_data.quality import CRITICAL_CHECKS, checks_for, run_checks  # noqa: E402
from market_data.storage import REPORT_PATH, load_processed  # noqa: E402
from market_data.universe import load_universe  # noqa: E402

SERIES_NAMES = {
    "close": "close (no dividends)",
    "close_adj": "our adjusted close",
    "adj_close": "Yahoo adj close",
}

st.set_page_config(page_title="Asset detail", page_icon="📊", layout="wide")
st.title("📊 One asset in detail")

universe = load_universe().set_index("ticker")
report = pd.read_csv(REPORT_PATH).set_index("ticker")

ticker = st.selectbox(
    "Asset",
    universe.index,
    format_func=lambda t: f"{t} · {universe.loc[t, 'name']} · {universe.loc[t, 'currency']}",
)
asset_class = universe.loc[ticker, "asset_class"]
data = load_processed(ticker)
quality = report.loc[ticker]

# --- Key figures (short values: long ones are cut with "...") -------------------
col1, col2, col3, col4 = st.columns(4)
col1.metric("Class", asset_class)
col2.metric("Status", quality["status"])
col3.metric("Score (% clean days)", f"{quality['score']:.2f}")
col4.metric(
    "History",
    f"{data.index[0]:%Y} → {data.index[-1]:%Y}",
    help=f"From {data.index[0]:%Y-%m-%d} to {data.index[-1]:%Y-%m-%d}, {len(data)} trading days",
)

if quality["adj_gap_%"] > 0.01:
    st.warning(
        f"Yahoo's adjusted close differs from ours by up to {quality['adj_gap_%']:.4f} %. "
        "Our adjustment is the reference: see the known data issues in the README."
    )

# --- Prices: raw close vs adjusted closes ---------------------------------------
st.subheader("Prices: without dividends, our adjustment, Yahoo's adjustment")
view = st.radio("Show", ["Base 100 (growth of 100 invested)", "Price level"], horizontal=True)
prices = data[list(SERIES_NAMES)].rename(columns=SERIES_NAMES)
if view.startswith("Base 100"):
    prices = prices / prices.bfill().iloc[0] * 100  # every line starts at 100

# One row per (date, series): the "long" format Altair expects for several lines
long_prices = prices.reset_index().melt("date", var_name="series", value_name="value")
price_chart = alt.Chart(long_prices).mark_line().encode(
    x=alt.X("date:T", title=None),
    y=alt.Y("value:Q", title=view.split(" (")[0], scale=alt.Scale(zero=False)),
    color=alt.Color(
        "series:N", sort=list(SERIES_NAMES.values()), legend=alt.Legend(orient="bottom", title=None)
    ),
)
st.altair_chart(price_chart)  # not .interactive(): scrolling the page does not zoom the chart

if (data["dividend"] + data["capital_gain"]).sum() == 0:
    st.info(
        "No dividend recorded for this asset: the three lines are identical and overlap. "
        "A price index (like the CAC 40), FX, yields, futures and crypto pay no dividend."
    )

# --- Days flagged by the quality checks -------------------------------------------
flags = run_checks(data, checks_for(asset_class))
critical = flags[[name for name in CRITICAL_CHECKS if name in flags.columns]]
flagged = critical.any(axis=1)

st.subheader(f"Days flagged by the critical checks: {int(flagged.sum())}")
line = alt.Chart(data[["close_adj"]].reset_index()).mark_line().encode(
    x=alt.X("date:T", title=None),
    y=alt.Y("close_adj:Q", title="our adjusted close", scale=alt.Scale(zero=False)),
)
dots = alt.Chart(data.loc[flagged, ["close_adj"]].reset_index()).mark_circle(
    color="red", size=50
).encode(x="date:T", y="close_adj:Q", tooltip=["date:T", "close_adj:Q"])
st.altair_chart(line + dots)

st.caption("Days flagged by each check (critical or not):")
st.dataframe(flags.sum().rename("days").to_frame().T, hide_index=True)

problems = critical[flagged].apply(lambda row: ", ".join(row.index[row]), axis=1)
st.caption("Most recent flagged days:")
st.dataframe(problems.rename("problems").sort_index(ascending=False).head(30))