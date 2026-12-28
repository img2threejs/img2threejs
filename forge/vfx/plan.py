"""Create or validate a local, host-model-authored cinematic VFX plan."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from forge.vfx._io import number, read_json, require, run, text, write_json
from forge.vfx.brief import identifier

BEATS = ("anticipation", "commitment", "contact", "consequence", "aftermath")
MODULES = frozenset(("lightning", "fire", "smoke", "weapon-trail", "shockwave", "destruction",
                     "energy", "particles", "atmosphere", "spirit", "camera-fx", "sound"))
TIERS = ("mobile", "desktop", "cinematic")
COUNTS = ("particles", "lights", "debris")
RESOURCES = (*COUNTS, "postScale")


def value_matches(value, rule: dict) -> bool:
    kind = rule.get("type")
    if kind in ("number", "int"):
        # JavaScript Number.isInteger accepts 3.0 as well as 3.
        return (number(value) and number(rule.get("min")) and number(rule.get("max"))
                and rule["min"] <= value <= rule["max"] and (kind != "int" or value == int(value)))
    if kind == "boolean":
        return type(value) is bool
    if kind == "enum":
        return isinstance(rule.get("values"), list) and any(
            type(value) is type(option) and value == option for option in rule["values"])
    if kind == "color":
        return isinstance(value, str) and re.fullmatch(r"#[a-fA-F0-9]{6}", value) is not None
    return False


def resources(row, label: str, *, complete: bool) -> dict:
    require(isinstance(row, dict) and set(row) <= set(RESOURCES)
            and (not complete or set(row) == set(RESOURCES)), f"over-budget: invalid {label} resource fields")
    values = {name: row.get(name, 0) for name in RESOURCES}
    require(all(type(values[name]) is int and values[name] >= 0 for name in COUNTS)
            and number(values["postScale"]) and 0 <= values["postScale"] <= 1,
            f"over-budget: invalid {label} resource values")
    return values


def catalogue_rows(catalogue: dict) -> tuple[dict, dict]:
    tiers = catalogue.get("quality")
    require(isinstance(tiers, dict) and set(tiers) == set(TIERS), "invalid-catalogue: export QUALITY")
    for tier, row in tiers.items():
        resources(row, f"catalogue.quality.{tier}", complete=True)
    entries = catalogue.get("modules")
    require(isinstance(entries, list), "invalid-catalogue: expected modules array containing META objects")
    meta = {}
    for entry in entries:
        require(isinstance(entry, dict) and text(entry.get("id")) and entry["id"] in MODULES
                and entry["id"] not in meta, "invalid-catalogue: unknown or duplicate META.id")
        params = entry.get("params")
        require(isinstance(params, dict) and isinstance(params.get("duration"), dict)
                and params["duration"].get("type") == "number" and number(params["duration"].get("min"))
                and params["duration"]["min"] >= 0, f"invalid-catalogue: {entry['id']} needs a duration number in seconds")
        for key, rule in params.items():
            require(isinstance(rule, dict) and "default" in rule and value_matches(rule["default"], rule),
                    f"invalid-catalogue: {entry['id']}.{key} has no valid default")
        require(params["duration"]["default"] > 0, f"invalid-catalogue: {entry['id']} has zero default duration")
        meta[entry["id"]] = params
    require(set(meta) == MODULES, f"invalid-catalogue: missing module(s) {', '.join(sorted(MODULES - set(meta)))}")
    return meta, tiers


def key_times(plan: dict) -> dict:
    """Validate story order and return the exact sample for each beat and final clear."""
    require(type(plan.get("version")) is int and plan["version"] == 1, "vfx-plan version must be 1")
    duration = plan.get("duration")
    require(number(duration) and duration > 0, "duration must be positive seconds")
    beats = plan.get("beats")
    require(isinstance(beats, list) and all(isinstance(beat, dict) for beat in beats), "no-anticipation: expected story beats")
    ids = tuple(beat.get("id") for beat in beats)
    require("anticipation" in ids, "no-anticipation: give the viewer a distinct windup beat before commitment")
    require(ids == BEATS, "story beats must be anticipation, commitment, contact, consequence, aftermath in order")
    starts = [beat.get("at") for beat in beats]
    require(all(map(number, starts)) and starts[0] == 0 and all(a < b for a, b in zip(starts, starts[1:] + [duration])),
            "no-anticipation: beat windows must start at zero and rise strictly to duration")
    keys = {}
    for beat, end in zip(beats, starts[1:] + [duration]):
        sample = beat.get("sample", beat["at"])
        require(number(sample) and beat["at"] <= sample < end and text(beat.get("intent")),
                f"{beat['id']}: sample must be inside its beat window and have a stated intent")
        keys[beat["id"]] = sample
    return {**keys, "end": duration}


def peak_costs(intervals: list[tuple]) -> dict:
    # End events retire before starts at equal timestamps; module lifetimes are [start, end).
    live_counts = dict.fromkeys(COUNTS, 0)
    peak = dict.fromkeys(RESOURCES, 0)
    for _, sign, cost in sorted(intervals, key=lambda event: event[:2]):
        for name in COUNTS:
            live_counts[name] += sign * cost[name]
            peak[name] = max(peak[name], live_counts[name])
        if sign == 1:
            peak["postScale"] = max(peak["postScale"], cost["postScale"])
    return peak


def validate_plan(plan: dict, brief: dict, catalogue: dict) -> dict:
    samples = key_times(plan)
    duration = plan["duration"]
    contact = plan["beats"][2]["at"]
    consequence = plan["beats"][3]["at"]
    meta, caps = catalogue_rows(catalogue)
    sockets = brief.get("sockets")
    tasks = brief.get("socketTasks")
    require(brief.get("version") == 1 and isinstance(sockets, dict) and isinstance(tasks, list),
            "invalid-brief: generate the weapon brief first")
    require(not tasks, "missing-anchor: resolve the weapon brief's socketTasks and regenerate the brief")
    scene = plan.get("sceneAnchors", {})
    require(isinstance(scene, dict) and all(identifier(key) and text(value) for key, value in scene.items()),
            "missing-anchor: sceneAnchors must map named scene mounts to their placement intent")
    anchors = set(sockets) | set(scene)

    budgets = plan.get("budgets")
    require(isinstance(budgets, dict) and set(budgets) == set(TIERS), "over-budget: budget all three quality tiers")
    for tier, row in budgets.items():
        budget = resources(row, tier, complete=True)
        for name in RESOURCES:
            require(budget[name] <= caps[tier][name], f"over-budget: {tier}.{name} exceeds the catalogue cap")

    cues = plan.get("cues")
    require(isinstance(cues, list) and 1 <= len(cues) <= 1024, "cues: expected between 1 and 1024 cue rows")
    names, times, visual_times, audio_ids = set(), set(), set(), set()
    intervals: dict[str, list[tuple]] = {tier: [] for tier in TIERS}
    for cue in cues:
        require(isinstance(cue, dict) and identifier(cue.get("id")) and cue["id"] not in names,
                "cues: invalid or duplicate id")
        cue_id = cue["id"]
        names.add(cue_id)
        module, at, anchor = cue.get("module"), cue.get("at"), cue.get("anchor")
        require(text(module) and module in meta, f"unknown-module: {cue_id} selects {module!r}")
        require(text(anchor) and anchor in anchors, f"missing-anchor: {cue_id} needs a brief socket or explicit scene mount ({anchor!r})")
        if module == "weapon-trail":
            endpoints = cue.get("trailSockets")
            require(isinstance(endpoints, dict) and set(endpoints) == {"base", "tip"}
                    and all(text(name) and name in sockets for name in endpoints.values())
                    and endpoints["base"] != endpoints["tip"],
                    f"missing-anchor: {cue_id} needs distinct base and tip sockets for sampleBlade")
        require(number(at) and 0 <= at < duration, f"{cue_id}: at must be in [0, duration)")
        times.add(at)
        params = cue.get("params")
        rules = meta[module]
        require(isinstance(params, dict) and set(params) <= set(rules), f"invalid-param: {cue_id} has unknown parameters or no params object")
        for key, value in params.items():
            require(value_matches(value, rules[key]), f"invalid-param: {cue_id}.{key} violates {module}.META")
        end = min(duration, at + params.get("duration", rules["duration"]["default"]))
        require(end > at, f"invalid-param: {cue_id} duration must be positive at its cue time")
        if module == "sound":
            audio_ids.add(cue_id)
            require("cost" not in cue, f"{cue_id}: sound does not consume visual resources")
            continue
        visual_times.add(at)
        cost = cue.get("cost")
        require(isinstance(cost, dict) and set(cost) == set(TIERS), f"over-budget: {cue_id} requires costs for all tiers")
        for tier, row in cost.items():
            values = resources(row, f"{cue_id}.{tier}", complete=False)
            intervals[tier].extend(((at, 1, values), (end, -1, values)))
    require(len(times) > 1 and len(visual_times) > 1, "all-at-once: stagger visible cues across beats, not just their sound")
    require(any(at < plan["beats"][1]["at"] for at in visual_times), "no-anticipation: give the windup a visible cue")
    require(any(contact <= at < consequence for at in visual_times), "contact: place a visible effect inside the strike window")

    hits = plan.get("hits")
    require(isinstance(hits, list) and hits, "weak-finisher: declare impact times and their intended strength")
    prior_at, prior_strength = -1, 0
    for index, hit in enumerate(hits):
        require(isinstance(hit, dict) and number(hit.get("at")) and number(hit.get("strength"))
                and prior_at < hit["at"] <= contact and 0 < hit["strength"] <= 1,
                "weak-finisher: hits must be chronological with strength in (0, 1]")
        require(hit["at"] >= 0, "weak-finisher: hits cannot precede the action")
        if index == len(hits) - 1:
            require(hit["at"] == contact and hit["strength"] > prior_strength,
                    "weak-finisher: the final contact must be stronger than every earlier hit")
        prior_at, prior_strength = hit["at"], max(prior_strength, hit["strength"])

    sound = plan.get("soundLayers")
    roles = {"charge", "foley", "transient", "body", "debris", "tail", "air"}
    mapped = set()
    require(isinstance(sound, list), "soundLayers: expected an array (empty for deliberate silence)")
    for row in sound:
        require(isinstance(row, dict) and text(row.get("cue")) and row["cue"] in audio_ids
                and row["cue"] not in mapped and text(row.get("role")) and row["role"] in roles,
                "soundLayers: reference each sound cue once with a mix role")
        mapped.add(row["cue"])
    require(mapped == audio_ids, "soundLayers: include each sound cue's role")
    camera = plan.get("camera")
    require(isinstance(camera, dict) and set(camera) == set(BEATS) and all(map(text, camera.values())),
            "camera: specify one framing/motion intent for each beat")
    stop = plan.get("hitStop")
    require(isinstance(stop, dict) and number(stop.get("at")) and stop["at"] == contact
            and number(stop.get("duration")) and 0 <= stop["duration"] <= min(0.25, consequence - contact),
            "hitStop: must begin at contact and end by consequence (maximum 0.25 seconds)")

    peaks = {tier: peak_costs(events) for tier, events in intervals.items()}
    for tier, peak in peaks.items():
        for name, value in peak.items():
            require(value <= budgets[tier][name], f"over-budget: {tier}.{name} peaks at {value}; budget is {budgets[tier][name]}")
    return {"status": "valid", "peakCosts": peaks, "keyTimes": samples}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("create", "validate"):
        command = commands.add_parser(name)
        command.add_argument("input", type=Path, help="the model's draft or an existing vfx-plan.json")
        command.add_argument("--brief", type=Path, required=True)
        command.add_argument("--catalogue", type=Path, required=True)
        if name == "create":
            command.add_argument("--out", type=Path, default=Path("vfx-plan.json"))
    args = parser.parse_args()
    plan = read_json(args.input)
    result = validate_plan(plan, read_json(args.brief), read_json(args.catalogue))
    if args.command == "create":
        write_json(args.out, plan)
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(run(main))
