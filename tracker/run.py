"""One daily run: fetch, build history, write status, open the issue.

Run it with:  python -m tracker.run
GitHub Actions commits the data files afterwards.
"""

import argparse
import os

from .build import write_history
from .config import DATA_DIR
from .fetch import fetch_all
from .issue import issue_body, sync_issue
from .moves import compute_moves
from .status import make_status, write_status


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--date", help="UTC run date (default: today)")
    parser.add_argument("--no-issue", action="store_true", help="skip the GitHub Issue")
    args = parser.parse_args(argv)

    log = fetch_all(args.date)  # 1. call every source, save raw files
    rows = write_history()  # 2. rebuild history.csv from raw files
    moves = compute_moves(rows, log["date"])
    status = make_status(log, rows, moves)
    write_status(status)  # 3. status.json
    print(f"{len(rows)} history rows; {status['items']} items today; {status['days_with_success']} days")

    repo = os.environ.get("GITHUB_REPOSITORY")
    token = os.environ.get("GITHUB_TOKEN")
    site = None
    if repo:
        owner, name = repo.split("/")
        site = f"https://{owner.lower()}.github.io/{name}/"
    body = issue_body(moves, status, site)
    if args.no_issue or not (repo and token):
        print("Issue skipped (no GITHUB_REPOSITORY/GITHUB_TOKEN). Body would be:\n" + body)
        return 0
    try:  # 4. the issue; a failure here must not stop the commit
        result = sync_issue(repo, token, log["date"], body)
        print(f"Issue #{result['number']} {result['action']}; closed {result['closed']}")
    except Exception as exc:
        print(f"WARNING: could not update the issue: {exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
