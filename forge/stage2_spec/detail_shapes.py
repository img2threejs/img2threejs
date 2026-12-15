"""Procedural detail fragments in local spec units, for the existing Three.js factory.

Authored spans and clearances use max(1e-4, 0.001 * largest local extent).
Coordinates are bounded to ±1e7; float32 checks detect collapsed or invalid
geometry, not screen visibility or manufacturing accuracy.
"""

from __future__ import annotations

import math
import re
import struct
from collections.abc import Iterator, Sequence
from typing import Any

_Point = tuple[float, float]
_LIMIT = 1e7
_LATHE_RADIUS_FLOOR = 1e-4  # The factory clamps smaller profile radii.
_FLOAT32 = struct.Struct("f")
_SAFE_NAME = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*")
# The factory indexes ordinary JavaScript objects by parent and material name.
_OBJECT_KEYS = frozenset({
    "__proto__", "constructor", "hasOwnProperty", "isPrototypeOf", "propertyIsEnumerable",
    "toLocaleString", "toString", "valueOf", "__defineGetter__", "__defineSetter__",
    "__lookupGetter__", "__lookupSetter__",
})


def _number(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not -_LIMIT <= value <= _LIMIT:
        raise ValueError(f"{name} must be a finite number within ±{_LIMIT:g}")
    return float(value)


def _integer(value: object, name: str, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
        raise ValueError(f"{name} must be an integer in {low}..{high}")
    return value


def _sequence(value: object, name: str, low: int, high: int) -> Sequence[object]:
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes, bytearray, memoryview)):
        try:
            if low <= len(value) <= high:
                return value
        except OverflowError:
            pass  # A range can exceed the maximum representable Python length.
    raise ValueError(f"{name} must be a sequence with {low}..{high} entries")


def _positive(value: object, name: str) -> float:
    result = _number(value, name)
    if result <= 0:
        raise ValueError(f"{name} must be positive")
    return result


def _min_feature(*extents: float) -> float:
    return max(1e-4, 0.001 * max(extents))


def _require_span(span: float, minimum: float, name: str) -> None:
    if span < minimum:
        raise ValueError(f"{name} must leave a span of at least {minimum:.6g} local units")


def _float32(value: float) -> float:
    # All coordinates have already been checked against the practical bound.
    return _FLOAT32.unpack(_FLOAT32.pack(value))[0]


def _quantized(loop: Sequence[_Point]) -> list[_Point]:
    return [(_float32(x), _float32(y)) for x, y in loop]


def stepped_sleeve(
    *, y0: float, bands: Sequence[Sequence[float]], bore: float, chamfer: float, segments: int = 64,
) -> dict[str, Any]:
    """Return a closed +Y lathe section with chamfered rims and shoulders.

    Each of 1–24 bands is (axial length, outer radius). The bore is a radius
    in local spec units: use half the measured inner diameter (for example,
    an inner diameter of 4.5 means bore=2.25). Use 12–128 segments, keep the
    bore above 0.0001, and leave straight wall after both edge trims.
    The repeated section endpoint lies on a straight outer wall.

    Author the section near local zero and translate the part for placement
    so a large axial offset does not round away small features in float32
    vertex coordinates.
    """
    start = _number(y0, "y0")
    bore = _positive(bore, "bore")
    chamfer = _positive(chamfer, "chamfer")
    segments = _integer(segments, "segments", 12, 128)
    stations: list[_Point] = []
    for i, row in enumerate(_sequence(bands, "bands", 1, 24)):
        name = f"bands[{i}]"
        length, radius = _sequence(row, name, 2, 2)
        length = _positive(length, name + " axial length")
        radius = _positive(radius, name + " outer radius")
        if radius <= bore:
            raise ValueError(f"{name} outer radius must exceed bore")
        if stations and radius == stations[-1][1]:
            raise ValueError(f"{name} outer radius must differ from the preceding band")
        stations.append((length, radius))

    minimum = _min_feature(2 * max(radius for _, radius in stations), math.fsum(d for d, _ in stations))
    if _float32(bore) <= _LATHE_RADIUS_FLOOR or bore <= _LATHE_RADIUS_FLOOR:
        raise ValueError("bore must exceed the 0.0001 lathe radius floor, including at float32 precision")
    _require_span(bore, minimum, "bore")
    _require_span(chamfer, minimum, "chamfer")
    for i, (length, radius) in enumerate(stations):
        _require_span(radius - bore, minimum, f"bands[{i}] / bore material web")
        _require_span(length - 2 * chamfer, minimum, f"bands[{i}] axial length after chamfer")
        if i:
            _require_span(abs(radius - stations[i - 1][1]) - 2 * chamfer, minimum,
                          f"bands[{i}] shoulder after chamfer")
    for radius in (stations[0][1], stations[-1][1]):
        _require_span(radius - bore - 2 * chamfer, minimum, "bands / bore end wall after chamfer")

    corners: list[_Point] = []
    y = start
    for length, radius in stations:
        corners.append((radius, y))
        y = _number(y + length, "y0 + bands axial lengths")
        corners.append((radius, y))
    corners.extend(((bore, y), (bore, start)))

    def trim(p: _Point, toward: _Point) -> _Point:
        # Every leg is axis-aligned, and both trims leave a straight span.
        if p[0] == toward[0]:
            return p[0], p[1] + math.copysign(chamfer, toward[1] - p[1])
        return p[0] + math.copysign(chamfer, toward[0] - p[0]), p[1]

    seam = (corners[0][0], start + stations[0][0] / 2)
    section = [seam]
    for j in range(1, len(corners) + 1):
        i = j % len(corners)
        p = corners[i]
        section.extend((trim(p, corners[i - 1]), trim(p, corners[(i + 1) % len(corners)])))
    section.append(seam)
    quantized = _quantized(section)
    if len(set(quantized[:-1])) != len(quantized) - 1 or any(
        (a != b and qa == qb)
        for p, q, qp, qq in zip(section, section[1:], quantized, quantized[1:])
        for a, b, qa, qb in zip(p, q, qp, qq)
    ):
        raise ValueError("y0 / bands / bore / chamfer lose a wall or bevel at float32 precision; recenter or widen the spans")
    return {"points": [list(p) for p in section], "segments": segments}


