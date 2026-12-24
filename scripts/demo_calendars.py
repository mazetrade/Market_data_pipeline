"""Demo: time zones and holidays across markets (real Yahoo data)."""
import pandas as pd
import yfinance as yf

TICKERS = {"CAC 40": "^FCHI", "S&P 500 ETF": "SPY", "Bitcoin": "BTC-USD"}

closes = {}
for name, symbol in TICKERS.items():
    data = yf.Ticker(symbol).history(start="2024-04-26", end="2024-05-04")
    print(f"{name:<12} {symbol:<8} time zone: {data.index.tz}")
    # Keep only the local calendar date: drop the time zone information
    data.index = data.index.tz_localize(None)
    closes[name] = data["Close"]

# Put the three assets side by side, aligned on the date
table = pd.DataFrame(closes)
table["weekday"] = table.index.day_name()
print()
print(table.round(2))