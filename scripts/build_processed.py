"""Build the processed layer: clean + adjusted data for every asset (action 6.1)."""
import sys
import time

import pandas as pd

from market_data.load import load_asset
from market_data.storage import PROCESSED_DIR, load_processed, save_processed
from market_data.universe import load_universe


def main() -> int:
    universe = load_universe()
    start = time.perf_counter()

    summary = []
    for ticker in universe["ticker"]:
        try:
            data = load_asset(ticker)
            path = save_processed(ticker, data)
            summary.append({
                "ticker": ticker,
                "rows": len(data),
                "last_date": data.index[-1].date(),
                "size_kb": path.stat().st_size / 1024,
            })
        except Exception as error:  # one failed asset must not stop the others
            print(f"FAILED {ticker}: {type(error).__name__}: {error}")
            summary.append({"ticker": ticker})

    elapsed = time.perf_counter() - start
    report = pd.DataFrame(summary).set_index("ticker")
    n_ok = report["rows"].notna().sum()

    print(f"{n_ok} / {len(report)} assets written to {PROCESSED_DIR} in {elapsed:.1f} s")
    print(f"Total size on disk: {report['size_kb'].sum() / 1024:.1f} MB "
          f"(largest file: {report['size_kb'].max():.0f} KB)")

    # Round trip: what we read back must be exactly what we wrote
    # (check_freq=False: the "frequency" label of the dates is not data, Parquet drops it)
    pd.testing.assert_frame_equal(load_processed("MC.PA"), load_asset("MC.PA"), check_freq=False)
    print("Round-trip check on MC.PA: the file read back is identical, types included")
    return 0 if n_ok == len(report) else 1


if __name__ == "__main__":
    sys.exit(main())