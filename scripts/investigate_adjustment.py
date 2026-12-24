"""Investigate why our adjustment differs from Yahoo's, for one ticker.

Usage:  python -m scripts.investigate_adjustment SHEL.L
"""
import sys

import pandas as pd

from market_data.adjust import add_adjusted_close
from market_data.clean import clean_raw
from market_data.storage import RAW_DIR, ticker_to_filename

STEP_TOLERANCE = 1e-4  # a jump in Yahoo's factor smaller than this is rounding noise
RATIO_TOLERANCE = 0.01  # Yahoo's dividend and ours more than 1 % apart = suspicious


def main(ticker: str) -> None:
    pd.set_option("display.width", 150)
    raw = pd.read_parquet(RAW_DIR / ticker_to_filename(ticker))
    data = add_adjusted_close(clean_raw(raw))

    # Yahoo's cumulative factor on each day, and its jump from one day to the next.
    # On an ex-date t: factor(t-1) = factor(t) x f_t, so f_t = factor(t-1) / factor(t)
    yahoo_factor = data["adj_close"] / data["close"]
    yahoo_step = yahoo_factor.shift(1) / yahoo_factor
    previous_close = data["close"].ffill().shift(1)

    events = pd.DataFrame({
        "prev_close": previous_close,
        "dividend": data["dividend"],
        "yield_%": data["dividend"] / previous_close * 100,
        "yahoo_implied_div": (1 - yahoo_step) * previous_close,
    })
    events["ratio"] = events["yahoo_implied_div"] / events["dividend"]

    # 1) Dividend days: which dividend does Yahoo really use?
    dividend_days = events[data["dividend"] > 0]
    print(f"=== {ticker}: {len(dividend_days)} dividend days ===")
    print(f"Median ratio (Yahoo implied dividend / our dividend): {dividend_days['ratio'].median():.4f}")

    # Dividend days where Yahoo used a different amount from the one it publishes
    suspicious = dividend_days[(dividend_days["ratio"] - 1).abs() > RATIO_TOLERANCE]
    print()
    print(f"Dividend days where Yahoo used a different amount: {len(suspicious)}")
    if not suspicious.empty:
        print(suspicious.head(15).round(4).to_string())

    # 2) Days where Yahoo adjusts although we have no dividend
    jumps = events[(data["dividend"] == 0) & ((yahoo_step - 1).abs() > STEP_TOLERANCE)]
    print()
    print(f"Days where Yahoo adjusts but we have NO dividend: {len(jumps)}")
    if not jumps.empty:
        print(jumps[["prev_close", "yahoo_implied_div"]].head(10).round(4).to_string())


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python -m scripts.investigate_adjustment TICKER")
    main(sys.argv[1])