"""The move rule.

A move is the percent change of an item's `close` from the previous run date in
the history to this run date:  (new - old) / old * 100.
Items are ranked by the size of the move (absolute value), largest first, ties
broken by item_id, and the issue lists the top TOP_MOVES. Items with a close on
this date but not on the previous run date "appeared"; items with a close on the
previous run date but not this one "disappeared".
"""

from .config import TOP_MOVES


def pct_change(old, new):
    if old in (None, 0) or new is None:
        return None
    return (new - old) / old * 100


def compute_moves(rows, today, top_n=TOP_MOVES):
    earlier = sorted({r["date"] for r in rows if r["date"] < today})
    previous = earlier[-1] if earlier else None
    now = {r["item_id"]: r for r in rows if r["date"] == today}
    before = {r["item_id"]: r for r in rows if r["date"] == previous} if previous else {}

    changes = []
    for item_id in sorted(set(now) & set(before)):
        old, new = before[item_id]["close"], now[item_id]["close"]
        pct = pct_change(old, new)
        if pct is None:
            continue
        changes.append(
            {
                "item_id": item_id,
                "item": now[item_id]["item"],
                "old": old,
                "new": new,
                "change": new - old,
                "pct": pct,
            }
        )
    changes.sort(key=lambda c: (-abs(c["pct"]), c["item_id"]))
    return {
        "date": today,
        "previous_date": previous,
        "top": changes[:top_n],
        "all": changes,
        "new": sorted(set(now) - set(before)),
        "gone": sorted(set(before) - set(now)),
    }
