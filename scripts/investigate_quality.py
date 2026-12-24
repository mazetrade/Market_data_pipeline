"""Show in which years a quality check flags an asset.

Usage:  python -m scripts.investigate_quality SHEL.L zero_volume
"""
import sys

from market_data.load import load_asset
from market_data.quality import checks_for
from market_data.universe import load_universe


def main(ticker: str, check_name: str) -> None:
    universe = load_universe().set_index("ticker")
    asset_class = universe.loc[ticker, "asset_class"]
    checks = checks_for(asset_class)
    if check_name not in checks:
        sys.exit(f"'{check_name}' does not apply to {asset_class}. Choose from: {list(checks)}")

    data = load_asset(ticker)
    flags = checks[check_name](data)
    by_year = flags.groupby(data.index.year).sum()
    by_year = by_year[by_year > 0]

    print(f"{ticker} [{asset_class}] - {check_name}: {int(flags.sum())} days flagged")
    print(by_year.to_frame("days").T.to_string())
    print("Last 5 flagged days:", ", ".join(str(day.date()) for day in flags.index[flags][-5:]))


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit("Usage: python -m scripts.investigate_quality TICKER CHECK_NAME")
    main(sys.argv[1], sys.argv[2])