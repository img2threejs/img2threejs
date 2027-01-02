#!/usr/bin/env python3
"""Collect img2threejs download numbers into a cumulative daily CSV.

GitHub keeps clone and view traffic for only 14 days and npm reports downloads per day, so the
only way to see all-time totals is to record them every day. This script upserts one row per
UTC day into ``daily.csv`` and rewrites ``summary.json`` plus shields.io endpoint badges.

Sources (each is optional; a missing one is skipped with a warning, never zeroed):
  npm      https://api.npmjs.org/downloads/range/<start>:<end>/<package>  (no token)
  traffic  GET /repos/<repo>/traffic/{clones,views}  (token with Administration: read)
  repo     GET /repos/<repo> and /releases            (any token, or anonymous)

Standard library only. Re-running on the same day is safe: values are replaced, not added.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

FIELDS = [
    "date",
    "npm_downloads",
    "clones",
    "clone_uniques",
    "views",
    "view_uniques",
    "release_asset_downloads",
    "stars",
    "forks",
]
# Per-day series are summed for totals; snapshot columns are read from the latest row only.
DAILY = ["npm_downloads", "clones", "clone_uniques", "views", "view_uniques"]
SNAPSHOT = ["release_asset_downloads", "stars", "forks"]

NPM_API = os.environ.get("NPM_API", "https://api.npmjs.org")
GITHUB_API = os.environ.get("GITHUB_API_URL", "https://api.github.com")
NPM_MAX_RANGE_DAYS = 365  # the npm range endpoint caps a single request at 18 months


def warn(msg: str) -> None:
    print(f"warning: {msg}", file=sys.stderr)


def get_json(url: str, token: str | None = None):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "img2threejs-download-stats"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)


def get_pages(url: str, token: str | None):
    items, page = [], 1
    while True:
        sep = "&" if "?" in url else "?"
        batch = get_json(f"{url}{sep}per_page=100&page={page}", token)
        items.extend(batch)
        if len(batch) < 100:
            return items
        page += 1


# ---------------------------------------------------------------- storage


def load_rows(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    with path.open(newline="") as f:
        return {row["date"]: {k: row.get(k, "") for k in FIELDS} for row in csv.DictReader(f)}


def upsert(rows: dict, day: str, **values) -> None:
    row = rows.setdefault(day, {k: "" for k in FIELDS} | {"date": day})
    for key, value in values.items():
        if value is not None:
            row[key] = str(int(value))


def save_rows(path: Path, rows: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        w.writeheader()
        for day in sorted(rows):
            w.writerow(rows[day])
    tmp.replace(path)


def summarize(rows: dict, generated_at: str) -> dict:
    def total(key):
        vals = [int(r[key]) for r in rows.values() if r.get(key)]
        return (sum(vals), len(vals))

    def first_day(key):
        days = [d for d in sorted(rows) if rows[d].get(key)]
        return days[0] if days else None

    out = {"generated_at": generated_at, "totals": {}, "tracked_since": {}, "latest": {}}
    for key in DAILY:
        value, days = total(key)
        out["totals"][key] = value
        out["tracked_since"][key] = first_day(key)
        out["tracked_since"][f"{key}_days"] = days
    for key in SNAPSHOT:
        days = [d for d in sorted(rows) if rows[d].get(key)]
        out["latest"][key] = int(rows[days[-1]][key]) if days else None
    # A clone and an npm install are different events (the npm installer itself clones the
    # release), so they are reported side by side and never added into one number.
    return out


def compact(n: int) -> str:
    for size, suffix in ((1_000_000, "M"), (1_000, "k")):
        if n >= size:
            text = f"{n / size:.1f}".rstrip("0").rstrip(".")
            return f"{text}{suffix}"
    return str(n)


def write_outputs(out_dir: Path, rows: dict, now: dt.datetime) -> dict:
    save_rows(out_dir / "daily.csv", rows)
    summary = summarize(rows, now.strftime("%Y-%m-%dT%H:%M:%SZ"))
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    badges = {
        "badge-npm.json": ("npm downloads", summary["totals"]["npm_downloads"], "cb3837"),
        "badge-clones.json": ("git clones", summary["totals"]["clones"], "24292f"),
    }
    for name, (label, value, color) in badges.items():
        badge = {"schemaVersion": 1, "label": label, "message": compact(value), "color": color}
        (out_dir / name).write_text(json.dumps(badge) + "\n", encoding="utf-8")
    return summary


# ---------------------------------------------------------------- sources


def collect_npm(rows: dict, package: str, start: dt.date, end: dt.date) -> int:
    """Upsert npm downloads for every day from start to end (inclusive)."""
    count = 0
    cursor = start
    while cursor <= end:
        chunk_end = min(end, cursor + dt.timedelta(days=NPM_MAX_RANGE_DAYS - 1))
        url = f"{NPM_API}/downloads/range/{cursor.isoformat()}:{chunk_end.isoformat()}/{package}"
        try:
            data = get_json(url)
        except urllib.error.HTTPError as e:
            if e.code == 404:  # npm answers 404 for a range before the first publish
                cursor = chunk_end + dt.timedelta(days=1)
                continue
            raise
        for item in data.get("downloads", []):
            upsert(rows, item["day"], npm_downloads=item["downloads"])
            count += 1
        cursor = chunk_end + dt.timedelta(days=1)
    return count


def collect_traffic(rows: dict, repo: str, token: str) -> int:
    """Upsert the last 14 days of clones and views. GitHub finalises a day once it has passed,
    so overwriting with the newest answer is correct, and today's partial day is fixed tomorrow."""
    count = 0
    clones = get_json(f"{GITHUB_API}/repos/{repo}/traffic/clones?per=day", token)
    for item in clones.get("clones", []):
        upsert(rows, item["timestamp"][:10], clones=item["count"], clone_uniques=item["uniques"])
        count += 1
    views = get_json(f"{GITHUB_API}/repos/{repo}/traffic/views?per=day", token)
    for item in views.get("views", []):
        upsert(rows, item["timestamp"][:10], views=item["count"], view_uniques=item["uniques"])
    return count


