#!/usr/bin/env python3
"""Render the README demo table from the showcase gallery's demos.json.

Usage: showcase_table.py [--catalog URL|FILE] [--readme FILE] [--limit N] [--write | --check]
Lists the newest N demos whose status is final (the gallery's own order), between
<!-- showcase:start --> and <!-- showcase:end -->. Work in progress stays in the gallery only.
No flag prints the rendered table. --check exits 1 on drift; --write updates the file.

Link-only mode: a README with no table may opt in with one standalone <!-- showcase:link-only -->
line directly below its [Showcase](https://img2threejs.io/) heading link. --check and --write then only
validate that shape (exit 0, no network, no writes) and exit 2 on any other state: a missing, wrong
or hidden link or marker (inside a fence, code span or comment), a duplicate or inline marker, or
table markers alongside it. With no flag the table is printed as before, after the same validation of a link-only document.
"""
import argparse
import json
import re
import sys
import urllib.request

from mdcommon import visible_text
from plugin_table import cell, replace_block

CATALOG_URL = "https://img2threejs.io/demos.json"
START, END = "<!-- showcase:start -->", "<!-- showcase:end -->"
LINK_ONLY = "<!-- showcase:link-only -->"
LINK_ONLY_TOKEN = "showcase-link-only-marker"  # plain text standing in for the marker when checking visibility
SHOWCASE_LINK = re.compile(r"#{1,6} \[Showcase\]\(https://img2threejs\.io/\)")
LIMIT = 12
REQUIRED = ("id", "title", "subjectClass", "status", "updatedAt", "url", "sourceUrl")


def load_demos(src):
    if re.match(r"https?://", src):
        req = urllib.request.Request(src, headers={"User-Agent": "img2threejs-readme-sync"})
        with urllib.request.urlopen(req, timeout=30) as r:  # noqa: S310 (fixed https URL)
            data = json.load(r)
    else:
        with open(src, encoding="utf-8") as f:
            data = json.load(f)
    demos = data.get("demos") if isinstance(data, dict) else None
    if not isinstance(demos, list):
        raise ValueError("demos.json has no 'demos' list")
    for d in demos:
        for k in REQUIRED:
            if not d.get(k):
                raise ValueError(f"demo missing '{k}': {d.get('id', d)!r}")
    return demos


def check_link_only(text):
    """Raise ValueError unless the single marker line sits directly below the canonical link."""
    lines = text.splitlines()
    at = [i for i, line in enumerate(lines) if line == LINK_ONLY]
    if len(at) != 1 or text.count(LINK_ONLY) != 1:
        raise ValueError(f"link-only mode needs exactly one standalone {LINK_ONLY} line")
    if START in text or END in text:
        raise ValueError("link-only mode cannot be mixed with the demo table markers")
    # The marker is a comment itself, so a plain token stands in for it: that token and the heading above it
    # must both stay visible. Either one inside a fence, code span or earlier comment is an example, not the link.
    lines[at[0]] = LINK_ONLY_TOKEN
    shown = visible_text("\n".join(lines)).split("\n")
    if at[0] == 0 or shown[at[0]] != LINK_ONLY_TOKEN or not SHOWCASE_LINK.match(shown[at[0] - 1]):
        raise ValueError(f"{LINK_ONLY} must directly follow a visible heading that starts with "
                         "[Showcase](https://img2threejs.io/), outside any fence, code span or comment")


def render(demos, limit=LIMIT):
    final = [d for d in demos if d["status"] == "final"]
    final.sort(key=lambda d: d["updatedAt"], reverse=True)  # stable: keeps the gallery's order on ties
    rows = [
        "| Demo | Subject | Built with | View | Source |",
        "| --- | --- | --- | --- | --- |",
    ]
    for d in final[:limit]:
        version = f"`{d['version']}`" if d.get("version") else "—"
        rows.append(
            f"| {cell(d['title'])} | {cell(d['subjectClass'])} | {version} "
            f"| [Live]({d['url']}) | [code]({d['sourceUrl']}) |"
        )
    return "\n".join(rows)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--catalog", default=CATALOG_URL, help="demos.json URL or local file")
    ap.add_argument("--readme", default="README.md")
    ap.add_argument("--limit", type=int, default=LIMIT)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--write", action="store_true")
    g.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    try:
        with open(a.readme, encoding="utf-8") as f:
            old = f.read()
        link_only = LINK_ONLY in old
        if link_only:
            check_link_only(old)
            if a.check or a.write:
                print("link-only showcase; no demo table to sync")
                return 0
        table = render(load_demos(a.catalog), a.limit)
        new = old if link_only else replace_block(old, table, START, END)
    except (OSError, ValueError, json.JSONDecodeError) as e:
        print(f"showcase_table: {e}", file=sys.stderr)
        return 2
    if a.check:
        if new != old:
            print(f"{a.readme}: demo table differs from the gallery; run showcase_table.py --write")
            return 1
        print("demo table matches the gallery")
    elif a.write:
        if new != old:
            with open(a.readme, "w", encoding="utf-8") as f:
                f.write(new)
            print(f"{a.readme}: demo table updated")
        else:
            print("demo table already up to date")
    else:
        print(table)
    return 0


if __name__ == "__main__":
    sys.exit(main())
