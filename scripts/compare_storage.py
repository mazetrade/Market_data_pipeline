"""Parquet vs SQLite: size and speed on our real use cases (action 6.3)."""
import statistics
import time

import pandas as pd

from market_data.storage import (
    DB_PATH, PROCESSED_DIR, connect, load_from_sqlite, load_processed, ticker_to_filename,
)
from market_data.universe import load_universe

REPEATS = 5         # each measure is repeated: we keep the median, less sensitive to noise
DAY = "2020-04-20"  # the day oil went negative


def median_ms(function) -> float:
    """Run a function REPEATS times and return its median duration in milliseconds."""
    durations = []
    for _ in range(REPEATS):
        start = time.perf_counter()
        function()
        durations.append((time.perf_counter() - start) * 1000)
    return statistics.median(durations)


def main() -> None:
    tickers = load_universe()["ticker"].tolist()
    connection = connect()

    # --- Use case 1: one asset, full history, all columns ---------------------------
    def one_asset_parquet():
        return load_processed("MC.PA")

    def one_asset_sqlite():
        return load_from_sqlite("MC.PA", connection)

    # --- Use case 2: one column for every asset (the "panel" F2 will need) -----------
    def panel_parquet():
        columns = {}
        for ticker in tickers:
            path = PROCESSED_DIR / ticker_to_filename(ticker)
            columns[ticker] = pd.read_parquet(path, columns=["close_adj"])["close_adj"]
        return pd.DataFrame(columns)

    def panel_sqlite():
        rows = pd.read_sql_query("SELECT date, ticker, close_adj FROM prices", connection)
        return rows.pivot(index="date", columns="ticker", values="close_adj")

    # --- Use case 3: every asset on ONE day (a cross-section) -------------------------
    def one_day_parquet():
        return {ticker: load_processed(ticker).loc[DAY:DAY, "close_adj"] for ticker in tickers}

    def one_day_sqlite():
        query = "SELECT ticker, close_adj FROM prices WHERE date = ?"
        return pd.read_sql_query(query, connection, params=(DAY,))

    def one_day_sqlite_no_index():
        query = "SELECT ticker, close_adj FROM prices NOT INDEXED WHERE date = ?"
        return pd.read_sql_query(query, connection, params=(DAY,))

    results = [
        ("1. One asset, all columns", median_ms(one_asset_parquet), median_ms(one_asset_sqlite)),
        ("2. One column, 68 assets", median_ms(panel_parquet), median_ms(panel_sqlite)),
        (f"3. One day ({DAY}), 68 assets", median_ms(one_day_parquet), median_ms(one_day_sqlite)),
    ]
    table = pd.DataFrame(results, columns=["use case", "parquet_ms", "sqlite_ms"]).set_index("use case")
    table["faster"] = table.apply(lambda r: "parquet" if r.parquet_ms < r.sqlite_ms else "sqlite", axis=1)
    table["ratio"] = (table[["parquet_ms", "sqlite_ms"]].max(axis=1)
                      / table[["parquet_ms", "sqlite_ms"]].min(axis=1)).round(1)

    parquet_mb = sum(f.stat().st_size for f in PROCESSED_DIR.glob("*.parquet")) / 1024**2
    sqlite_mb = DB_PATH.stat().st_size / 1024**2

    print(f"Size on disk: Parquet {parquet_mb:.1f} MB  vs  SQLite {sqlite_mb:.1f} MB "
          f"(x{sqlite_mb / parquet_mb:.1f})")
    print()
    print(f"Median of {REPEATS} runs, in milliseconds:")
    print(table.round(1).to_string())
    print()
    print(f"Effect of the date index on use case 3: {median_ms(one_day_sqlite):.1f} ms with it, "
          f"{median_ms(one_day_sqlite_no_index):.1f} ms without it")

    connection.close()


if __name__ == "__main__":
    main()