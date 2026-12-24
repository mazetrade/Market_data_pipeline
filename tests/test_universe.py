"""Tests for market_data.universe: a wrong config file must fail loudly."""
import pytest

from market_data.universe import VALID_ASSET_CLASSES, load_universe

HEADER = "ticker,name,asset_class,region,currency"


def write_csv(tmp_path, *lines: str):
    """Write a small universe file in a temporary folder and return its path."""
    path = tmp_path / "universe.csv"
    path.write_text("\n".join([HEADER, *lines]) + "\n", encoding="utf-8")
    return path


def test_real_universe_is_valid():
    universe = load_universe()
    assert len(universe) >= 50  # the project promises 50+ assets
    assert set(universe["asset_class"]) <= VALID_ASSET_CLASSES


def test_duplicate_ticker_is_refused(tmp_path):
    path = write_csv(tmp_path, "MC.PA,LVMH,equity,France,EUR", "MC.PA,LVMH,equity,France,EUR")
    with pytest.raises(ValueError, match="Duplicate tickers"):
        load_universe(path)


def test_unknown_asset_class_is_refused(tmp_path):
    path = write_csv(tmp_path, "BTC-USD,Bitcoin,cryptos,Global,USD")
    with pytest.raises(ValueError, match="Unknown asset classes"):
        load_universe(path)


def test_empty_value_is_refused_with_its_line_number(tmp_path):
    path = write_csv(tmp_path, "MC.PA,LVMH,equity,France,EUR", "AAPL,Apple,equity,US,")
    with pytest.raises(ValueError, match=r"lines \[3\]"):
        load_universe(path)


def test_missing_column_is_refused(tmp_path):
    path = tmp_path / "universe.csv"
    path.write_text("ticker,name\nMC.PA,LVMH\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Missing columns"):
        load_universe(path)