"""Bonus: how much intraday history does Yahoo really give?"""
import time
from datetime import date, timedelta

import yfinance as yf

TICKER = "MC.PA"
# Yahoo's limits are 8, 60 and 730 days: we ask a bit less, as a safety margin
LOOKBACK_DAYS = {"1m": 7, "5m": 59, "1h": 729}

print(f"Intraday history available on Yahoo for {TICKER}:")
for interval, days in LOOKBACK_DAYS.items():
    start = (date.today() - timedelta(days=days)).isoformat()
    data = yf.Ticker(TICKER).history(start=start, interval=interval)
    if data.empty:
        print(f"{interval:>3}: no data")
        continue
    first, last = data.index[0], data.index[-1]
    span_days = (last - first).days
    print(
        f"{interval:>3}: {len(data):>6} bars, from {first:%Y-%m-%d %H:%M} "
        f"to {last:%Y-%m-%d %H:%M}  ({span_days} days)"
    )
    time.sleep(1)  # be gentle with Yahoo