"""Copy the processed layer into one SQLite database (action 6.2)."""
import sys
import time

import pandas as pd

from market_data.storage import DB_PATH, connect, load_from_sqlite, load_processed, save_to_sqlite
from market_data.universe import load_universe


def main() -> int:
    pd.set_option("display.width", 150)
    universe = load_universe()
    connection = connect()

    start = time.perf_counter()
    for ticker in universe["ticker"]:
        save_to_sqlite(ticker, load_processed(ticker), connection)
    elapsed = time.perf_counter() - start

    n_rows = connection.execute("SELECT COUNT(*) FROM prices").fetchone()[0]
    size_mb = DB_PATH.stat().st_size / 1024 / 1024
    print(f"{len(universe)} assets, {n_rows:,} rows written to {DB_PATH.name} "
          f"in {elapsed:.1f} s ({size_mb:.1f} MB)")

    # Round trip: SQLite must give back exactly what Parquet holds
    pd.testing.assert_frame_equal(
        load_from_sqlite("MC.PA", connection), load_processed("MC.PA"), check_freq=False
    )
    print("Round-trip check on MC.PA: SQLite returns exactly the Parquet data")

    # Your first SQL query: the 5 assets with the shortest history
    query = """
        SELECT ticker, COUNT(*) AS days, MIN(date) AS first_date
        FROM prices
        GROUP BY ticker
        ORDER BY days
        LIMIT 5
    """
    print()
    print("SQL - the 5 shortest histories:")
    print(pd.read_sql_query(query, connection).to_string(index=False))

    connection.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())