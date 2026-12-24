"""Download the full daily history of every asset in the universe (raw data)."""
import sys
import time
from datetime import date

import pandas as pd

from market_data.download import download_with_retry
from market_data.storage import RAW_DIR, ticker_to_filename
from market_data.universe import load_universe

PAUSE_SECONDS = 1.0  # pause between two tickers, to stay below Yahoo's limits
REPORT_COLUMNS = ["ticker", "status", "rows", "first_date", "last_date", "error"]


def main() -> int:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    universe = load_universe()

    # Keep only finished trading days: 'end' is excluded, so today is skipped.
    end = date.today().isoformat()

    summary = []
    for i, ticker in enumerate(universe["ticker"], start=1):
        print(f"[{i:>2}/{len(universe)}] {ticker}")
        try:
            data = download_with_retry(ticker, end=end)
            data.to_parquet(RAW_DIR / ticker_to_filename(ticker))
            summary.append({
                "ticker": ticker,
                "status": "OK",
                "rows": len(data),
                "first_date": data.index[0].date(),
                "last_date": data.index[-1].date(),
            })
        except Exception as error:  # one failed asset must not stop the others
            print(f"  FAILED: {type(error).__name__}: {error}")
            summary.append({"ticker": ticker, "status": "FAILED", "error": str(error)[:80]})
        time.sleep(PAUSE_SECONDS)

    # Fixed columns: the report works even if every download failed
    report = pd.DataFrame(summary, columns=REPORT_COLUMNS).set_index("ticker")
    n_ok = (report["status"] == "OK").sum()

    print()
    print(f"{n_ok} / {len(report)} assets downloaded to {RAW_DIR}")
    print()
    print(report.sort_values("first_date").to_string())
    return 0 if n_ok == len(report) else 1


if __name__ == "__main__":
    sys.exit(main())