"""The move rule."""

import pytest

from tracker.moves import compute_moves, pct_change


def row(date, item_id, close):
    return {"date": date, "item_id": item_id, "item": item_id.title(), "close": close}


def test_pct_change():
    assert pct_change(100, 105) == pytest.approx(5)
    assert pct_change(100, 90) == pytest.approx(-10)
    assert pct_change(0, 5) is None
    assert pct_change(None, 5) is None
    assert pct_change(5, None) is None


def test_ranked_by_absolute_percent_change():
    rows = [
        row("2026-12-01", "a", 100), row("2026-12-02", "a", 101),   # +1%
        row("2026-12-01", "b", 50), row("2026-12-02", "b", 45),     # -10%
        row("2026-12-01", "c", 10), row("2026-12-02", "c", 10.5),   # +5%
    ]
    m = compute_moves(rows, "2026-12-02")
    assert m["previous_date"] == "2026-12-01"
    assert [x["item_id"] for x in m["top"]] == ["b", "c", "a"]
    assert m["top"][0]["old"] == 50 and m["top"][0]["new"] == 45
    assert m["top"][0]["pct"] == pytest.approx(-10)


def test_top_n_and_ties_broken_by_item_id():
    rows = []
    for name in ["d", "c", "b", "a"]:
        rows += [row("2026-12-01", name, 100), row("2026-12-02", name, 102)]
    m = compute_moves(rows, "2026-12-02", top_n=3)
    assert [x["item_id"] for x in m["top"]] == ["a", "b", "c"]
    assert len(m["all"]) == 4


def test_compares_with_latest_earlier_date_not_calendar_yesterday():
    rows = [row("2026-12-01", "a", 100), row("2026-12-05", "a", 110)]
    m = compute_moves(rows, "2026-12-05")
    assert m["previous_date"] == "2026-12-01"
    assert m["top"][0]["pct"] == pytest.approx(10)


def test_appeared_and_disappeared():
    rows = [
        row("2026-12-01", "a", 1), row("2026-12-01", "gone", 1),
        row("2026-12-02", "a", 1), row("2026-12-02", "new", 1),
    ]
    m = compute_moves(rows, "2026-12-02")
    assert m["new"] == ["new"]
    assert m["gone"] == ["gone"]


def test_no_changes_still_reports():
    rows = [row("2026-12-01", "a", 5), row("2026-12-02", "a", 5)]
    m = compute_moves(rows, "2026-12-02")
    assert m["top"][0]["pct"] == 0
    assert m["new"] == [] and m["gone"] == []


def test_first_run_has_no_previous_date():
    m = compute_moves([row("2026-12-01", "a", 5)], "2026-12-01")
    assert m["previous_date"] is None
    assert m["top"] == []
    assert m["new"] == ["a"]


def test_missing_close_is_skipped():
    rows = [row("2026-12-01", "a", None), row("2026-12-02", "a", 5)]
    assert compute_moves(rows, "2026-12-02")["top"] == []
