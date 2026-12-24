"""Where the data lives on disk, and how it is written and read back."""
import sqlite3
from pathlib import Path

import pandas as pd

from market_data.clean import DATE_UNIT
from market_data.universe import PROJECT_ROOT

RAW_DIR = PROJECT_ROOT / "data" / "raw"              # exactly as received from Yahoo
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"  # clean + our adjustment
DB_PATH = PROJECT_ROOT / "data" / "market_data.db"   # the same data, in SQLite
REPORT_PATH = PROJECT_ROOT / "reports" / "quality_report.csv"  # read by the dashboard

def ticker_to_filename(ticker: str) -> str:
    """Turn a Yahoo ticker into a safe file name: '^FCHI' -> '_FCHI.parquet'."""
    return ticker.replace("^", "_").replace("=", "_") + ".parquet"


# --- Parquet: one file per asset (action 6.1) ---------------------------------

def save_processed(ticker: str, data: pd.DataFrame) -> Path:
    """Write one asset to the processed layer, safely.

    We write to a temporary file first, then rename it. If the program stops
    in the middle, the previous file is still complete: nobody can read a
    half-written file.
    """
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    path = PROCESSED_DIR / ticker_to_filename(ticker)
    temporary = path.with_suffix(".tmp")
    data.to_parquet(temporary)
    temporary.replace(path)
    return path


def load_processed(ticker: str) -> pd.DataFrame:
    """Read one asset from the processed layer (clean and adjusted)."""
    return pd.read_parquet(PROCESSED_DIR / ticker_to_filename(ticker))


# --- SQLite: one table for every asset (action 6.2) -------------------------------

CREATE_PRICES_TABLE = """
CREATE TABLE IF NOT EXISTS prices (
    ticker       TEXT NOT NULL,
    date         TEXT NOT NULL,   -- 'YYYY-MM-DD'
    open         REAL,
    high         REAL,
    low          REAL,
    close        REAL,
    adj_close    REAL,
    volume       INTEGER,
    dividend     REAL,
    split_ratio  REAL,
    capital_gain REAL,
    adj_factor   REAL,
    close_adj    REAL,
    PRIMARY KEY (ticker, date)    -- one row per asset and per day, never two
)
"""
# The primary key already finds an asset quickly. This index finds a DATE quickly.
CREATE_DATE_INDEX = "CREATE INDEX IF NOT EXISTS idx_prices_date ON prices (date)"


def connect(path: Path = DB_PATH) -> sqlite3.Connection:
    """Open the database (the file is created if needed) and make sure the table exists."""
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.execute(CREATE_PRICES_TABLE)
    connection.execute(CREATE_DATE_INDEX)
    return connection


def save_to_sqlite(ticker: str, data: pd.DataFrame, connection: sqlite3.Connection) -> None:
    """Replace all the rows of one asset, in a single transaction."""
    rows = data.reset_index()
    rows["date"] = rows["date"].dt.strftime("%Y-%m-%d")
    rows.insert(0, "ticker", ticker)
    with connection:  # all the rows of this asset are replaced, or none of them
        connection.execute("DELETE FROM prices WHERE ticker = ?", (ticker,))
        rows.to_sql("prices", connection, if_exists="append", index=False)


def load_from_sqlite(ticker: str, connection: sqlite3.Connection) -> pd.DataFrame:
    """Read one asset back from SQLite, with the same format as load_processed()."""
    data = pd.read_sql_query(
        "SELECT * FROM prices WHERE ticker = ? ORDER BY date",
        connection,
        params=(ticker,),
        parse_dates=["date"],
        index_col="date",
    )
    data.index = data.index.as_unit(DATE_UNIT)  # SQLite text -> our standard resolution
    return data.drop(columns="ticker").astype({"volume": "Int64"})