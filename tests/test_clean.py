"""Tests for market_data.clean."""
import pandas as pd
import pytest

from market_data.clean import COLUMN_TYPES, DATE_UNIT, clean_raw


def make_raw(dates: list[str], closes: list[float]) -> pd.DataFrame:
    """Build a small table that looks like Yahoo's raw data (Paris time zone)."""
    n = len(closes)
    return pd.DataFrame(
        {
            "Open": closes,
            "High": closes,
            "Low": closes,
            "Close": closes,
            "Adj Close": closes,
            "Volume": [1000] * n,
            "Dividends": [0.0] * n,
            "Stock Splits": [0.0] * n,
        },
        index=pd.DatetimeIndex(pd.to_datetime(dates)).tz_localize("Europe/Paris"),
    )


def test_standard_columns_and_types():
    clean = clean_raw(make_raw(["2024-06-03", "2024-06-04"], [10.0, 11.0]))
    assert list(clean.columns) == list(COLUMN_TYPES)
    assert clean.dtypes.astype(str).to_dict() == COLUMN_TYPES


def test_dates_lose_time_zone_and_are_sorted():
    clean = clean_raw(make_raw(["2024-06-04", "2024-06-03"], [11.0, 10.0]))
    assert clean.index.tz is None
    assert list(clean.index) == [pd.Timestamp("2024-06-03"), pd.Timestamp("2024-06-04")]


def test_duplicate_dates_keep_last_version():
    clean = clean_raw(make_raw(["2024-06-03", "2024-06-03"], [10.0, 99.0]))
    assert len(clean) == 1
    assert clean["close"].iloc[0] == 99.0


def test_missing_column_fails_loudly():
    raw = make_raw(["2024-06-03"], [10.0]).drop(columns=["Adj Close"])
    with pytest.raises(KeyError):
        clean_raw(raw)


def test_unfinished_last_day_is_dropped():
    raw = make_raw(["2024-06-03", "2024-06-04"], [10.0, float("nan")])
    clean = clean_raw(raw)
    assert list(clean.index) == [pd.Timestamp("2024-06-03")]


def test_missing_close_in_the_middle_is_kept():
    # Only an unfinished LAST day is dropped: a hole in the history stays visible
    raw = make_raw(["2024-06-03", "2024-06-04", "2024-06-05"], [10.0, float("nan"), 11.0])
    clean = clean_raw(raw)
    assert len(clean) == 3
    assert pd.isna(clean["close"].iloc[1])


def test_dates_have_our_standard_resolution():
    # Yahoo gives timestamps in seconds: the clean table must use DATE_UNIT anyway
    raw = make_raw(["2024-06-03", "2024-06-04"], [10.0, 11.0])
    raw.index = raw.index.as_unit("s")
    assert clean_raw(raw).index.unit == DATE_UNIT