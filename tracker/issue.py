"""Open (or update) today's GitHub Issue and close earlier daily issues."""

import requests

from .config import TOP_MOVES

API = "https://api.github.com"
LABEL = "daily-report"


def _fmt(value):
    if value is None:
        return "—"
    return f"{value:,.4f}".rstrip("0").rstrip(".")


def issue_body(moves, status, site_url=None):
    lines = [f"# Daily report for {moves['date']}", ""]
    if moves["previous_date"]:
        lines.append(f"Compared with the previous run on **{moves['previous_date']}**.")
    else:
        lines.append("This is the first run, so there is nothing to compare with yet.")
    lines += [
        "",
        f"**Move rule:** percent change of `close` since the previous run, "
        f"ranked by size (up or down); the top {TOP_MOVES} are listed.",
        "",
        "## Biggest moves",
        "",
    ]
    if moves["top"]:
        lines += ["| Item | Old close | New close | Change |", "|---|---:|---:|---:|"]
        for m in moves["top"]:
            lines.append(f"| {m['item']} | {_fmt(m['old'])} | {_fmt(m['new'])} | {m['pct']:+.2f}% |")
    else:
        lines.append("No changes to report today.")
    lines += ["", "## Appeared / disappeared", ""]
    lines.append(f"- Appeared: {', '.join(moves['new']) if moves['new'] else 'none'}")
    lines.append(f"- Disappeared: {', '.join(moves['gone']) if moves['gone'] else 'none'}")
    ok = sum(1 for s in status["sources"] if s["ok"])
    lines += ["", "## Sources", "", f"{ok} of {len(status['sources'])} sources succeeded."]
    for s in status["sources"]:
        if not s["ok"]:
            lines.append(f"- {s['name']} failed: {s.get('error') or 'unknown error'}")
    if site_url:
        lines += ["", f"Site: {site_url}"]
    return "\n".join(lines) + "\n"


def sync_issue(repo, token, title, body, session=None):
    """Create or update the issue titled `title`; close other open daily issues."""
    session = session or requests.Session()
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
    base = f"{API}/repos/{repo}"

    label = session.post(f"{base}/labels", headers=headers, json={"name": LABEL, "color": "1f6feb"}, timeout=30)
    if label.status_code not in (201, 422):  # 422 means it already exists
        label.raise_for_status()

    resp = session.get(
        f"{base}/issues", headers=headers, params={"state": "open", "labels": LABEL, "per_page": 100}, timeout=30
    )
    resp.raise_for_status()
    open_issues = [i for i in resp.json() if "pull_request" not in i]

    mine = [i for i in open_issues if i["title"] == title]
    if mine:
        number = mine[0]["number"]
        session.patch(f"{base}/issues/{number}", headers=headers, json={"body": body}, timeout=30).raise_for_status()
        action = "updated"
    else:
        created = session.post(
            f"{base}/issues", headers=headers, json={"title": title, "body": body, "labels": [LABEL]}, timeout=30
        )
        created.raise_for_status()
        number = created.json()["number"]
        action = "opened"

    closed = []
    for issue in open_issues:
        if issue["number"] != number:
            session.patch(
                f"{base}/issues/{issue['number']}", headers=headers, json={"state": "closed"}, timeout=30
            ).raise_for_status()
            closed.append(issue["number"])
    return {"action": action, "number": number, "closed": closed}