def _edges(loop: Sequence[_Point]) -> Iterator[tuple[_Point, _Point]]:
    return ((loop[i - 1], p) for i, p in enumerate(loop))


def _cross(a: _Point, b: _Point, p: _Point) -> float:
    return (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])


def _strict_convex(loop: Sequence[_Point], winding: int, name: str, minimum_width: float = 0) -> None:
    # Test *all* other vertices against each edge, not just local turns. A
    # pentagram can keep a consistent local turn without bounding a convex set.
    for i, (a, b) in enumerate(_edges(loop)):
        previous = (i - 1) % len(loop)
        furthest = 0.0
        for j, p in enumerate(loop):
            if j == i or j == previous:
                continue
            side = winding * _cross(a, b, p)
            if side <= 0:
                raise ValueError(f"{name} must form a simple, strictly convex loop with distinct vertices")
            if side > furthest:
                furthest = side
        if minimum_width and furthest < minimum_width * math.dist(a, b):
            raise ValueError(f"{name} must be at least {minimum_width:.6g} local units wide")


def _bounds(loop: Sequence[_Point]) -> tuple[float, float, float, float]:
    xs, ys = zip(*loop)
    return min(xs), min(ys), max(xs), max(ys)


def _rounded_clockwise(corners: list[_Point], radii: list[float], steps: int, minimum: float) -> list[_Point]:
    reverse = _cross(corners[0], corners[1], corners[2]) > 0
    if reverse:
        corners.reverse()
        radii.reverse()
    _strict_convex(corners, -1, "corners")
    lengths = [math.dist(a, b) for a, b in _edges(corners)]
    _require_span(min(lengths), minimum, "corners edge length")
    trims = [0.0] * len(corners)
    outline: list[_Point] = []
    for i, ((x, y), r) in enumerate(zip(corners, radii)):
        if r == 0:
            outline.append((x, y))
            continue
        index = len(corners) - 1 - i if reverse else i
        _require_span(r, minimum, f"radii[{index}] fillet radius")
        nx = (i + 1) % len(corners)
        px, py = corners[i - 1]
        qx, qy = corners[nx]
        ux, uy = (px - x) / lengths[i], (py - y) / lengths[i]
        vx, vy = (qx - x) / lengths[nx], (qy - y) / lengths[nx]
        cross = abs(_cross(corners[i - 1], corners[i], corners[nx]))
        dot = (px - x) * (qx - x) + (py - y) * (qy - y)
        # trim = r * cot(theta / 2). Choose the half-angle identity without
        # cancellation on either side of a right angle.
        length_product = lengths[i] * lengths[nx]
        numerator, denominator = (length_product + dot, cross) if dot >= 0 else (cross, length_product - dot)
        if r * numerator >= denominator * min(lengths[i], lengths[nx]):
            raise ValueError(f"radii[{index}] fillet does not fit within the two adjacent edges")
        trim = r * numerator / denominator
        trims[i] = trim
        entry = (x + ux * trim, y + uy * trim)
        end = (x + vx * trim, y + vy * trim)
        _require_span(math.dist(entry, end), minimum, f"radii[{index}] fillet corner")
        # The center lies to the right of the incoming edge. Evaluate the arc
        # relative to its entry so large fillet centers do not lose precision.
        outline.append(entry)
        sweep = -math.atan2(cross, -dot)  # clockwise exterior turn
        for j in range(1, steps):
            a = j * sweep / steps
            c, s = -2 * math.sin(a / 2)**2, math.sin(a)  # cos(a) - 1
            outline.append((entry[0] + r * (uy * c + ux * s), entry[1] + r * (-ux * c + uy * s)))
        outline.append(end)
    for i, length in enumerate(lengths):
        _require_span(length - trims[i - 1] - trims[i], minimum, "corners / radii straight edge after fillets")
    return outline


