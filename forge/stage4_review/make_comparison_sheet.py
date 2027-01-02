#!/usr/bin/env python3
"""Create a side-by-side visual acceptance sheet for AI vision review.

The sheet is only evidence packaging. It does not score the images. the agent or
another AI vision reviewer should inspect the generated sheet and write the
score back with stage4_review/append_review.py.
"""

from __future__ import annotations

import argparse
import json
from math import floor
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

FORGE = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(FORGE / "_shared"), str(FORGE)]
from jpeg import UnsupportedJpeg, decode_jpeg, is_jpeg  # noqa: E402
from console import use_utf8_output  # noqa: E402
from stage0_route.images import _jpeg_header, prepare_reference  # noqa: E402
from stage0_route.storage import RouteError  # noqa: E402


PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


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


def read_png(path: Path) -> tuple[int, int, list[tuple[int, int, int, int]]]:
    data = path.read_bytes()
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError("not a PNG file")
    cursor = len(PNG_SIGNATURE)
    width = height = bit_depth = color_type = interlace = None
    idat = bytearray()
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
                row[index] = (row[index] + paeth_predictor(left, up, up_left)) & 0xFF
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


def write_png_rgb(path: Path, width: int, height: int, pixels: list[tuple[int, int, int]]) -> None:
    if len(pixels) != width * height:
        raise ValueError("pixel payload has the wrong size")

    def chunk(kind: bytes, payload: bytes) -> bytes:
        checksum = zlib.crc32(kind)
        checksum = zlib.crc32(payload, checksum) & 0xFFFFFFFF
        return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", checksum)

    scanlines = bytearray()
    for y in range(height):
        scanlines.append(0)
        for red, green, blue in pixels[y * width : (y + 1) * width]:
            scanlines.extend((red, green, blue))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        PNG_SIGNATURE
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes(scanlines), level=6))
        + chunk(b"IEND", b"")
    )


def load_image(path: Path) -> tuple[int, int, list[tuple[int, int, int, int]]]:
    try:
        return read_png(path)
    except Exception as direct_error:
        jpeg_bytes = path.read_bytes()
        if is_jpeg(jpeg_bytes):
            try:
                if b"Exif\0\0" in jpeg_bytes:
                    try:
                        _, orientation = _jpeg_header(jpeg_bytes)
                        if orientation != 1:
                            (width, height, _, upright), _ = prepare_reference(jpeg_bytes)
                            return width, height, list(zip(upright[0::4], upright[1::4], upright[2::4], upright[3::4]))
                    except RouteError:
                        # Keep the existing decoder fallback for JPEGs outside the route's stricter contract.
                        pass
                return decode_jpeg(jpeg_bytes)[:3]
            except UnsupportedJpeg:
                pass
        sips = shutil.which("sips")
        if not sips:
            raise ValueError(f"could not decode {path.name} as PNG and sips is unavailable: {direct_error}") from direct_error
        with tempfile.TemporaryDirectory() as tmpdir:
            converted = Path(tmpdir) / "converted.png"
            result = subprocess.run(
                [sips, "-s", "format", "png", str(path), "--out", str(converted)],
                capture_output=True,
                text=True,
                check=False,
            )
            if result.returncode != 0:
                raise ValueError(result.stderr.strip() or result.stdout.strip() or "sips conversion failed")
            return read_png(converted)


