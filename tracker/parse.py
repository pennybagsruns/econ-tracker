"""Convert a raw source response into rows with the common history columns."""

import json
from datetime import datetime, timedelta, timezone

from .config import COLUMNS


class ParseError(ValueError):
    """The raw file does not hold a usable chart response."""


def _num(value, digits=4):
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number:  # NaN
        return None
    return round(number, digits)


def _int(value):
    number = _num(value, 0)
    return None if number is None else int(number)


def _pick(series, index):
    if not series or index is None or index >= len(series):
        return None
    return series[index]


def parse_yahoo_chart(raw, item, date, source):
    """Turn one Yahoo chart response (bytes or str) into one history row.

    The row's values come from the latest daily bar that has a close. The bar
    before it supplies prev_close. market_date is the trading day of that bar
    in the exchange's own time zone, which differs from `date` on weekends and
    holidays.
    """
    try:
        payload = json.loads(raw)
        result = payload["chart"]["result"][0]
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise ParseError(f"not a chart response: {exc}") from exc

    meta = result.get("meta") or {}
    timestamps = result.get("timestamp") or []
    quotes = ((result.get("indicators") or {}).get("quote") or [{}])[0] or {}
    closes = quotes.get("close") or []

    bars = [i for i in range(min(len(timestamps), len(closes))) if closes[i] is not None]
    if not bars:
        raise ParseError("no bar with a close")
    last = bars[-1]
    prev = bars[-2] if len(bars) > 1 else None

    offset = meta.get("gmtoffset") or 0
    market_day = datetime.fromtimestamp(timestamps[last], tz=timezone.utc) + timedelta(seconds=offset)

    row = {
        "date": date,
        "item_id": item["item_id"],
        "item": item["item"],
        "source": source,
        "symbol": meta.get("symbol") or item["symbol"],
        "sector": item["sector"],
        "asset_type": (meta.get("instrumentType") or "").upper() or None,
        "unit": item["unit"],
        "currency": meta.get("currency"),
        "health_sign": item["health_sign"],
        "market_date": market_day.strftime("%Y-%m-%d"),
        "open": _num(_pick(quotes.get("open"), last)),
        "high": _num(_pick(quotes.get("high"), last)),
        "low": _num(_pick(quotes.get("low"), last)),
        "close": _num(closes[last]),
        "prev_close": _num(_pick(closes, prev)),
        "volume": _int(_pick(quotes.get("volume"), last)),
    }
    # Yahoo reports 0 volume for indexes such as ^TNX: that is "not reported".
    if row["volume"] == 0 and row["asset_type"] == "INDEX":
        row["volume"] = None
    return [{col: row.get(col) for col in COLUMNS}]


# One parser per source format. All ten sources share the Yahoo chart format.
PARSERS = {"yahoo_chart": parse_yahoo_chart}


def parse_raw(raw, item, date, source, fmt="yahoo_chart"):
    return PARSERS[fmt](raw, item, date, source)
