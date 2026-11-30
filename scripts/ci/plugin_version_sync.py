#!/usr/bin/env python3
"""Fail when Claude plugin metadata diverges from the skill version."""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Final

VERSION_PATTERN: Final = re.compile(r"^version: (\d+\.\d+\.\d+(?:-beta\.\d+)?)$", re.MULTILINE)
PLUGIN_NAME: Final = "img2threejs"


def skill_version(root: Path) -> str:
    text = (root / "SKILL.md").read_text(encoding="utf-8")
    matches = VERSION_PATTERN.findall(text)
    if len(matches) != 1:
        raise ValueError("SKILL.md must contain exactly one supported version field")
    return matches[0]


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def check(root: Path) -> list[str]:
    expected = skill_version(root)
    plugin_path = root / ".claude-plugin" / "plugin.json"
    marketplace_path = root / ".claude-plugin" / "marketplace.json"
    plugin = load_json(plugin_path)
    marketplace = load_json(marketplace_path)
    if not isinstance(plugin, dict) or not isinstance(marketplace, dict):
        raise ValueError("plugin.json and marketplace.json must contain JSON objects")
    problems: list[str] = []

    for label, version in (
        (".claude-plugin/plugin.json version", plugin.get("version")),
        (".claude-plugin/marketplace.json version", marketplace.get("version")),
    ):
        if version != expected:
            problems.append(f"{label} is {version!r}, expected SKILL.md version {expected!r}")

    plugins = marketplace.get("plugins")
    matches = [entry for entry in plugins or [] if isinstance(entry, dict) and entry.get("name") == PLUGIN_NAME]
    if len(matches) != 1:
        problems.append(".claude-plugin/marketplace.json must contain exactly one img2threejs plugin entry")
    elif matches[0].get("version") != expected:
        problems.append(
            f"marketplace plugin entry version is {matches[0].get('version')!r}, expected {expected!r}"
        )
    return problems


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    arguments = parser.parse_args(argv)
    try:
        problems = check(arguments.root)
    except (OSError, json.JSONDecodeError, ValueError) as error:
        print(f"plugin version sync check failed: {error}")
        return 2
    if problems:
        for problem in problems:
            print(problem)
        return 1
    print(f"plugin metadata matches SKILL.md version {skill_version(arguments.root)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
