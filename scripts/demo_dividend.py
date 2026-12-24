"""Demo: why a dividend creates a fake drop in raw prices (fictional numbers)."""
import pandas as pd

# A fictional European stock that pays a 1.00 EUR dividend
EX_DATE = pd.Timestamp("2024-06-21")  # first day the stock trades WITHOUT the dividend
DIVIDEND = 1.00  # EUR per share

prices = pd.DataFrame(
    {"close": [99.00, 99.80, 100.00, 99.50, 100.00]},
    index=pd.to_datetime(
        ["2024-06-18", "2024-06-19", "2024-06-20", "2024-06-21", "2024-06-24"]
    ),
)

# 1) Daily returns on RAW prices
prices["ret_raw_%"] = prices["close"].pct_change() * 100

# 2) Adjustment factor = 1 - dividend / last close BEFORE the ex-date
close_before_ex = prices.loc[prices.index < EX_DATE, "close"].iloc[-1]
factor = 1 - DIVIDEND / close_before_ex

multiplier = pd.Series(1.0, index=prices.index)
multiplier.loc[prices.index < EX_DATE] = factor
prices["close_adj"] = prices["close"] * multiplier

# 3) Daily returns on ADJUSTED prices
prices["ret_adj_%"] = prices["close_adj"].pct_change() * 100

print(f"Close before ex-date: {close_before_ex:.2f} -> factor = {factor:.4f}")
print()
print(prices.round(3))