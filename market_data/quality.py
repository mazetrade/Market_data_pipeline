"""Data-quality checks.

Each check returns one True/False flag per date: True means "problem on that day".
Checks only SIGNAL problems: they never change or delete data.
Which checks apply depends on the asset class (see checks_for).
"""
import numpy as np
import pandas as pd

from market_data.load import load_asset
from market_data.universe import load_universe

PRICE_COLUMNS = ["open", "high", "low", "close"]
TOLERANCE = 1e-6          # relative tolerance for Yahoo's float32 rounding noise
MAX_MISSING_WEEKDAYS = 3  # longer holes than this cannot be just holidays
STALE_DAYS = 5            # same close 5 trading days in a row = frozen price?
VOL_WINDOW = 63           # about 3 months of trading days for the "usual" volatility
Z_THRESHOLD = 8           # a move bigger than 8 usual days must be looked at

# Rules per asset class (action 5.5)
CAN_BE_NEGATIVE = {"yield", "commodity"}   # rates and futures can go to 0 or below
MOVES_IN_LEVELS = {"yield", "commodity"}   # judge daily changes in level, not in %
HAS_REAL_VOLUME = {"equity", "etf", "bond_etf", "commodity", "crypto"}
TRADES_EVERY_DAY = {"crypto"}              # 7 days a week, no holidays

# Checks that affect close-to-close returns: they make the score and the alerts (action 5.8).
# zero_volume and inconsistent_high_low only touch volume / high / low.
CRITICAL_CHECKS = ["missing_prices", "non_positive_prices", "date_gap", "stale_close", "abnormal_move"]


# --- Basic checks (action 5.2) ---------------------------------------------

def missing_prices(data: pd.DataFrame) -> pd.Series:
    """At least one of open / high / low / close is missing."""
    return data[PRICE_COLUMNS].isna().any(axis=1)


def non_positive_prices(data: pd.DataFrame) -> pd.Series:
    """At least one price is zero or negative."""
    return (data[PRICE_COLUMNS] <= 0).any(axis=1)


def inconsistent_high_low(data: pd.DataFrame) -> pd.Series:
    """The high is below another price of the day, or the low is above one."""
    top = data[["open", "close", "low"]].max(axis=1)
    bottom = data[["open", "close", "high"]].min(axis=1)
    high_too_low = data["high"] < top - TOLERANCE * top.abs()
    low_too_high = data["low"] > bottom + TOLERANCE * bottom.abs()
    return high_too_low | low_too_high


def zero_volume(data: pd.DataFrame) -> pd.Series:
    """Nothing was traded that day (only meaningful where volume is real)."""
    return data["volume"].eq(0).fillna(False).astype(bool)


# --- Calendar checks (action 5.3) ------------------------------------------

def weekdays_skipped(data: pd.DataFrame) -> pd.Series:
    """For each date, the number of weekdays (Mon-Fri) missing since the previous row."""
    days = data.index.values.astype("datetime64[D]")
    skipped = np.busday_count(days[:-1], days[1:]) - 1
    return pd.Series(np.concatenate([[0], skipped]), index=data.index).clip(lower=0)


def date_gap(data: pd.DataFrame) -> pd.Series:
    """More than MAX_MISSING_WEEKDAYS weekdays are missing just before this date."""
    return weekdays_skipped(data) > MAX_MISSING_WEEKDAYS


def calendar_date_gap(data: pd.DataFrame) -> pd.Series:
    """At least one calendar day is missing (for assets that trade every day)."""
    days_between = data.index.to_series().diff().dt.days
    return (days_between > 1).fillna(False)


def stale_close(data: pd.DataFrame) -> pd.Series:
    """The close has not changed for STALE_DAYS trading days in a row."""
    unchanged = data["close"].eq(data["close"].shift(1))
    run_id = (~unchanged).cumsum()                    # a new id each time the close changes
    repeats = unchanged.astype(int).groupby(run_id).cumsum()  # repeats so far in this run
    return repeats >= STALE_DAYS - 1


# --- Abnormal moves (actions 5.4 and 5.5) ------------------------------------

def move_z_scores(data: pd.DataFrame, in_levels: bool = False) -> pd.DataFrame:
    """Daily move and its size in "usual days" (z-score).

    in_levels=False: return of our adjusted close, in % (stocks, ETFs, FX, crypto...)
    in_levels=True : change of the close level (yields near 0, futures below 0)
    """
    if in_levels:
        moves = data["close"].diff()
    else:
        moves = data["close_adj"].pct_change(fill_method=None)
    # Volatility of the PREVIOUS days only: shift(1) keeps the tested day out of it
    past_vol = moves.rolling(VOL_WINDOW, min_periods=20).std().shift(1)
    return pd.DataFrame({"move": moves, "z_score": moves / past_vol})


def abnormal_move(data: pd.DataFrame) -> pd.Series:
    """The daily return is more than Z_THRESHOLD times the usual volatility."""
    return move_z_scores(data)["z_score"].abs() > Z_THRESHOLD


def abnormal_level_change(data: pd.DataFrame) -> pd.Series:
    """The daily change in level is more than Z_THRESHOLD times the usual one."""
    return move_z_scores(data, in_levels=True)["z_score"].abs() > Z_THRESHOLD


# --- Which checks for which asset class (action 5.5) -------------------------

def checks_for(asset_class: str) -> dict:
    """Return the checks that make sense for this asset class."""
    checks = {
        "missing_prices": missing_prices,
        "inconsistent_high_low": inconsistent_high_low,
        "stale_close": stale_close,
    }
    if asset_class not in CAN_BE_NEGATIVE:
        checks["non_positive_prices"] = non_positive_prices
    if asset_class in HAS_REAL_VOLUME:
        checks["zero_volume"] = zero_volume
    if asset_class in TRADES_EVERY_DAY:
        checks["date_gap"] = calendar_date_gap
    else:
        checks["date_gap"] = date_gap
    if asset_class in MOVES_IN_LEVELS:
        checks["abnormal_move"] = abnormal_level_change
    else:
        checks["abnormal_move"] = abnormal_move
    return checks


def run_checks(data: pd.DataFrame, checks: dict) -> pd.DataFrame:
    """One column per check, one row per date: True where the check finds a problem."""
    return pd.DataFrame({name: check(data) for name, check in checks.items()})


def missing_weekdays_by_year(data: pd.DataFrame) -> pd.Series:
    """Number of weekdays without any data, per year (holidays included)."""
    all_weekdays = pd.bdate_range(data.index[0], data.index[-1])
    missing = all_weekdays.difference(data.index)
    return pd.Series(missing.year).value_counts().sort_index()


if __name__ == "__main__":
    pd.set_option("display.width", 150)
    universe = load_universe().set_index("ticker")

    for ticker in ["MC.PA", "^FCHI", "EURUSD=X", "^IRX", "CL=F", "BTC-USD"]:
        asset_class = universe.loc[ticker, "asset_class"]
        flags = run_checks(load_asset(ticker), checks_for(asset_class))
        counts = "  ".join(f"{name}={n}" for name, n in flags.sum().items())
        print(f"{ticker:<9} [{asset_class}]")
        print(f"    {counts}")

    print()
    print("^IRX - biggest daily changes in LEVEL (percentage points):")
    irx = load_asset("^IRX")
    moves = move_z_scores(irx, in_levels=True)
    flagged = moves.loc[abnormal_level_change(irx)]
    print(flagged.sort_values("z_score", key=abs, ascending=False).head(5).round(3).to_string())