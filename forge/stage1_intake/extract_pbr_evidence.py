#!/usr/bin/env python3
"""Extract reference-derived PBR map evidence from an object image.

This is not photogrammetry and it does not claim exact inverse rendering from a
single image. It extracts pixel evidence that is useful for procedural PBR:
albedo palette, de-lit albedo, roughness estimate, height, normal, and AO maps.
If the estimated confidence is below the requested target, the script exits
non-zero and refuses to patch the sculpt spec unless --allow-low-confidence is
passed.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from collections import Counter
from collections.abc import Iterator
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "_shared"))
from artifact_names import safe_file_part  # noqa: E402
from jpeg import UnsupportedJpeg, decode_jpeg, is_jpeg  # noqa: E402
from console import use_utf8_output  # noqa: E402


PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

# A background mask that dropped more than this share of the picture always says so.
NOTABLE_DISCARD = 0.1
# Where a doubtful mask stops the evidence from passing. A whole image is only warned about: a small subject
# on a plain backdrop looks the same as a crop that lost its colour, and stopping it refused many right ones.
MASK_DOUBT_STOPS = {"region"}
# Below the default 0.70 target: evidence that may be the background's leftovers must not pass alone.
AMBIGUOUS_MASK_CONFIDENCE_CAP = 0.6
TINY_COVERAGE = 0.035
# With more transparent pixels than this, transparency and not the corner colour says what is background.
CUT_OUT_SHARE = 0.03
# A mask under TINY_COVERAGE is given up and everything is measured. One connected mark of at least this share
# of the picture (and this many pixels) may have been the subject; less is grain or dust.
SMALL_SUBJECT_SHARE = 0.0005
SMALL_SUBJECT_PIXELS = 9


def slugify(value: str) -> str:
    parts: list[str] = []
    last_dash = False
    for char in value.strip().lower():
        if char.isalnum():
            parts.append(char)
            last_dash = False
        elif not last_dash:
            parts.append("-")
            last_dash = True
    return safe_file_part("".join(parts).strip("-") or "material")


def clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(maximum, value))


def clamp01(value: float) -> float:
    return clamp(value, 0.0, 1.0)


def srgb_luma(rgb: tuple[int, int, int]) -> float:
    red, green, blue = rgb
    return (0.2126 * red + 0.7152 * green + 0.0722 * blue) / 255.0


def color_distance(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    return math.sqrt(sum((a[index] - b[index]) ** 2 for index in range(3)))


def saturation(rgb: tuple[int, int, int]) -> float:
    high = max(rgb)
    low = min(rgb)
    return 0.0 if high <= 0 else (high - low) / high


def percentile(values: list[float], fraction: float, fallback: float = 0.0) -> float:
    if not values:
        return fallback
    ordered = sorted(values)
    index = int(round(clamp01(fraction) * (len(ordered) - 1)))
    return ordered[index]


def median_color(samples: list[tuple[int, int, int]]) -> tuple[int, int, int]:
    if not samples:
        return (255, 255, 255)
    return tuple(
        int(percentile([float(sample[channel]) for sample in samples], 0.5))
        for channel in range(3)
    )  # type: ignore[return-value]


def read_png(path: Path) -> tuple[int, int, list[tuple[int, int, int, int]]]:
    data = path.read_bytes()
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError("not a PNG file")
    cursor = len(PNG_SIGNATURE)
    width = height = bit_depth = color_type = None
    idat = bytearray()
    interlace = 0
    while cursor + 8 <= len(data):
        length = struct.unpack(">I", data[cursor : cursor + 4])[0]
        chunk_type = data[cursor + 4 : cursor + 8]
        chunk_data = data[cursor + 8 : cursor + 8 + length]
        cursor += 12 + length
        if chunk_type == b"IHDR":
            width, height, bit_depth, color_type, _, _, interlace = struct.unpack(">IIBBBBB", chunk_data)
        elif chunk_type == b"IDAT":
            idat.extend(chunk_data)
        elif chunk_type == b"IEND":
            break
    if width is None or height is None or bit_depth != 8 or interlace != 0:
        raise ValueError("unsupported PNG; expected 8-bit non-interlaced image")
    channels_by_type = {0: 1, 2: 3, 4: 2, 6: 4}
    if color_type not in channels_by_type:
        raise ValueError("unsupported PNG color type; convert to RGB/RGBA first")
    channels = channels_by_type[color_type]
    row_bytes = width * channels
    raw = zlib.decompress(bytes(idat))
    rows: list[bytearray] = []
    offset = 0
    previous = bytearray(row_bytes)
    for _ in range(height):
        filter_type = raw[offset]
        offset += 1
        row = bytearray(raw[offset : offset + row_bytes])
        offset += row_bytes
        for index in range(row_bytes):
            left = row[index - channels] if index >= channels else 0
            up = previous[index]
            up_left = previous[index - channels] if index >= channels else 0
            if filter_type == 1:
                row[index] = (row[index] + left) & 0xFF
            elif filter_type == 2:
                row[index] = (row[index] + up) & 0xFF
            elif filter_type == 3:
                row[index] = (row[index] + ((left + up) // 2)) & 0xFF
            elif filter_type == 4:
                predictor = paeth_predictor(left, up, up_left)
                row[index] = (row[index] + predictor) & 0xFF
            elif filter_type != 0:
                raise ValueError(f"unsupported PNG filter {filter_type}")
        rows.append(row)
        previous = row
    pixels: list[tuple[int, int, int, int]] = []
    for row in rows:
        for x in range(width):
            base = x * channels
            if color_type == 0:
                gray = row[base]
                pixels.append((gray, gray, gray, 255))
            elif color_type == 2:
                pixels.append((row[base], row[base + 1], row[base + 2], 255))
            elif color_type == 4:
                gray = row[base]
                pixels.append((gray, gray, gray, row[base + 1]))
            elif color_type == 6:
                pixels.append((row[base], row[base + 1], row[base + 2], row[base + 3]))
    return width, height, pixels


def paeth_predictor(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def write_png_rgb(path: Path, width: int, height: int, rgb: bytes) -> None:
    if len(rgb) != width * height * 3:
        raise ValueError("RGB payload has the wrong size")
    path.parent.mkdir(parents=True, exist_ok=True)

    def chunk(kind: bytes, payload: bytes) -> bytes:
        checksum = zlib.crc32(kind)
        checksum = zlib.crc32(payload, checksum) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", checksum)

    scanlines = bytearray()
    stride = width * 3
    for y in range(height):
        scanlines.append(0)
        scanlines.extend(rgb[y * stride : (y + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    path.write_bytes(
        PNG_SIGNATURE
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(bytes(scanlines), level=6))
        + chunk(b"IEND", b"")
    )


def load_image(path: Path) -> tuple[int, int, list[tuple[int, int, int, int]], list[str]]:
    warnings: list[str] = []
    try:
        return (*read_png(path), warnings)
    except Exception as direct_error:
        jpeg_bytes = path.read_bytes()
        if is_jpeg(jpeg_bytes):
            try:
                return (*decode_jpeg(jpeg_bytes), warnings)
            except UnsupportedJpeg as unsupported:
                warnings.append(f"{path.name} needs an external converter: {unsupported}")
        sips = shutil.which("sips")
        if not sips:
            raise ValueError(
                f"could not decode {path.name} as PNG and macOS sips is unavailable: {direct_error}"
            ) from direct_error
        with tempfile.TemporaryDirectory() as tmpdir:
            converted = Path(tmpdir) / "converted.png"
            command = [sips, "-s", "format", "png", str(path), "--out", str(converted)]
            result = subprocess.run(command, capture_output=True, text=True, check=False)
            if result.returncode != 0:
                raise ValueError(result.stderr.strip() or result.stdout.strip() or "sips conversion failed")
            warnings.append("source image was converted to PNG with macOS sips before pixel extraction")
            width, height, pixels = read_png(converted)
            return width, height, pixels, warnings


def sample_corner_background(
    width: int,
    height: int,
    pixels: list[tuple[int, int, int, int]],
) -> tuple[tuple[int, int, int], float]:
    radius = max(3, min(width, height) // 40)
    samples: list[tuple[int, int, int]] = []
    corner_ranges = [
        (0, radius, 0, radius),
        (width - radius, width, 0, radius),
        (0, radius, height - radius, height),
        (width - radius, width, height - radius, height),
    ]
    for x0, x1, y0, y1 in corner_ranges:
        for y in range(max(0, y0), min(height, y1)):
            for x in range(max(0, x0), min(width, x1)):
                red, green, blue, alpha = pixels[y * width + x]
                if alpha > 16:
                    samples.append((red, green, blue))
    background = median_color(samples)
    noise = percentile([color_distance(sample, background) for sample in samples], 0.75, 0.0)
    return background, noise


def outline_rings(width: int, height: int, kept: list[bool]) -> Iterator[tuple[list[int], bytearray]]:
    """The outer outline of what is kept, then the outline one pixel further in, and so on.

    With each ring comes a marker for every pixel: 1 on the ring and outside it, 0 inside.
    """
    seen = bytearray(len(kept))

    def reach(index: int, found: list[int]) -> None:
        x = index % width
        for near, exists in (
            (index - width, index >= width), (index + width, index + width < len(kept)),
            (index - 1, x > 0), (index + 1, x < width - 1),
        ):
            if exists and not seen[near]:
                seen[near] = 1
                found.append(near)

    last_row = (height - 1) * width
    front = list({*range(width), *range(last_row, last_row + width), *range(0, last_row, width), *range(width - 1, last_row, width)})
    for index in front:
        seen[index] = 1
    while front:
        ring = []
        while front:
            index = front.pop()
            if kept[index]:
                ring.append(index)
            else:
                reach(index, front)
        if ring:
            yield ring, seen
        for index in ring:
            reach(index, front)


def background_threshold(background_noise: float) -> float:
    return max(24.0, background_noise * 2.4)


def visible(pixels: list[tuple[int, int, int, int]]) -> list[bool]:
    return [pixel[3] > 24 for pixel in pixels]


def solid(pixels: list[tuple[int, int, int, int]]) -> list[bool]:
    return [pixel[3] >= 245 for pixel in pixels]


def transparent_share(pixels: list[tuple[int, int, int, int]]) -> float:
    return sum(1 for pixel in pixels if pixel[3] < 245) / max(1, len(pixels))


def largest_mark(width: int, mask: list[bool]) -> int:
    """Pixels in the largest connected mark of a mask, diagonal neighbours included."""
    left = {index for index, keep in enumerate(mask) if keep}
    largest = 0
    while left:
        stack = [left.pop()]
        size = 0
        while stack:
            index = stack.pop()
            size += 1
            x = index % width
            for row in (index - width, index, index + width):
                for near in range(row - (x > 0), row + (x < width - 1) + 1):
                    if near in left:
                        left.remove(near)
                        stack.append(near)
        largest = max(largest, size)
    return largest


def without_margin(width: int, height: int, mask: list[bool]) -> list[bool]:
    """The mask less the lines along each side that it fills, up to a tenth: they are a margin of a tight box."""
    def depth(lines: list[list[bool]]) -> int:
        limit = int(NOTABLE_DISCARD * len(lines))
        return next((count for count, line in enumerate(lines[:limit]) if sum(line) < 0.9 * len(line)), limit)

    rows = [mask[y * width : (y + 1) * width] for y in range(height)]
    columns = [mask[x::width] for x in range(width)]
    top, bottom, left, right = depth(rows), depth(rows[::-1]), depth(columns), depth(columns[::-1])
    return [
        keep and left <= index % width < width - right and top <= index // width < height - bottom
        for index, keep in enumerate(mask)
    ]


def may_be_a_subject(mark: int, total: int) -> bool:
    return mark >= max(SMALL_SUBJECT_PIXELS, SMALL_SUBJECT_SHARE * total)


def build_foreground_mask(
    width: int,
    height: int,
    pixels: list[tuple[int, int, int, int]],
    interior_crop: bool = False,
    region: bool = False,
) -> tuple[list[bool], dict[str, Any], list[str]]:
    """Separate the subject from its background.

    An opaque image is masked by distance from its corner colour, which assumes the corners show
    background. A crop taken from inside a material has none: its corners ARE the material, so that
    test discards the material and keeps the creases and stains. Pass `interior_crop` for such an
    image; every opaque pixel is then material.

    A `region` can hold a backdrop and see-through pixels at once, such as a picture with rounded corners.
    See-through pixels then count as black background beside the corner test, and are never material.
    """
    warnings: list[str] = []
    transparent_fraction = transparent_share(pixels)
    by_alpha = interior_crop or (transparent_fraction > CUT_OUT_SHARE and not region)
    seen = visible(pixels)
    if region and not by_alpha and transparent_fraction:
        pixels = [(*pixel[:3], 255) if pixel[3] >= 16 else (0, 0, 0, 255) for pixel in pixels]
    background, background_noise = sample_corner_background(width, height, pixels)
    threshold = background_threshold(background_noise)
    mask: list[bool] = []
    if by_alpha:
        for red, green, blue, alpha in pixels:
            mask.append(alpha > 24)
    else:
        for red, green, blue, alpha in pixels:
            rgb = (red, green, blue)
            distance = color_distance(rgb, background)
            sat = saturation(rgb)
            luma = srgb_luma(rgb)
            mask.append(alpha > 16 and (distance > threshold or (sat > 0.16 and luma < 0.94)))
    if region:
        mask = [keep and shown for keep, shown in zip(mask, seen)]
    mode = "interior-crop" if interior_crop else ("alpha" if by_alpha else "corner-background")
    coverage = sum(1 for value in mask if value) / max(1, len(mask))
    small_subject = 0.0
    if coverage < TINY_COVERAGE:
        if mode == "corner-background":
            mark = largest_mark(width, without_margin(width, height, mask))
            if may_be_a_subject(mark, len(mask)):
                small_subject = mark / len(mask)
        warnings.append("foreground mask is tiny; material extraction is likely unreliable")
        mask = seen if region else [pixel[3] > 16 for pixel in pixels]
        coverage = sum(1 for value in mask if value) / max(1, len(mask))
    if coverage > 0.9 and not interior_crop:
        warnings.append("image is not clearly isolated from background; using most pixels as material evidence")
    return (
        mask,
        {
            "backgroundColor": rgb_to_hex(background),
            "backgroundNoise": round(background_noise, 3),
            "transparentPixelFraction": round(transparent_fraction, 4),
            "foregroundCoverage": round(coverage, 4),
            "smallSubjectShare": round(small_subject, 6),
            "mode": mode,
        },
        warnings,
    )


def discarded_the_dominant_colour(
    pixels: list[tuple[int, int, int, int]], diagnostics: dict[str, Any]
) -> bool:
    """The signature of the corner test running on an image that has no background.

    A small subject on a plain backdrop looks the same from here, and a crop that lost its colour but
    kept over half its pixels does not show it. `review_mask` states what was dropped in every case.
    """
    background = hex_to_rgb(diagnostics["backgroundColor"])
    if diagnostics["foregroundCoverage"] > 0.5:
        return False
    return color_distance(mean_color(pixels), background) <= background_threshold(diagnostics["backgroundNoise"])  # type: ignore[arg-type]


def mean_color(pixels: list[tuple[int, int, int, int]]) -> tuple[float, float, float]:
    count = max(1, len(pixels))
    return tuple(sum(pixel[channel] for pixel in pixels) / count for channel in range(3))  # type: ignore[return-value]


def even_edge_colour(width: int, height: int, pixels: list[tuple[int, int, int, int]]) -> str | None:
    """The colour that runs round at least 90% of the edge when the middle is clearly another one, else None.

    A backdrop looks like this. So does a plain panel with one large mark in its middle, so the answer
    is worth a line to the reader and nothing more. A backdrop with a strong gradient is not noticed.
    """
    edge = [p[:3] for p in pixels[:width] + pixels[-width:] + pixels[::width] + pixels[width - 1 :: width]]
    colour = median_color(edge)
    if sum(color_distance(p, colour) <= 24.0 for p in edge) < 0.9 * len(edge):
        return None
    middle = median_color([
        pixels[y * width + x][:3]
        for y in range(height * 2 // 5, height * 3 // 5 + 1)
        for x in range(width * 2 // 5, width * 3 // 5 + 1)
    ])
    return rgb_to_hex(colour) if color_distance(middle, colour) > 40.0 else None


def enclosing_colour(
    width: int, height: int, pixels: list[tuple[int, int, int, int]], mask: list[bool]
) -> str | None:
    """The even colour round the visible outline when a measured mark of another colour lies within, else None.

    It finds a backdrop that the mask kept: one with a colour of its own, which the mask takes for material,
    or one whose corners are see-through, so that black was taken for the background.
    """
    edge = next(([pixels[index][:3] for index in ring] for ring, _ in outline_rings(width, height, solid(pixels))), None)
    if not edge:
        return None
    colour = median_color(edge)
    distances = [color_distance(value, colour) for value in edge]
    if sum(distance <= 24.0 for distance in distances) >= 0.9 * len(edge):
        limit = 40.0
    elif 0 < transparent_share(pixels) <= CUT_OUT_SHARE:
        # Rounded corners, not a cut-out: the outline stands in for the corners, uneven or not.
        limit = background_threshold(percentile(distances, 0.75, 0.0))
    else:
        return None
    other = [keep and color_distance(pixel[:3], colour) > limit for keep, pixel in zip(mask, pixels)]
    mark = largest_mark(width, without_margin(width, height, other))
    return rgb_to_hex(colour) if may_be_a_subject(mark, len(pixels)) else None


def inside_margin(
    width: int, height: int, pixels: list[tuple[int, int, int, int]], mask: list[bool]
) -> tuple[int, int, list[tuple[int, int, int, int]]] | None:
    """The region less the thin margin all round it, or None when it has none.

    A tight box leaves an even line of backdrop round the subject. Under a tenth of what was measured has its
    colour, so it changes the result little. It ends, soft edge included, at the first ring of another colour
    that the next ring shares.
    """
    measured = sum(mask)
    if sum(keep and pixel[3] < 245 for keep, pixel in zip(mask, pixels)) > NOTABLE_DISCARD * measured:
        return None  # Beside a translucent backdrop the outline of what is solid is the subject's own.
    margin = previous = None
    passed = 0
    for depth, (ring, seen) in enumerate(outline_rings(width, height, solid(pixels))):
        edge = [pixels[index][:3] for index in ring]
        colour = median_color(edge)
        if margin is None:
            margin = colour
            if sum(color_distance(value, margin) <= 24.0 for value in edge) < 0.9 * len(edge):
                return None
            same = sum(keep and color_distance(pixel[:3], margin) <= 24.0 for keep, pixel in zip(mask, pixels))
            if same > NOTABLE_DISCARD * measured:
                return None
        elif color_distance(previous, colour) <= 12.0 and color_distance(colour, margin) > 24.0:  # type: ignore[arg-type]
            for index in ring:
                seen[index] = 0
            rest = [(0, 0, 0, 0) if out else pixel for pixel, out in zip(pixels, seen)]
            return width - 2 * depth, height - 2 * depth, [
                pixel for y in range(depth, height - depth) for pixel in rest[y * width + depth : (y + 1) * width - depth]
            ]
        previous = colour
        passed += len(ring)
        if passed > 2 * NOTABLE_DISCARD * len(pixels):
            return None
    return None


def review_mask(
    width: int,
    height: int,
    pixels: list[tuple[int, int, int, int]],
    mask: list[bool],
    diagnostics: dict[str, Any],
    scope: str = "image",
    whole: int = 0,
) -> tuple[str, bool]:
    """One line on what the mask may have got wrong ("" when there is nothing to say), and whether it is a doubt.

    The line is information. A doubt means that the material itself may be what was dropped, that hardly any
    of it is visible, or that it was too small to be told from the background and both were measured.
    `extract` decides from MASK_DOUBT_STOPS whether that stops the evidence. `scope` is "image" for a whole
    file and "region" for a manifest bbox, which is meant to show one material, so there any notable loss is
    a doubt. A region with a thin margin is judged by what lies within it, as if the box had been drawn there;
    `whole` is then the size of the region with its margins, which may take a fifth of it together.
    """
    closer = "draw a tighter bbox" if scope == "region" else "crop closer to the subject"
    # Counted again: the diagnostics hold a rounded share, which lets a region just under the limit through.
    if sum(mask) < TINY_COVERAGE * len(mask):
        return f"under {TINY_COVERAGE:.1%} of the {scope} is visible, which is little to measure; {closer}", True
    way_out = 'set "interiorCrop": true' if scope == "region" else "use --interior-crop"
    if diagnostics["mode"] == "interior-crop":
        edge = even_edge_colour(width, height, pixels) if diagnostics["transparentPixelFraction"] <= CUT_OUT_SHARE else None
        # Not "drop the mark": without it the same picture can be stopped, with the advice to set it.
        keep = 'keep "interiorCrop": true and draw the bbox' if scope == "region" else "keep --interior-crop and crop"
        return (
            f"{edge} runs round the edge of the {scope} and the middle is another colour; "
            f"if that is a backdrop, it was measured as material: {keep} fully inside the material"
        ) if edge else "", False
    share = 1.0 - diagnostics["foregroundCoverage"]
    notable = share > NOTABLE_DISCARD
    if scope == "region" and diagnostics["transparentPixelFraction"]:
        # See-through pixels, soft edges and shadows are no loss, unless over three quarters of what is visible is translucent.
        kept = [keep for keep, seen in zip(mask, visible(pixels)) if seen]
        opaque = [keep for keep, full in zip(mask, solid(pixels)) if full]
        share = 1.0 - sum(kept) / len(kept)
        measured = opaque if len(opaque) >= 0.25 * len(kept) else kept
        notable = sum(measured) < (1.0 - NOTABLE_DISCARD) * len(measured)
    if diagnostics["mode"] != "corner-background" or not notable:
        inside = inside_margin(width, height, pixels, mask) if scope == "region" else None
        whole = whole or len(pixels)
        if inside and len(inside[2]) >= (1.0 - 2 * NOTABLE_DISCARD) * whole:
            inner_mask, inner, _ = build_foreground_mask(*inside, region=True)
            note, doubt = review_mask(*inside, inner_mask, inner, scope, whole)
            return f"without its thin margin: {note}" if note else "", doubt
        if diagnostics["smallSubjectShare"]:
            colour = rgb_to_hex(tuple(round(value) for value in mean_color(pixels)))  # type: ignore[arg-type]
            return (
                f"a mark on {diagnostics['smallSubjectShare']:.2%} of the {scope} was too small to be measured alone, so everything "
                f"was, average colour {colour}; if the {scope} shows only this material, {way_out}, otherwise {closer}"
            ), True
        backdrop = enclosing_colour(width, height, pixels, mask) if scope == "region" else None
        return (
            f"{backdrop} runs round the edge of the region and a mark of another colour lies within, so one "
            f"of them may be a backdrop; if the region shows only this material, {way_out}, otherwise {closer}"
        ) if backdrop else "", bool(backdrop)
    dropped = mean_color([pixel for pixel, keep in zip(pixels, mask) if not keep and pixel[3] > 16])
    colour = rgb_to_hex(tuple(round(value) for value in dropped))  # type: ignore[arg-type]
    note = f"{share:.0%} of the {scope} was dropped as background, average colour {colour}"
    if scope == "region" or discarded_the_dominant_colour(pixels, diagnostics):
        return f"{note}; if the {scope} shows only this material, {way_out}, otherwise {closer}", True
    return f"{note}; if that is the material, {way_out}", False


def mask_bbox(width: int, height: int, mask: list[bool]) -> tuple[int, int, int, int]:
    xs: list[int] = []
    ys: list[int] = []
    for index, value in enumerate(mask):
        if value:
            ys.append(index // width)
            xs.append(index % width)
    if not xs or not ys:
        return (0, 0, width, height)
    padding = max(2, min(width, height) // 80)
    x0 = max(0, min(xs) - padding)
    y0 = max(0, min(ys) - padding)
    x1 = min(width, max(xs) + padding + 1)
    y1 = min(height, max(ys) + padding + 1)
    return (x0, y0, max(1, x1 - x0), max(1, y1 - y0))


def resample_crop(
    width: int,
    height: int,
    pixels: list[tuple[int, int, int, int]],
    mask: list[bool],
    bbox: tuple[int, int, int, int],
    size: int,
) -> tuple[list[tuple[int, int, int]], list[bool]]:
    x0, y0, crop_w, crop_h = bbox
    sampled_pixels: list[tuple[int, int, int]] = []
    sampled_mask: list[bool] = []
    for y in range(size):
        source_y = y0 + (y + 0.5) * crop_h / size
        sy = min(height - 1, max(0, int(source_y)))
        for x in range(size):
            source_x = x0 + (x + 0.5) * crop_w / size
            sx = min(width - 1, max(0, int(source_x)))
            index = sy * width + sx
            red, green, blue, alpha = pixels[index]
            sampled_pixels.append((red, green, blue))
            sampled_mask.append(mask[index] and alpha > 16)
    return sampled_pixels, sampled_mask


def representative_samples(
    pixels: list[tuple[int, int, int]],
    mask: list[bool],
    limit: int = 7000,
) -> list[tuple[int, int, int]]:
    candidates = [pixel for pixel, keep in zip(pixels, mask) if keep]
    if not candidates:
        candidates = pixels
    if len(candidates) <= limit:
        return candidates
    step = max(1, len(candidates) // limit)
    return candidates[::step][:limit]


def kmeans_palette(samples: list[tuple[int, int, int]], k: int = 5) -> list[str]:
    if not samples:
        return ["#8A7A5F"]
    ordered = sorted(samples, key=lambda rgb: (srgb_luma(rgb), rgb[0], rgb[1], rgb[2]))
    centers = [
        ordered[int((index + 0.5) * (len(ordered) - 1) / k)]
        for index in range(k)
    ]
    for _ in range(8):
        groups: list[list[tuple[int, int, int]]] = [[] for _ in centers]
        for sample in samples:
            nearest = min(range(len(centers)), key=lambda idx: color_distance(sample, centers[idx]))
            groups[nearest].append(sample)
        new_centers: list[tuple[int, int, int]] = []
        for group, center in zip(groups, centers):
            if not group:
                new_centers.append(center)
                continue
            new_centers.append(
                tuple(int(round(sum(sample[channel] for sample in group) / len(group))) for channel in range(3))
            )  # type: ignore[arg-type]
        centers = new_centers
    counts = Counter(
        min(range(len(centers)), key=lambda idx: color_distance(sample, centers[idx]))
        for sample in samples
    )
    palette = [rgb_to_hex(centers[index]) for index, _ in counts.most_common()]
    return palette[:k]


def rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(*rgb)


def blur_scalar(values: list[float], size: int, radius: int) -> list[float]:
    if radius <= 0:
        return values[:]
    horizontal = [0.0] * (size * size)
    for y in range(size):
        row_offset = y * size
        running = 0.0
        count = 0
        for x in range(-radius, size + radius):
            if 0 <= x < size:
                running += values[row_offset + x]
                count += 1
            remove = x - radius * 2 - 1
            if 0 <= remove < size:
                running -= values[row_offset + remove]
                count -= 1
            write_x = x - radius
            if 0 <= write_x < size:
                horizontal[row_offset + write_x] = running / max(1, count)
    vertical = [0.0] * (size * size)
    for x in range(size):
        running = 0.0
        count = 0
        for y in range(-radius, size + radius):
            if 0 <= y < size:
                running += horizontal[y * size + x]
                count += 1
            remove = y - radius * 2 - 1
            if 0 <= remove < size:
                running -= horizontal[remove * size + x]
                count -= 1
            write_y = y - radius
            if 0 <= write_y < size:
                vertical[write_y * size + x] = running / max(1, count)
    return vertical


def make_maps(
    pixels: list[tuple[int, int, int]],
    mask: list[bool],
    size: int,
    palette: list[str],
) -> tuple[dict[str, bytes], dict[str, Any]]:
    masked_lumas = [srgb_luma(pixel) for pixel, keep in zip(pixels, mask) if keep]
    fallback_luma = percentile(masked_lumas, 0.5, 0.55)
    fallback_color = hex_to_rgb(palette[0] if palette else "#8A7A5F")
    lumas = [srgb_luma(pixel) if keep else fallback_luma for pixel, keep in zip(pixels, mask)]
    blur_radius = max(4, min(28, size // 48))
    low_frequency = blur_scalar(lumas, size, blur_radius)
    p05 = percentile(masked_lumas, 0.05, 0.2)
    p95 = percentile(masked_lumas, 0.95, 0.8)
    value_range = max(0.08, p95 - p05)
    high_pass = [
        clamp((luma - low + value_range * 0.5) / value_range, 0.0, 1.0)
        for luma, low in zip(lumas, low_frequency)
    ]
    height = blur_scalar(high_pass, size, max(1, size // 256))
    gradient_values: list[float] = []
    for y in range(size):
        for x in range(size):
            left = height[y * size + max(0, x - 1)]
            right = height[y * size + min(size - 1, x + 1)]
            up = height[max(0, y - 1) * size + x]
            down = height[min(size - 1, y + 1) * size + x]
            gradient_values.append(math.sqrt((right - left) ** 2 + (down - up) ** 2))
    grad_p90 = percentile(gradient_values, 0.9, 0.0)
    normal_strength = clamp(10.0 + grad_p90 * 75.0, 10.0, 38.0)
    albedo = bytearray()
    roughness = bytearray()
    height_map = bytearray()
    normal = bytearray()
    ao = bytearray()
    roughness_values: list[float] = []
    for index, ((red, green, blue), keep) in enumerate(zip(pixels, mask)):
        luma = lumas[index]
        shade = clamp(low_frequency[index], 0.08, 1.0)
        scale = clamp((fallback_luma / shade) ** 0.42, 0.72, 1.35)
        if keep:
            out_r = clamp(red * scale, 0, 255)
            out_g = clamp(green * scale, 0, 255)
            out_b = clamp(blue * scale, 0, 255)
        else:
            out_r, out_g, out_b = fallback_color
        albedo.extend((round(out_r), round(out_g), round(out_b)))
        h = height[index]
        local_gradient = gradient_values[index]
        bright_highlight = max(0.0, luma - p95) / max(0.02, 1.0 - p95)
        rough = clamp01(0.68 + min(0.22, local_gradient * 2.6) + (0.5 - h) * 0.12 - bright_highlight * 0.22)
        roughness_values.append(rough)
        rough_byte = round(rough * 255)
        roughness.extend((rough_byte, rough_byte, rough_byte))
        height_byte = round(h * 255)
        height_map.extend((height_byte, height_byte, height_byte))
    for y in range(size):
        for x in range(size):
            index = y * size + x
            left = height[y * size + max(0, x - 1)]
            right = height[y * size + min(size - 1, x + 1)]
            up = height[max(0, y - 1) * size + x]
            down = height[min(size - 1, y + 1) * size + x]
            dx = (right - left) * normal_strength
            dy = (down - up) * normal_strength
            inv_len = 1.0 / math.sqrt(dx * dx + dy * dy + 1.0)
            nx = -dx * inv_len
            ny = -dy * inv_len
            nz = inv_len
            normal.extend(
                (
                    round((nx * 0.5 + 0.5) * 255),
                    round((ny * 0.5 + 0.5) * 255),
                    round((nz * 0.5 + 0.5) * 255),
                )
            )
            neighbors = (
                left
                + right
                + up
                + down
            ) * 0.25
            cavity = max(0.0, neighbors - height[index])
            ao_value = clamp01(1.0 - cavity * 8.0 - max(0.0, 0.35 - height[index]) * 0.16)
            ao_byte = round(ao_value * 255)
            ao.extend((ao_byte, ao_byte, ao_byte))
    return (
        {
            "albedo": bytes(albedo),
            "roughness": bytes(roughness),
            "height": bytes(height_map),
            "normal": bytes(normal),
            "ao": bytes(ao),
        },
        {
            "valueRange": round(value_range, 4),
            "heightP90Gradient": round(grad_p90, 5),
            "roughnessBase": round(percentile(roughness_values, 0.5, 0.72), 3),
            "roughnessVariation": round(max(0.05, percentile(roughness_values, 0.85, 0.82) - percentile(roughness_values, 0.15, 0.62)), 3),
            "normalStrength": round(normal_strength / 64.0, 3),
            "blurRadius": blur_radius,
        },
    )


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    if len(value) == 4 and value.startswith("#"):
        return tuple(int(char * 2, 16) for char in value[1:])  # type: ignore[return-value]
    if len(value) == 7 and value.startswith("#"):
        return (int(value[1:3], 16), int(value[3:5], 16), int(value[5:7], 16))
    return (138, 122, 95)


def surface_bands_from_stats(stats: dict[str, Any]) -> list[dict[str, Any]]:
    value_range = float(stats.get("valueRange", 0.4))
    detail = float(stats.get("heightP90Gradient", 0.02))
    return [
        {
            "id": "macro",
            "frequency": 2.0,
            "amplitude": round(clamp(0.28 + value_range * 0.35, 0.22, 0.52), 3),
            "role": "reference-derived broad albedo and height breakup",
        },
        {
            "id": "meso",
            "frequency": 14.0,
            "amplitude": round(clamp(0.15 + detail * 4.2, 0.12, 0.35), 3),
            "role": "reference-derived cracks, ridges, pores, grain, or leaf clusters",
        },
        {
            "id": "micro",
            "frequency": 72.0,
            "amplitude": round(clamp(0.055 + detail * 2.4, 0.045, 0.14), 3),
            "role": "reference-derived micro highlight breakup under grazing light",
        },
    ]


def estimate_confidence(
    width: int,
    height: int,
    mask_diagnostics: dict[str, Any],
    stats: dict[str, Any],
    warnings: list[str],
    single_image: bool,
) -> tuple[float, list[str]]:
    confidence_notes: list[str] = []
    min_dim = min(width, height)
    resolution_score = clamp(min_dim / 1024.0, 0.35, 1.0)
    coverage = float(mask_diagnostics.get("foregroundCoverage", 1.0))
    if 0.08 <= coverage <= 0.82 or (coverage > 0.82 and mask_diagnostics.get("mode") == "interior-crop"):
        mask_score = 1.0
    elif TINY_COVERAGE <= coverage < 0.08:
        mask_score = 0.55
        confidence_notes.append("foreground mask is very small")
    elif coverage > 0.9:
        mask_score = 0.68
        confidence_notes.append("object/background separation is weak")
    else:
        mask_score = 0.78
    value_range = float(stats.get("valueRange", 0.0))
    dynamic_score = clamp(value_range / 0.48, 0.35, 1.0)
    detail_score = clamp(float(stats.get("heightP90Gradient", 0.0)) * 52.0, 0.35, 1.0)
    warning_penalty = min(0.16, len(warnings) * 0.035)
    single_image_cap = 0.86 if single_image else 0.93
    confidence = (
        0.44
        + resolution_score * 0.14
        + mask_score * 0.14
        + dynamic_score * 0.12
        + detail_score * 0.16
        - warning_penalty
    )
    confidence = min(single_image_cap, clamp01(confidence))
    if single_image:
        confidence_notes.append("single-image inverse rendering cannot prove true physical PBR; confidence is capped")
    if dynamic_score < 0.5:
        confidence_notes.append("low value range weakens height/roughness inference")
    if detail_score < 0.5:
        confidence_notes.append("low high-frequency detail weakens normal/roughness inference")
    return round(confidence, 3), confidence_notes


def map_url(url_prefix: str, filename: str) -> str:
    if not url_prefix:
        return filename
    return url_prefix.rstrip("/") + "/" + filename


def material_patch(
    material_id: str,
    image: Path,
    out_dir: Path,
    url_prefix: str,
    size: int,
    threshold: float,
    confidence: float,
    verdict: str,
    palette: list[str],
    map_stats: dict[str, Any],
    diagnostics: dict[str, Any],
    warnings: list[str],
) -> dict[str, Any]:
    prefix = slugify(material_id)
    maps = {
        channel: {
            "path": str((out_dir / f"{prefix}_{channel}.png").resolve()),
            "url": map_url(url_prefix, f"{prefix}_{channel}.png"),
            "channel": channel,
            "source": "reference-pixel-extraction",
        }
        for channel in ("albedo", "roughness", "height", "normal", "ao")
    }
    usable = confidence >= threshold
    return {
        "referencePbr": {
            "version": "1.0",
            "sourceImage": str(image.resolve()),
            "extractor": "stage1_intake/extract_pbr_evidence.py",
            "method": "single-image pixel evidence with de-lighting estimate; not photogrammetry",
            "usable": usable,
            "verdict": verdict,
            "confidence": confidence,
            "estimatedFidelity": confidence,
            "targetThreshold": threshold,
            "hardLimit": "A single image cannot uniquely recover true albedo/roughness/normal/AO; maps are reference-derived estimates.",
            "maps": maps,
            "diagnostics": diagnostics,
            "warnings": warnings,
        },
        "textureResolution": size,
        "albedo": {
            "dominant": palette[0],
            "secondary": palette[1:4],
            "samplingNotes": "Reference-derived from foreground pixels; de-lit to reduce baked shadows/highlights.",
            "map": maps["albedo"],
        },
        "colorVariation": {
            "palette": palette,
            "pattern": "reference-derived pixel palette",
            "amplitude": round(clamp(float(map_stats.get("valueRange", 0.4)) * 0.42, 0.08, 0.35), 3),
            "heightCorrelation": 0.42,
        },
        "roughness": {
            "base": map_stats["roughnessBase"],
            "variation": map_stats["roughnessVariation"],
            "map": maps["roughness"],
            "localResponse": "reference-derived roughness estimate; cavities and textured zones trend rougher, bright highlights trend smoother",
        },
        "normal": {
            "pattern": "reference-derived height-gradient normal map",
            "strength": map_stats["normalStrength"],
            "map": maps["normal"],
            "heightSource": maps["height"],
            "space": "tangent",
        },
        "bump": {
            "pattern": "reference-derived height field",
            "amplitude": round(clamp(float(map_stats.get("heightP90Gradient", 0.02)) * 0.45, 0.01, 0.08), 3),
            "map": maps["height"],
        },
        "ambientOcclusion": {
            "cavityStrength": 0.38,
            "contactShadowBias": 0.35,
            "map": maps["ao"],
            "notes": "Reference-derived cavity estimate from local height minima; verify against grazing-light screenshot.",
        },
        "surfaceFrequencyBands": surface_bands_from_stats(map_stats),
        "localOverrides": [
            {
                "id": "reference-pbr-pixel-evidence",
                "type": "material-map-evidence",
                "evidenceRefs": ["full-object"],
                "channels": ["albedo", "roughness", "height", "normal", "ambient-occlusion"],
                "notes": "Use generated maps as material evidence, then refine after browser screenshot comparison.",
            }
        ],
        "shaderNotes": [
            "Reference-derived maps are estimates from image pixels; verify with neutral, grazing, and reference-matched renders.",
            "Do not treat baked image shadows as final albedo; rerun extraction with a tighter material crop if highlights/shadows pollute the maps.",
        ],
    }


def merge_material_patch(spec: dict[str, Any], material_id: str, patch: dict[str, Any]) -> None:
    materials = spec.get("materials")
    if not isinstance(materials, list):
        raise ValueError("spec.materials must be an array")
    material = next(
        (item for item in materials if isinstance(item, dict) and item.get("id") == material_id),
        None,
    )
    if material is None:
        raise ValueError(f"could not find material {material_id!r} in spec")
    for key, value in patch.items():
        if key == "localOverrides" and isinstance(material.get(key), list) and isinstance(value, list):
            material[key].extend(value)
        elif key == "shaderNotes" and isinstance(material.get(key), list) and isinstance(value, list):
            material[key].extend(value)
        else:
            material[key] = value
    history = spec.setdefault("pbrExtractionHistory", [])
    if isinstance(history, list):
        history.append(
            {
                "materialId": material_id,
                "confidence": patch["referencePbr"]["confidence"],
                "verdict": patch["referencePbr"]["verdict"],
                "usable": patch["referencePbr"]["usable"],
                "maps": patch["referencePbr"]["maps"],
            }
        )


def extract(args: argparse.Namespace) -> tuple[dict[str, Any], dict[str, Any]]:
    image = args.image.expanduser().resolve()
    if not image.exists():
        raise ValueError(f"{image} does not exist")
    size = int(2 ** round(math.log2(args.size)))
    size = max(256, min(2048, size))
    out_dir = args.out_dir.expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    width, height, source_pixels, load_warnings = load_image(image)
    interior_crop = bool(getattr(args, "interior_crop", False))
    mask_scope = getattr(args, "mask_scope", "image")
    mask, mask_diag, mask_warnings = build_foreground_mask(
        width, height, source_pixels, interior_crop, mask_scope == "region")
    if not any(mask):
        raise ValueError(f"{image.name} has no visible pixels to measure")
    mask_note, mask_doubtful = review_mask(width, height, source_pixels, mask, mask_diag, mask_scope)
    bbox = mask_bbox(width, height, mask)
    sampled_pixels, sampled_mask = resample_crop(width, height, source_pixels, mask, bbox, size)
    samples = representative_samples(sampled_pixels, sampled_mask)
    palette = kmeans_palette(samples, max(2, min(6, args.palette_size)))
    maps, map_stats = make_maps(sampled_pixels, sampled_mask, size, palette)
    for channel, payload in maps.items():
        write_png_rgb(out_dir / f"{slugify(args.material_id)}_{channel}.png", size, size, payload)
    warnings = load_warnings + mask_warnings
    diagnostics = {
        "sourceWidth": width,
        "sourceHeight": height,
        "mapSize": size,
        "cropBBoxPixels": {
            "x": bbox[0],
            "y": bbox[1],
            "width": bbox[2],
            "height": bbox[3],
        },
        "mask": mask_diag,
        "mapStats": map_stats,
        "palette": palette,
    }
    confidence, confidence_notes = estimate_confidence(
        width,
        height,
        mask_diag,
        map_stats,
        warnings,
        single_image=not args.multi_view_reference,
    )
    if mask_doubtful:
        # Added after the score, which takes points off for each warning: only the cap below may stop a pass.
        warnings.append(mask_note)
    if mask_doubtful and mask_scope in MASK_DOUBT_STOPS:
        confidence = min(confidence, AMBIGUOUS_MASK_CONFIDENCE_CAP)
    warnings.extend(confidence_notes)
    threshold = clamp01(args.target_threshold)
    verdict = "pass" if confidence >= threshold else ("conditional" if confidence >= threshold - 0.12 else "reject")
    patch = material_patch(
        args.material_id,
        image,
        out_dir,
        args.url_prefix,
        size,
        threshold,
        confidence,
        verdict,
        palette,
        map_stats,
        diagnostics,
        warnings,
    )
    report = {
        "ok": confidence >= threshold,
        "verdict": verdict,
        "confidence": confidence,
        "estimatedFidelity": confidence,
        "targetThreshold": threshold,
        "materialId": args.material_id,
        "sourceImage": str(image),
        "outDir": str(out_dir),
        "palette": palette,
        "maps": patch["referencePbr"]["maps"],
        "diagnostics": diagnostics,
        "maskNote": mask_note,
        "warnings": warnings,
        "limitation": "single-image PBR extraction is an estimate; 70%+ extraction confidence still needs render screenshot review",
    }
    return report, patch


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--material-id", default="base")
    parser.add_argument("--size", type=int, default=1024)
    parser.add_argument("--palette-size", type=int, default=5)
    parser.add_argument("--target-threshold", type=float, default=0.7)
    parser.add_argument("--url-prefix", default="")
    parser.add_argument("--spec", type=Path, help="Optional ObjectSculptSpec JSON to patch")
    parser.add_argument("--in-place", action="store_true", help="Patch --spec in place when confidence passes")
    parser.add_argument("--out-spec", type=Path, help="Write patched spec to this path")
    parser.add_argument("--report", type=Path, help="Write extraction report JSON")
    parser.add_argument("--allow-low-confidence", action="store_true", help="Patch/write even when confidence is below threshold")
    parser.add_argument("--multi-view-reference", action="store_true", help="Raise confidence cap when image belongs to a multi-view reference set")
    parser.add_argument("--interior-crop", action="store_true", help="The image is a crop of one material with no background in it; use every opaque pixel")
    args = parser.parse_args(argv)

    try:
        report, patch = extract(args)
        if report["maskNote"]:
            print(f"mask: {report['maskNote']}", file=sys.stderr)
        if args.report:
            args.report.expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
            args.report.expanduser().resolve().write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        if args.spec:
            if not report["ok"] and not args.allow_low_confidence:
                raise ValueError(
                    f"PBR extraction confidence {report['confidence']} is below target "
                    f"{report['targetThreshold']}; spec was not patched"
                )
            spec_path = args.spec.expanduser().resolve()
            spec = json.loads(spec_path.read_text(encoding="utf-8"))
            if not isinstance(spec, dict):
                raise ValueError("spec must be a JSON object")
            merge_material_patch(spec, args.material_id, patch)
            output = spec_path if args.in_place else (args.out_spec.expanduser().resolve() if args.out_spec else None)
            if output:
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_text(json.dumps(spec, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0 if report["ok"] or args.allow_low_confidence else 1
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    use_utf8_output()
    raise SystemExit(main(sys.argv[1:]))
