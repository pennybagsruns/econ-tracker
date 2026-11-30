"""History logic: build from raw files, failed sources, and a second run on the same day."""

import gzip
import json

from tests.conftest import make_chart, write_day
from tracker.build import build_history, read_history, write_history
from tracker.config import COLUMNS, ITEMS
from tracker.fetch import fetch_all
from tracker.moves import compute_moves
from tracker.status import make_status

ALL = {i["item_id"]: 100.0 + n for n, i in enumerate(ITEMS)}


class FakeResponse:
    def __init__(self, status, content):
        self.status_code = status
        self.content = content


class FakeSession:
    """Answers chart requests with a fixed close per symbol; listed symbols fail."""

    def __init__(self, closes, failing=()):
        self.closes = closes
        self.failing = set(failing)
        self.calls = 0

    def get(self, url, params=None, headers=None, timeout=None):
        self.calls += 1
        symbol = url.rsplit("/", 1)[1].replace("%3D", "=").replace("%5E", "^")
        if symbol in self.failing:
            return FakeResponse(429, b"Too Many Requests")
        return FakeResponse(200, make_chart(symbol, [self.closes[symbol] - 1, self.closes[symbol]]))


def closes_by_symbol(value):
    return {i["symbol"]: value + n for n, i in enumerate(ITEMS)}


def test_build_sorted_by_date_then_item(data_dir):
    write_day(data_dir, "2026-12-02", ALL)
    write_day(data_dir, "2026-12-01", ALL)
    rows = build_history(data_dir)
    assert len(rows) == 2 * len(ITEMS)
    keys = [(r["date"], r["item_id"]) for r in rows]
    assert keys == sorted(keys)
    assert len(set(keys)) == len(keys)


def test_day_without_raw_file_has_no_rows_from_that_source(data_dir):
    write_day(data_dir, "2026-12-01", ALL)
    write_day(data_dir, "2026-12-02", ALL, skip={"lumber"})
    rows = build_history(data_dir)
    day2 = {r["item_id"] for r in rows if r["date"] == "2026-12-02"}
    assert "lumber" not in day2 and len(day2) == len(ITEMS) - 1
    m = compute_moves(rows, "2026-12-02")
    assert m["gone"] == ["lumber"]


def test_build_is_reproducible(data_dir):
    write_day(data_dir, "2026-12-01", ALL)
    write_day(data_dir, "2026-12-02", {k: v * 1.01 for k, v in ALL.items()})
    write_history(data_dir)
    first = (data_dir / "history.csv").read_bytes()
    write_history(data_dir)
    assert (data_dir / "history.csv").read_bytes() == first
    header = first.decode().splitlines()[0]
    assert header == ",".join(COLUMNS)


def test_history_round_trips(data_dir):
    write_day(data_dir, "2026-12-01", ALL)
    write_history(data_dir)
    back = read_history(data_dir / "history.csv")
    assert len(back) == len(ITEMS)
    assert back[0]["close"] == ALL[back[0]["item_id"]]


def test_unreadable_and_unknown_files_are_skipped(data_dir):
    write_day(data_dir, "2026-12-01", ALL)
    day = data_dir / "raw" / "2026-12-01"
    (day / "yahoo_copper.json.gz").write_bytes(b"not gzip")
    (day / "somebody_else.json.gz").write_bytes(gzip.compress(b"{}"))
    rows = build_history(data_dir)
    assert {r["item_id"] for r in rows} == set(ALL) - {"copper"}


def test_failed_source_writes_no_raw_file_and_is_logged(data_dir):
    log = fetch_all("2026-12-01", data_dir, FakeSession(closes_by_symbol(50), failing={"LBR=F"}), pause=0, between=0)
    files = sorted(p.name for p in (data_dir / "raw" / "2026-12-01").iterdir())
    assert "yahoo_lumber.json.gz" not in files and len(files) == len(ITEMS) - 1
    lumber = next(s for s in log["sources"] if s["name"] == "yahoo_lumber")
    assert lumber["ok"] is False and "429" in lumber["error"]
    assert sum(s["ok"] for s in log["sources"]) == len(ITEMS) - 1
    saved = json.loads((data_dir / "logs" / "2026-12-01.json").read_text())
    assert saved["sources"] == log["sources"]


def test_raw_file_is_what_the_source_returned(data_dir):
    fetch_all("2026-12-01", data_dir, FakeSession(closes_by_symbol(50)), pause=0, between=0)
    raw = gzip.decompress((data_dir / "raw" / "2026-12-01" / "yahoo_gold.json.gz").read_bytes())
    assert raw == make_chart("GC=F", [58, 59])


def test_all_sources_failing_leaves_no_day(data_dir):
    symbols = {i["symbol"] for i in ITEMS}
    log = fetch_all("2026-12-01", data_dir, FakeSession(closes_by_symbol(1), failing=symbols), pause=0, between=0)
    assert not (data_dir / "raw" / "2026-12-01").exists()
    assert not any(s["ok"] for s in log["sources"])
    assert build_history(data_dir) == []


def test_second_run_same_day_replaces_that_day(data_dir):
    fetch_all("2026-12-01", data_dir, FakeSession(closes_by_symbol(10)), pause=0, between=0)
    fetch_all("2026-12-02", data_dir, FakeSession(closes_by_symbol(20)), pause=0, between=0)
    write_history(data_dir)
    # Second run on 12-02: new prices, and copper fails this time.
    log = fetch_all("2026-12-02", data_dir, FakeSession(closes_by_symbol(30), failing={"HG=F"}), pause=0, between=0)
    rows = write_history(data_dir)

    day2 = [r for r in rows if r["date"] == "2026-12-02"]
    assert len(day2) == len(ITEMS) - 1  # replaced, not appended
    assert "copper" not in {r["item_id"] for r in day2}
    assert all(r["close"] >= 30 for r in day2)  # values from the second run only
    assert len([r for r in rows if r["date"] == "2026-12-01"]) == len(ITEMS)

    status = make_status(log, rows, compute_moves(rows, "2026-12-02"), data_dir)
    assert status["days_with_success"] == 2  # the day counts once
    assert status["first_run_date"] == "2026-12-01"
    assert status["items"] == len(ITEMS) - 1
    assert status["gone_today"] == ["copper"]
    copper = next(s for s in status["sources"] if s["name"] == "yahoo_copper")
    assert copper == {**copper, "ok": False, "count": 0}
