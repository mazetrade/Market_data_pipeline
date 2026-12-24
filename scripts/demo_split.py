"""Demo: why a stock split breaks raw price data (fictional numbers)."""
import pandas as pd

# A fictional stock that does a 10-for-1 split on 2024-06-10
SPLIT_DATE = pd.Timestamp("2024-06-10")
SPLIT_RATIO = 10  # 1 old share becomes 10 new shares

prices = pd.DataFrame(
    {
        "close": [1000.0, 1010.0, 1020.0, 103.0, 104.0],
        "volume": [1_000, 1_100, 900, 12_000, 11_000],
    },
    index=pd.to_datetime(
        ["2024-06-05", "2024-06-06", "2024-06-07", "2024-06-10", "2024-06-11"]
    ),
)

# 1) Daily returns on RAW prices
prices["ret_raw_%"] = (prices["close"].pct_change() * 100).round(2)

# 2) Adjustment: every day BEFORE the split is restated in "new shares"
multiplier = pd.Series(1, index=prices.index)
multiplier.loc[prices.index < SPLIT_DATE] = SPLIT_RATIO

prices["close_adj"] = prices["close"] / multiplier
prices["volume_adj"] = prices["volume"] * multiplier

# 3) Daily returns on ADJUSTED prices
prices["ret_adj_%"] = (prices["close_adj"].pct_change() * 100).round(2)

print(prices)