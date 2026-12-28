"""Measure an offline frame sequence; require a separate, capture-bound visual review."""
from __future__ import annotations

import argparse
from collections import deque
import hashlib
import json
from pathlib import Path
import sys

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from forge.stage0_route.images import decode, png
from forge.stage0_route.storage import RouteError
from forge.vfx._io import number, read_json, run, text, write_json
from forge.vfx.plan import BEATS, TIERS, validate_plan

MAX_SAMPLE_GAP = 1 / 24
THRESHOLDS = {
    "whiteChannelMin": 250, "whiteFractionMax": 0.18,
    "blackLumaMax": 8, "blackFractionMin": 0.98,
    "flashDeltaMin": 55, "flashAreaMin": 0.25, "flashWindowSeconds": 0.32,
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


def image(folder: Path, name, binding):
    path = frame_path(folder, name)
    data = path.read_bytes()
    checked(data.startswith(b"\x89PNG\r\n\x1a\n"), f"{name}: expected a PNG capture")
    try:
        width, height, channels, pixels = decode(data)
    except RouteError as exc:
        raise ValueError(f"{name}: {exc}") from exc
    if channels in (2, 4):
        checked(all(alpha == 255 for alpha in pixels[channels - 1::channels]),
                f"{name}: capture must have an opaque background")
    binding.update(hashlib.sha256(data).digest())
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


def measure(plan: dict, manifest_path: Path, times: dict) -> tuple[dict, bytes]:
    t = THRESHOLDS
    manifest = read_json(manifest_path)
    rows = capture_rows(manifest, times)
    folder = manifest_path.resolve().parent
    by_time = {at: label for label, at in times.items()}
    binding = hashlib.sha256(json.dumps([plan, manifest["quality"]], sort_keys=True).encode("utf-8"))
    tiles, flags, samples, beats = [], [], [], {}
    last_luma = last_key_luma = size = None
    flashes = deque(maxlen=3)
    strobing = False

    def flag(code, at, value):
        flags.append({"code": code, "at": at, "value": round(value, 6)})

    for row in rows:
        at = row["at"]
        binding.update(f"{float(at).hex()}\0".encode("ascii"))
        width, height, channels, pixels = image(folder, row.get("beauty"), binding)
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
        if last_luma is not None and not strobing:
            brighter = darker = 0
            for current, previous in zip(luma, last_luma):
                delta = current - previous
                brighter += delta >= t["flashDeltaMin"]
                darker += delta <= -t["flashDeltaMin"]
            area = max(brighter, darker) / count
            if area >= t["flashAreaMin"]:
                direction = 1 if brighter > darker else -1
                if flashes and flashes[-1][1] == direction:
                    flashes.clear()
                flashes.append((at, direction))
                if len(flashes) == 3 and at - flashes[0][0] <= t["flashWindowSeconds"]:
                    flag("strobing", at, area)
                    strobing = True
        last_luma = luma

        label = by_time.get(at)
        if label is None:
            continue
        cw, ch, clean_channels, clean = image(folder, row["clean"], binding)
        mw, mh, mask_channels, mask = image(folder, row["subject"], binding)
        checked((cw, ch) == size == (mw, mh), f"{label}: mismatched clean or subject-mask dimensions")
        clean_luma, mask_luma = lumas(clean, clean_channels), lumas(mask, mask_channels)
        foreground = mask_luma.count(255)
        checked(foreground and foreground + mask_luma.count(0) == count and foreground < count,
                f"{label}: expected a nonempty binary subject mask with some background")
        total = retained = residue = 0
        for actual, baseline, selected in zip(luma, clean_luma, mask_luma):
            delta = abs(actual - baseline)
            total += delta
            retained += selected == 255 and delta <= t["subjectDeltaMax"]
            residue += delta >= t["residueDeltaMin"]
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
            metric["residue"] = residue / count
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


def visual_gate(result: dict, record: dict | None) -> dict:
    if record is None:
        return {"status": "missing"}
    if record.get("captureSha256") != result["captureSha256"]:
        return {"status": "stale"}
    observations = record.get("beats")
    if (not text(record.get("reviewer")) or record.get("decision") not in ("pass", "refine")
            or not isinstance(observations, dict) or set(observations) != set(BEATS)
            or not all(map(text, observations.values()))):
        return {"status": "incomplete"}
    return {"status": record["decision"], "reviewer": record["reviewer"], "beats": observations}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    for name in ("frames", "out", "sheet", "brief", "catalogue"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--visual-review", type=Path)
    args = parser.parse_args()
    plan = read_json(args.plan)
    validated = validate_plan(plan, read_json(args.brief), read_json(args.catalogue))
    report, sheet = measure(plan, args.frames, validated["keyTimes"])
    report["visual"] = visual_gate(report, read_json(args.visual_review) if args.visual_review else None)
    passed = report["visual"]["status"] == "pass" and not report["flags"]
    report["status"] = "pass" if passed else "blocked"
    args.sheet.parent.mkdir(parents=True, exist_ok=True)
    args.sheet.write_bytes(sheet)
    report["contactSheet"] = str(args.sheet.resolve())
    write_json(args.out, report)
    print(f"{report['status']}: {len(report['flags'])} measured flags; visual review {report['visual']['status']}")
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(run(main))
