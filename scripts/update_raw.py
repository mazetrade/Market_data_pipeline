"""Update the raw layer: incremental by default, full when needed (action 6.4).

Usage:  python -m scripts.update_raw            (every asset of the universe)
        python -m scripts.update_raw MC.PA AAPL (only these ones)
"""
import sys
import time

from market_data.universe import load_universe
from market_data.update import update_raw

PAUSE_SECONDS = 0.5


def main(tickers: list[str]) -> int:
    start = time.perf_counter()
    n_failed = 0
    for i, ticker in enumerate(tickers, start=1):
        try:
            action = update_raw(ticker)
        except Exception as error:  # one failed asset must not stop the others
            action = f"FAILED: {type(error).__name__}: {error}"[:80]
            n_failed += 1
        print(f"[{i:>2}/{len(tickers)}] {ticker:<10} {action}")
        time.sleep(PAUSE_SECONDS)

    print()
    print(f"{len(tickers) - n_failed} / {len(tickers)} assets updated "
          f"in {time.perf_counter() - start:.0f} s")
    return 0 if n_failed == 0 else 1


if __name__ == "__main__":
    tickers = sys.argv[1:] or load_universe()["ticker"].tolist()
    sys.exit(main(tickers))