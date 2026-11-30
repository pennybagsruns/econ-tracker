"""The ten items the tracker follows, one source per item.

Every item is downloaded from Yahoo Finance's public chart endpoint, which
needs no login and no API key. Each item is its own source, so one symbol
failing never affects the others.

item_id is the key that lines an item up from one day to the next. It does not
depend on the ticker, so if a ticker ever has to change (for example a futures
contract is renamed), the item keeps its history.

health_sign says which way is "good news" for the economy on paper:
+1 means a rise is read as healthy, -1 means a rise is read as stress.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"

CHART_URLS = [
    "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}",
    "https://query2.finance.yahoo.com/v8/finance/chart/{symbol}",
]
CHART_PARAMS = {"range": "5d", "interval": "1d"}

ITEMS = [
    {
        "item_id": "crude_oil",
        "item": "Crude Oil (WTI)",
        "symbol": "CL=F",
        "sector": "Energy",
        "unit": "USD per barrel",
        "health_sign": 1,
    },
    {
        "item_id": "copper",
        "item": "Copper",
        "symbol": "HG=F",
        "sector": "Manufacturing",
        "unit": "USD per pound",
        "health_sign": 1,
    },
    {
        "item_id": "lumber",
        "item": "Lumber",
        "symbol": "LBR=F",
        "sector": "Housing",
        "unit": "USD per 1,000 board feet",
        "health_sign": 1,
    },
    {
        "item_id": "live_cattle",
        "item": "Live Cattle",
        "symbol": "LE=F",
        "sector": "Food & Agriculture",
        "unit": "US cents per pound",
        "health_sign": 1,
    },
    {
        "item_id": "diesel",
        "item": "Diesel (NY Harbor ULSD)",
        "symbol": "HO=F",
        "sector": "Transportation & Freight",
        "unit": "USD per gallon",
        "health_sign": -1,
    },
    {
        "item_id": "retail",
        "item": "Retail Stocks (XRT)",
        "symbol": "XRT",
        "sector": "Consumer Spending",
        "unit": "USD per share",
        "health_sign": 1,
    },
    {
        "item_id": "healthcare",
        "item": "Healthcare Stocks (XLV)",
        "symbol": "XLV",
        "sector": "Healthcare",
        "unit": "USD per share",
        "health_sign": 1,
    },
    {
        "item_id": "regional_banks",
        "item": "Regional Banks (KRE)",
        "symbol": "KRE",
        "sector": "Banking & Credit",
        "unit": "USD per share",
        "health_sign": 1,
    },
    {
        "item_id": "treasury_10y",
        "item": "10-Year Treasury Yield",
        "symbol": "^TNX",
        "sector": "Interest Rates",
        "unit": "percent",
        "health_sign": -1,
    },
    {
        "item_id": "gold",
        "item": "Gold",
        "symbol": "GC=F",
        "sector": "Safe Haven (Fear)",
        "unit": "USD per troy ounce",
        "health_sign": -1,
    },
]


def source_name(item):
    """Name of the source for an item, also the raw file's base name."""
    return f"yahoo_{item['item_id']}"


SOURCES = {source_name(item): item for item in ITEMS}

# history.csv columns, in order. The first four are fixed by the assignment.
COLUMNS = [
    "date",
    "item_id",
    "item",
    "source",
    "symbol",
    "sector",
    "asset_type",
    "unit",
    "currency",
    "health_sign",
    "market_date",
    "open",
    "high",
    "low",
    "close",
    "prev_close",
    "volume",
]

NUMERIC_COLUMNS = ["open", "high", "low", "close", "prev_close", "volume"]

# The move rule: rank items by the absolute percent change of `close` between
# the previous run date in the history and this run date, and list the top N.
TOP_MOVES = 5
