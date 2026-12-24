"""Demo: simple returns vs log returns (fictional numbers)."""
import numpy as np
import pandas as pd

prices = pd.Series(
    [100.0, 110.0, 99.0],
    index=pd.to_datetime(["2024-06-03", "2024-06-04", "2024-06-05"]),
    name="close",
)

# 1) The two kinds of daily returns
simple = prices.pct_change()                # P_t / P_(t-1) - 1
log = np.log(prices / prices.shift(1))      # ln(P_t / P_(t-1))

table = pd.DataFrame({"close": prices, "simple_%": simple * 100, "log_%": log * 100})
print(table.round(3))
print()

# 2) Adding up returns over time
true_total = prices.iloc[-1] / prices.iloc[0] - 1
print(f"True total return             : {true_total:+.3%}")
print(f"Sum of simple returns (WRONG) : {simple.sum():+.3%}")
print(f"Compounded simple returns     : {(1 + simple).prod() - 1:+.3%}")
print(f"Sum of log returns, converted : {np.exp(log.sum()) - 1:+.3%}")
print()

# 3) Small move vs big moves
for start, end in [(100, 101), (100, 150), (100, 50)]:
    r_simple = end / start - 1
    r_log = np.log(end / start)
    print(f"{start} -> {end}: simple {r_simple:+.3%}   log {r_log:+.3%}")