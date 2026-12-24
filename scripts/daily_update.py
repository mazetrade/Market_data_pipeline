"""The whole daily pipeline in one command: this is what n8n will run (action 6.5).

Exit codes:  0 = everything is OK
             1 = finished, but something needs a look (a failed asset, an ALERT...)
             2 = a step crashed: the following steps were not run
"""
import sys
import time
import traceback
from datetime import datetime

from market_data.universe import load_universe
from scripts import build_processed, build_sqlite, quality_report, update_raw


def log(message: str) -> None:
    """Print a message with the date and time, immediately (flush) for n8n."""
    print(f"{datetime.now():%Y-%m-%d %H:%M:%S}  {message}", flush=True)


def main() -> int:
    steps = [
        ("1/4 update raw data from Yahoo", lambda: update_raw.main(load_universe()["ticker"].tolist())),
        ("2/4 build processed layer (Parquet)", build_processed.main),
        ("3/4 build SQLite database", build_sqlite.main),
        ("4/4 quality report", quality_report.main),
    ]

    worst = 0
    for name, step in steps:
        log(f"START {name}")
        start = time.perf_counter()
        try:
            code = step()
        except Exception:
            traceback.print_exc()  # the full error, for the log
            log(f"CRASH {name}: the following steps are not run")
            return 2
        log(f"END   {name}: exit code {code} ({time.perf_counter() - start:.0f} s)")
        worst = max(worst, code)

    log("DAILY UPDATE OK" if worst == 0 else "DAILY UPDATE DONE, BUT SOMETHING NEEDS A LOOK")
    return worst


if __name__ == "__main__":
    sys.exit(main())