"""Build data/history.csv from the raw files alone.

Run it with:  python -m tracker.build

The history depends only on data/raw/, so running the build again produces the
same file, and a change to a parsing rule applies to every day of the history.
"""

import csv
import gzip
import io
import re
import sys

from .config import COLUMNS, DATA_DIR, SOURCES
from .parse import ParseError, parse_raw

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def raw_dates(raw_dir):
    """Sorted dates that have at least one raw file."""
    if not raw_dir.exists():
        return []
    return sorted(
        d.name for d in raw_dir.iterdir() if d.is_dir() and DATE_RE.match(d.name) and any(d.glob("*.gz"))
    )


def day_rows(day_dir, date):
    """Convert one day's raw files into rows with the common columns."""
    rows = []
    for path in sorted(day_dir.glob("*.gz")):
        source = path.name.split(".")[0]
        item = SOURCES.get(source)
        if item is None:
            print(f"skipping unknown source file {path}", file=sys.stderr)
            continue
        try:
            raw = gzip.decompress(path.read_bytes())
            rows.extend(parse_raw(raw, item, date, source))
        except (OSError, ParseError) as exc:
            print(f"skipping unreadable raw file {path}: {exc}", file=sys.stderr)
    return rows


def build_history(data_dir=DATA_DIR):
    raw_dir = data_dir / "raw"
    rows = []
    for date in raw_dates(raw_dir):
        rows.extend(day_rows(raw_dir / date, date))
    rows.sort(key=lambda r: (r["date"], r["item_id"]))
    return rows


def _cell(value):
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.4f}".rstrip("0").rstrip(".")
    return str(value)


def to_csv(rows):
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(COLUMNS)
    for row in rows:
        writer.writerow([_cell(row.get(col)) for col in COLUMNS])
    return buf.getvalue()


def write_history(data_dir=DATA_DIR):
    rows = build_history(data_dir)
    (data_dir / "history.csv").write_text(to_csv(rows))
    return rows


def read_history(path):
    """Read history.csv back into dicts with numbers converted."""
    from .config import NUMERIC_COLUMNS

    rows = []
    with open(path, newline="") as fh:
        for rec in csv.DictReader(fh):
            for col in NUMERIC_COLUMNS + ["health_sign"]:
                rec[col] = float(rec[col]) if rec.get(col) not in (None, "") else None
            rows.append(rec)
    return rows


if __name__ == "__main__":
    built = write_history()
    print(f"wrote {len(built)} rows to {DATA_DIR / 'history.csv'}")
