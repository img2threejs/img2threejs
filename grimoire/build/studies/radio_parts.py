"""Emit the Seaward pocket radio's editable descriptors as an ES module.

Run with the core forge/stage2_spec on PYTHONPATH. The unflared upper
mold datum is X -70..70; the photograph does not establish mm per unit.
"""

from __future__ import annotations

import argparse
import json
from typing import Any

from detail_shapes import radial_grip, shoulder_plate, stepped_sleeve


DEFAULT_FLUTES = 40
MIN_FLUTES = 20
MAX_FLUTES = 56


def rectangle(left: float, bottom: float, right: float, top: float) -> list[tuple[float, float]]:
    return [(left, bottom), (left, top), (right, top), (right, bottom)]


def build_parts(flutes: int = DEFAULT_FLUTES) -> dict[str, Any]:
    if type(flutes) is not int or not MIN_FLUTES <= flutes <= MAX_FLUTES:
        raise ValueError(f"--flutes must be an integer in {MIN_FLUTES}..{MAX_FLUTES}")

    # Cabinet coordinates apply to both halves. The rear fittings are original
    # inferences, authored viewed from behind (local +Z becomes cabinet -Z).
    cabinet = {
        "shell": shoulder_plate(
            corners=[(-71.6, -48.1), (-70, 44.85), (-35, 46.03), (12, 46.39),
                     (49, 45.68), (70, 44.65), (71.55, -48.1)],
            radii=[6.1, 7.1, 90, 90, 90, 6.5, 5.4], depth=36.8, arc_steps=10,
        ),
        # The depth and crown of the returns are inferences from the outline.
        "returns": {"lateral": [3.8, 2.8], "aft": 3.4, "crown": 0.58},
        "liner": shoulder_plate(
            corners=[(-68.6, -44.2), (-68.7, 35.7), (68.7, 35.45), (68.35, -44.05)],
            radii=[4.5, 4.8, 4.4, 4.5], depth=1.8, arc_steps=8,
        ),
        "brow": shoulder_plate(
            corners=[(-66.8, 35.05), (-66.1, 42.65), (66.6, 42.35), (67, 34.95)],
            radii=[2.15, 2.6, 2.35, 2.15], depth=1.1, arc_steps=7,
        ),
        "backDoor": shoulder_plate(
            corners=[(-51.8, -37.2), (-53, -4.2), (52.2, -4.4), (52.2, -37.2)],
            radii=[4.1, 3.3, 3.7, 4.1], depth=1.1, arc_steps=8,
        ),
        "vents": shoulder_plate(
            corners=rectangle(-57.7, 4.7, 57.7, 35.1), radii=[4, 4, 4, 4], depth=1.0,
            holes=[(x, y, 19.1, 0.92) for x in (-27, 27) for y in (9.35, 14.45, 19.55, 24.65, 29.75)],
            arc_steps=8, hole_steps=32,
        ),
        "foot": shoulder_plate(
            corners=rectangle(-9.5, -7.9, 9.5, 7.9), radii=[2.5, 2.5, 2.5, 2.5], depth=1.55,
        ),
        "socket": stepped_sleeve(y0=0, bands=[(0.64, 3.5), (0.52, 3.98)], bore=1.8,
                                 chamfer=0.14, segments=48),
    }
    grille = {
        "edge": shoulder_plate(
            corners=rectangle(-67.0, -43.0, 67.0, 34.65), radii=[2.7, 3.0, 3.2, 2.8],
            depth=0.43, arc_steps=8,
        ),
        "counts": [64, 43],
        "pitch": [2.055, 1.74],
        "bottom": -41.6,
        "faceZ": 19.4,
        "backingZ": 17.38,
        # The woven backing is open around the fixed tuner axle.
        "axleOpening": 3.2,
        "boreRadii": [0.568, 0.445],
        "punchBevel": 0.14,
    }
    dial = {
        "center": [45.1, 16.45],
        "bezel": shoulder_plate(
            corners=[(-19.2, -14.45), (-19.8, 14.75), (19.95, 14.45), (19.95, -14.38)],
            radii=[3.1, 3.6, 3.4, 3.05], depth=1.78, arc_steps=9,
        ),
        "opening": shoulder_plate(
            corners=[(-16.7, -11.94), (-17.1, 12.26), (17.46, 12.05), (17.46, -11.93)],
            radii=[2.0, 2.35, 2.2, 2.0], depth=0.46, arc_steps=9,
        ),
        "printZ": 19.4,
        "glassZ": 20.19,
        # The sheet is cut this far around the scale plate; the bezel seats on the face.
        "cutawayClearance": 0.1,
    }
    tuner = {
        "center": [43, -13.7],
        # The collar flange seats on the grille face; its pilot drops through
        # the sheet cutaway with clearance. Perforations stop at openingRadius.
        "collarZ": 19.4,
        "collar": stepped_sleeve(
            y0=-0.9, bands=[(0.9, 11.75), (0.59, 15.13), (0.41, 14.74)],
            bore=10.74, chamfer=0.12, segments=128,
        ),
        "cutawayRadius": 12.0,
        "openingRadius": 13.2,
        "turnZ": 20.58,
        "crownDepth": 4.82,
        # Radial stations, inset in Z from the high lip. The shallow center
        # rises from the bottom of the dish without overtaking the lip.
        "faceRoll": [(12.22, 0.20), (11.67, 0.62), (10.63, 0.85), (8.75, 0.73), (5.6, 0.58), (1.75, 0.50)],
        "axleRadius": 3.0,
        "stem": stepped_sleeve(y0=-1.445, bands=[(2.15, 10.35)], bore=3.16, chamfer=0.15, segments=96),
        "travel": [-51, 53],
        "flutes": radial_grip(
            id="Tuner-flutes", parent="Tuning-knob-pivot", material="Tuner-elastomer",
            level="micro", count=flutes, pitch_radius=14.38, radial_depth=0.44,
            axial_length=2.2, tangential_width=0.43, phase_deg=90,
            # The study adapter uses one segment per box, not the factory's hero tier.
            box_segments=1, max_triangles=MAX_FLUTES * 12,
        ),
    }
    return {
        "scaleReference": {"name": "unflared upper cabinet mold datum (X -70..70)", "units": 140, "MM_PER_UNIT": None},
        "cabinet": cabinet, "grille": grille, "dial": dial, "tuner": tuner,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--flutes", type=int, default=DEFAULT_FLUTES,
        help=f"tuner crown and side flute count, {MIN_FLUTES}..{MAX_FLUTES} (default: %(default)s)",
    )
    args = parser.parse_args()
    try:
        parts = build_parts(args.flutes)
    except ValueError as error:
        parser.error(str(error))
    print(f"export default {json.dumps(parts, allow_nan=False, separators=(',', ':'))};")


if __name__ == "__main__":
    main()
