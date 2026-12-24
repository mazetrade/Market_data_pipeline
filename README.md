# Market data pipeline

A reproducible Python pipeline that downloads, cleans, adjusts, checks and stores
**daily market data for 68 assets** (US and European equities, indices, ETFs, bond ETFs,
rates, FX, commodities and crypto, from 2000 to today), with a Streamlit dashboard
that answers one question in one screen: *can I trust this data today?*

> **Headline finding.** Yahoo Finance's adjusted close for London-listed stocks
> under-adjusts for dividends. For Shell, Yahoo's adjusted close shows **+112 %**
> since 2000, while the dividend-reinvested return computed by this pipeline is **+512 %**.
> The quality report flags the gap automatically.

![Shell: price without dividends, my adjusted close and Yahoo's adjusted close](docs/dashboard_shell.png)

## What the pipeline does

1. **Universe**: `config/universe.csv` lists 68 assets with their class, region and quote currency, validated on load.
2. **Download**: daily OHLCV, dividends and splits from Yahoo Finance (via `yfinance`), with retries and exponential backoff. Raw data is stored exactly as received.
3. **Cleaning**: standard column names and types, exchange-local dates, duplicates removed, unfinished current day dropped.
4. **Adjustment**: my own dividend-adjusted close (total return), computed from the raw dividends and compared with Yahoo's.
5. **Quality checks**: up to 7 checks per asset, chosen by asset class, summarised in a daily report with an **OK / WARN / ALERT** status per asset.
6. **Storage**: Parquet (one file per asset, the source of truth) and SQLite (a query layer, rebuilt daily).
7. **Daily update**: incremental download with a 10-day overlap, full refresh when the history changed.
8. **Dashboard**: Streamlit, 3 pages (quality overview, one asset in detail, coverage and one day for all assets).
9. **Tests**: 51 `pytest` tests, run without any network access.

```mermaid
flowchart LR
    U["config/universe.csv<br/>68 assets"] --> D["download<br/>yfinance + retries"]
    D --> R[("data/raw<br/>Parquet, as received")]
    R --> C["clean<br/>dates, duplicates, types"]
    C --> A["adjust<br/>dividend adjustment"]
    A --> P[("data/processed<br/>Parquet, source of truth")]
    A --> Q["quality checks<br/>rules per asset class"]
    Q --> REP["reports/quality_report.csv<br/>OK / WARN / ALERT"]
    P --> S[("data/market_data.db<br/>SQLite query layer")]
    P --> DASH["Streamlit dashboard"]
    S --> DASH
    REP --> DASH
```

## Universe

| Asset class | Assets | Examples |
|---|---:|---|
| Equities | 28 | AAPL, NVDA, JPM, MC.PA, TTE.PA, SIE.DE, ASML.AS, NESN.SW, SHEL.L, NOVO-B.CO |
| Indices | 8 | ^GSPC, ^FCHI, ^GDAXI, ^STOXX50E, ^FTSE |
| ETFs | 7 | SPY, FEZ, GLD, VNQ |
| Commodity futures | 7 | CL=F (WTI), BZ=F (Brent), GC=F (gold), ZW=F (wheat) |
| FX | 6 | EURUSD=X, GBPUSD=X, EURCHF=X |
| Bond ETFs | 5 | SHY, IEF, TLT, LQD, HYG |
| Yields | 4 | ^IRX (13 weeks), ^FVX (5 years), ^TNX (10 years) |
| Crypto | 3 | BTC-USD, ETH-USD, SOL-USD |

Prices are kept in their **quote currency**, including the unusual units: London stocks in pence (`GBp`) and wheat in US cents (`USX`).

## Dividend adjustment

Yahoo's `Close` is already adjusted for splits, but not for dividends. On each ex-dividend
date *t* with a distribution *D* (dividend, plus capital gains for funds):

```
factor_t = 1 - D_t / Close_(t-1)
adjusted price = price x product of all the factors AFTER its date
```

*Example:* the close is 100 the day before the ex-date and the dividend is 2, so the factor is 0.98.
Every earlier price is multiplied by 0.98. The mechanical 2-point drop on the ex-date is no longer
a loss in the adjusted series: the dividend is treated as reinvested.

**Validation against Yahoo:** 60 of the 68 assets match Yahoo's adjusted close within 0.01 %
(for LVMH, the adjustment factors match to within 0.00001 %). The 8 other assets are explained
in [Known issues](#known-issues-and-limitations).

## Data quality checks

Checks only **flag** problems: they never change or delete data.

| Check | Flags a day when | Applies to |
|---|---|---|
| `missing_prices` | open, high, low or close is missing | all |
| `non_positive_prices` | a price is zero or negative | all except yields and futures (WTI closed at -37.63 on 20 April 2020) |
| `inconsistent_high_low` | the high is below another price of the day, or the low above one | all |
| `zero_volume` | nothing was traded | classes with real volume |
| `date_gap` | more than 3 weekdays are missing (any calendar day for crypto) | all |
| `stale_close` | the close has not changed for 5 trading days | all |
| `abnormal_move` | the daily move exceeds 8 times the volatility of the previous 63 days (measured in level changes for yields and futures) | all |

- **Critical checks** are those that affect close-to-close returns (all except `zero_volume` and `inconsistent_high_low`). The **score** is the % of days without any critical problem.
- **No look-ahead:** the volatility used for a day's z-score only uses the days *before* it.
- **Status:** **ALERT** = new and actionable (data older than 5 days, or a critical problem in the last 5 rows). **WARN** = known historical issue (score below 99.5 %, or a gap of more than 0.01 % vs Yahoo's adjusted close). Otherwise **OK**. Separating the two avoids alert fatigue.

**Result on 23 December 2026: 57 OK, 11 WARN, 0 ALERT.**

![Quality overview](docs/dashboard_home.png)

Real market events are flagged and kept, because they are not errors: the 9/11 market closure,
the 2008 crisis, the March 2020 crash, negative oil in April 2020.

## Storage: Parquet and SQLite

| Query (median of 5 runs, my laptop) | Parquet | SQLite |
|---|---:|---:|
| One asset, full history | **6.4 ms** | 40.8 ms |
| All assets, full history | **226.5 ms** | 635.6 ms |
| All assets, one day | 222.5 ms | **0.6 ms** |
| Size on disk | **21.2 MB** | 58.3 MB |

Without its date index, the SQLite "one day" query takes 62.7 ms instead of 0.5 ms.

**Decision:** Parquet is the **source of truth** (compact, fast for time series). SQLite is a
**derived query layer**, rebuilt from Parquet every day, used for cross-sectional queries
(the dashboard's "one day, all assets" view uses a `LAG` window function).

## Daily update

```bat
python -m scripts.daily_update
```

Runs 4 steps in order: incremental download, processed Parquet, SQLite, quality report.

- **Incremental with overlap:** it re-downloads the last 10 days and compares them with the stored data.
- **Full refresh** of an asset when a new split or dividend appears, or when Yahoo revised its history, because those change every past adjusted price.
- **Exit codes** for any scheduler: `0` = OK, `1` = at least one ALERT, `2` = a step crashed.

## Tests

```bat
python -m pytest
```

51 tests: cleaning (time zones, duplicates, unfinished day), adjustment (worked examples),
every quality check, incremental update logic (with a fake Yahoo, no network),
storage round trips (Parquet and SQLite), and universe validation.

## Quick start

Tested with Python 3.13 on Windows.

```bat
git clone https://github.com/mazetrade/Market_data_pipeline.git
cd Market_data_pipeline
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m scripts.download_all
python -m scripts.daily_update
streamlit run dashboard/app.py
```

On macOS or Linux, activate with `source .venv/bin/activate`.
`requirements-lock.txt` pins the exact versions I used.
The data is not in the repository: the two `scripts` commands rebuild it in a few minutes.

## Project structure

```
config/universe.csv      the 68 assets
market_data/             the library: universe, download, clean, adjust, quality, storage, update
scripts/                 command-line steps, the daily orchestrator and investigation scripts
dashboard/               Streamlit app (app.py + pages/)
tests/                   pytest suite
docs/                    screenshots
```

## Known issues and limitations

**Issues found in the source data (documented, not corrected):**

- **London stocks (SHEL.L, AZN.L):** Yahoo's adjusted close uses dividends that are 100 times too small (ratio 0.0100, most likely a pence / pound mix-up). Shell since 2000: price +109.6 %, Yahoo adjusted +111.9 %, this pipeline +512.3 %. My adjustment is the reference.
- **Unexplained factor of about 1.067** in Yahoo's adjustment on a few dates (SIE.DE: 2002-01-29, 2003-01-29, 2010-02-08; MC.PA: 2008-11-05), plus small gaps (at most 0.06 %) for SAN.PA, RMS.PA, ALV.DE and SU.PA. Not corrected without an independent source.
- **Euro Stoxx 50 (^STOXX50E):** history starts in 2007, with 200 missing weekdays. 80 of them were trading days in Paris, and most match Swiss holidays (likely a Swiss calendar in Yahoo's feed).
- **Old data:** Shell before 2005 is unreliable (so the exact +512 % figure should be read with care), AXA (CS.PA) has frozen closes in 2003-2007, and FX high / low values are often inconsistent.
- **Unfinished day:** Yahoo serves the current day before the official close, so the pipeline drops it. It comes back complete the next day, through the overlap.

**Methodological limits:**

- **Survivorship bias:** the universe is today's list of assets. Companies delisted since 2000 are missing, so a backtest on this universe looks too good.
- **Not point-in-time:** a full refresh overwrites past data with Yahoo's latest version, so past revisions are not kept.
- **Different start dates:** bond ETFs start in 2002, HYG and Brent in 2007, crypto from 2014.
- **Dates, not times:** each bar is keyed by its exchange's local date. A US and a European close on the same date are several hours apart.
- **Gross dividends, local currencies:** no withholding tax, and no conversion to a common currency.
- **Futures:** Yahoo's continuous `=F` series are not adjusted for contract rolls.
- **Intraday:** only explored in a demo script (Yahoo keeps 1-minute bars for about a week, and some European quotes are delayed by about 15 minutes). Nothing intraday is stored.
- **Single source:** `yfinance` is an unofficial library that can break when Yahoo changes its site.

## Next steps

- Daily automation with **n8n** (scheduled run of `scripts.daily_update`, alert on exit code 1 or 2).
- Keep a dated snapshot of each download, to measure Yahoo's revisions (point-in-time data).
- A second data source, to settle the unexplained adjustment gaps.

## Disclaimer

`yfinance` is not affiliated with Yahoo. The data is used for research and education only.
This is why the repository contains the code, but not the data. Nothing here is investment advice.

---

Author: Mazen Ismail