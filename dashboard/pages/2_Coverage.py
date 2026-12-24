"""Dashboard page: data coverage and one day for all assets (action 8.3).

Both views read the SQLite query layer: SQL is fast for "all assets, one day".
"""
import sys
import time
from contextlib import closing
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

# pages/ -> dashboard/ -> project root
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from market_data.quality import MOVES_IN_LEVELS  # noqa: E402
from market_data.storage import DB_PATH, connect  # noqa: E402
from market_data.universe import VALID_ASSET_CLASSES, load_universe  # noqa: E402

LOOKBACK_DAYS = 10  # calendar days searched for the previous trading day (long holidays)
ROW_HEIGHT = 22     # pixels per asset: below that, the chart hides one label out of two

# Same colour for the same asset class in every chart (the domain lists ALL classes)
CLASS_COLORS = alt.Color(
    "asset_class:N",
    scale=alt.Scale(domain=sorted(VALID_ASSET_CLASSES)),
    legend=alt.Legend(orient="top", title=None),
)
ALL_LABELS = alt.Axis(labelOverlap=False)  # show every ticker

COVERAGE_SQL = """
SELECT ticker, MIN(date) AS first_date, MAX(date) AS last_date, COUNT(*) AS rows
FROM prices
GROUP BY ticker
"""

# For each asset: the chosen day and its previous trading day (LAG = value of the previous row).
# The inner WHERE keeps only the last few days: the date index makes it fast,
# and no day after the chosen one is ever read.
ONE_DAY_SQL = """
SELECT ticker, close, close_adj, previous_date, previous_close, previous_close_adj
FROM (
    SELECT ticker, date, close, close_adj,
           LAG(date) OVER w AS previous_date,
           LAG(close) OVER w AS previous_close,
           LAG(close_adj) OVER w AS previous_close_adj
    FROM prices
    WHERE date BETWEEN ? AND ?
    WINDOW w AS (PARTITION BY ticker ORDER BY date)
)
WHERE date = ?
"""

st.set_page_config(page_title="Coverage", page_icon="🗓️", layout="wide")
st.title("🗓️ Coverage and one day for all assets")

if not DB_PATH.exists():
    st.error("No SQLite database yet. Run: python -m scripts.daily_update")
    st.stop()

universe = load_universe()

# --- Coverage: which period does each asset cover? ---------------------------------
with closing(connect()) as connection:
    coverage = pd.read_sql_query(COVERAGE_SQL, connection, parse_dates=["first_date", "last_date"])
coverage = coverage.merge(universe[["ticker", "name", "asset_class"]], on="ticker")
coverage = coverage.sort_values(["asset_class", "first_date"])

st.subheader(f"Coverage · {len(coverage)} assets")
coverage_chart = alt.Chart(coverage).mark_bar(height=ROW_HEIGHT - 8).encode(
    x=alt.X("first_date:T", title=None, axis=alt.Axis(orient="top")),
    x2="last_date:T",
    y=alt.Y("ticker:N", sort=list(coverage["ticker"]), title=None, axis=ALL_LABELS),
    color=CLASS_COLORS,
    tooltip=["ticker", "name", "first_date:T", "last_date:T", "rows"],
).properties(height=ROW_HEIGHT * len(coverage))
st.altair_chart(coverage_chart)
st.caption(
    "Survivorship bias: this universe is today's list of assets. Companies that were "
    "delisted or went bankrupt since 2000 are not in it, so a backtest on it looks too good."
)

# --- One day, all assets -----------------------------------------------------------
st.subheader("One day, all assets")
day = st.date_input(
    "Day",
    value=coverage["last_date"].max(),
    min_value=coverage["first_date"].min(),
    max_value=coverage["last_date"].max(),
)
start = day - pd.Timedelta(days=LOOKBACK_DAYS)

started = time.perf_counter()
with closing(connect()) as connection:
    one_day = pd.read_sql_query(
        ONE_DAY_SQL, connection, params=(start.isoformat(), day.isoformat(), day.isoformat())
    )
query_ms = (time.perf_counter() - started) * 1000

if one_day.empty:
    st.info(f"No asset has data on {day:%A %Y-%m-%d}: weekend or holiday everywhere.")
    st.stop()

one_day = one_day.merge(universe[["ticker", "name", "asset_class"]], on="ticker")
in_levels = one_day["asset_class"].isin(MOVES_IN_LEVELS)
# Yields and futures: a % return makes no sense near or below 0, we show the change in level
one_day["return_%"] = ((one_day["close_adj"] / one_day["previous_close_adj"] - 1) * 100).where(~in_levels)
one_day["change"] = one_day["close"] - one_day["previous_close"]

missing = sorted(set(universe["ticker"]) - set(one_day["ticker"]))
col1, col2 = st.columns(2)
col1.metric("Assets with data that day", f"{len(one_day)} / {len(universe)}")
col2.metric("SQLite query", f"{query_ms:.1f} ms")
if missing:
    st.caption("No data that day (holiday on that market, or not listed yet): " + ", ".join(missing))

returns = one_day.dropna(subset=["return_%"])
returns_chart = alt.Chart(returns).mark_bar().encode(
    x=alt.X("return_%:Q", title="daily return (%)", axis=alt.Axis(orient="top")),
    y=alt.Y("ticker:N", sort="-x", title=None, axis=ALL_LABELS),
    color=CLASS_COLORS,
    tooltip=["ticker", "name", "previous_date", alt.Tooltip("return_%:Q", format=".2f")],
).properties(height=ROW_HEIGHT * len(returns))
st.altair_chart(returns_chart)

st.caption("Yields and futures (change in level, not in %):")
st.dataframe(
    one_day.loc[in_levels, ["ticker", "name", "previous_date", "previous_close", "close", "change"]],
    hide_index=True,
)
st.caption("All assets that day:")
st.dataframe(
    one_day[["ticker", "name", "asset_class", "previous_date", "close", "return_%", "change"]]
    .sort_values("return_%", ascending=False),
    hide_index=True,
    column_config={"return_%": st.column_config.NumberColumn("return (%)", format="%.2f")},
)