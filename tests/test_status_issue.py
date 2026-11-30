"""status.json contents and the daily GitHub Issue."""

from tests.conftest import write_day
from tracker.build import build_history
from tracker.config import ITEMS, source_name
from tracker.issue import issue_body, sync_issue
from tracker.moves import compute_moves
from tracker.status import make_status

ALL = {i["item_id"]: 100.0 + n for n, i in enumerate(ITEMS)}


def ok_log(date, failing=()):
    return {
        "date": date,
        "run_time": f"{date}T22:17:05Z",
        "sources": [
            {"name": source_name(i), "ok": i["item_id"] not in failing, "count": 1, "error": None}
            for i in ITEMS
        ],
    }


def test_status_has_required_keys(data_dir):
    write_day(data_dir, "2026-12-01", ALL)
    write_day(data_dir, "2026-12-02", ALL)
    rows = build_history(data_dir)
    status = make_status(ok_log("2026-12-02"), rows, compute_moves(rows, "2026-12-02"), data_dir)
    for key in ["run_time", "first_run_date", "days_with_success", "items", "new_today", "gone_today", "sources"]:
        assert key in status
    assert status["run_time"] == "2026-12-02T22:17:05Z"
    assert status["first_run_date"] == "2026-12-01"
    assert status["days_with_success"] == 2
    assert status["items"] == len(ITEMS)
    assert len(status["sources"]) == len(ITEMS)
    assert all(set(s) >= {"name", "ok", "count"} for s in status["sources"])
    assert all(s["count"] == 1 for s in status["sources"])


class Resp:
    def __init__(self, status, data=None):
        self.status_code = status
        self._data = data

    def json(self):
        return self._data

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(self.status_code)


class FakeGitHub:
    def __init__(self, open_issues):
        self.open = open_issues
        self.calls = []

    def post(self, url, headers=None, json=None, timeout=None):
        self.calls.append(("POST", url, json))
        if url.endswith("/labels"):
            return Resp(422)
        return Resp(201, {"number": 99})

    def get(self, url, headers=None, params=None, timeout=None):
        self.calls.append(("GET", url, params))
        return Resp(200, self.open)

    def patch(self, url, headers=None, json=None, timeout=None):
        self.calls.append(("PATCH", url, json))
        return Resp(200, {})


def test_new_issue_opened_and_previous_closed():
    gh = FakeGitHub([{"number": 7, "title": "2026-12-01"}])
    result = sync_issue("me/econ-tracker", "t", "2026-12-02", "body", session=gh)
    assert result == {"action": "opened", "number": 99, "closed": [7]}
    created = [c for c in gh.calls if c[0] == "POST" and c[1].endswith("/issues")]
    assert created[0][2]["title"] == "2026-12-02"
    assert ("PATCH", "https://api.github.com/repos/me/econ-tracker/issues/7", {"state": "closed"}) in gh.calls


def test_second_run_updates_todays_issue():
    gh = FakeGitHub([{"number": 8, "title": "2026-12-02"}])
    result = sync_issue("me/econ-tracker", "t", "2026-12-02", "new body", session=gh)
    assert result == {"action": "updated", "number": 8, "closed": []}
    assert not [c for c in gh.calls if c[0] == "POST" and c[1].endswith("/issues")]
    assert ("PATCH", "https://api.github.com/repos/me/econ-tracker/issues/8", {"body": "new body"}) in gh.calls


def test_issue_body_lists_moves_and_changes(data_dir):
    write_day(data_dir, "2026-12-01", ALL)
    write_day(data_dir, "2026-12-02", {**ALL, "gold": ALL["gold"] * 1.5}, skip={"lumber"})
    rows = build_history(data_dir)
    moves = compute_moves(rows, "2026-12-02")
    status = make_status(ok_log("2026-12-02", failing={"lumber"}), rows, moves, data_dir)
    body = issue_body(moves, status, "https://me.github.io/econ-tracker/")
    assert "Gold" in body and "+50.00%" in body
    assert "Disappeared: lumber" in body
    assert "yahoo_lumber failed" in body
    assert "Move rule" in body


def test_issue_body_on_quiet_first_day(data_dir):
    write_day(data_dir, "2026-12-01", ALL)
    rows = build_history(data_dir)
    moves = compute_moves(rows, "2026-12-01")
    body = issue_body(moves, make_status(ok_log("2026-12-01"), rows, moves, data_dir))
    assert "first run" in body and "No changes to report" in body
