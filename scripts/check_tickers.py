"""Check that every ticker of the universe returns data from Yahoo Finance."""
import time

import pandas as pd
import yfinance as yf

from market_data.universe import load_universe

PAUSE_SECONDS = 0.5  # be gentle with Yahoo: a short pause between requests


def check_ticker(ticker: str) -> dict:
    """Download one month of daily data for one ticker and summarise it."""
    try:
        yahoo = yf.Ticker(ticker)
        data = yahoo.history(period="1mo")
        if data.empty:
            return {"status": "EMPTY"}
        return {
            "status": "OK",
            "rows": len(data),
            "last_date": data.index[-1].date(),
            "last_close": round(data["Close"].iloc[-1], 4),
            "yahoo_currency": yahoo.history_metadata.get("currency"),
        }
    except Exception as error:  # we want to see every problem, not stop at the first
        return {"status": "ERROR", "error": str(error)[:60]}


def main() -> None:
    universe = load_universe()
    results = []

    for i, row in enumerate(universe.itertuples(), start=1):
        print(f"[{i:>2}/{len(universe)}] {row.ticker}")
        result = check_ticker(row.ticker)
        result["ticker"] = row.ticker
        result["csv_currency"] = row.currency
        results.append(result)
        time.sleep(PAUSE_SECONDS)

    report = pd.DataFrame(results).set_index("ticker")
    report["currency_ok"] = report["yahoo_currency"] == report["csv_currency"]

    problems = report[(report["status"] != "OK") | (~report["currency_ok"])]

    print()
    print(f"{(report['status'] == 'OK').sum()} / {len(report)} tickers returned data")
    print()
    if problems.empty:
        print("No problem found.")
    else:
        print("Tickers to look at:")
        print(problems.to_string())


if __name__ == "__main__":
    main()