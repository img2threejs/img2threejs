"""Measure an offline frame sequence; require a separate, capture-bound visual review."""
from __future__ import annotations

import argparse
from collections import deque
import hashlib
import json
import math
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

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "_shared"))
from console import use_utf8_output  # noqa: E402

MAX_SAMPLE_GAP = 1 / 24
METRIC_VERSION = 5
REVIEWABLE_FLAGS = frozenset(("subject-obscured", "weak-contact-contrast", "weak-motion",
                              "brief-flicker", "partial-flicker"))
VISUAL_FIELDS = frozenset(("captureSha256", "reviewer", "decision", "beats", "weaponAtContact", "acceptedFlags"))
THRESHOLDS = {
    "whiteChannelMin": 250, "whiteFractionMax": 0.18,
    "blackLumaMax": 8, "blackFractionMin": 0.98,
    # A change is 55 of 255 levels in R, G or B, or 0.10 of relative luminance. A flash is two opposing
    # changes, so seven changes in under a second may be more than three flashes and count as such.
    "flashDeltaMin": 55, "flashLuminanceMin": 0.10, "flashWindowSeconds": 1.0, "flashGridMax": 24,
    "strobeTransitionsMin": 7, "strobeAreaMin": 0.6, "partialFlickerAreaMin": 0.25,
    "briefTransitionsMin": 5, "briefFlickerAreaMin": 0.6, "slowChangeSeconds": 1 / 6,
    "contactContrastGainMin": 0.02, "motionMin": 0.01,
    "subjectDeltaMax": 48, "subjectRetentionMin": 0.35,
    "edgeContrastCap": 24, "edgeSupportMin": 8, "edgeContrastMin": 6, "subjectClearMin": 0.6,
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


def block_means(plane, width, spans_x, spans_y, table=range(256)):
    """Mean of each grid block, row by row, after looking every level up in the table."""
    means = []
    for top, bottom in spans_y:
        rows = [plane[y * width:(y + 1) * width] for y in range(top, bottom)]
        for left, right in spans_x:
            total = sum(map(table.__getitem__, b"".join([row[left:right] for row in rows])))
            means.append(total / ((right - left) * (bottom - top)))
    return means


# Linear light, 0 to 1, for each sRGB byte. Not rounded: a change just over the limit must stay over it.
LINEAR = tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4
               for v in (level / 255 for level in range(256)))


