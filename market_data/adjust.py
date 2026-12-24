"""Our own dividend adjustment (the CRSP-style method used by Yahoo)."""
import pandas as pd

from market_data.clean import clean_raw
from market_data.universe import PROJECT_ROOT


def add_adjusted_close(data: pd.DataFrame) -> pd.DataFrame:
    """Add 'adj_factor' and 'close_adj' to a clean table.

    'close' is already split-adjusted by Yahoo, so we only adjust for
    distributions (dividends + capital gains). On each ex-date t:
        factor_t = 1 - distribution_t / close of the previous trading day
    Every price BEFORE t is multiplied by factor_t, and factors stack up.
    """
    data = data.copy()
    distribution = data["dividend"] + data["capital_gain"]

    # Close of the previous trading day (last known close if one is missing)
    previous_close = data["close"].ffill().shift(1)

    # One factor per row: 1 on normal days, 1 - D / previous close on ex-dates
    daily_factor = (1 - distribution / previous_close).where(distribution > 0, 1.0)
    daily_factor = daily_factor.fillna(1.0)  # e.g. a dividend on the very first row

    # Cumulative factor for date s = product of the factors of all ex-dates AFTER s
    after = daily_factor[::-1].cumprod()[::-1].shift(-1, fill_value=1.0)

    data["adj_factor"] = after
    data["close_adj"] = data["close"] * after
    return data


if __name__ == "__main__":
    pd.set_option("display.width", 150)

    raw = pd.read_parquet(PROJECT_ROOT / "data" / "raw" / "MC.PA.parquet")
    data = add_adjusted_close(clean_raw(raw))

    dividend_days = data.loc[data["dividend"] > 0].loc["2024":]
    table = dividend_days[["close", "dividend", "adj_close", "close_adj", "adj_factor"]].copy()
    table["gap_%"] = (table["close_adj"] / table["adj_close"] - 1) * 100

    print("LVMH dividend days since 2024 (adj_close = Yahoo, close_adj = ours):")
    print(table.round(5))