def _point_segment_distance(p: _Point, a: _Point, b: _Point) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    x, y = p[0] - a[0], p[1] - a[1]
    t = min(1.0, max(0.0, (x * dx + y * dy) / (dx * dx + dy * dy)))
    return math.hypot(x - t * dx, y - t * dy)


def _check_holes(outer: list[_Point], holes: list[list[_Point]], minimum: float, suffix: str = "") -> None:
    if not holes:
        return
    walls = [(a, b, math.dist(a, b) * minimum) for a, b in _edges(outer)]
    bounds = [_bounds(loop) for loop in holes]
    for i, loop in enumerate(holes):
        name = f"holes[{i}]{suffix}"
        _strict_convex(loop, 1, name)
        for a, b, required in walls:
            for p in loop:
                distance_scaled = -_cross(a, b, p)
                if distance_scaled <= 0 or distance_scaled < required:
                    raise ValueError(f"{name} must be strictly inside the sampled plate with a material web"
                                     + (f" of at least {minimum:.6g} local units" if minimum else ""))
        x1, y1, x2, y2 = bounds[i]
        for j in range(i):
            u1, v1, u2, v2 = bounds[j]
            gap = math.hypot(max(0.0, x1 - u2, u1 - x2), max(0.0, y1 - v2, v1 - y2))
            if gap > 0 and gap >= minimum:
                continue
            other = holes[j]
            pairs = ((loop, list(_edges(other))), (other, list(_edges(loop))))
            if not any(all(_cross(a, b, p) < 0 for p in vertices)
                       for vertices, edges in pairs for a, b in edges):
                raise ValueError(f"{name} touches, overlaps or nests with holes[{j}]")
            # For disjoint polygons, a closest pair includes a vertex (even
            # for parallel edges). Bounds above prune widely spaced holes.
            if minimum and any(_point_segment_distance(p, a, b) < minimum
                               for vertices, edges in pairs for a, b in edges for p in vertices):
                raise ValueError(f"{name} needs at least {minimum:.6g} local units of web to holes[{j}]")


def shoulder_plate(
    *, corners: Sequence[Sequence[float]], radii: Sequence[float], depth: float,
    holes: Sequence[Sequence[float]] = (), arc_steps: int = 6, hole_steps: int = 16,
) -> dict[str, Any]:
    """Return a clockwise filleted XY plate extruded from Z=0 to depth.

    Supply 3–16 convex corners and matching radii (zero leaves a sharp corner),
    1–12 chords per fillet, and up to 96 (cx, cy, rx, ry) through-cutouts.
    Counterclockwise holes use 8–32 points each, at most 1536 in total.
    """
    points: list[_Point] = []
    for i, row in enumerate(_sequence(corners, "corners", 3, 16)):
        name = f"corners[{i}]"
        x, y = _sequence(row, name, 2, 2)
        points.append((_number(x, name + " x"), _number(y, name + " y")))
    rs = [_number(r, f"radii[{i}]") for i, r in enumerate(_sequence(radii, "radii", len(points), len(points)))]
    if any(r < 0 for r in rs):
        raise ValueError("radii must be nonnegative; use zero for a sharp corner")
    depth = _positive(depth, "depth")
    arc_steps = _integer(arc_steps, "arc_steps", 1, 12)
    hole_steps = _integer(hole_steps, "hole_steps", 8, 32)
    holes = _sequence(holes, "holes", 0, 96)
    if len(holes) * hole_steps > 1536:
        raise ValueError("holes × hole_steps must not exceed 1536 sampled vertices")
    x1, y1, x2, y2 = _bounds(points)
    minimum = _min_feature(x2 - x1, y2 - y1, depth)
    _require_span(depth, minimum, "depth")
    outer = _rounded_clockwise(points, rs, arc_steps, minimum)
    _strict_convex(outer, -1, "corners / radii sampled outline", minimum)
    outer32 = _quantized(outer)
    _strict_convex(outer32, -1, "corners / radii sampled outline at float32 precision")

    cutouts: list[list[_Point]] = []
    for i, row in enumerate(holes):
        name = f"holes[{i}]"
        x, y, w, h = _sequence(row, name, 4, 4)
        x, y = _number(x, name + " cx"), _number(y, name + " cy")
        rx, ry = _positive(w, name + " rx"), _positive(h, name + " ry")
        _require_span(min(rx, ry), minimum, name + " ellipse radii")
        cutouts.append([(x + rx * math.cos(j * math.tau / hole_steps),
                         y + ry * math.sin(j * math.tau / hole_steps)) for j in range(hole_steps)])
    _check_holes(outer, cutouts, minimum)
    _check_holes(outer32, [_quantized(loop) for loop in cutouts], 0.0, " at float32 precision")
    return {"points": [list(p) for p in outer], "depth": depth,
            "holes": [[list(p) for p in loop] for loop in cutouts]}