class FlickerMeter:
    """Count opposing changes in brightness or colour, per grid block and for the frame as a whole.

    A block follows R, G, B and relative luminance. A track changes once it has moved a full step from
    its last turning level, however many samples that takes, so ramps and frame rates do not matter.
    Tracks that move together, or go on moving the same way, are one change. The frame changes when
    enough blocks change at the same moment, whichever way each one goes.

    A lead-in is a change with nothing before it for a second, such as a sky that dims before a strike.
    If it is a ramp and not a jump, it does not turn the three flashes after it into four.
    """
    def __init__(self, width, height):
        t, grid = THRESHOLDS, THRESHOLDS["flashGridMax"]
        spans = [[(i * size // n, (i + 1) * size // n) for i in range(n)]
                 for size, n in ((width, min(width, grid)), (height, min(height, grid)))]
        self.width, (self.spans_x, self.spans_y) = width, spans
        self.weights = [(right - left) * (bottom - top) / (width * height)
                        for top, bottom in self.spans_y for left, right in self.spans_x]
        # Changes per block and for the frame: [time, was it slow, area, {block: its lead-in or None}].
        # One more than the limit is kept, to see what follows a lead-in and three flashes.
        self.history = [deque(maxlen=t["strobeTransitionsMin"] + 1) for _ in self.weights]
        self.signs = [{} for _ in self.weights]  # tracks in each block's latest change, and their direction
        self.frame = deque(maxlen=t["strobeTransitionsMin"] + 1)
        self.together, self.pool = {}, []  # blocks in the latest frame change; changes not yet in one
        self.leads, self.ramps = [None for _ in self.weights], []  # latest lead-in per block; those still moving
        self.low = self.pixels = None
        self.live, self.peaks, self.episodes = {}, {}, []

    def levels(self, pixels, channels):
        planes = [pixels[c::channels] for c in range(3 if channels >= 3 else 1)]
        rgb = [block_means(plane, self.width, self.spans_x, self.spans_y) for plane in planes]
        light = [block_means(plane, self.width, self.spans_x, self.spans_y, LINEAR) for plane in planes]
        if len(planes) == 1:
            rgb, light = rgb * 3, light * 3
        # Scaled so that one step means the same on every track.
        scale = THRESHOLDS["flashDeltaMin"] / THRESHOLDS["flashLuminanceMin"]
        luminance = [scale * (0.2126 * r + 0.7152 * g + 0.0722 * b) for r, g, b in zip(*light)]
        return [*luminance, *rgb[0], *rgb[1], *rgb[2]]

    def add(self, at, pixels, channels):
        if pixels != self.pixels:  # held frames repeat exactly
            self.pixels, self.current = pixels, self.levels(pixels, channels)
        levels, step = self.current, THRESHOLDS["flashDeltaMin"]
        if self.low is None:
            self.low, self.high, self.direction = levels[:], levels[:], [0] * len(levels)
            self.left_low, self.left_high = [at] * len(levels), [at] * len(levels)
            self.last_low, self.last_high, self.before = [at] * len(levels), [at] * len(levels), levels
            return
        low, high, direction, fresh = self.low, self.high, self.direction, []
        for i, level in enumerate(levels):
            if direction[i] <= 0 and level - low[i] >= step:
                sign, since, turned, origin = 1, self.left_low[i], self.last_low[i], low[i]
            elif direction[i] >= 0 and high[i] - level >= step:
                sign, since, turned, origin = -1, self.left_high[i], self.last_high[i], high[i]
            else:
                # A change starts at the last sample near the turning level; noise there is not a start.
                # Apart from that, last_low and last_high keep when the level last turned within that margin.
                low[i], high[i] = min(low[i], level), max(high[i], level)
                if level <= low[i] + step / 5:
                    self.left_low[i] = at
                    if level <= self.before[i]:
                        self.last_low[i] = at
                if level >= high[i] - step / 5:
                    self.left_high[i] = at
                    if level >= self.before[i]:
                        self.last_high[i] = at
                continue
            direction[i] = sign
            low[i] = high[i] = level
            self.left_low[i] = self.left_high[i] = self.last_low[i] = self.last_high[i] = at
            self.change(at, since, turned, origin, i, sign, fresh)
        self.before = levels
        for lead in self.ramps:
            if (levels[lead["track"]] - lead["level"]) * lead["sign"] > step / 5:
                lead.update(level=levels[lead["track"]], end=at)
        self.ramps = [lead for lead in self.ramps if direction[lead["track"]] == lead["sign"]]
        if fresh:
            self.frame_change(at, fresh)
        n = THRESHOLDS["briefTransitionsMin"]
        since = at - THRESHOLDS["flashWindowSeconds"] + TIME_TOLERANCE
        self.flag("strobing", at, self.strobes(self.frame, since, THRESHOLDS["strobeAreaMin"] - 1e-9), "strobeAreaMin")
        self.flag("partial-flicker", at, sum(
            self.strobes(rows, since, weight) for weight, rows in zip(self.weights, self.history)), "partialFlickerAreaMin")
        self.flag("brief-flicker", at, sum(
            weight for weight, rows in zip(self.weights, self.history)
            if len(rows) >= n and rows[-n][0] > since), "briefFlickerAreaMin")

    def change(self, at, since, turned, origin, i, sign, fresh):
        track, block = divmod(i, len(self.weights))
        rows, signs, lead = self.history[block], self.signs[block], self.leads[block]
        if lead and lead["sign"] == sign and (lead["origins"].get(track, origin) - origin) * sign >= THRESHOLDS["flashDeltaMin"]:
            lead["passed"] = True  # a flash went well past the level the lead-in came from
        opposes = signs.get(track) == -sign or (track not in signs and sign not in signs.values())
        if rows and (since < rows[-1][0] or not opposes):
            signs.setdefault(track, sign)  # the same event, seen by one more track
            if lead and lead is rows[-1][3][block] and lead["sign"] == sign:
                lead["origins"].setdefault(track, origin)
                lead["start"] = max(lead["start"], since)  # a jump on any track is a jump
            return
        self.signs[block] = {track: sign}
        first = not rows or at - rows[-1][0] >= THRESHOLDS["flashWindowSeconds"] - TIME_TOLERANCE
        if first:
            # The margin for noise hides up to a fifth of a step: give that time back, to the real turn at most.
            slow = self.slow(at - max(turned, since - (at - since) / 4))
            self.leads[block] = {"track": i, "sign": sign, "origins": {track: origin}, "slow": slow, "passed": False,
                                 "start": since, "end": at, "level": self.current[i]}
            self.ramps.append(self.leads[block])
        lead = self.leads[block] if first else None
        rows.append([at, self.slow(at - since), self.weights[block], {block: lead}])
        fresh.append((since, block, lead))

    @staticmethod
    def slow(seconds):
        return seconds > THRESHOLDS["slowChangeSeconds"] + TIME_TOLERANCE

    def frame_change(self, at, fresh):
        """Add a frame change if enough blocks were changing at one common moment."""
        near = MAX_SAMPLE_GAP - TIME_TOLERANCE  # one 24 Hz sample: the same event at any capture rate
        for since, block, lead in fresh:
            if self.frame and block not in self.together and (
                    since < self.frame[-1][0] or at - self.frame[-1][0] <= near):
                self.together[block] = lead  # a late part of the previous frame change
                self.frame[-1][2] += self.weights[block]
            else:
                self.pool.append((min(since, at - near), at, block, lead))
        self.pool = [row for row in self.pool if row[1] > at - THRESHOLDS["flashWindowSeconds"]]
        earliest = min((row[0] for row in self.pool if row[1] == at), default=at)
        for moment in {row[0] for row in self.pool if row[0] >= earliest}:
            blocks = {block: lead for start, end, block, lead in self.pool if start <= moment < end}
            area = sum(self.weights[block] for block in blocks)
            if area >= THRESHOLDS["strobeAreaMin"] - 1e-9:
                self.frame.append([at, self.slow(at - moment), area, blocks])
                self.together, self.pool = blocks, []
                return

    def strobes(self, rows, since, minimum):
        """The area that made more than three flashes since then, or 0.

        Seven changes in under a second count as that, without waiting for an eighth. A slow lead-in or
        recovery is not a part of them. Neither is a quicker ramp as lead-in before exactly three flashes.
        If one more change follows within a second, there were four. Only a slow recovery may follow, and
        only if the flashes went well past the level the ramp came from; otherwise it is a flash fading.
        """
        n = THRESHOLDS["strobeTransitionsMin"]
        if len(rows) < n:
            return 0

        def area(run, after=None):
            if run[0][1] or run[-1][1]:
                return 0
            counted = sum(self.weights[block] for block, lead in run[0][3].items() if not (lead and (lead["slow"] or (
                lead["end"] - lead["start"] > MAX_SAMPLE_GAP + TIME_TOLERANCE and (after is None or after[1] and lead["passed"])))))
            return min(counted, *(row[2] for row in run))

        rows = list(rows)
        found = area(rows[-n:]) if rows[-n][0] > since else 0
        window = THRESHOLDS["flashWindowSeconds"] - TIME_TOLERANCE
        if (len(rows) > n and rows[-1][0] > since and rows[-1][0] - rows[-2][0] < window
                and rows[-2][0] - rows[0][0] < window and area(rows[:n]) < minimum):
            found = max(found, area(rows[:n], rows[n]))
        return found

    def flag(self, kind, at, area, minimum):
        self.peaks[kind] = max(self.peaks.get(kind, 0), area)
        if area < THRESHOLDS[minimum] - 1e-9:
            self.live[kind] = None
            return
        episode = self.live.get(kind)
        if episode is None:
            episode = self.live[kind] = {"kind": kind, "start": at, "at": at, "area": area}
            self.episodes.append(episode)
        episode["end"] = at
        if area > episode["area"] + 1e-9:
            episode.update(at=at, area=area)

    def flags(self):
        strobes = [row for row in self.episodes if row["kind"] == "strobing"]
        for row in self.episodes:
            if row in strobes or not any(row["start"] <= s["end"] and s["start"] <= row["end"] for s in strobes):
                yield row["kind"], row["at"], row["area"]

    def summary(self):
        return {"grid": [len(self.spans_x), len(self.spans_y)],
                "peakAreaThreeFlashesPerSecond": round(self.peaks.get("brief-flicker", 0), 6),
                "peakAreaOverThreeFlashesPerSecond": round(self.peaks.get("partial-flicker", 0), 6),
                "peakAreaOverThreeFlashesTogether": round(self.peaks.get("strobing", 0), 6)}


def one_line(points, limit) -> bool:
    """Do all these points lie along one straight line, no wider than limit?"""
    count = len(points)
    if not count:
        return False
    mx, my = (sum(axis) / count for axis in zip(*points))
    xx = sum((x - mx) ** 2 for x, _ in points) / count
    yy = sum((y - my) ** 2 for _, y in points) / count
    xy = sum((x - mx) * (y - my) for x, y in points) / count
    return max(0, (xx + yy) / 2 - math.hypot((xx - yy) / 2, xy)) <= limit ** 2


def weapon_visibility(actual, channels, clean, clean_channels, mask, width, height) -> dict:
    """Compare contrast across the mask edge with contrast inside the weapon, FX-on and FX-off.

    Texture drawn over a buried weapon is as busy inside the mask as across its edge, so the edge
    excess stays near zero. For a weapon whose own detail rivals its outline, the match between
    its FX-on and FX-off detail is used instead when it is higher. Contrast is the largest R, G or
    B difference, capped so a few bright bolts cannot stand in for the whole outline.

    These numbers only point the reader at a contact frame worth a second look. They cannot prove
    that a weapon is visible: any straight edge or glow in the right place adds contrast.
    """
    cap = THRESHOLDS["edgeContrastCap"]
    lag = max(1, round(min(width, height) / 130))
    fx, base = rgb_channels(actual, channels), rgb_channels(clean, clean_channels)
    sums = {True: [0] * 3, False: [0] * 3}  # across the edge / inside: pairs, FX-on and FX-off contrast
    cross = square = 0
    seen_on, seen_off = [], []  # where the outline still shows contrast, FX-on and FX-off

    def contrast(planes, a, b):
        return min(cap, max(abs(plane[a] - plane[b]) for plane in planes))

    for y in range(height):
        start = y * width
        for step, stop in ((lag, start + width - lag), (lag * width, start + width if y + lag < height else start)):
            for a in range(start, stop):
                b = a + step
                if mask[a] or mask[b]:
                    on, off = contrast(fx, a, b), contrast(base, a, b)
                    edge = mask[a] != mask[b]
                    if edge:
                        point = (a % width + b % width, a // width + b // width)
                        if on >= THRESHOLDS["edgeSupportMin"]:
                            seen_on.append(point)
                        if off >= THRESHOLDS["edgeSupportMin"]:
                            seen_off.append(point)
                    row = sums[edge]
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
    # Points are doubled midpoints, hence twice the lag. A blade that is itself one line is no surprise.
    straight = one_line(seen_on, 2 * lag) and not one_line(seen_off, 2 * lag)
    return {"subjectVisibility": round(score, 6), "edgeContrast": round(edge_on / edges, 3),
            "cleanEdgeContrast": round(edge_off / edges, 3), "edgeOnOneLine": straight}


def rgb_tile(pixels: bytearray, channels: int, width: int, box, tw: int, th: int) -> bytes:
    """Copy the box (left, top, right, bottom) at tw by th pixels."""
    left, top, right, bottom = box
    tile = bytearray()
    for y in range(th):
        row = (top + y * (bottom - top) // th) * width + left
        for x in range(tw):
            i = (row + x * (right - left) // tw) * channels
            tile.extend(pixels[i:i + 3] if channels >= 3 else bytes((pixels[i],)) * 3)
    return bytes(tile)


def weapon_box(mask: bytes, width: int, height: int) -> list[int]:
    """The weapon's bounds in the mask, with a margin of a fifth of its longer side."""
    rows = [y for y in range(height) if 255 in mask[y * width:(y + 1) * width]]
    columns = [x for x in range(width) if 255 in mask[x::width]]
    margin = 2 + max(rows[-1] - rows[0], columns[-1] - columns[0]) // 5
    return [max(0, columns[0] - margin), max(0, rows[0] - margin),
            min(width, columns[-1] + 1 + margin), min(height, rows[-1] + 1 + margin)]


def contact_sheet(tiles: list[bytes], width: int, height: int, crop) -> bytes:
    """Six frames in two rows, then the weapon at contact enlarged: FX-off on the left, beauty on the right."""
    gap = 4
    across = 3 * width + gap * 2
    box, looks = crop
    scale = min((across - gap) / 2 / (box[2] - box[0]), across / (box[3] - box[1]))
    cw, ch = (max(1, int((box[i + 2] - box[i]) * scale)) for i in (0, 1))
    down = 2 * (height + gap) + ch
    pixels = bytearray(b"\x18" * (across * down * 3))

    def paste(tile, stride, left, top):
        for y in range(len(tile) // stride):
            start = ((top + y) * across + left) * 3
            pixels[start:start + stride] = tile[y * stride:(y + 1) * stride]

    for index, tile in enumerate(tiles):
        paste(tile, width * 3, index % 3 * (width + gap), index // 3 * (height + gap))
    for side, look in enumerate(looks):
        paste(rgb_tile(*look, box, cw, ch), cw * 3, side * (across + gap) // 2, 2 * (height + gap))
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
    last_key_luma = size = flicker = crop = None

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
        flicker.add(at, pixels, channels)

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
        signs = [sign for sign, unclear in (
            ("few-pixels-kept", metric["subjectRetention"] < t["subjectRetentionMin"]),
            ("low-visibility", metric["subjectVisibility"] < t["subjectClearMin"]),
            ("low-contrast", metric["edgeContrast"] < t["edgeContrastMin"]),
            ("one-straight-edge", metric["edgeOnOneLine"])) if unclear]
        if signs:
            flag("subject-obscured", at, metric["subjectRetention"], label)
            flags[-1].update(visibility=metric["subjectVisibility"], signs=signs)
        if label == "contact":
            metric["sheetCrop"] = weapon_box(mask_luma, width, height)
            crop = metric["sheetCrop"], ((clean, clean_channels, width), (pixels, channels, width))
        if label == "end":
            metric["residue"] = residue_fraction(pixels, channels, clean, clean_channels, t["residueDeltaMin"], count)
            if metric["residue"] > t["residueFractionMax"]:
                flag("end-residue", at, metric["residue"], label)
        tiles.append(rgb_tile(pixels, channels, width, (0, 0, width, height), tw, th))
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
    return result, contact_sheet(tiles, tw, th, crop)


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


def reason_for(flag: dict, reasons: dict):
    """The reason that covers this flag, or None if it still blocks."""
    reason = reasons.get(flag["code"])
    if isinstance(reason, dict):
        reason = reason.get(flag.get("where"))
    return reason if flag["code"] in REVIEWABLE_FLAGS else None


def reason_problems(flags: list[dict], reasons, seen: set) -> list[str]:
    if not isinstance(reasons, dict):
        return ["acceptedFlags: expected an object keyed by flag code"]
    problems = []
    for code, value in reasons.items():
        places = [flag.get("where") for flag in flags if flag["code"] == code and code in REVIEWABLE_FLAGS]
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


def contact_problems(answer, decision) -> list[str]:
    """Only a person or model who looked can say that the weapon is visible; insist on that answer."""
    if (not isinstance(answer, dict) or answer.keys() != {"visible", "where", "evidence"}
            or type(answer["visible"]) is not bool):
        return ['weaponAtContact: look at the enlarged contact crop, then write '
                '{"visible": true or false, "where": "...", "evidence": "..."}']
    problems = []
    if not text(answer["where"]) or not any(char.isalnum() for char in answer["where"]):
        problems.append("weaponAtContact.where: say where in the crop the weapon is, or should be")
    if not meaningful_words(answer["evidence"]):
        problems.append("weaponAtContact.evidence: note is too short or only filler")
    if decision == "pass" and not answer["visible"]:
        problems.append("weaponAtContact: a weapon that is not visible at contact cannot pass; choose refine")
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
    answer = record.get("weaponAtContact")
    contact = contact_problems(answer, record.get("decision"))
    problems += contact
    seen = set() if contact else {meaningful_words(answer["evidence"])}
    problems += reason_problems(result["flags"], record.get("acceptedFlags", {}), seen)
    if problems:
        return {"status": "incomplete", "problems": problems}
    return {**record, "status": record["decision"]}


def verdict(report: dict, visual: dict) -> dict:
    """What the measured flags and a checked visual record add up to."""
    accepted = visual.get("acceptedFlags", {}) if visual["status"] == "pass" else {}
    blockers = sum(reason_for(flag, accepted) is None for flag in report["flags"])
    passed = visual["status"] == "pass" and not blockers
    return {"status": "pass" if passed else "blocked", "acceptedFlags": accepted, "blockers": blockers}


def measurement_sha(report: dict, sheet: bytes) -> str:
    # Detect stale or edited files; this is a local checksum, not a signature.
    return hashlib.sha256(json_bytes([METRIC_VERSION, report, hashlib.sha256(sheet).hexdigest()])).hexdigest()


def split_report(report: dict) -> tuple[dict, str | None]:
    """Separate the measured part of a saved report from its checksum and review fields."""
    measured = {key: value for key, value in report.items()
                if key not in ("measurementSha256", "acceptedFlags", "visual", "status", "blockers", "contactSheet")}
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
    report.update(verdict(report, visual), visual=visual,
                  contactSheet=str(args.sheet.resolve()), measurementSha256=checksum)
    write_json(args.out, report)
    reuse_note = " (measurements reused)" if cached is not None else ""
    print(f"{report['status']}: {len(report['flags'])} measured flags, {report['blockers']} blocking; "
          f"visual review {visual['status']}{reuse_note}")
    for problem in visual.get("problems", ()):
        print(f"visual review: {problem}")
    return 0 if report["status"] == "pass" else 1


if __name__ == "__main__":
    use_utf8_output()
    raise SystemExit(run(main))
