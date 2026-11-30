"""Download every source and save what it returns, gzipped, under data/raw/<date>/."""

import gzip
import json
import shutil
import time
from datetime import datetime, timezone

import requests

from .config import CHART_PARAMS, CHART_URLS, DATA_DIR, ITEMS, source_name
from .parse import parse_raw

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Accept": "application/json",
}


def utc_today():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def utc_now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def make_session():
    """A session that connects like a real Chrome browser when curl_cffi is installed.

    Yahoo answers plain Python requests from cloud servers (such as GitHub's
    runners) with HTTP 429, but accepts browser-like connections.
    """
    try:
        from curl_cffi import requests as browser_requests

        return browser_requests.Session(impersonate="chrome")
    except ImportError:
        return requests.Session()


def download(item, session, attempts=3, pause=2.0):
    """Return the raw bytes of a usable response for one item, or raise."""
    last_error = None
    for attempt in range(attempts):
        for url in CHART_URLS:
            full = url.format(symbol=requests.utils.quote(item["symbol"], safe=""))
            try:
                # A browser-like session sends its own matching headers; plain requests gets ours.
                headers = HEADERS if isinstance(session, requests.Session) else None
                resp = session.get(full, params=CHART_PARAMS, headers=headers, timeout=30)
                if resp.status_code != 200:
                    last_error = f"HTTP {resp.status_code} from {full}"
                    continue
                raw = resp.content
                parse_raw(raw, item, "check", source_name(item))  # validate before saving
                return raw
            except Exception as exc:  # network errors from either library, or a bad response
                last_error = f"{type(exc).__name__}: {exc}"
        if attempt + 1 < attempts:
            time.sleep(pause * (attempt + 1))
    raise RuntimeError(last_error or "unknown error")


def fetch_all(date=None, data_dir=DATA_DIR, session=None, pause=2.0, between=1.0):
    """Fetch every source for `date` (the UTC date of this run).

    A second run on the same date replaces that date's raw files. A source that
    fails writes no raw file. The result of every source is written to
    data/logs/<date>.json and returned.
    """
    date = date or utc_today()
    session = session or make_session()
    day_dir = data_dir / "raw" / date
    if day_dir.exists():
        shutil.rmtree(day_dir)
    day_dir.mkdir(parents=True)

    results = []
    for n, item in enumerate(ITEMS):
        name = source_name(item)
        entry = {"name": name, "symbol": item["symbol"], "ok": False, "count": 0, "error": None}
        try:
            raw = download(item, session, pause=pause)
            path = day_dir / f"{name}.json.gz"
            path.write_bytes(gzip.compress(raw, mtime=0))
            entry["ok"] = True
            entry["count"] = len(parse_raw(raw, item, date, name))
            entry["file"] = str(path.relative_to(data_dir.parent))
        except Exception as exc:  # one source failing must not stop the run
            entry["error"] = str(exc)[:300]
        results.append(entry)
        print(f"{name:24s} {'ok' if entry['ok'] else 'FAILED'} {entry['error'] or ''}")
        if between and n + 1 < len(ITEMS):
            time.sleep(between)

    if not any(day_dir.iterdir()):
        day_dir.rmdir()  # no successful source: the day has no raw files

    log = {"date": date, "run_time": utc_now(), "sources": results}
    log_dir = data_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    (log_dir / f"{date}.json").write_text(json.dumps(log, indent=2) + "\n")
    return log
