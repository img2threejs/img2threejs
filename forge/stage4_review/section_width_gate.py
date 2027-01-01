#!/usr/bin/env python3
"""Is the built body as wide, station by station, as the spec says it is?

A side or three-quarter view says almost nothing about how the width of a long body changes from end
to end, so a car body that is one constant width from axle to axle passes every silhouette gate. A
component can declare its widths instead:

    "sectionWidths": {
      "along": "x", "across": "z", "confidence": 0.5,
      "stations": [{"at": 0.1, "width": 0.33}, {"at": 0.5, "width": 0.36}, {"at": 0.9, "width": 0.31}]
    }

`at` is the position along the body, 0 to 1 from the low end of the axis. `width` is the full width
there divided by the body's length, so neither depends on scale. Both axes are axes of the exported
model. This gate cuts the exported meshes at each station and compares.

A photo rarely shows the plan view, so declared widths are usually the author's inference. The gate
proves that the model has the widths the spec states, never that the subject does.

Exit codes: 0 pass, or nothing declared; 1 a width is wrong or could not be measured; 2 bad input.
Pure Python 3.10+ stdlib.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "stage2_spec"))
from check_part_coverage import norm  # noqa: E402
from validate_sculpt_spec import validate_section_widths  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "_shared"))
from console import use_utf8_output  # noqa: E402

AXES = ("x", "y", "z")
# Fraction of the widest declared width. A starting value, not calibrated on real subjects.
DEFAULT_TOLERANCE = 0.05


def _key(name: Any) -> str:
    # norm() keeps ASCII only, so a name in another script would fold to nothing and match every other one.
    return norm(name) or str(name)


def _part(mesh: dict[str, Any], yaw: float) -> tuple[list[tuple[float, float, float]], list[tuple[int, int]]]:
    """World vertices, with a turn of `yaw` degrees about +Y undone, and the triangle edges."""
    cosine, sine = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    vertices = [
        (cosine * float(x) - sine * float(z), float(y), sine * float(x) + cosine * float(z))
        for x, y, z in mesh.get("vertices") or []
    ]
    if not all(map(math.isfinite, (value for vertex in vertices for value in vertex))):
        raise ValueError(f"mesh {mesh.get('name')!r} contains a non-finite vertex")
    indices = mesh.get("indices") or []
    if indices and isinstance(indices[0], (list, tuple)):
        indices = [index for triangle in indices for index in triangle]
    edges = {
        (min(a, b), max(a, b))
        for start in range(0, len(indices) - 2, 3)
        for a, b in ((indices[start], indices[start + 1]), (indices[start + 1], indices[start + 2]),
                     (indices[start + 2], indices[start]))
    }
    return vertices, sorted(edges)


def _extent(parts: list, axis: int) -> tuple[float, float]:
    values = [vertices[index][axis] for vertices, edges in parts for edge in edges for index in edge]
    return min(values), max(values)


def built_widths(parts: list, along: int, across: int, stations: list[float]) -> list[float]:
    """Width of the cut at each station, divided by the length. 0 where the cut meets no surface."""
    low, high = _extent(parts, along)
    length = high - low
    if length <= 0:
        raise ValueError(f"the mesh has no length along {AXES[along]}")
    widths = []
    for station in stations:
        plane = low + station * length
        hits = []
        for vertices, edges in parts:
            for first, second in edges:
                a, b = vertices[first], vertices[second]
                start, end = a[along] - plane, b[along] - plane
                if start == 0 or end == 0:
                    hits.extend(point[across] for point, offset in ((a, start), (b, end)) if offset == 0)
                elif (start < 0) != (end < 0):
                    hits.append(a[across] + (b[across] - a[across]) * start / (start - end))
        widths.append((max(hits) - min(hits)) / length if hits else 0.0)
    return widths


def compare_widths(stations: list[dict[str, Any]], built: list[float], tolerance: float) -> list[str]:
    allowed = tolerance * max(station["width"] for station in stations)
    failures = [
        f"at {station['at']:g}: built width {width:.3f} of the length, declared {station['width']:.3f} "
        f"(allowed difference {allowed:.3f})"
        for station, width in zip(stations, built)
        if abs(width - station["width"]) > allowed
    ]
    # A constant width halfway between two declared ones is inside the tolerance at both. So every
    # declared change larger than the tolerance must be followed at least halfway; the largest miss is named.
    unfollowed = []
    for i, first in enumerate(stations):
        for j in range(i + 1, len(stations)):
            change = stations[j]["width"] - first["width"]
            if abs(change) > allowed and (built[j] - built[i]) / change < 0.5:
                unfollowed.append((abs(change), i, j))
    if unfollowed:
        _, i, j = max(unfollowed)
        failures.append(
            f"from {stations[i]['at']:g} to {stations[j]['at']:g}: declared width goes "
            f"{stations[i]['width']:.3f} to {stations[j]['width']:.3f}, built width goes "
            f"{built[i]:.3f} to {built[j]:.3f}"
        )
    return failures


def analyze_section_widths(
    spec: dict[str, Any], geometry: Any, *, tolerance: float = DEFAULT_TOLERANCE, yaw: float = 0.0,
) -> dict[str, Any]:
    if not 0 <= tolerance < 1:
        raise ValueError("tolerance must be from 0 up to 1")
    raw = geometry.get("meshes") if isinstance(geometry, dict) else geometry
    if not isinstance(raw, list) or not raw:
        raise ValueError("geometry must be the meshes.json written by export_mesh_geometry.mjs")
    meshes = [(str(mesh.get("name") or mesh.get("id") or "?"), _part(mesh, yaw)) for mesh in raw]
    meshes = [(name, part) for name, part in meshes if part[1]]

    components: list[dict[str, Any]] = []
    failures: list[str] = []
    unmeasured: list[str] = []
    for component in spec.get("componentTree") or []:
        if not isinstance(component, dict) or component.get("sectionWidths") is None:
            continue
        declared, component_id = component["sectionWidths"], str(component.get("id"))
        errors: list[str] = []
        validate_section_widths(component_id, declared, errors)
        if errors:
            raise ValueError("; ".join(errors))
        # Without `meshes` one mesh is enough, named after the component's name or its id.
        wanted = [[name] for name in declared.get("meshes") or []] or [[component.get("name") or component_id, component_id]]
        found = [[part for name, part in meshes if _key(name) in map(_key, names)] for names in wanted]
        missing = [" or ".join(dict.fromkeys(names)) for names, parts in zip(wanted, found) if not parts]
        if missing:
            unmeasured.append(component_id)
            failures.append(f"{component_id}: not measured, no exported mesh named {', '.join(missing)}")
            continue
        stations = declared["stations"]
        built = built_widths(
            [part for parts in found for part in parts], AXES.index(declared["along"]), AXES.index(declared["across"]),
            [station["at"] for station in stations],
        )
        problems = compare_widths(stations, built, tolerance)
        failures.extend(f"{component_id}: {problem}" for problem in problems)
        components.append({
            "id": component_id,
            "along": declared["along"],
            "across": declared["across"],
            "confidence": declared["confidence"],
            "evidenceRefs": declared.get("evidenceRefs") or [],
            "stations": [
                {"at": station["at"], "declared": station["width"], "built": round(width, 6)}
                for station, width in zip(stations, built)
            ],
            "passed": not problems,
        })
    return {
        "passed": not failures,
        "tolerance": tolerance,
        "components": components,
        "failures": failures,
        "unmeasuredComponents": unmeasured,
    }


def _format_summary(result: dict[str, Any]) -> str:
    lines = []
    for component in result["components"]:
        source = ", ".join(component["evidenceRefs"]) or "no evidenceRefs, the author's inference"
        lines.append(f"{component['id']}: width along {component['along']}, across {component['across']} "
                     f"(confidence {component['confidence']:g}; {source})")
        lines.append("  at        " + "".join(f"{row['at']:>7g}" for row in component["stations"]))
        lines.append("  declared  " + "".join(f"{row['declared']:>7.3f}" for row in component["stations"]))
        lines.append("  built     " + "".join(f"{row['built']:>7.3f}" for row in component["stations"]))
    lines.extend(f"FAIL {failure}" for failure in result["failures"])
    if not result["passed"]:
        lines.append("verdict: GATE FAILURE")
    elif result["components"]:
        lines.append("verdict: PASS")
    else:
        lines.append("verdict: NOTHING DECLARED, no width was checked")
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--spec", type=Path, required=True)
    parser.add_argument("--geometry", type=Path, required=True, help="meshes.json from export_mesh_geometry.mjs")
    parser.add_argument("--tolerance", type=float, default=DEFAULT_TOLERANCE,
                        help="allowed difference, as a fraction of the widest declared width (default %(default)s)")
    parser.add_argument("--yaw", type=float, default=0.0,
                        help="degrees the body is turned about +Y in the exported scene; undone before measuring")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        result = analyze_section_widths(
            json.loads(args.spec.read_text(encoding="utf-8")),
            json.loads(args.geometry.read_text(encoding="utf-8")),
            tolerance=args.tolerance, yaw=args.yaw,
        )
    except (OSError, ValueError, TypeError, AttributeError, IndexError, KeyError, OverflowError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2) if args.json else _format_summary(result))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    use_utf8_output()
    raise SystemExit(main(sys.argv[1:]))
