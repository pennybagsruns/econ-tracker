"""Conversion of each source's raw response to the common history columns."""

import json

import pytest

from tests.conftest import FIXTURES, make_chart
from tracker.config import COLUMNS, ITEMS, SOURCES, source_name
from tracker.parse import ParseError, parse_raw


def item(item_id):
    return next(i for i in ITEMS if i["item_id"] == item_id)


def test_columns_are_fixed_and_first_four_in_order():
    assert COLUMNS[:4] == ["date", "item_id", "item", "source"]
    assert len(COLUMNS) == len(set(COLUMNS))


def test_future_converts_to_common_columns():
    raw = (FIXTURES / "gold_future.json").read_bytes()
    [row] = parse_raw(raw, item("gold"), "2026-11-28", "yahoo_gold")
    assert list(row) == COLUMNS
    assert row["date"] == "2026-11-28"
    assert row["item_id"] == "gold"
    assert row["item"] == "Gold"
    assert row["source"] == "yahoo_gold"
    assert row["symbol"] == "GC=F"
    assert row["asset_type"] == "FUTURE"
    assert row["market_date"] == "2026-11-27"
    assert row["close"] == pytest.approx(4211.2998)
    assert row["prev_close"] == pytest.approx(4199.2002)
    assert row["open"] == 4199.0 and row["high"] == 4220.5 and row["low"] == 4190.8
    assert row["volume"] == 31002
    assert row["health_sign"] == -1


def test_etf_converts_to_common_columns():
    raw = (FIXTURES / "retail_etf.json").read_bytes()
    [row] = parse_raw(raw, item("retail"), "2026-11-28", "yahoo_retail")
    assert row["asset_type"] == "ETF"
    assert row["market_date"] == "2026-11-27"
    assert row["close"] == pytest.approx(84.52)
    assert row["prev_close"] == pytest.approx(83.86)
    assert row["volume"] == 2100400
    assert row["unit"] == "USD per share"


def test_index_skips_null_bar_and_leaves_volume_empty():
    raw = (FIXTURES / "treasury_index.json").read_bytes()
    [row] = parse_raw(raw, item("treasury_10y"), "2026-11-28", "yahoo_treasury_10y")
    assert row["asset_type"] == "INDEX"
    assert row["market_date"] == "2026-11-25"  # last bar had no close
    assert row["close"] == pytest.approx(4.118)
    assert row["prev_close"] == pytest.approx(4.105)
    assert row["volume"] is None  # an index reports no volume


@pytest.mark.parametrize("it", ITEMS, ids=[i["item_id"] for i in ITEMS])
def test_every_source_converts(it):
    name = source_name(it)
    assert SOURCES[name] is it
    raw = make_chart(it["symbol"], [10.0, 11.0])
    [row] = parse_raw(raw, it, "2026-12-01", name)
    assert row["item_id"] == it["item_id"]
    assert row["source"] == name
    assert row["sector"] == it["sector"]
    assert row["close"] == 11.0 and row["prev_close"] == 10.0


def test_single_bar_has_no_prev_close():
    [row] = parse_raw(make_chart("CL=F", [70.5]), item("crude_oil"), "2026-12-01", "yahoo_crude_oil")
    assert row["prev_close"] is None


@pytest.mark.parametrize(
    "raw",
    [
        b"<html>not json</html>",
        json.dumps({"chart": {"result": None, "error": {"code": "Not Found"}}}).encode(),
        make_chart("CL=F", [None, None]),
    ],
)
def test_bad_responses_raise(raw):
    with pytest.raises(ParseError):
        parse_raw(raw, item("crude_oil"), "2026-12-01", "yahoo_crude_oil")
