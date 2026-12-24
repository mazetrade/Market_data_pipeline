"""Tests for market_data.quality: each check catches its problem, and only it."""
import numpy as np
import pandas as pd
import pytest

from market_data.quality import (
    abnormal_level_change, abnormal_move, calendar_date_gap, checks_for, date_gap,
    inconsistent_high_low, missing_prices, non_positive_prices, run_checks, stale_close,
)


def make_data(closes: list[float], dates=None) -> pd.DataFrame:
    """A small clean table: open = high = low = close, volume 1000, on business days."""
    if dates is None:
        dates = pd.bdate_range("2024-06-03", periods=len(closes))
    closes = np.asarray(closes, dtype=float)
    return pd.DataFrame(
        {
            "open": closes, "high": closes, "low": closes, "close": closes,
            "close_adj": closes, "volume": pd.array([1000] * len(closes), dtype="Int64"),
        },
        index=pd.DatetimeIndex(dates, name="date"),
    )


def random_walk(n_days: int = 100) -> list[float]:
    """Prices moving about 1 % a day, always the same thanks to the fixed seed."""
    returns = np.random.default_rng(seed=0).normal(0, 0.01, n_days)
    return list(100 * np.exp(np.cumsum(returns)))


# --- Basic checks -------------------------------------------------------------------

def test_missing_prices_flags_only_the_bad_day():
    flags = missing_prices(make_data([10.0, float("nan"), 11.0]))
    assert flags.tolist() == [False, True, False]


def test_non_positive_prices():
    flags = non_positive_prices(make_data([10.0, 0.0, -5.0, 11.0]))
    assert flags.tolist() == [False, True, True, False]


def test_inconsistent_high_low_ignores_rounding_noise():
    data = make_data([10.0, 10.0, 10.0])
    data.loc[data.index[1], "high"] = 10.0 * (1 - 1e-9)  # float32-style noise: fine
    data.loc[data.index[2], "high"] = 9.0                # high below the close: wrong
    assert inconsistent_high_low(data).tolist() == [False, False, True]


# --- Calendar checks ----------------------------------------------------------------

def test_date_gap_ignores_holidays_but_flags_long_holes():
    dates = ["2026-12-24", "2026-12-28", "2027-01-01", "2027-01-15"]
    # 1 weekday missing (Christmas), 3 missing (still possible), 9 missing (a hole)
    flags = date_gap(make_data([1.0, 1.0, 1.0, 1.0], dates=pd.to_datetime(dates)))
    assert flags.tolist() == [False, False, False, True]


def test_calendar_date_gap_for_assets_that_trade_every_day():
    dates = pd.to_datetime(["2024-06-01", "2024-06-02", "2024-06-04"])  # the 3rd is missing
    assert calendar_date_gap(make_data([1.0, 1.0, 1.0], dates=dates)).tolist() == [False, False, True]


def test_stale_close_flags_the_fifth_identical_close():
    flags = stale_close(make_data([10.0, 10.0, 10.0, 10.0, 10.0, 11.0]))
    assert flags.tolist() == [False, False, False, False, True, False]


# --- Abnormal moves -----------------------------------------------------------------

def test_abnormal_move_catches_a_bad_tick_and_its_way_back():
    closes = random_walk()
    closes[80] = closes[80] * 0.1  # a price 10 times too small, on one day only
    flagged_days = np.flatnonzero(abnormal_move(make_data(closes)))
    assert flagged_days.tolist() == [80, 81]  # down 90 %, then back up the next day


def test_abnormal_move_stays_quiet_on_normal_days():
    assert not abnormal_move(make_data(random_walk())).any()


def test_negative_oil_price_is_judged_in_dollars():
    closes = [60.0 + 0.5 * np.sin(i) for i in range(70)] + [-37.0]  # a sudden fall below zero
    flags = abnormal_level_change(make_data(closes))
    assert flags.iloc[-1]


# --- Rules per asset class -------------------------------------------------------------

@pytest.mark.parametrize(
    "asset_class, can_be_negative",
    [("equity", False), ("index", False), ("crypto", False), ("yield", True), ("commodity", True)],
)
def test_negative_prices_allowed_only_for_yields_and_commodities(asset_class, can_be_negative):
    flags = run_checks(make_data([10.0, -1.0, 10.0]), checks_for(asset_class))
    assert ("non_positive_prices" not in flags.columns) == can_be_negative


def test_volume_is_checked_only_where_it_is_real():
    assert "zero_volume" in checks_for("equity")
    assert "zero_volume" not in checks_for("index")
    assert "zero_volume" not in checks_for("fx")


def test_crypto_uses_the_7_day_calendar():
    assert checks_for("crypto")["date_gap"] is calendar_date_gap
    assert checks_for("equity")["date_gap"] is date_gap