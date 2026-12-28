"""Measure an offline frame sequence; require a separate, capture-bound visual review."""
from __future__ import annotations

import argparse
from collections import deque
import hashlib
import json
from pathlib import Path
import re
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from forge.stage0_route.images import decode, png
from forge.stage0_route.storage import RouteError
from forge.vfx._io import number, protect_inputs, read_json, run, text, write_json
from forge.vfx.plan import BEATS, TIERS, validate_plan

MAX_SAMPLE_GAP = 1 / 24
METRIC_VERSION = 2
REVIEWABLE_FLAGS = frozenset(("subject-obscured", "weak-contact-contrast", "weak-motion"))
THRESHOLDS = {
    "whiteChannelMin": 250, "whiteFractionMax": 0.18,
    "blackLumaMax": 8, "blackFractionMin": 0.98,
    "flashDeltaMin": 55, "flashAreaMin": 0.6, "flashWindowSeconds": 0.48,
    "flashLagSeconds": 1 / 30, "flashTransitionsMin": 5,
    "contactContrastGainMin": 0.02, "motionMin": 0.01,
    "subjectDeltaMax": 48, "subjectRetentionMin": 0.35,
    "residueDeltaMin": 20, "residueFractionMax": 0.02,
}


def checked(condition, message):
    if not condition:
        raise ValueError(message)


def frame_path(folder: Path, name) -> Path:
    checked(text(name) and not Path(name).is_absolute() and Path(name).suffix.lower() == ".png",
            "capture: expected a relative PNG path")
    path = (folder / name).resolve()
    checked(path.is_relative_to(folder), f"capture: {name} escapes the capture folder")
    return path


def image(data: bytes, name: str):
    checked(data.startswith(b"\x89PNG\r\n\x1a\n"), f"{name}: expected a PNG capture")
    try:
        width, height, channels, pixels = decode(data)
    except RouteError as exc:
        raise ValueError(f"{name}: {exc}") from exc
    if channels in (2, 4):
        checked(all(alpha == 255 for alpha in pixels[channels - 1::channels]),
                f"{name}: capture must have an opaque background")
    return width, height, channels, pixels


def lumas(pixels: bytearray, channels: int) -> bytes | bytearray:
    if channels == 1:
        return pixels
    if channels == 2:
        return pixels[::2]
    return bytes((54 * r + 183 * g + 19 * b + 128) >> 8
                 for r, g, b in zip(pixels[::channels], pixels[1::channels], pixels[2::channels]))


