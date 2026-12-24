"""Turn raw Yahoo data into a clean, standard table."""
import pandas as pd

from market_data.universe import PROJECT_ROOT

# Yahoo column name -> our standard name
COLUMN_NAMES = {
    "Open": "open",
    "High": "high",
    "Low": "low",
    "Close": "close",                 # already split-adjusted by Yahoo
    "Adj Close": "adj_close",         # Yahoo's split + dividend adjusted close
    "Volume": "volume",
    "Dividends": "dividend",
    "Stock Splits": "split_ratio",    # 0 means "no split that day"
    "Capital Gains": "capital_gain",  # only exists for some funds
}

# Our standard time resolution for dates. Each storage format brings back its own
# (Yahoo: seconds, Parquet: milliseconds, SQLite: microseconds): we always convert.
DATE_UNIT = "us"

# Our standard columns, in this order, with their type
COLUMN_TYPES = {
    "open": "float64",
    "high": "float64",
    "low": "float64",
    "close": "float64",
    "adj_close": "float64",
    "volume": "Int64",  # integer that accepts missing values
    "dividend": "float64",
    "split_ratio": "float64",
    "capital_gain": "float64",
}


def clean_raw(raw: pd.DataFrame) -> pd.DataFrame:
    """Standardise a raw Yahoo table: column names, dates, order, duplicates, types.

    It does NOT judge the values (zero prices, gaps, jumps...): that is the job
    of the quality checks. Cleaning changes the format, it never hides data.
    One exception: trailing rows without a close are an UNFINISHED day, not data
    yet. They are dropped and will come back, complete, with the next download.
    """
    data = raw.rename(columns=COLUMN_NAMES)

    # Most assets have no capital gains column: add it, filled with 0
    if "capital_gain" not in data.columns:
        data["capital_gain"] = 0.0

    # Keep our standard columns only, in a fixed order (KeyError if one is missing)
    data = data[list(COLUMN_TYPES)]

    # Dates: keep the local calendar date, drop the time and the time zone
    if data.index.tz is not None:
        data.index = data.index.tz_localize(None)
    data.index = data.index.normalize().as_unit(DATE_UNIT)
    data.index.name = "date"

    # One row per date (keep the last version sent by Yahoo), then oldest first
    data = data[~data.index.duplicated(keep="last")]
    data = data.sort_index()

    # Unfinished last day(s): keep everything up to the last row that has a close
    data = data.loc[: data["close"].last_valid_index()]

    return data.astype(COLUMN_TYPES)


if __name__ == "__main__":
    pd.set_option("display.width", 150)
    pd.set_option("display.max_columns", None)

    raw = pd.read_parquet(PROJECT_ROOT / "data" / "raw" / "MC.PA.parquet")
    clean = clean_raw(raw)

    print(f"Raw  : {raw.shape[0]} rows x {raw.shape[1]} columns, first date: {raw.index[0]}")
    print(f"Clean: {clean.shape[0]} rows x {clean.shape[1]} columns, first date: {clean.index[0]}")
    print(f"Rows removed (duplicates, unfinished last day): {len(raw) - len(clean)}")
    print()
    print(clean.dtypes)
    print()
    print(clean.tail(3))