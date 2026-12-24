"""Tests for market_data.storage: what we write is exactly what we read back."""
import sqlite3

import pandas as pd
import pytest

from market_data import storage
from market_data.adjust import add_adjusted_close
from market_data.clean import clean_raw
from market_data.universe import load_universe


def processed_sample() -> pd.DataFrame:
    """A small table in the processed format, built with our own pipeline functions."""
    days = pd.bdate_range("2024-06-03", periods=5)
    closes = [100.0, 101.0, 102.0, 101.5, 103.0]
    raw = pd.DataFrame(
        {
            "Open": closes, "High": closes, "Low": closes, "Close": closes, "Adj Close": closes,
            "Volume": [1000, 0, 2000, 1500, 1200],
            "Dividends": [0.0, 0.0, 1.0, 0.0, 0.0], "Stock Splits": 0.0,
        },
        index=pd.DatetimeIndex(days.as_unit("s")).tz_localize("Europe/Paris"),
    )
    return add_adjusted_close(clean_raw(raw))


@pytest.mark.parametrize(
    "ticker, filename",
    [("MC.PA", "MC.PA.parquet"), ("^FCHI", "_FCHI.parquet"),
     ("EURUSD=X", "EURUSD_X.parquet"), ("GC=F", "GC_F.parquet")],
)
def test_ticker_to_filename(ticker, filename):
    assert storage.ticker_to_filename(ticker) == filename


def test_every_asset_of_the_universe_gets_its_own_file():
    # Two tickers with the same file name would silently overwrite each other
    tickers = load_universe()["ticker"]
    filenames = {storage.ticker_to_filename(ticker) for ticker in tickers}
    assert len(filenames) == len(tickers)


def test_parquet_round_trip(monkeypatch, tmp_path):
    monkeypatch.setattr(storage, "PROCESSED_DIR", tmp_path)
    data = processed_sample()
    storage.save_processed("MC.PA", data)
    pd.testing.assert_frame_equal(storage.load_processed("MC.PA"), data, check_freq=False)
    assert not list(tmp_path.glob("*.tmp"))  # the temporary file was renamed, not left behind


def test_sqlite_round_trip(tmp_path):
    connection = storage.connect(tmp_path / "test.db")
    data = processed_sample()
    storage.save_to_sqlite("MC.PA", data, connection)
    pd.testing.assert_frame_equal(storage.load_from_sqlite("MC.PA", connection), data, check_freq=False)


def test_saving_twice_does_not_duplicate_rows(tmp_path):
    connection = storage.connect(tmp_path / "test.db")
    data = processed_sample()
    storage.save_to_sqlite("MC.PA", data, connection)
    storage.save_to_sqlite("MC.PA", data, connection)
    n_rows = connection.execute("SELECT COUNT(*) FROM prices").fetchone()[0]
    assert n_rows == len(data)


def test_primary_key_refuses_a_duplicate_day(tmp_path):
    connection = storage.connect(tmp_path / "test.db")
    storage.save_to_sqlite("MC.PA", processed_sample(), connection)
    with pytest.raises(sqlite3.IntegrityError):
        connection.execute("INSERT INTO prices (ticker, date) VALUES (?, ?)", ("MC.PA", "2024-06-03"))