def white_fraction(pixels: bytearray, channels: int) -> float:
    cutoff = THRESHOLDS["whiteChannelMin"]
    if channels <= 2:
        return sum(value >= cutoff for value in pixels[::channels]) / (len(pixels) // channels)
    return sum(r >= cutoff and g >= cutoff and b >= cutoff
               for r, g, b in zip(pixels[::channels], pixels[1::channels], pixels[2::channels])) / (len(pixels) // channels)


def rgb_channels(pixels, channels):
    view = memoryview(pixels)
    if channels <= 2:
        mono = view[::channels]
        return mono, mono, mono
    return view[::channels], view[1::channels], view[2::channels]


def residue_fraction(actual, channels, clean, clean_channels, cutoff, count):
    ar, ag, ab = rgb_channels(actual, channels)
    cr, cg, cb = rgb_channels(clean, clean_channels)
    return sum(abs(r - rr) >= cutoff or abs(g - gg) >= cutoff or abs(b - bb) >= cutoff
               for r, g, b, rr, gg, bb in zip(ar, ag, ab, cr, cg, cb)) / count


def flash_change(current, previous, minimum, count):
    brighter = darker = 0
    for a, b in zip(current, previous):
        delta = a - b
        if delta >= minimum:
            brighter += 1
        elif delta <= -minimum:
            darker += 1
    area = max(brighter, darker) / count
    return (1 if brighter > darker else -1) if area >= THRESHOLDS["flashAreaMin"] else 0, area


def rgb_thumb(pixels: bytearray, channels: int, width: int, height: int, tw: int, th: int) -> bytes:
    tile = bytearray()
    for y in range(th):
        row = (y * height // th) * width
        for x in range(tw):
            i = (row + x * width // tw) * channels
            tile.extend(pixels[i:i + 3] if channels >= 3 else bytes((pixels[i],)) * 3)
    return bytes(tile)


def contact_sheet(tiles: list[bytes], width: int, height: int) -> bytes:
    gap = 4
    stride = width * 3
    across = 3 * width + gap * 2
    down = 2 * height + gap
    pixels = bytearray(b"\x18" * (across * down * 3))
    for index, tile in enumerate(tiles):
        col, row = index % 3, index // 3
        for y in range(height):
            start = ((row * (height + gap) + y) * across + col * (width + gap)) * 3
            pixels[start:start + stride] = tile[y * stride:(y + 1) * stride]
    return png(across, down, 3, pixels)


def capture_rows(manifest: dict, times: dict) -> list[dict]:
    quality = manifest.get("quality")
    checked(quality in TIERS, "capture: declare mobile, desktop or cinematic quality")
    rows = manifest.get("frames")
    checked(isinstance(rows, list) and 2 <= len(rows) <= 21601, "capture: expected 2–21601 frame rows")
    last = None
    for row in rows:
        checked(isinstance(row, dict) and number(row.get("at")), "capture: each sample needs a finite time")
        at = row["at"]
        if last is not None:
            checked(0 < at - last <= MAX_SAMPLE_GAP + 1e-7, f"sampling-gap: {last}s to {at}s (minimum 24 Hz, increasing)")
        last = at
    checked(rows[0]["at"] == 0 and rows[-1]["at"] == times["end"], "capture: cover [0, duration], including the exact final clear")
    by_at = {row["at"]: row for row in rows}
    for label, at in times.items():
        row = by_at.get(at, {})
        checked(text(row.get("clean")) and text(row.get("subject")),
                f"capture: {label} at {at}s needs beauty, FX-off clean and subject-mask images")
    return rows


def capture_paths(folder: Path, rows: list[dict]) -> list[dict]:
    paths = []
    for row in rows:
        beauty = frame_path(folder, row.get("beauty"))
        entry = {"beauty": beauty}
        for role in ("clean", "subject"):
            if role in row:
                path = frame_path(folder, row[role])
                checked(path != beauty and not path.samefile(beauty),
                        f"capture: {row['at']}s beauty and {role} need distinct files")
                entry[role] = path
        paths.append(entry)
    return paths


def json_bytes(value) -> bytes:
    return json.dumps(value, sort_keys=True, allow_nan=False, separators=(",", ":")).encode("utf-8")


def capture_data(paths, binding):
    for entry in paths:
        images = {}
        for role, path in entry.items():
            data = path.read_bytes()
            binding.update(hashlib.sha256(data).digest())
            images[role] = data
        yield images


def measure(manifest: dict, manifest_path: Path, times: dict, paths, binding) -> tuple[dict, bytes]:
    t = THRESHOLDS
    by_time = {at: label for label, at in times.items()}
    tiles, flags, samples, beats = [], [], [], {}
    previous = last_key_luma = size = None
    recent = deque()
    flashes = deque(maxlen=t["flashTransitionsMin"])
    strobing = False

    def flag(code, at, value):
        flags.append({"code": code, "at": at, "value": round(value, 6)})

    for row, data in zip(manifest["frames"], capture_data(paths, binding)):
        at = row["at"]
        width, height, channels, pixels = image(data["beauty"], row["beauty"])
        if size is None:
            size = (width, height)
            tw = min(width, 390)
            th = max(1, round(tw * height / width))
        checked((width, height) == size, "capture: inconsistent beauty dimensions")
        count = width * height
        luma = lumas(pixels, channels)
        white = white_fraction(pixels, channels)
        black = sum(luma.count(level) for level in range(t["blackLumaMax"] + 1)) / count
        samples.append({"at": at, "frame": row["beauty"], "clippedWhite": white, "black": black})
        if white > t["whiteFractionMax"]:
            flag("clipped-white", at, white)
        if black >= t["blackFractionMin"]:
            flag("black-frame", at, black)
        if not strobing:
            if previous is not None:
                # Prefer an adjacent edge. Also look back at least 1/30 s so a
                # rise spread over several high-rate samples still counts.
                cutoff = at - t["flashLagSeconds"] + 1e-7
                while len(recent) > 1 and recent[1][0] <= cutoff:
                    recent.popleft()
                dt, lookback = recent[0]
                direction, area = flash_change(luma, previous, t["flashDeltaMin"], count)
                if not direction and dt <= cutoff and lookback is not previous:
                    direction, area = flash_change(luma, lookback, t["flashDeltaMin"], count)
                if direction and (not flashes or direction != flashes[-1][1]):
                    # A sustained rise is one edge, not several flashes. Two complete
                    # strokes only contribute four edges; require repeated oscillation.
                    flashes.append((at, direction))
                    if len(flashes) == flashes.maxlen and at - flashes[0][0] <= t["flashWindowSeconds"]:
                        flag("strobing", at, area)
                        strobing = True
                        recent.clear()
            if not strobing:
                previous = luma
                # Keep a bounded lookback even if key samples cluster at one time.
                if not recent or at - recent[-1][0] >= t["flashLagSeconds"] / 2 - 1e-7:
                    recent.append((at, luma))

        label = by_time.get(at)
        if label is None:
            continue
        cw, ch, clean_channels, clean = image(data["clean"], row["clean"])
        mw, mh, mask_channels, mask = image(data["subject"], row["subject"])
        checked((cw, ch) == size == (mw, mh), f"{label}: mismatched clean or subject-mask dimensions")
        clean_luma, mask_luma = lumas(clean, clean_channels), lumas(mask, mask_channels)
        foreground = mask_luma.count(255)
        checked(foreground and foreground + mask_luma.count(0) == count and foreground < count,
                f"{label}: expected a nonempty binary subject mask with some background")
        total = retained = 0
        for actual, baseline, selected in zip(luma, clean_luma, mask_luma):
            delta = abs(actual - baseline)
            total += delta
            retained += selected == 255 and delta <= t["subjectDeltaMax"]
        metric = {**samples[-1], "cleanFrame": row["clean"], "subjectMask": row["subject"],
                  "fxContrast": total / (255 * count), "subjectCoverage": foreground / count,
                  "subjectRetention": retained / foreground, "sheetCell": len(tiles) + 1}
        if last_key_luma is not None:
            motion = sum(abs(a - b) for a, b in zip(luma, last_key_luma)) / (255 * count)
            metric["motionFromPrevious"] = motion
            if label in ("commitment", "contact") and motion < t["motionMin"]:
                flag("weak-motion", at, motion)
        if metric["subjectRetention"] < t["subjectRetentionMin"]:
            flag("subject-obscured", at, metric["subjectRetention"])
        if label == "end":
            metric["residue"] = residue_fraction(pixels, channels, clean, clean_channels, t["residueDeltaMin"], count)
            if metric["residue"] > t["residueFractionMax"]:
                flag("end-residue", at, metric["residue"])
        tiles.append(rgb_thumb(pixels, channels, width, height, tw, th))
        beats[label] = metric
        last_key_luma = luma

    gain = beats["contact"]["fxContrast"] - beats["commitment"]["fxContrast"]
    if gain < t["contactContrastGainMin"]:
        flag("weak-contact-contrast", times["contact"], gain)
    result = {"version": 1, "kind": "vfx-review", "quality": manifest["quality"], "size": list(size),
              "framesManifest": str(manifest_path.resolve()),
              "captureSha256": binding.hexdigest(), "sampleCount": len(samples), "thresholds": t,
              "samples": samples, "beats": {label: beats[label] for label in BEATS}, "end": beats["end"],
              "contactContrastGain": gain, "flags": flags}
    return result, contact_sheet(tiles, tw, th)


def meaningful_words(value) -> tuple[str, ...]:
    if not text(value):
        return ()
    words = tuple(re.findall(r"[^\W_]+", value.casefold()))
    return words if len(words) >= 3 and sum(map(len, words)) >= 12 else ()


def accepted_reasons(flags: list[dict], reasons) -> dict | None:
    if not isinstance(reasons, dict) or reasons.keys() - REVIEWABLE_FLAGS:
        return None
    if reasons.keys() - {flag["code"] for flag in flags} or not all(map(meaningful_words, reasons.values())):
        return None
    return reasons


def visual_gate(result: dict, record: dict | None) -> dict:
    if record is None:
        return {"status": "missing"}
    if record.get("captureSha256") != result["captureSha256"]:
        return {"status": "stale"}
    observations = record.get("beats")
    if (not text(record.get("reviewer")) or record.get("decision") not in ("pass", "refine")
            or not isinstance(observations, dict) or observations.keys() != set(BEATS)):
        return {"status": "incomplete"}
    evidence = set(map(meaningful_words, observations.values()))
    reasons = accepted_reasons(result["flags"], record.get("acceptedFlags", {}))
    if () in evidence or len(evidence) != len(BEATS) or reasons is None:
        return {"status": "incomplete"}
    return {"status": record["decision"], "reviewer": record["reviewer"], "beats": observations,
            "acceptedFlags": reasons}


def measurement_sha(report: dict, sheet: bytes) -> str:
    # Detect stale or edited files; this is a local checksum, not a signature.
    return hashlib.sha256(json_bytes([METRIC_VERSION, report, hashlib.sha256(sheet).hexdigest()])).hexdigest()


def cached_measurement(report_path: Path, sheet_path: Path, manifest_path: Path, paths, binding) -> tuple[dict, str] | None:
    try:
        previous = read_json(report_path)
        if (previous.get("contactSheet") != str(sheet_path.resolve())
                or previous.get("framesManifest") != str(manifest_path.resolve())
                or previous.get("thresholds") != THRESHOLDS):
            return None
        checksum = previous.pop("measurementSha256", None)
        for field in ("acceptedFlags", "visual", "status", "contactSheet"):
            previous.pop(field, None)
        if not checksum or checksum != measurement_sha(previous, sheet_path.read_bytes()):
            return None
    except (OSError, ValueError):
        return None
    current = binding.copy()
    for _ in capture_data(paths, current):
        pass
    if previous.get("captureSha256") == current.hexdigest():
        return previous, checksum
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    for name in ("frames", "out", "sheet", "brief", "catalogue"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--visual-review", type=Path)
    args = parser.parse_args()
    plan = read_json(args.plan)
    validated = validate_plan(plan, read_json(args.brief), read_json(args.catalogue))
    manifest = read_json(args.frames)
    times = validated["keyTimes"]
    paths = capture_paths(args.frames.resolve().parent, capture_rows(manifest, times))
    protect_inputs([args.out, args.sheet], [args.plan, args.brief, args.catalogue, args.frames, args.visual_review,
                                          *(path for row in paths for path in row.values())])
    binding = hashlib.sha256(json_bytes([plan, manifest]))
    cached = cached_measurement(args.out, args.sheet, args.frames, paths, binding)
    if cached is None:
        report, sheet = measure(manifest, args.frames, times, paths, binding)
        checksum = measurement_sha(report, sheet)
        args.sheet.parent.mkdir(parents=True, exist_ok=True)
        args.sheet.write_bytes(sheet)
    else:
        report, checksum = cached
    visual = visual_gate(report, read_json(args.visual_review) if args.visual_review else None)
    accepted = visual.get("acceptedFlags", {}) if visual["status"] == "pass" else {}
    blockers = sum(flag["code"] not in accepted for flag in report["flags"])
    passed = visual["status"] == "pass" and not blockers
    report.update(visual=visual, acceptedFlags=accepted, status="pass" if passed else "blocked",
                  contactSheet=str(args.sheet.resolve()), measurementSha256=checksum)
    write_json(args.out, report)
    reuse_note = " (measurements reused)" if cached is not None else ""
    print(f"{report['status']}: {len(report['flags'])} measured flags, {blockers} blocking; "
          f"visual review {visual['status']}{reuse_note}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(run(main))
