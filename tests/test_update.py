"""Tests for market_data.update, with a FAKE Yahoo: no network, always the same answers."""
import numpy as np
import pandas as pd

from market_data import update

TICKER = "TEST"
OLD_LAST_DAY = "2024-06-25"  # our file stops on Tuesday 25 June; Yahoo has 3 more days


def yahoo_history(split_on=None, dividend_on=None, changed_on=None) -> pd.DataFrame:
    """What our fake Yahoo knows: business days of 2024 H1, shaped like yfinance data."""
    days = pd.bdate_range("2024-01-01", "2024-06-28")
    closes = 100 + np.arange(len(days)) * 0.1  # each day always has the same close
    data = pd.DataFrame(
        {
            "Open": closes, "High": closes, "Low": closes, "Close": closes, "Adj Close": closes,
            "Volume": 1000, "Dividends": 0.0, "Stock Splits": 0.0,
        },
        index=pd.DatetimeIndex(days.as_unit("s")).tz_localize("Europe/Paris"),  # seconds, like Yahoo
    )
    if split_on:
        data.loc[split_on, "Stock Splits"] = 2.0
    if dividend_on:
        data.loc[dividend_on, "Dividends"] = 1.0
    if changed_on:
        data.loc[changed_on, "Close"] *= 1.05  # Yahoo revised one close by 5 %
    return data


def setup(monkeypatch, tmp_path, yahoo: pd.DataFrame, old: pd.DataFrame | None) -> list:
    """Point update.py to a temporary folder and to a fake Yahoo. Returns the list of calls."""
    calls = []

    def fake_download(ticker, start=None, end=None):
        calls.append(start)  # None = full download, a date = incremental
        if start is None:
            return yahoo
        return yahoo[yahoo.index >= pd.Timestamp(start, tz="Europe/Paris")]

    monkeypatch.setattr(update, "download_with_retry", fake_download)
    monkeypatch.setattr(update, "RAW_DIR", tmp_path)
    if old is not None:
        old.to_parquet(tmp_path / f"{TICKER}.parquet")
    return calls


def our_file(tmp_path) -> pd.DataFrame:
    return pd.read_parquet(tmp_path / f"{TICKER}.parquet")


def test_new_asset_is_downloaded_in_full(monkeypatch, tmp_path):
    calls = setup(monkeypatch, tmp_path, yahoo_history(), old=None)
    assert update.update_raw(TICKER) == "full (new asset)"
    assert calls == [None]
    assert len(our_file(tmp_path)) == len(yahoo_history())


def test_normal_day_is_incremental_without_duplicates(monkeypatch, tmp_path):
    yahoo = yahoo_history()
    calls = setup(monkeypatch, tmp_path, yahoo, old=yahoo.loc[:OLD_LAST_DAY])
    assert update.update_raw(TICKER) == "incremental (+3 days)"
    assert calls[0] is not None  # only the recent days were asked
    assert len(our_file(tmp_path)) == len(yahoo)
    assert not our_file(tmp_path).index.duplicated().any()


def test_unfinished_day_is_replaced_by_the_complete_one(monkeypatch, tmp_path):
    yahoo = yahoo_history()
    old = yahoo.loc[:OLD_LAST_DAY].copy()
    old.loc[OLD_LAST_DAY, "Close"] = np.nan  # yesterday, Yahoo had no close yet
    setup(monkeypatch, tmp_path, yahoo, old=old)
    update.update_raw(TICKER)
    assert our_file(tmp_path)["Close"].notna().all()


def test_new_split_triggers_a_full_download(monkeypatch, tmp_path):
    yahoo = yahoo_history(split_on="2024-06-27")
    calls = setup(monkeypatch, tmp_path, yahoo, old=yahoo.loc[:OLD_LAST_DAY])
    assert update.update_raw(TICKER) == "full (new split)"
    assert calls[-1] is None


def test_new_dividend_triggers_a_full_download(monkeypatch, tmp_path):
    yahoo = yahoo_history(dividend_on="2024-06-26")
    setup(monkeypatch, tmp_path, yahoo, old=yahoo.loc[:OLD_LAST_DAY])
    assert update.update_raw(TICKER) == "full (new dividend)"


def test_revised_history_triggers_a_full_download(monkeypatch, tmp_path):
    old = yahoo_history().loc[:OLD_LAST_DAY]
    setup(monkeypatch, tmp_path, yahoo_history(changed_on="2024-06-20"), old=old)
    assert update.update_raw(TICKER) == "full (history changed)"


def test_known_split_does_not_trigger_again(monkeypatch, tmp_path):
    # The split of 20 June is already in our file: no need to download everything again
    yahoo = yahoo_history(split_on="2024-06-20")
    setup(monkeypatch, tmp_path, yahoo, old=yahoo.loc[:OLD_LAST_DAY])
    assert update.update_raw(TICKER) == "incremental (+3 days)"