def collect_repo(rows: dict, repo: str, token: str | None, day: str) -> None:
    meta = get_json(f"{GITHUB_API}/repos/{repo}", token)
    releases = get_pages(f"{GITHUB_API}/repos/{repo}/releases", token)
    assets = sum(a.get("download_count", 0) for r in releases for a in r.get("assets", []))
    upsert(
        rows,
        day,
        release_asset_downloads=assets,
        stars=meta.get("stargazers_count"),
        forks=meta.get("forks_count"),
    )


# ---------------------------------------------------------------- main


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out", default=os.environ.get("STATS_DIR", "stats"), type=Path)
    p.add_argument("--repo", default=os.environ.get("GITHUB_REPOSITORY", "img2threejs/img2threejs"))
    p.add_argument("--npm-package", default=os.environ.get("NPM_PACKAGE", "img2threejs"))
    p.add_argument(
        "--npm-since",
        default=os.environ.get("NPM_SINCE", "2026-10-01"),
        help="first day to request from npm; later runs only refresh the last 30 days",
    )
    args = p.parse_args(argv)

    now = dt.datetime.now(dt.timezone.utc)
    today = now.date()
    traffic_token = os.environ.get("STATS_TOKEN") or None
    api_token = os.environ.get("GITHUB_TOKEN") or traffic_token or None  # traffic token may expire
    csv_path = args.out / "daily.csv"
    rows = load_rows(csv_path)
    failures = 0

    # npm: full backfill on the first run, then a 30-day window so late corrections land.
    start = dt.date.fromisoformat(args.npm_since)
    if any(r.get("npm_downloads") for r in rows.values()):
        start = max(start, today - dt.timedelta(days=30))
    try:
        n = collect_npm(rows, args.npm_package, start, today - dt.timedelta(days=1))
        print(f"npm: {n} days from {start}")
    except Exception as e:  # noqa: BLE001 - one source failing must not drop the others
        failures += 1
        warn(f"npm skipped: {e}")

    if traffic_token:
        try:
            print(f"traffic: {collect_traffic(rows, args.repo, traffic_token)} days")
        except Exception as e:  # noqa: BLE001
            failures += 1
            warn(f"traffic skipped (token needs Administration: read on {args.repo}): {e}")
    else:
        warn("traffic skipped: set the STATS_TOKEN secret to record clones and views")

    try:
        collect_repo(rows, args.repo, api_token, today.isoformat())
        print("repo: stars, forks and release asset downloads recorded")
    except Exception as e:  # noqa: BLE001
        failures += 1
        warn(f"repo snapshot skipped: {e}")

    summary = write_outputs(args.out, rows, now)
    print(json.dumps(summary["totals"]))
    return 1 if failures == 3 else 0


if __name__ == "__main__":
    sys.exit(main())
