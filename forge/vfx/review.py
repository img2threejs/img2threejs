"""Measure an offline frame sequence; require a separate, capture-bound visual review."""
from __future__ import annotations

import argparse
from collections import deque
import hashlib
import json
from pathlib import Path
import re
import sys
import unicodedata

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from forge.stage0_route.images import decode, png
from forge.stage0_route.storage import RouteError
from forge.vfx._io import number, protect_inputs, read_json, run, text, write_json
from forge.vfx.plan import BEATS, TIERS, TIME_TOLERANCE, validate_plan

MAX_SAMPLE_GAP = 1 / 24
METRIC_VERSION = 3
REVIEWABLE_FLAGS = frozenset(("subject-obscured", "subject-hidden", "weak-contact-contrast", "weak-motion",
                              "brief-flicker", "partial-flicker"))
VISUAL_FIELDS = frozenset(("captureSha256", "reviewer", "decision", "beats", "acceptedFlags"))
THRESHOLDS = {
    "whiteChannelMin": 250, "whiteFractionMax": 0.18,
    "blackLumaMax": 8, "blackFractionMin": 0.98,
    # A flash is two opposing changes. Seven changes in under a second is more than three flashes.
    "flashDeltaMin": 55, "flashWindowSeconds": 1.0, "flashGridMax": 24,
    "strobeTransitionsMin": 7, "strobeAreaMin": 0.6, "partialFlickerAreaMin": 0.25,
    "briefTransitionsMin": 5, "briefFlickerAreaMin": 0.6,
    "contactContrastGainMin": 0.02, "motionMin": 0.01,
    "subjectDeltaMax": 48, "subjectRetentionMin": 0.35,
    "edgeContrastCap": 24, "subjectVisibilityMin": 0.25, "subjectClearMin": 0.6,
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


def block_means(plane, width, spans_x, spans_y):
    """Mean level of each grid block, row by row."""
    means = []
    for top, bottom in spans_y:
        starts = range(top * width, bottom * width, width)
        for left, right in spans_x:
            total = sum(sum(plane[start + left:start + right]) for start in starts)
            means.append(total / ((right - left) * (bottom - top)))
    return means


class FlickerMeter:
    """Count opposing brightness or colour changes per grid block, then add up the affected area.

    Each block keeps its last turning level in luma, R, G and B. A change counts once the level has
    moved flashDeltaMin away from it, however many samples that takes, so ramps and frame rates do
    not matter. Blocks are counted whatever their phase: two halves flashing in turn both count.
    """
    def __init__(self, width, height):
        t, grid = THRESHOLDS, THRESHOLDS["flashGridMax"]
        spans = [[(i * size // n, (i + 1) * size // n) for i in range(n)]
                 for size, n in ((width, min(width, grid)), (height, min(height, grid)))]
        self.width, (self.spans_x, self.spans_y) = width, spans
        self.weights = [(right - left) * (bottom - top) / (width * height)
                        for top, bottom in self.spans_y for left, right in self.spans_x]
        self.low = self.high = None
        self.rules = {"over": (t["strobeTransitionsMin"], t["partialFlickerAreaMin"]),
                      "brief": (t["briefTransitionsMin"], t["briefFlickerAreaMin"])}
        self.live = dict.fromkeys(self.rules)
        self.peaks = dict.fromkeys(self.rules, 0.0)
        self.episodes = []

    def add(self, at, luma, pixels, channels):
        planes = [luma] if channels <= 2 else [luma, *(pixels[c::channels] for c in range(3))]
        levels = [level for plane in planes for level in block_means(plane, self.width, self.spans_x, self.spans_y)]
        if channels <= 2:
            levels *= 4  # grey repeats in R, G and B
        if self.low is None:
            self.low, self.high, self.direction = levels[:], levels[:], [0] * len(levels)
            self.changes = [deque(maxlen=THRESHOLDS["strobeTransitionsMin"]) for _ in levels]
            return
        low, high, direction, step = self.low, self.high, self.direction, THRESHOLDS["flashDeltaMin"]
        for i, level in enumerate(levels):
            if direction[i] <= 0 and level - low[i] >= step:
                direction[i] = 1
            elif direction[i] >= 0 and high[i] - level >= step:
                direction[i] = -1
            else:
                low[i], high[i] = min(low[i], level), max(high[i], level)
                continue
            low[i] = high[i] = level
            self.changes[i].append(at)
        since = at - THRESHOLDS["flashWindowSeconds"] + TIME_TOLERANCE
        blocks = len(self.weights)
        for kind, (needed, minimum) in self.rules.items():
            active = {i % blocks for i, row in enumerate(self.changes) if len(row) >= needed and row[-needed] > since}
            area = sum(self.weights[i] for i in active)
            self.peaks[kind] = max(self.peaks[kind], area)
            if area < minimum - 1e-9:
                self.live[kind] = None
                continue
            episode = self.live[kind]
            if episode is None:
                episode = self.live[kind] = {"kind": kind, "start": at, "at": at, "area": area}
                self.episodes.append(episode)
            episode["end"] = at
            if area > episode["area"] + 1e-9:
                episode.update(at=at, area=area)

    def flags(self):
        strobes = [row for row in self.episodes
                   if row["kind"] == "over" and row["area"] >= THRESHOLDS["strobeAreaMin"] - 1e-9]
        for row in self.episodes:
            if row in strobes:
                yield "strobing", row["at"], row["area"]
            elif row["kind"] == "over":
                yield "partial-flicker", row["at"], row["area"]
            elif not any(row["start"] <= s["end"] and s["start"] <= row["end"] for s in strobes):
                yield "brief-flicker", row["at"], row["area"]

    def summary(self):
        return {"grid": [len(self.spans_x), len(self.spans_y)],
                "peakAreaThreeFlashesPerSecond": round(self.peaks["brief"], 6),
                "peakAreaOverThreeFlashesPerSecond": round(self.peaks["over"], 6)}


def weapon_visibility(actual, channels, clean, clean_channels, mask, width, height) -> dict:
    """Compare contrast across the mask edge with contrast inside the weapon, FX-on and FX-off.

    Texture drawn over a buried weapon is as busy inside the mask as across its edge, so the edge
    excess stays near zero. For a weapon whose own detail rivals its outline, the match between
    its FX-on and FX-off detail is used instead when it is higher. Contrast is the largest R, G or
    B difference, capped so a few bright bolts cannot stand in for the whole outline.
    """
    cap = THRESHOLDS["edgeContrastCap"]
    lag = max(1, round(min(width, height) / 130))
    fx, base = rgb_channels(actual, channels), rgb_channels(clean, clean_channels)
    sums = {True: [0] * 3, False: [0] * 3}  # across the edge / inside: pairs, FX-on and FX-off contrast
    cross = square = 0

    def contrast(planes, a, b):
        return min(cap, max(abs(plane[a] - plane[b]) for plane in planes))

    for y in range(height):
        start = y * width
        for step, stop in ((lag, start + width - lag), (lag * width, start + width if y + lag < height else start)):
            for a in range(start, stop):
                b = a + step
                if mask[a] or mask[b]:
                    on, off = contrast(fx, a, b), contrast(base, a, b)
                    row = sums[mask[a] != mask[b]]
                    row[0] += 1
                    row[1] += on
                    row[2] += off
                    cross += on * off
                    square += off * off
    (edges, edge_on, edge_off), (inner, inner_on, inner_off) = sums[True], sums[False]
    count = max(1, edges + inner)
    edges, inner = max(1, edges), max(1, inner)
    excess, clean_excess = edge_on / edges - inner_on / inner, edge_off / edges - inner_off / inner
    mean_on, mean_off = (edge_on + inner_on) / count, (edge_off + inner_off) / count
    covariance, variance = cross / count - mean_on * mean_off, square / count - mean_off * mean_off
    # A clean contrast of a level or two is not a visible weapon either; the floors keep it near zero.
    score = max(0.0, excess / max(clean_excess, 2), covariance / max(variance, 4))
    return {"subjectVisibility": round(score, 6), "edgeContrast": round(edge_on / edges, 3),
            "cleanEdgeContrast": round(edge_off / edges, 3)}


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
            checked(0 < at - last <= MAX_SAMPLE_GAP + TIME_TOLERANCE, f"sampling-gap: {last}s to {at}s (minimum 24 Hz, increasing)")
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
    beauty = {entry["beauty"] for entry in paths}
    identities = {(st.st_dev, st.st_ino) for st in (path.stat() for path in beauty)}
    for row, entry in zip(rows, paths):
        for role in ("clean", "subject"):
            if role in entry:
                st = entry[role].stat()
                checked(entry[role] not in beauty and (st.st_dev, st.st_ino) not in identities,
                        f"capture: {row['at']}s {role} is also a beauty frame; render the FX-off pass to its own file")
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
    last_key_luma = size = flicker = None

    def flag(code, at, value, where=None):
        flags.append({"code": code, "at": at, "where": where or f"{at:.3f}s", "value": round(value, 6)})

    for row, data in zip(manifest["frames"], capture_data(paths, binding)):
        at = row["at"]
        width, height, channels, pixels = image(data["beauty"], row["beauty"])
        if size is None:
            size = (width, height)
            tw = min(width, 390)
            th = max(1, round(tw * height / width))
            flicker = FlickerMeter(width, height)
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
        flicker.add(at, luma, pixels, channels)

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
                flag("weak-motion", at, motion, label)
        metric.update(weapon_visibility(pixels, channels, clean, clean_channels, mask_luma, width, height))
        visibility = metric["subjectVisibility"]
        if metric["subjectRetention"] < t["subjectRetentionMin"] or t["subjectVisibilityMin"] <= visibility < t["subjectClearMin"]:
            flag("subject-obscured", at, metric["subjectRetention"], label)
            flags[-1]["visibility"] = visibility  # near 0 when buried, about 1 or more when merely relit
        if visibility < t["subjectVisibilityMin"]:
            flag("subject-hidden", at, visibility, label)
        if label == "end":
            metric["residue"] = residue_fraction(pixels, channels, clean, clean_channels, t["residueDeltaMin"], count)
            if metric["residue"] > t["residueFractionMax"]:
                flag("end-residue", at, metric["residue"], label)
        tiles.append(rgb_thumb(pixels, channels, width, height, tw, th))
        beats[label] = metric
        last_key_luma = luma

    gain = beats["contact"]["fxContrast"] - beats["commitment"]["fxContrast"]
    if gain < t["contactContrastGainMin"]:
        flag("weak-contact-contrast", times["contact"], gain, "contact")
    for code, at, area in flicker.flags():
        flag(code, at, area)
    flags.sort(key=lambda row: row["at"])
    result = {"version": 1, "kind": "vfx-review", "quality": manifest["quality"], "size": list(size),
              "framesManifest": str(manifest_path.resolve()),
              "captureSha256": binding.hexdigest(), "sampleCount": len(samples), "thresholds": t,
              "samples": samples, "beats": {label: beats[label] for label in BEATS}, "end": beats["end"],
              "contactContrastGain": gain, "flicker": flicker.summary(), "flags": flags}
    return result, contact_sheet(tiles, tw, th)


def unspaced(char: str) -> bool:
    """Han, kana, Thai, Lao, Khmer and Myanmar text has no spaces between words."""
    return unicodedata.name(char, "").startswith(("CJK UNIFIED", "HIRAGANA", "KATAKANA", "THAI", "LAO", "KHMER", "MYANMAR"))


def meaningful_words(value) -> tuple[str, ...]:
    """Return the note without beat names, numbers or filler, or () if too little is left."""
    if not text(value):
        return ()
    note = re.sub(r"(?:\bat\s+)?\.?\d+[a-z]*", " ", unicodedata.normalize("NFC", value).casefold())
    words = [word for word in re.findall(r"[^\W_]+", note)
             if word not in BEATS and (len(word) == 1 or len(set(word)) > 1)]
    dense = [char for char in "".join(words) if unspaced(char)]
    if (len(set(words)) >= 3 and sum(map(len, words)) >= 12) or (len(dense) >= 8 and len(set(dense)) >= 5):
        return tuple(words)
    return ()


def reviewable(flag: dict) -> bool:
    return flag["code"] in REVIEWABLE_FLAGS and (flag["code"], flag.get("where")) != ("subject-hidden", "contact")


def reason_for(flag: dict, reasons: dict):
    """The reason that covers this flag, or None if it still blocks."""
    reason = reasons.get(flag["code"])
    if isinstance(reason, dict):
        reason = reason.get(flag.get("where"))
    return reason if reviewable(flag) else None


def reason_problems(flags: list[dict], reasons) -> list[str]:
    if not isinstance(reasons, dict):
        return ["acceptedFlags: expected an object keyed by flag code"]
    problems, seen = [], set()
    for code, value in reasons.items():
        places = [flag.get("where") for flag in flags if flag["code"] == code and reviewable(flag)]
        if not places:
            problems.append(f"acceptedFlags.{code}: not a measured flag that can be accepted")
            continue
        if not isinstance(value, dict):
            if len(places) > 1:
                problems.append(f"acceptedFlags.{code}: give each of {', '.join(map(str, places))} its own reason")
            value = {places[0]: value}
        for where, reason in value.items():
            words = meaningful_words(reason)
            if where not in places:
                problems.append(f"acceptedFlags.{code}.{where}: nothing was flagged there")
            elif not words:
                problems.append(f"acceptedFlags.{code}.{where}: reason is too short or only filler")
            elif words in seen:
                problems.append(f"acceptedFlags.{code}.{where}: reason repeats another one")
            seen.add(words)
    return problems


def visual_gate(result: dict, record: dict | None) -> dict:
    if record is None:
        return {"status": "missing"}
    if record.get("captureSha256") != result["captureSha256"]:
        return {"status": "stale"}
    problems = []
    unknown = record.keys() - VISUAL_FIELDS
    if unknown:
        problems.append(f"unknown field(s): {', '.join(sorted(unknown))}")
    if not text(record.get("reviewer")):
        problems.append("reviewer: name who looked")
    if record.get("decision") not in ("pass", "refine"):
        problems.append("decision: choose pass or refine")
    observations = record.get("beats")
    if not isinstance(observations, dict) or observations.keys() != set(BEATS):
        problems.append(f"beats: write one note for each of {', '.join(BEATS)}")
    else:
        seen = set()
        for beat in BEATS:
            words = meaningful_words(observations[beat])
            if not words:
                problems.append(f"beats.{beat}: note is too short or only filler")
            elif words in seen:
                problems.append(f"beats.{beat}: note repeats another beat")
            seen.add(words)
    reasons = record.get("acceptedFlags", {})
    problems += reason_problems(result["flags"], reasons)
    if problems:
        return {"status": "incomplete", "problems": problems}
    return {"status": record["decision"], "reviewer": record["reviewer"], "beats": observations,
            "acceptedFlags": reasons}


def measurement_sha(report: dict, sheet: bytes) -> str:
    # Detect stale or edited files; this is a local checksum, not a signature.
    return hashlib.sha256(json_bytes([METRIC_VERSION, report, hashlib.sha256(sheet).hexdigest()])).hexdigest()


def split_report(report: dict) -> tuple[dict, str | None]:
    """Separate the measured part of a saved report from its checksum and review fields."""
    measured = {key: value for key, value in report.items()
                if key not in ("measurementSha256", "acceptedFlags", "visual", "status", "contactSheet")}
    return measured, report.get("measurementSha256")


def cached_measurement(report_path: Path, sheet_path: Path, manifest_path: Path, paths, binding) -> tuple[dict, str] | None:
    try:
        previous = read_json(report_path)
        if (previous.get("contactSheet") != str(sheet_path.resolve())
                or previous.get("framesManifest") != str(manifest_path.resolve())
                or previous.get("thresholds") != THRESHOLDS):
            return None
        previous, checksum = split_report(previous)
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
    blockers = sum(reason_for(flag, accepted) is None for flag in report["flags"])
    passed = visual["status"] == "pass" and not blockers
    report.update(visual=visual, acceptedFlags=accepted, status="pass" if passed else "blocked",
                  contactSheet=str(args.sheet.resolve()), measurementSha256=checksum)
    write_json(args.out, report)
    reuse_note = " (measurements reused)" if cached is not None else ""
    print(f"{report['status']}: {len(report['flags'])} measured flags, {blockers} blocking; "
          f"visual review {visual['status']}{reuse_note}")
    for problem in visual.get("problems", ()):
        print(f"visual review: {problem}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(run(main))