def _safe_name(value: object, name: str) -> str:
    if not isinstance(value, str) or not _SAFE_NAME.fullmatch(value) or value in _OBJECT_KEYS:
        raise ValueError(f"{name} must be a safe name (ASCII letters, digits, underscores, dots and hyphens; no reserved object keys)")
    return value


def radial_grip(
    *, id: str, parent: str, material: str, level: str, count: int,
    pitch_radius: float, radial_depth: float, axial_length: float, tangential_width: float,
    box_segments: int, max_triangles: int, phase_deg: float = 0,
) -> dict[str, Any]:
    """Return a budgeted 3–128 box repeat about the named +Y pivot.

    Phase is in degrees (±1e7), from +X toward −Z; instance extents are absolute.
    Use the factory's box_segments (1, 4 or 12) and a per-repeat triangle budget.
    The assembly author must ensure unique IDs and an available parent/material.
    """
    id = _safe_name(id, "id")
    parent = _safe_name(parent, "parent")
    material = _safe_name(material, "material")
    if not isinstance(level, str) or level not in ("macro", "meso", "micro"):
        raise ValueError("level must be macro, meso or micro")
    count = _integer(count, "count", 3, 128)
    if isinstance(box_segments, bool) or not isinstance(box_segments, int) or box_segments not in (1, 4, 12):
        raise ValueError("box_segments must be the factory tier's integer segment count (1, 4 or 12)")
    if isinstance(max_triangles, bool) or not isinstance(max_triangles, int) or max_triangles <= 0:
        raise ValueError("max_triangles must be a positive integer budget for this repetition")
    triangles = count * 12 * box_segments**2
    if triangles > max_triangles:
        raise ValueError(f"max_triangles cannot fit {triangles} triangles; reduce count or use a lower factory tier")
    pitch_radius = _positive(pitch_radius, "pitch_radius")
    radial_depth = _positive(radial_depth, "radial_depth")
    axial_length = _positive(axial_length, "axial_length")
    tangential_width = _positive(tangential_width, "tangential_width")
    phase_deg = _number(phase_deg, "phase_deg")

    inner = pitch_radius - radial_depth / 2
    outer = _number(math.hypot(pitch_radius + radial_depth / 2, tangential_width / 2),
                    "pitch_radius / radial_depth / tangential_width outer extent")
    minimum = _min_feature(2 * outer, axial_length)
    _require_span(inner, minimum, "pitch_radius minus half radial_depth")
    _require_span(radial_depth, minimum, "radial_depth")
    _require_span(axial_length, minimum, "axial_length")
    _require_span(tangential_width, minimum, "tangential_width")
    step = math.tau / count
    if 2 * math.atan2(tangential_width / 2, inner) >= step:
        raise ValueError("tangential_width overlaps adjacent inner corners; reduce width or count, or increase pitch_radius")
    # The relative floor is much larger than float32 matrix rounding at this
    # local radius. Enforce it on the gap as well as on the box dimensions.
    _require_span(inner * step - tangential_width, minimum, "tangential_width / count inner packing gap")
    return {
        "id": id, "parent": parent, "material": material, "level": level, "count": count,
        "primitive": "box", "instanceScale": [radial_depth, axial_length, tangential_width],
        "buildsGeometry": True,
        "placement": {"mode": "radial", "axis": [0, 1, 0], "radius": 2 * pitch_radius, "startAngleDeg": phase_deg},
    }
