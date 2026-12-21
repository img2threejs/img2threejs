"""Emit the local Three.js lens study's editable construction descriptors.

In a copy of the studies directory, with forge/stage2_spec on PYTHONPATH:
    python3 -B lens_parts.py --grip-count 48 > lens-parts.mjs

--grip-count (48..108, default 48) edits only the long zoom ribs. The visible
maximum barrel radius is the 35-unit reference; no physical scale is known.
The lathe and radial helper records use +Y; lens.mjs turns them onto +Z.
"""

from __future__ import annotations

import argparse
import json
import math
from typing import Any

from detail_shapes import radial_grip, shoulder_plate, stepped_sleeve


_RADIUS = 35
_COUNT_RANGE = range(48, 109)


def _grip_count(text: str) -> int:
    try:
        value = int(text)
        if value in _COUNT_RANGE:
            return value
    except ValueError:
        pass
    raise argparse.ArgumentTypeError("expected an integer in 48..108")


def _repeat(name: str, parent: str, material: str, count: int, pitch: float,
            depth: float, length: float, width: float, phase: float) -> dict[str, Any]:
    # The study adapter instances a one-segment box. The zoom crown is an
    # explicit Three.js refinement of its placement, not a second repeat.
    return radial_grip(
        id=name, parent=parent, material=material, count=count, level="micro",
        pitch_radius=pitch, radial_depth=depth, axial_length=length, tangential_width=width,
        phase_deg=phase, box_segments=1, max_triangles=108 * 12,
    )


def _iris_outline() -> list[tuple[float, float]]:
    def polar(radius: float, angle: float) -> tuple[float, float]:
        return radius * math.cos(angle), radius * math.sin(angle)

    # Swept leaves overlap radially, but their inner arc leaves a clear opening.
    tip, heel = polar(6.45, -0.29), polar(6.9, 0.88)
    rim_start, rim_end = polar(20.4, 0.77), polar(20.4, 2.32)
    outline = [tip]

    def curve(control: tuple[float, float], end: tuple[float, float]) -> None:
        start = outline[-1]
        for i in range(1, 17):
            t = i / 16
            u = 1 - t
            outline.append((
                u * u * start[0] + 2 * u * t * control[0] + t * t * end[0],
                u * u * start[1] + 2 * u * t * control[1] + t * t * end[1],
            ))

    curve(polar(6.1, 0.23), heel)
    curve(polar(14.6, 1.88), rim_end)
    outline.extend(polar(20.4, 2.32 + (0.77 - 2.32) * i / 20) for i in range(1, 20))
    outline.append(rim_start)
    curve(polar(13.2, 0.43), tip)
    return outline[:-1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--grip-count", type=_grip_count, default=48,
                        help="number of long zoom ribs, 48..108 (default: %(default)s)")
    count = parser.parse_args().grip_count
    zoom_pitch, zoom_depth = 33.94, 1.76
    parts = {
        "coordinateFrame": {
            "scaleReference": {"dimension": "maximum barrel radius", "units": _RADIUS, "MM_PER_UNIT": None},
        },
        "profiles": {
            "housing": stepped_sleeve(
                y0=-40.6, bore=25, chamfer=0.16, segments=128,
                bands=[(8.6, 28.6), (12.3, 30.05), (4.9, 30.75), (26.7, 32.9),
                       (1.55, 33.5), (4.85, 31.65), (6.6, 29.8), (6.2, 28.7)],
            ),
            "spacer": stepped_sleeve(y0=-19.65, bore=30.63, chamfer=0.11, segments=128,
                                     bands=[(0.64, 31.3), (3.53, 31.8), (0.57, 31.4)]),
            "zoomRubber": stepped_sleeve(y0=-14.77, bore=32.75, chamfer=0.12, segments=128,
                                         bands=[(1.05, 33.5), (24.57, 33.87), (1.1, 33.51)]),
            "focus": stepped_sleeve(y0=18.35, bore=29.67, chamfer=0.12, segments=128,
                                     bands=[(0.68, 30.62), (4.8, 31.15), (1.02, 30.67)]),
            "retaining": stepped_sleeve(y0=26.02, bore=24.68, chamfer=0.12, segments=128,
                                         bands=[(3.04, 29.75), (2.18, 28.97)]),
            # Knife edges on a continuous tube, behind rather than across the iris.
            "rearChamber": {"segments": 96, "points": [
                (25.16, -33.48), (25.16, -1.82), (16.8, -1.82),
                (16.8, -6.1), (15.88, -6.1), (15.7, -6.32), (15.81, -6.6),
                (16.8, -8.3), (16.8, -14.9), (14.78, -14.9), (14.6, -15.12),
                (14.71, -15.4), (16.8, -17.1), (16.8, -25), (13.98, -25),
                (13.8, -25.22), (13.91, -25.5), (16.8, -27.2), (16.8, -33.48),
                (25.16, -33.48),
            ]},
        },
        "repeats": {
            "zoomRibs": _repeat("Zoom-ribs", "Zoom-ring", "Elastomer", count, zoom_pitch, zoom_depth,
                                22.2, 0.385 * math.tau * (zoom_pitch - zoom_depth / 2) / count, 5),
            "fineGrip": _repeat("Filter-rim-knurl", "Filter-rim", "Anodized-metal", 108,
                                 29.86, 0.58, 2.72, 0.69, 5),
            "rearGrip": _repeat("Rear-flutes", "Rear-control-ring", "Polymer", 62,
                                 29.2, 1.55, 8.08, 1.7, 5),
        },
        "iris": {"outline": _iris_outline(), "count": 7, "depth": 0.23, "axialPitch": 0.28},
        "selectorBezel": shoulder_plate(corners=[(-5.1, -2.6), (4.8, -2.6), (5.7, 2.6), (-5.1, 2.6)],
                                        radii=[1.15, 1.08, 1.22, 1.15], depth=0.7,
                                        holes=[(0, 0, 3.5, 1.32)], hole_steps=24),
    }
    print("export default " + json.dumps(parts, allow_nan=False, separators=(",", ":")) + ";")


if __name__ == "__main__":
    main()
