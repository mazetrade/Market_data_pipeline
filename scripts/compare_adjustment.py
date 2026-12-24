"""Compare our dividend adjustment with Yahoo's 'Adj Close', for every asset."""
import numpy as np
import pandas as pd

from market_data.adjust import add_adjusted_close
from market_data.clean import clean_raw
from market_data.universe import load_universe
from market_data.storage import RAW_DIR, ticker_to_filename

TOLERANCE_PCT = 0.01  # gaps below 0.01 % are rounding noise from Yahoo


def compare_one(ticker: str) -> dict:
    """Return the largest gap (in %) between our close_adj and Yahoo's adj_close."""
    raw = pd.read_parquet(RAW_DIR / ticker_to_filename(ticker))
    data = add_adjusted_close(clean_raw(raw))

    gap_pct = (data["close_adj"] / data["adj_close"] - 1) * 100
    gap_pct = gap_pct.replace([np.inf, -np.inf], np.nan).dropna()  # e.g. adj_close = 0

    abs_gap = gap_pct.abs()
    return {
        "ticker": ticker,
        "dividends": int((data["dividend"] > 0).sum()),
        "max_gap_%": abs_gap.max(),
        "worst_date": abs_gap.idxmax().date(),
        "days_above_tol": int((abs_gap > TOLERANCE_PCT).sum()),
    }


def main() -> None:
    pd.set_option("display.width", 150)
    universe = load_universe()

    results = [compare_one(ticker) for ticker in universe["ticker"]]
    report = pd.DataFrame(results).set_index("ticker").sort_values("max_gap_%", ascending=False)

    n_ok = (report["max_gap_%"] <= TOLERANCE_PCT).sum()
    print(f"{n_ok} / {len(report)} assets match Yahoo within {TOLERANCE_PCT} %")
    print()
    print("The 10 largest gaps:")
    print(report.head(10).round(5).to_string())


if __name__ == "__main__":
    main()