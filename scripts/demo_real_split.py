"""Look at a real split in Yahoo data: NVIDIA 10-for-1 in June 2024."""
import yfinance as yf

nvda = yf.Ticker("NVDA")

print("=== Split history ===")
print(nvda.splits)

print()
print("=== Prices around the split ===")
prices = nvda.history(start="2024-06-04", end="2024-06-14", auto_adjust=False)
print(prices[["Close", "Adj Close", "Volume", "Stock Splits"]])