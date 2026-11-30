# Economy Health Tracker

[![Tests](https://github.com/pennybagsruns/econ-tracker/actions/workflows/tests.yml/badge.svg)](https://github.com/pennybagsruns/econ-tracker/actions/workflows/tests.yml)
[![Daily run](https://github.com/pennybagsruns/econ-tracker/actions/workflows/daily.yml/badge.svg)](https://github.com/pennybagsruns/econ-tracker/actions/workflows/daily.yml)

**Live site:** https://pennybagsruns.github.io/econ-tracker/

The Big Mac Index only updates twice a year. This tool does the same job every day: it follows ten market prices, one for each corner of the US economy, and reads them together as an "on paper" health check. Once a day, with no one touching it, a GitHub Action downloads the latest values, adds them to a history with one row per item per day, opens a GitHub Issue that lists what moved, and publishes everything to a three-page website that installs as an app.

## The ten items

| item_id | Item | Ticker | Sector | Unit | Rise reads as |
|---|---|---|---|---|---|
| `crude_oil` | Crude Oil (WTI) | `CL=F` | Energy | USD per barrel | healthy (+1) |
| `copper` | Copper ("Dr. Copper") | `HG=F` | Manufacturing | USD per pound | healthy (+1) |
| `lumber` | Lumber | `LBR=F` | Housing | USD per 1,000 board feet | healthy (+1) |
| `live_cattle` | Live Cattle (the Big Mac's beef) | `LE=F` | Food & Agriculture | US cents per pound | healthy (+1) |
| `diesel` | Diesel (NY Harbor ULSD) | `HO=F` | Transportation & Freight | USD per gallon | stress (−1) |
| `retail` | Retail Stocks (XRT) | `XRT` | Consumer Spending | USD per share | healthy (+1) |
| `healthcare` | Healthcare Stocks (XLV) | `XLV` | Healthcare | USD per share | healthy (+1) |
| `regional_banks` | Regional Banks (KRE) | `KRE` | Banking & Credit | USD per share | healthy (+1) |
| `treasury_10y` | 10-Year Treasury Yield | `^TNX` | Interest Rates | percent | stress (−1) |
| `gold` | Gold | `GC=F` | Safe Haven (Fear) | USD per troy ounce | stress (−1) |

The key is `item_id`. It is defined in `tracker/config.py` and does not depend on the ticker, so the same item lines up day after day even if a ticker has to change.

## Sources

There are ten sources, one per item, so one failing never affects the others. All ten use the same public endpoint, which needs no login and no API key:

| Source | URL | Format | Raw file |
|---|---|---|---|
| `yahoo_<item_id>` (×10) | `https://query1.finance.yahoo.com/v8/finance/chart/<ticker>?range=5d&interval=1d` (falls back to `query2`) | JSON | `data/raw/<date>/yahoo_<item_id>.json.gz` |

**What is kept:** each response holds the last five trading days of daily bars. The raw file keeps the whole response exactly as it came. The history keeps only the latest bar that has a close (open, high, low, close, volume) and the close of the bar before it (`prev_close`).

## The move rule

A move is the percent change in `close` from the previous run date in the history to this run date: `(new − old) ÷ old × 100`. Items are ranked by the size of the move, up or down (ties broken by `item_id`), and the daily Issue lists the **top 5** with their old and new values. It also lists any item that appeared (has a row today but not on the previous run date) or disappeared (the reverse). The Today page uses the same rule.

## Data files

### `data/history.csv`

One row per item per run date, sorted by `date`, then `item_id`. A value the source does not report is left empty.

| Column | Meaning | Unit |
|---|---|---|
| `date` | UTC date of the run that downloaded the row | YYYY-MM-DD |
| `item_id` | Key that identifies the item from day to day | text |
| `item` | Item name | text |
| `source` | Source the row came from (`yahoo_<item_id>`) | text |
| `symbol` | Ticker the source reported | text |
| `sector` | Part of the economy the item stands for | text |
| `asset_type` | `FUTURE`, `ETF` or `INDEX`, as reported by the source | text |
| `unit` | Unit of the price columns | text |
| `currency` | Currency reported by the source | ISO code |
| `health_sign` | +1 if a rise reads as healthy, −1 if it reads as stress | +1 / −1 |
| `market_date` | Trading day of the bar, in the exchange's time zone. On weekends and holidays it is the last trading day, so the values repeat | YYYY-MM-DD |
| `open` | Opening price of the latest bar | see `unit` |
| `high` | Highest price of the latest bar | see `unit` |
| `low` | Lowest price of the latest bar | see `unit` |
| `close` | Latest close (the value moves are measured on) | see `unit` |
| `prev_close` | Close of the bar before the latest one | see `unit` |
| `volume` | Contracts or shares traded in the latest bar; empty for the Treasury yield index, which has no volume | contracts / shares |

### `data/status.json`

Describes the latest run: `run_time` (UTC), `run_date`, `previous_date`, `first_run_date` (date of the earliest raw file), `days_with_success` (number of different dates with a raw file), `items` (items in the latest run), `new_today`, `gone_today`, and `sources`: one entry per source with `name`, `ok`, `count` (rows it added today), `symbol` and `error`.

### `data/raw/<date>/` and `data/logs/<date>.json`

The gzipped responses exactly as each source returned them, and the result of every source on every run (success or failure, with the error).

## How it runs

Every day at 22:17 UTC (4:17 PM Central, after US markets close) `.github/workflows/daily.yml` runs `python -m tracker.run`, which:

1. Calls every source and saves its response to `data/raw/<date>/<source>.json.gz`. A source that fails writes no raw file, and every result is logged.
2. Rebuilds `data/history.csv` from the raw files alone.
3. Writes `data/status.json`.
4. Opens a GitHub Issue titled with the date (labelled `daily-report`) and closes the previous day's issue.

The workflow then commits the data files. A second run on the same day deletes that day's raw files before downloading, rebuilds the history, and updates that day's Issue instead of opening a new one, so each day counts once.

**Build the history from the raw files:**

```
python -m tracker.build
```

**Run the tests:**

```
pip install -r requirements.txt
python -m pytest
```

## The site

The site is served by GitHub Pages from the `main` branch. All three pages load `data/history.csv` and `data/status.json` in the browser and do the calculations there.

- **Today** (`index.html`): time of the last run, status of every source, counts from the status file, a health score, the latest value of every item with its change since the previous run, and the biggest moves.
- **Browse** (`browse.html`): latest values with a search box, filters for sector, type and direction, sorting by every numeric column up and down, and a ★ shortlist saved in the browser.
- **Trends** (`trends.html`): a chart of every numeric value over time with an item picker, plus five findings: who rose and fell most since the first run, the day with the biggest moves, the economy health score, the most volatile item, and how many items rise together. Each says how its numbers are computed from `history.csv`.

The **health score** for a date is the average, across items, of `health_sign × percent change in close since the item's first date in the history`.

The site installs as an app (`manifest.webmanifest`, `sw.js`). Online, pages and data come from the network; offline, the service worker serves the last copy it saved.

## Files

| File | What it does |
|---|---|
| `tracker/config.py` | The ten items, their sources, the history columns, and the number of moves listed |
| `tracker/fetch.py` | Downloads every source, saves raw files, logs each result |
| `tracker/parse.py` | Converts a raw response into rows with the common columns |
| `tracker/build.py` | Rebuilds `data/history.csv` from the raw files (`python -m tracker.build`) |
| `tracker/moves.py` | The move rule: changes since the previous run, appeared and disappeared items |
| `tracker/status.py` | Writes `data/status.json` |
| `tracker/issue.py` | Opens or updates the daily GitHub Issue and closes the previous one |
| `tracker/run.py` | One daily run, in order (`python -m tracker.run`) |
| `tests/` | pytest suite: conversion of each source, the move rule, history logic including a second run on the same day, the status file and the Issue |
| `tests/fixtures/` | Sample source responses (a future, an ETF, and an index) |
| `.github/workflows/daily.yml` | Runs the pipeline daily and commits the data |
| `.github/workflows/tests.yml` | Runs the tests on every push |
| `index.html`, `browse.html`, `trends.html` | The three pages |
| `css/style.css` | Shared fonts, colors and layout |
| `js/common.js` | Shared data loading, move rule, formatting and SVG charts |
| `js/today.js`, `js/browse.js`, `js/trends.js` | Code for each page |
| `manifest.webmanifest`, `sw.js`, `icons/` | Make the site installable and work offline |
| `.nojekyll` | Tells GitHub Pages to serve the files as they are |
| `requirements.txt` | Python packages |
| `data/` | `history.csv`, `status.json`, raw files and run logs, written by the pipeline |

*Built with Claude Code. Not investment advice.*
