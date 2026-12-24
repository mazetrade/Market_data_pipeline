"""Data-quality dashboard - home page (step 8).

Run from the project root:  streamlit run dashboard/app.py
"""
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd
import streamlit as st

# Streamlit runs this file from the dashboard/ folder: we add the project root
# to Python's search path, so that "import market_data" always works.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from market_data.storage import REPORT_PATH  # noqa: E402 (import after the path fix)

STATUS_ICONS = {"ALERT": "🔴 ALERT", "WARN": "🟡 WARN", "OK": "🟢 OK"}

st.set_page_config(page_title="Market data quality", page_icon="📈", layout="wide")
st.title("📈 Market data pipeline - data quality")

if not REPORT_PATH.exists():
    st.error("No quality report yet. Run: python -m scripts.daily_update")
    st.stop()

report = pd.read_csv(REPORT_PATH, parse_dates=["first_date", "last_date"])
report["issues"] = report["issues"].fillna("")
generated = datetime.fromtimestamp(REPORT_PATH.stat().st_mtime)
st.caption(
    f"Data up to {report['last_date'].max():%Y-%m-%d} · "
    f"report generated on {generated:%Y-%m-%d at %H:%M}"
)

# --- Key figures -------------------------------------------------------------
counts = report["status"].value_counts()
col1, col2, col3, col4 = st.columns(4)
col1.metric("Assets", len(report))
col2.metric("🟢 OK", int(counts.get("OK", 0)))
col3.metric("🟡 WARN (known issues)", int(counts.get("WARN", 0)))
col4.metric("🔴 ALERT (act today)", int(counts.get("ALERT", 0)))

# --- Filters (in the left sidebar) ---------------------------------------------
st.sidebar.header("Filters")
classes = st.sidebar.multiselect("Asset class", sorted(report["asset_class"].unique()))
statuses = st.sidebar.multiselect("Status", list(STATUS_ICONS))

shown = report
if classes:
    shown = shown[shown["asset_class"].isin(classes)]
if statuses:
    shown = shown[shown["status"].isin(statuses)]

# --- Quality table ---------------------------------------------------------------
st.subheader(f"Quality report · {len(shown)} assets")
columns = ["ticker", "asset_class", "status", "score", "adj_gap_%", "first_date", "last_date", "issues"]
st.dataframe(
    shown.assign(status=shown["status"].map(STATUS_ICONS))[columns],
    hide_index=True,
    column_config={
        "score": st.column_config.ProgressColumn(
            "score (% clean days)", min_value=0, max_value=100, format="%.2f"
        ),
        "adj_gap_%": st.column_config.NumberColumn("gap vs Yahoo adj. (%)", format="%.4f"),
        "first_date": st.column_config.DateColumn("first date"),
        "last_date": st.column_config.DateColumn("last date"),
    },
)
st.caption(
    "🟡 WARN = known, documented issues (old data, Yahoo adjustment bugs). "
    "🔴 ALERT = something new: a recent problem or data that is not fresh."
)