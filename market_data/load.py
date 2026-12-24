"""Read one asset from the raw layer and return it clean and adjusted."""
import pandas as pd

from market_data.adjust import add_adjusted_close
from market_data.clean import clean_raw
from market_data.storage import RAW_DIR, ticker_to_filename


def load_asset(ticker: str) -> pd.DataFrame:
    """Read the raw file of one asset, clean it and add our adjusted close."""
    raw = pd.read_parquet(RAW_DIR / ticker_to_filename(ticker))
    return add_adjusted_close(clean_raw(raw))


def total_change(prices: pd.Series) -> float:
    """Change between the first and the last known value (0.25 = +25 %)."""
    known = prices.dropna()
    return known.iloc[-1] / known.iloc[0] - 1


if __name__ == "__main__":
    data = load_asset("SHEL.L")
    start, end = data.index[0].date(), data.index[-1].date()

    print(f"Shell (SHEL.L), {start} -> {end}")
    print(f"  Price only (no dividends)      : {total_change(data['close']):+.1%}")
    print(f"  With dividends, Yahoo adj_close: {total_change(data['adj_close']):+.1%}")
    print(f"  With dividends, our close_adj  : {total_change(data['close_adj']):+.1%}")