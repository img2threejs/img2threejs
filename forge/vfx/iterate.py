"""Keep the strongest reviewed round and stop at a fixed correction limit."""
from __future__ import annotations

import argparse
from pathlib import Path
import re
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from forge.vfx._io import read_json, require, run, text, write_json
from forge.vfx.plan import BEATS, TIERS


def receipt(path: Path) -> dict:
    report = read_json(path)
    require(report.get("version") == 1 and report.get("kind") == "vfx-review"
            and report.get("status") in ("pass", "blocked") and report.get("quality") in TIERS,
            "iteration: expected a vfx-review report for one quality tier")
    digest = report.get("captureSha256")
    require(text(digest) and re.fullmatch(r"[0-9a-f]{64}", digest), "iteration: report has no capture binding")
    visual = report.get("visual")
    require(isinstance(visual, dict) and visual.get("status") in ("pass", "refine"),
            "iteration: each round needs a separate, fresh visual review")
    beats = report.get("beats")
    require(isinstance(beats, dict) and set(beats) == set(BEATS)
            and all(isinstance(row, dict) and text(row.get("frame")) and "at" in row for row in beats.values()),
            "iteration: report must include a frame for every beat")
    return {"report": str(path.resolve()), "captureSha256": digest, "status": report["status"],
            "quality": report["quality"],
            "beats": {beat: {"at": row["at"], "frame": row["frame"]} for beat, row in beats.items()}}


def status(best: dict, weakness: str, rounds: int, limit: int) -> str:
    if not weakness.strip():
        require(best["status"] == "pass", "iteration: name what remains weak while the best report is blocked")
        return "complete"
    return "limit" if rounds == limit else "continue"


def initialize(args) -> dict:
    require(not args.record.exists(), "iteration: record already exists; resume it instead")
    require(1 <= args.max_rounds <= 20, "iteration: max-rounds must be between 1 and 20")
    best = receipt(args.baseline)
    return {"version": 1, "kind": "vfx-iteration", "maxRounds": args.max_rounds, "rounds": [],
            "baseline": best, "best": best, "bestRound": 0, "remainingWeakness": args.weakness,
            "status": status(best, args.weakness, 0, args.max_rounds)}


def append_round(args) -> dict:
    record = read_json(args.record)
    require(record.get("version") == 1 and record.get("kind") == "vfx-iteration"
            and isinstance(record.get("rounds"), list) and type(record.get("maxRounds")) is int
            and isinstance(record.get("best"), dict), "iteration: expected a version 1 iteration record")
    rounds = record["rounds"]
    require(record.get("status") == "continue" and len(rounds) < record["maxRounds"],
            f"iteration: stopped ({record.get('status')}); retain round {record.get('bestRound')}")
    require(all(map(text, (args.change, args.before_evidence, args.after_evidence))),
            "iteration: name one change and concrete before/after evidence")
    before, after = record["best"], receipt(args.after)
    require(before["quality"] == after["quality"], "iteration: compare frames at the same quality tier")
    require(before["captureSha256"] != after["captureSha256"], "iteration: before and after must be different captures")
    require(not (args.choice == "keep" and before["status"] == "pass" and after["status"] != "pass"),
            "iteration: cannot replace a passing best round with a blocked candidate")
    index = len(rounds) + 1
    entry = {"round": index, "beat": args.beat, "change": args.change, "choice": args.choice,
             "before": {"report": before["report"], "captureSha256": before["captureSha256"],
                        **before["beats"][args.beat], "evidence": args.before_evidence},
             "after": {"report": after["report"], "captureSha256": after["captureSha256"],
                       **after["beats"][args.beat], "evidence": args.after_evidence},
             "remainingWeakness": args.weakness}
    if args.choice == "keep":
        record.update(best=after, bestRound=index)
    record.update(remainingWeakness=args.weakness, status=status(record["best"], args.weakness, index, record["maxRounds"]))
    rounds.append(entry)
    return record


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    init = commands.add_parser("init")
    init.add_argument("--baseline", type=Path, required=True)
    init.add_argument("--max-rounds", type=int, required=True)
    record = commands.add_parser("record")
    record.add_argument("--after", type=Path, required=True)
    record.add_argument("--beat", choices=BEATS, required=True)
    record.add_argument("--choice", choices=("keep", "revert"), required=True)
    for name in ("change", "before-evidence", "after-evidence"):
        record.add_argument(f"--{name}", required=True)
    for command in (init, record):
        command.add_argument("record", type=Path)
        command.add_argument("--weakness", required=True, help="remaining weakness, or empty for a finished passing round")
    args = parser.parse_args()
    result = initialize(args) if args.command == "init" else append_round(args)
    write_json(args.record, result)
    print(f"{result['status']}: retain round {result['bestRound']}; remaining weakness: {result['remainingWeakness'] or 'none'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(run(main))
