"""Quality report for every asset of the universe (actions 5.6 and 5.8)."""
import sys
from datetime import date

import numpy as np
import pandas as pd

from market_data.load import load_asset
from market_data.quality import CRITICAL_CHECKS, checks_for, run_checks
from market_data.storage import REPORT_PATH
from market_data.universe import load_universe

MAX_AGE_DAYS = 5          # last data older than this = not fresh (weekend + holiday)
ADJ_TOLERANCE_PCT = 0.01  # our adjustment vs Yahoo's: same tolerance as action 4.3
OK_SCORE = 99.5           # % of clean days needed to be OK
RECENT_DAYS = 5           # a critical problem in the last 5 rows is NEW: raise an alert
STATUS_ORDER = {"ALERT": 0, "WARN": 1, "OK": 2}  # worst first in the report


def assess(ticker: str, asset_class: str) -> dict:
    """Run the checks of this asset class and summarise them in one row."""
    data = load_asset(ticker)
    flags = run_checks(data, checks_for(asset_class))
    critical = flags[[name for name in CRITICAL_CHECKS if name in flags.columns]]

    # Score = % of days with no critical problem
    bad_days = int(critical.any(axis=1).sum())
    score = 100 * (1 - bad_days / len(data))

    # New problems = critical problems in the most recent rows
    recent = critical.tail(RECENT_DAYS)
    recent_checks = [name for name in recent.columns if recent[name].any()]

    # Our adjustment vs Yahoo's (largest gap, in %)
    gap = (data["close_adj"] / data["adj_close"] - 1).abs() * 100
    adj_gap = gap.replace(np.inf, np.nan).max()

    # Freshness: is the last day recent enough?
    last_date = data.index[-1].date()
    fresh = (date.today() - last_date).days <= MAX_AGE_DAYS

    if not fresh or recent_checks:
        status = "ALERT"   # new and actionable: look at it today
    elif score < OK_SCORE or adj_gap > ADJ_TOLERANCE_PCT:
        status = "WARN"    # known, historical: documented, no alert
    else:
        status = "OK"

    issues = []
    if recent_checks:
        issues.append("RECENT " + "+".join(recent_checks))
    if not fresh:
        issues.append("not_fresh")
    history = critical.sum().sort_values(ascending=False)
    issues += [name for name, n in history.items() if n > 0 and name not in recent_checks][:2]
    if adj_gap > ADJ_TOLERANCE_PCT:
        issues.append("adj_gap_vs_yahoo")

    return {
        "ticker": ticker,
        "asset_class": asset_class,
        "rows": len(data),
        "first_date": data.index[0].date(),
        "last_date": last_date,
        "bad_days": bad_days,
        "score": round(score, 2),
        "adj_gap_%": round(adj_gap, 4),
        "status": status,
        "issues": ", ".join(issues),
        **flags.sum().to_dict(),  # one column per check (critical or not): days flagged
    }


def main() -> int:
    pd.set_option("display.width", 160)
    universe = load_universe()

    results = []
    for row in universe.itertuples():
        try:
            results.append(assess(row.ticker, row.asset_class))
        except Exception as error:  # e.g. a missing raw file: act on it today
            results.append({
                "ticker": row.ticker,
                "asset_class": row.asset_class,
                "status": "ALERT",
                "issues": f"{type(error).__name__}: {error}"[:60],
            })

    report = pd.DataFrame(results).set_index("ticker")
    report["rank"] = report["status"].map(STATUS_ORDER)
    report = report.sort_values(["rank", "score"]).drop(columns="rank")
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    report.to_csv(REPORT_PATH)

    print(report["status"].value_counts().to_string())
    print()
    print("Assets to look at (ALERT and WARN):")
    columns = ["asset_class", "first_date", "score", "adj_gap_%", "status", "issues"]
    print(report.loc[report["status"] != "OK", columns].to_string())
    print()
    print(f"Full report saved to {REPORT_PATH}")
    return 1 if (report["status"] == "ALERT").any() else 0


if __name__ == "__main__":
    sys.exit(main())