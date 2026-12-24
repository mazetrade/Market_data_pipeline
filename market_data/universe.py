"""Load and validate the asset universe defined in config/universe.csv."""
from pathlib import Path

import pandas as pd

# Project root = the folder above market_data/
PROJECT_ROOT = Path(__file__).resolve().parents[1]
UNIVERSE_PATH = PROJECT_ROOT / "config" / "universe.csv"

REQUIRED_COLUMNS = ["ticker", "name", "asset_class", "region", "currency"]
VALID_ASSET_CLASSES = {
    "equity", "index", "etf", "bond_etf", "yield", "fx", "commodity", "crypto",
}


def load_universe(path: Path = UNIVERSE_PATH) -> pd.DataFrame:
    """Read the universe CSV and check that it is consistent.

    Raises ValueError with a clear message if something is wrong.
    """
    universe = pd.read_csv(path, skipinitialspace=True)

    missing = [col for col in REQUIRED_COLUMNS if col not in universe.columns]
    if missing:
        raise ValueError(f"Missing columns in {path.name}: {missing}")

    has_empty = universe[REQUIRED_COLUMNS].isna().any(axis=1)
    if has_empty.any():
        lines = (universe.index[has_empty] + 2).tolist()  # +2 = header + count from 1
        raise ValueError(f"Empty values in {path.name}, lines {lines}")

    duplicates = universe.loc[universe["ticker"].duplicated(), "ticker"].tolist()
    if duplicates:
        raise ValueError(f"Duplicate tickers in {path.name}: {duplicates}")

    unknown = sorted(set(universe["asset_class"]) - VALID_ASSET_CLASSES)
    if unknown:
        raise ValueError(f"Unknown asset classes in {path.name}: {unknown}")

    return universe


if __name__ == "__main__":
    universe = load_universe()
    print(f"{len(universe)} assets loaded from {UNIVERSE_PATH}")
    print()
    print(universe.groupby("asset_class")["ticker"].count())