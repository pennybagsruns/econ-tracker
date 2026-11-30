"""Write data/status.json describing the latest run."""

import json

from .build import raw_dates
from .config import DATA_DIR, ITEMS, source_name


def make_status(log, rows, moves, data_dir=DATA_DIR):
    dates = raw_dates(data_dir / "raw")
    today = log["date"]
    by_source = {}
    for r in rows:
        if r["date"] == today:
            by_source[r["source"]] = by_source.get(r["source"], 0) + 1
    logged = {s["name"]: s for s in log["sources"]}
    sources = []
    for item in ITEMS:
        name = source_name(item)
        entry = logged.get(name, {})
        sources.append(
            {
                "name": name,
                "ok": bool(entry.get("ok")),
                "count": by_source.get(name, 0),
                "symbol": item["symbol"],
                "error": entry.get("error"),
            }
        )
    return {
        "run_time": log["run_time"],
        "run_date": today,
        "previous_date": moves["previous_date"],
        "first_run_date": dates[0] if dates else None,
        "days_with_success": len(dates),
        "items": sum(1 for r in rows if r["date"] == today),
        "new_today": moves["new"],
        "gone_today": moves["gone"],
        "sources": sources,
    }


def write_status(status, data_dir=DATA_DIR):
    (data_dir / "status.json").write_text(json.dumps(status, indent=2) + "\n")
