"""Incremental update of the raw layer (action 6.4)."""
from datetime import date, timedelta

import pandas as pd

from market_data.download import download_with_retry
from market_data.storage import RAW_DIR, ticker_to_filename

OVERLAP_DAYS = 10         # always download the last 10 days again (late or partial data)
OVERLAP_TOLERANCE = 1e-4  # 0.01 %: the overlap must match what we already have


def save_raw(ticker: str, data: pd.DataFrame) -> None:
    """Write one raw file safely (temporary file, then rename)."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    path = RAW_DIR / ticker_to_filename(ticker)
    temporary = path.with_suffix(".tmp")
    data.to_parquet(temporary)
    temporary.replace(path)


def history_has_changed(old: pd.DataFrame, new: pd.DataFrame) -> bool:
    """Compare the closes of the days present in both tables."""
    common = old.index.intersection(new.index)
    before = old.loc[common, "Close"]
    after = new.loc[common, "Close"]
    both_known = before.notna() & after.notna()
    gap = (after[both_known] / before[both_known] - 1).abs()
    return bool((gap > OVERLAP_TOLERANCE).any())


def update_raw(ticker: str) -> str:
    """Bring the raw file of one asset up to date and say what was done."""
    end = date.today().isoformat()  # today is excluded: only finished days
    path = RAW_DIR / ticker_to_filename(ticker)

    if not path.exists():
        save_raw(ticker, download_with_retry(ticker, end=end))
        return "full (new asset)"

    old = pd.read_parquet(path)
    start = (old.index.max().date() - timedelta(days=OVERLAP_DAYS)).isoformat()
    new = download_with_retry(ticker, start=start, end=end)
    new.index = new.index.as_unit(old.index.unit)  # same time resolution as the file

    # Corporate actions on days we did not have yet:
    # - a split rescales every past price (Yahoo's close is split-adjusted),
    # - a dividend changes Yahoo's adj_close for every past day.
    # In both cases, the whole history must be downloaded again.
    fresh = new[~new.index.isin(old.index)]
    if (fresh["Stock Splits"] > 0).any():
        save_raw(ticker, download_with_retry(ticker, end=end))
        return "full (new split)"
    distributions = fresh["Dividends"] + fresh.get("Capital Gains", 0)
    if (distributions > 0).any():
        save_raw(ticker, download_with_retry(ticker, end=end))
        return "full (new dividend)"

    # Yahoo changed a close we already had: do not mix two versions of history
    if history_has_changed(old, new):
        save_raw(ticker, download_with_retry(ticker, end=end))
        return "full (history changed)"

    # Normal case: keep the old rows before the overlap, take the new ones after
    kept = old[old.index < new.index.min()]
    save_raw(ticker, pd.concat([kept, new]))
    return f"incremental (+{len(new.index.difference(old.index))} days)"