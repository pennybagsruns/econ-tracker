import gzip
import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from tracker.config import ITEMS, source_name

FIXTURES = Path(__file__).parent / "fixtures"


def epoch(day, hour=14, minute=30):
    """Seconds since 1970 for a UTC date string and time."""
    dt = datetime.strptime(day, "%Y-%m-%d").replace(hour=hour, minute=minute, tzinfo=timezone.utc)
    return int(dt.timestamp())


def make_chart(symbol, closes, days=None, instrument="FUTURE", volume=1000):
    """A minimal Yahoo chart response with one daily bar per close."""
    days = days or [f"2026-11-{23 + i:02d}" for i in range(len(closes))]
    return json.dumps(
        {
            "chart": {
                "result": [
                    {
                        "meta": {
                            "currency": "USD",
                            "symbol": symbol,
                            "instrumentType": instrument,
                            "gmtoffset": -18000,
                            "exchangeTimezoneName": "America/New_York",
                            "regularMarketPrice": closes[-1],
                        },
                        "timestamp": [epoch(d) for d in days],
                        "indicators": {
                            "quote": [
                                {
                                    "open": [c and c - 1 for c in closes],
                                    "high": [c and c + 2 for c in closes],
                                    "low": [c and c - 2 for c in closes],
                                    "close": closes,
                                    "volume": [volume if c is not None else None for c in closes],
                                }
                            ]
                        },
                    }
                ],
                "error": None,
            }
        }
    ).encode()


def write_day(data_dir, date, closes_by_item, skip=()):
    """Write raw files for one run date; closes_by_item maps item_id -> latest close."""
    day = data_dir / "raw" / date
    day.mkdir(parents=True, exist_ok=True)
    for item in ITEMS:
        if item["item_id"] in skip or item["item_id"] not in closes_by_item:
            continue
        close = closes_by_item[item["item_id"]]
        raw = make_chart(item["symbol"], [close * 0.99, close])
        (day / f"{source_name(item)}.json.gz").write_bytes(gzip.compress(raw, mtime=0))


@pytest.fixture
def data_dir(tmp_path):
    d = tmp_path / "data"
    (d / "raw").mkdir(parents=True)
    return d