def composite_over_checker(pixel: tuple[int, int, int, int], x: int, y: int) -> tuple[int, int, int]:
    red, green, blue, alpha = pixel
    if alpha == 255:
        return red, green, blue
    background = 238 if ((x // 12 + y // 12) % 2 == 0) else 210
    mix = alpha / 255.0
    return (
        round(red * mix + background * (1 - mix)),
        round(green * mix + background * (1 - mix)),
        round(blue * mix + background * (1 - mix)),
    )


def axis_samples(source_size: int, scaled_size: int) -> list[list[tuple[int, int]]]:
    if scaled_size >= source_size:
        # Pixel centers keep the outer cells the same width as the interior on integer upscales.
        return [[(int((i + 0.5) * source_size / scaled_size), 1)] for i in range(scaled_size)]
    samples = []
    for i in range(scaled_size):
        # Integer coordinates in units of 1/scaled_size source pixels.
        start, end = i * source_size, (i + 1) * source_size
        samples.append([
            (p, min(end, (p + 1) * scaled_size) - max(start, p * scaled_size))
            for p in range(start // scaled_size, (end - 1) // scaled_size + 1)
        ])
    return samples


def sample_area(
    pixels: list[tuple[int, int, int, int]],
    width: int,
    columns: list[tuple[int, int]],
    rows: list[tuple[int, int]],
    area: int,
) -> tuple[int, int, int, int]:
    if len(columns) == len(rows) == 1:
        return pixels[rows[0][0] * width + columns[0][0]]
    red = green = blue = opacity = 0
    for y, y_weight in rows:
        for x, x_weight in columns:
            r, g, b, alpha = pixels[y * width + x]
            # Weight RGB by coverage so hidden colors cannot tint visible edges.
            coverage = x_weight * y_weight * alpha
            red += r * coverage
            green += g * coverage
            blue += b * coverage
            opacity += coverage
    if not opacity:
        return 0, 0, 0, 0
    return round(red / opacity), round(green / opacity), round(blue / opacity), round(opacity / area)


def opaque_box_rows(pixels, width, height, scaled_w, scaled_h):
    columns = axis_samples(width, scaled_w)
    rows = axis_samples(height, scaled_h)
    area = sum(weight for _, weight in columns[0]) * sum(weight for _, weight in rows[0])
    # Sum all three channels together. Each field can hold the maximum weighted
    # channel sum, so the additions and multiplications cannot carry into its neighbor.
    bits = (255 * area).bit_length()
    mask = (1 << bits) - 1
    red = [value << (2 * bits) for value in range(256)]
    green = [value << bits for value in range(256)]
    spans = []
    for samples in columns:
        first, first_weight = samples[0]
        last, last_weight = samples[-1]
        spans.append((first, first_weight, slice(first + 1, last), last, last_weight if last != first else 0))

    cached_y, horizontal = -1, []
    for source_rows in rows:
        totals = [0] * scaled_w
        for y, weight in source_rows:
            if y != cached_y:
                start = y * width
                packed = [red[r] + green[g] + b for r, g, b, _ in pixels[start:start + width]]
                # Only the two boundary pixels can have partial horizontal coverage.
                horizontal = [
                    packed[first] * first_weight + scaled_w * sum(packed[interior]) + packed[last] * last_weight
                    for first, first_weight, interior, last, last_weight in spans
                ]
                cached_y = y
            totals = [total + value * weight for total, value in zip(totals, horizontal)]
        yield [(round((value >> (2 * bits)) / area),
                round(((value >> bits) & mask) / area),
                round((value & mask) / area)) for value in totals]


def area_rows(pixels, width, height, scaled_w, scaled_h, offset_x, offset_y):
    source_columns = axis_samples(width, scaled_w)
    source_rows = axis_samples(height, scaled_h)
    area = sum(weight for _, weight in source_columns[0]) * sum(weight for _, weight in source_rows[0])
    for target_y, rows in enumerate(source_rows, start=offset_y):
        yield (
            composite_over_checker(sample_area(pixels, width, columns, rows, area), target_x, target_y)
            for target_x, columns in enumerate(source_columns, start=offset_x)
        )


def panel_fit(width: int, height: int, target_w: int, target_h: int) -> tuple[int, int, int, int]:
    """Return the fitted raster size and its top-left offset inside the panel."""
    # Keep rounding and centering consistent with forge/textured/sheet.py:fit_box.
    scale = min(target_w / width, target_h / height)
    scaled_w = max(1, round(width * scale))
    scaled_h = max(1, round(height * scale))
    return scaled_w, scaled_h, (target_w - scaled_w) // 2, (target_h - scaled_h) // 2


def resize_contain(
    width: int,
    height: int,
    pixels: list[tuple[int, int, int, int]],
    target_w: int,
    target_h: int,
) -> list[tuple[int, int, int]]:
    """Fit the full silhouette inside the panel without cropping acceptance evidence."""
    scaled_w, scaled_h, offset_x, offset_y = panel_fit(width, height, target_w, target_h)
    # Flat grey bars keep the image bounds visible when the source itself is transparent.
    bar = (230, 230, 230)
    if (width > scaled_w or height > scaled_h) and all(pixel[3] == 255 for pixel in pixels):
        fitted_rows = opaque_box_rows(pixels, width, height, scaled_w, scaled_h)
    else:
        fitted_rows = area_rows(pixels, width, height, scaled_w, scaled_h, offset_x, offset_y)
    output = [bar] * (offset_y * target_w)
    left_bar = [bar] * offset_x
    right_bar = [bar] * (target_w - scaled_w - offset_x)
    for row in fitted_rows:
        output.extend(left_bar)
        output.extend(row)
        output.extend(right_bar)
    output.extend([bar] * ((target_h - scaled_h - offset_y) * target_w))
    return output


def fill_rect(
    canvas: list[tuple[int, int, int]],
    width: int,
    x0: int,
    y0: int,
    rect_w: int,
    rect_h: int,
    color: tuple[int, int, int],
) -> None:
    height = len(canvas) // width
    for y in range(max(0, y0), min(height, y0 + rect_h)):
        row = y * width
        for x in range(max(0, x0), min(width, x0 + rect_w)):
            canvas[row + x] = color


def blit(
    canvas: list[tuple[int, int, int]],
    width: int,
    image: list[tuple[int, int, int]],
    image_w: int,
    x0: int,
    y0: int,
) -> None:
    image_h = len(image) // image_w
    height = len(canvas) // width
    for y in range(image_h):
        target_y = y0 + y
        if target_y < 0 or target_y >= height:
            continue
        for x in range(image_w):
            target_x = x0 + x
            if 0 <= target_x < width:
                canvas[target_y * width + target_x] = image[y * image_w + x]


def parse_feature(text: str) -> tuple[str, tuple[float, float, float, float]]:
    match = re.fullmatch(r"([A-Za-z0-9][A-Za-z0-9_-]*)=([^,]+),([^,]+),([^,]+),([^,]+)", text.strip())
    try:
        if match:
            x, y, box_w, box_h = map(float, match.groups()[1:])
            return match[1], (x, y, box_w, box_h)
    except ValueError:
        pass
    raise argparse.ArgumentTypeError(f"{text!r} is not ID=X,Y,WIDTH,HEIGHT (ID: letters, digits, '-' and '_')")


def write_feature_crop(
    out: Path,
    feature_id: str,
    box: tuple[float, float, float, float],
    reference: tuple[int, int, list[tuple[int, int, int, int]]],
    render: tuple[int, int, list[tuple[int, int, int, int]]],
    panel_w: int,
    panel_h: int,
    gutter: int,
) -> dict:
    """Cut one feature out of both images at the same place of the sheet's panel, enlarged to panel size.

    `box` is x, y, width, height in the reference: pixels, or fractions when no value is above 1.
    """
    ref_w, ref_h, _ = reference
    if max(box) <= 1:
        box = (box[0] * ref_w, box[1] * ref_h, box[2] * ref_w, box[3] * ref_h)
    x, y, box_w, box_h = box
    slack = 1e-6 * max(ref_w, ref_h)
    if not (x >= 0 and y >= 0 and box_w > 0 and box_h > 0 and x + box_w <= ref_w + slack and y + box_h <= ref_h + slack):
        raise ValueError(f"feature {feature_id!r} does not lie inside the {ref_w}x{ref_h} reference")

    scaled_w, scaled_h, offset_x, offset_y = panel_fit(ref_w, ref_h, panel_w, panel_h)
    scale_x, scale_y = scaled_w / ref_w, scaled_h / ref_h
    left, top = offset_x + x * scale_x, offset_y + y * scale_y
    box_w, box_h = box_w * scale_x, box_h * scale_y
    zoom = min(panel_w / box_w, panel_h / box_h)
    crop_w = max(1, round(box_w * zoom))
    crop_h = max(1, round(box_h * zoom))

    canvas_w, canvas_h = crop_w * 2 + gutter * 3, crop_h + gutter * 2
    canvas = [(246, 242, 236)] * (canvas_w * canvas_h)
    boxes = []
    for column, (width, height, pixels) in enumerate((reference, render)):
        scaled_w, scaled_h, offset_x, offset_y = panel_fit(width, height, panel_w, panel_h)
        scale_x, scale_y = scaled_w / width, scaled_h / height
        source_left, source_top = left - offset_x, top - offset_y
        columns = [floor((source_left + (i + 0.5) / zoom) / scale_x) for i in range(crop_w)]
        rows = [floor((source_top + (i + 0.5) / zoom) / scale_y) for i in range(crop_h)]
        inside = sum(0 <= sx < width for sx in columns) * sum(0 <= sy < height for sy in rows)
        crop = [
            composite_over_checker(pixels[sy * width + sx], i, j)
            if 0 <= sx < width and 0 <= sy < height else (230, 230, 230)
            for j, sy in enumerate(rows) for i, sx in enumerate(columns)
        ]
        blit(canvas, canvas_w, crop, crop_w, gutter + column * (crop_w + gutter), gutter)
        boxes.append([round(value, 2) for value in (
            source_left / scale_x, source_top / scale_y, crop_w / zoom / scale_x, crop_h / zoom / scale_y)])
    if not inside:  # counted last for the render; the reference box was checked above
        raise ValueError(f"feature {feature_id!r} falls outside the render, whose framing differs from the reference")
    path = out.with_name(f"{out.stem}.{feature_id}.png")
    write_png_rgb(path, canvas_w, canvas_h, canvas)
    return {
        "id": feature_id,
        "image": str(path),
        "referenceBox": boxes[0],
        "renderBox": boxes[1],
        "renderCoverage": round(inside / (crop_w * crop_h), 3),
    }


# The sheet is WHOLE-IMAGE. It composites the full reference beside the full render, at which scale a
# few-pixel tear is invisible to a human reviewer and to a VLM alike -- so a sheet that "looks right"
# is not evidence about small features. Ask for `features` to see those.
# See grimoire/review/divine_eye_microscope.md.
def create_sheet(
    reference: Path,
    render: Path,
    out: Path,
    width: int,
    height: int,
    gutter: int,
    top_render: Path | None = None,
    features: list[tuple[str, tuple[float, float, float, float]]] | None = None,
) -> dict:
    features = features or []
    if len({feature_id for feature_id, _ in features}) != len(features):
        raise ValueError("every --feature needs its own ID")
    ref_w, ref_h, ref_pixels = load_image(reference)
    ren_w, ren_h, ren_pixels = load_image(render)
    panel_w = width
    panel_h = height
    canvas_w = panel_w * 2 + gutter * 3
    if top_render is not None:
        top_w, top_h, top_pixels = load_image(top_render)
        # The panel takes the capture's own shape, so neither end of a long body is cropped away.
        top_panel_w = max(1, round(panel_h * top_w / top_h))
        top_x = canvas_w
        canvas_w += top_panel_w + gutter
    header_h = 28
    canvas_h = panel_h + gutter * 2 + header_h
    canvas = [(246, 242, 236)] * (canvas_w * canvas_h)
    fill_rect(canvas, canvas_w, gutter, gutter, panel_w, header_h, (40, 45, 48))
    fill_rect(canvas, canvas_w, gutter * 2 + panel_w, gutter, panel_w, header_h, (40, 45, 48))
    ref_panel = resize_contain(ref_w, ref_h, ref_pixels, panel_w, panel_h)
    ren_panel = resize_contain(ren_w, ren_h, ren_pixels, panel_w, panel_h)
    blit(canvas, canvas_w, ref_panel, panel_w, gutter, gutter + header_h)
    blit(canvas, canvas_w, ren_panel, panel_w, gutter * 2 + panel_w, gutter + header_h)
    fill_rect(canvas, canvas_w, panel_w + gutter + gutter // 2, gutter, max(2, gutter // 5), canvas_h - gutter * 2, (170, 146, 92))
    if top_render is not None:
        fill_rect(canvas, canvas_w, top_x, gutter, top_panel_w, header_h, (40, 45, 48))
        top_panel = resize_contain(top_w, top_h, top_pixels, top_panel_w, panel_h)
        blit(canvas, canvas_w, top_panel, top_panel_w, top_x, gutter + header_h)
    write_png_rgb(out, canvas_w, canvas_h, canvas)
    crops = [
        write_feature_crop(out, feature_id, box, (ref_w, ref_h, ref_pixels), (ren_w, ren_h, ren_pixels),
                           panel_w, panel_h, gutter)
        for feature_id, box in features
    ]
    payload = {
        "comparisonImage": str(out.resolve()),
        "referenceImage": str(reference.resolve()),
        "renderScreenshot": str(render.resolve()),
        "layout": "left=reference,right=render",
        "panelWidth": panel_w,
        "panelHeight": panel_h,
        "note": "Send this image to AI vision for global, layer, and semantic feature scores; this script does not score.",
        **({"featureCrops": crops} if crops else {}),
    }
    if top_render is not None:
        payload["topRender"] = str(top_render.resolve())
        payload["layout"] = "left=reference,middle=render,right=top-down render"
    return payload


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--render", type=Path, required=True)
    parser.add_argument("--top-render", type=Path,
                        help="top-down render added as a third panel, for bodies whose width changes along their length")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--panel-width", type=int, default=720)
    parser.add_argument("--panel-height", type=int, default=720)
    parser.add_argument("--gutter", type=int, default=24)
    parser.add_argument(
        "--feature", type=parse_feature, action="append", metavar="ID=X,Y,WIDTH,HEIGHT",
        help="Also write <out>.<ID>.png: this box of the reference, and the same place of the render, enlarged. "
             "Reference pixels, or fractions of the reference when no value is above 1. Repeatable.",
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        payload = create_sheet(
            args.reference.expanduser().resolve(),
            args.render.expanduser().resolve(),
            args.out.expanduser().resolve(),
            max(128, args.panel_width),
            max(128, args.panel_height),
            max(6, args.gutter),
            args.top_render.expanduser().resolve() if args.top_render else None,
            args.feature,
        )
    except Exception as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(payload, indent=2, ensure_ascii=False) if args.json else payload["comparisonImage"])
    if not args.json:
        for crop in payload.get("featureCrops", []):
            print(crop["image"])
    return 0


if __name__ == "__main__":
    use_utf8_output()
    raise SystemExit(main(sys.argv[1:]))
