"""Download daily market data from Yahoo Finance."""
import time

import pandas as pd
import yfinance as yf

DEFAULT_START = "2000-01-01"
MAX_ATTEMPTS = 3
BASE_WAIT_SECONDS = 5


def download_daily(
    ticker: str,
    start: str = DEFAULT_START,
    end: str | None = None,
) -> pd.DataFrame:
    """Download daily prices, volume, dividends and splits for one ticker.

    - auto_adjust=False: keep Yahoo's 'Close' (already split-adjusted) AND
      'Adj Close' side by side, so we can do and check our own adjustment.
    - actions=True: also get the 'Dividends' and 'Stock Splits' columns.

    Raises ValueError if Yahoo returns no data.
    """
    data = yf.Ticker(ticker).history(
        start=start,
        end=end,
        interval="1d",
        auto_adjust=False,
        actions=True,
    )
    # By default, yfinance does not raise an error for a bad ticker:
    # it prints a message and returns an empty table. We make it explicit.
    if data.empty:
        raise ValueError(f"No data returned by Yahoo for {ticker}")
    return data


def download_with_retry(
    ticker: str,
    start: str = DEFAULT_START,
    end: str | None = None,
    max_attempts: int = MAX_ATTEMPTS,
    base_wait: float = BASE_WAIT_SECONDS,
) -> pd.DataFrame:
    """Call download_daily and retry with a growing pause if it fails.

    Pauses base_wait, then 2 x base_wait, then 4 x base_wait... between
    attempts (exponential backoff). If every attempt fails, the last error
    is raised again.
    """
    for attempt in range(1, max_attempts + 1):
        try:
            return download_daily(ticker, start=start, end=end)
        except Exception as error:
            if attempt == max_attempts:
                raise
            wait = base_wait * 2 ** (attempt - 1)
            print(
                f"  {ticker}: attempt {attempt}/{max_attempts} failed "
                f"({type(error).__name__}), retrying in {wait:.0f}s"
            )
            time.sleep(wait)


if __name__ == "__main__":
    pd.set_option("display.width", 150)
    pd.set_option("display.max_columns", None)

    data = download_with_retry("MC.PA", start="2024-01-01")
    print(f"{len(data)} rows, from {data.index[0].date()} to {data.index[-1].date()}")
    print(f"Columns: {list(data.columns)}")
    print()
    print("Last 3 days:")
    print(data.tail(3).round(2))
    print()
    print("Dividend days:")
    print(data.loc[data["Dividends"] > 0, ["Close", "Adj Close", "Dividends"]].round(2))