"""Exercise the editable lens recipe via the same emission command as the study."""

import json
import math
import os
from pathlib import Path
import subprocess
import sys
import unittest
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
RECIPE = ROOT / "grimoire" / "build" / "studies" / "lens_parts.py"


def emit(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-B", str(RECIPE), *args],
        env={**os.environ, "PYTHONPATH": str(ROOT / "forge" / "stage2_spec")},
        check=False, capture_output=True, text=True,
    )


def radii_at(section: dict[str, Any], z: float) -> list[float]:
    points = section["points"]
    return sorted(
        r0 + (r1 - r0) * (z - z0) / (z1 - z0)
        for (r0, z0), (r1, z1) in zip(points, points[1:])
        if min(z0, z1) < z < max(z0, z1)
    )


def inside(loop: list[list[float]], x: float, y: float) -> bool:
    return sum(
        (y0 > y) != (y1 > y) and x < x0 + (x1 - x0) * (y - y0) / (y1 - y0)
        for (x0, y0), (x1, y1) in zip(loop, loop[1:] + loop[:1])
    ) % 2 == 1


class LensStudyTest(unittest.TestCase):
    def recipe(self, *args: str) -> dict[str, Any]:
        result = emit(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, "")
        self.assertTrue(result.stdout.startswith("export default "))
        self.assertTrue(result.stdout.endswith(";\n"))
        return json.loads(result.stdout[len("export default "):-2])

    def test_deterministic_hollow_section_and_recessed_controls(self) -> None:
        design = self.recipe()
        self.assertEqual(emit().stdout, emit().stdout)
        self.assertIsNone(design["coordinateFrame"]["scaleReference"]["MM_PER_UNIT"])
        profiles = design["profiles"]
        housing = profiles["housing"]
        self.assertEqual(housing["points"][0], housing["points"][-1])
        self.assertEqual(radii_at(housing, -36), [25, 28.6])
        self.assertEqual(radii_at(housing, 10), [25, 32.9])
        self.assertEqual(radii_at(housing, 30), [25, 28.7])
        self.assertGreater(radii_at(housing, 31.02)[0], 25, "front bore needs a real lead-in")
        zoom = profiles["zoomRubber"]
        self.assertGreater(radii_at(zoom, 0)[1], radii_at(housing, 0)[1])
        self.assertEqual(radii_at(zoom, 15), [])
        self.assertLess(radii_at(profiles["focus"], 21)[1], radii_at(zoom, 0)[1])
        bezel = design["selectorBezel"]
        self.assertGreater(bezel["depth"], 0)
        (opening,) = bezel["holes"]
        self.assertLess(min(x for x, _ in opening), 0)
        self.assertGreater(max(x for x, _ in opening), 0)

    def test_iris_opens_into_a_clear_baffled_rear_chamber(self) -> None:
        design = self.recipe()
        iris = design.get("iris")
        self.assertIsNotNone(iris, "the model must emit the actual leaf outline and stack")
        outline = iris["outline"]
        count, depth, step = (iris[key] for key in ("count", "depth", "axialPitch"))
        self.assertGreaterEqual(count, 5)
        self.assertGreater(step, depth, "overlapping faces need axial clearance")
        self.assertLess(step * (count - 1) + depth, 2, "the stack should fit the diaphragm seat")
        tunnel = design["profiles"]["rearChamber"]
        for z in (-29, -18, -9, -3):
            bore, wall = radii_at(tunnel, z)
            self.assertGreater(bore, 10, "no opaque stock on the clear path to the rear element")
            self.assertGreater(wall, 24, "the chamber must seat against the housing")
        for i in range(72):
            a = (i + 0.31) * math.tau / 72
            c = [math.cos(a - j * math.tau / count) for j in range(count)]
            s = [math.sin(a - j * math.tau / count) for j in range(count)]
            with self.subTest(angle=a):
                for radius in (0, 3, 5):
                    self.assertFalse(any(inside(outline, radius * x, radius * y) for x, y in zip(c, s)))
                for radius in (8, 13, 17):
                    self.assertTrue(any(inside(outline, radius * x, radius * y) for x, y in zip(c, s)))

    def test_grip_edit_retains_datum_and_changes_only_zoom_spacing(self) -> None:
        coarse = self.recipe("--grip-count", "48")
        fine = self.recipe("--grip-count=108")
        coarse_ribs = coarse["repeats"].pop("zoomRibs")
        fine_ribs = fine["repeats"].pop("zoomRibs")
        self.assertEqual(coarse, fine)
        self.assertEqual(coarse_ribs["placement"], fine_ribs["placement"])
        self.assertEqual(coarse_ribs["instanceScale"][:2], fine_ribs["instanceScale"][:2])
        self.assertGreater(coarse_ribs["instanceScale"][2], fine_ribs["instanceScale"][2])
        land = radii_at(coarse["profiles"]["zoomRubber"], 0)[1]
        angles = []
        for ribs, count in ((coarse_ribs, 48), (fine_ribs, 108)):
            self.assertEqual(ribs["count"], count)
            depth, length, width = ribs["instanceScale"]
            pitch = ribs["placement"]["radius"] / 2
            phase = math.radians(ribs["placement"]["startAngleDeg"])
            angles.append([phase + a * math.tau / count for a in range(count)])
            self.assertLess(pitch - depth / 2, land, "ribs must be embedded")
            self.assertGreater(pitch + depth / 2, land, "ribs must rise above the land")
            self.assertLessEqual(pitch + depth / 2, 35)
            period = math.tau * (pitch - depth / 2) / count
            self.assertGreaterEqual(period - width, 0.07)
            self.assertLess(width / period, 0.42, "preserve wide rubber valleys at either density")
            self.assertLess(length, 22.6, "preserve axial lands before both zoom shoulders")
        self.assertEqual(angles[0][0], angles[1][0])
        self.assertNotEqual(angles[0][1], angles[1][1])

    def test_invalid_count_does_not_emit_a_module(self) -> None:
        for invalid in ("47", "109", "48.5", "inf", "-inf", "NaN"):
            with self.subTest(invalid=invalid):
                result = emit(f"--grip-count={invalid}")
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertIn("--grip-count", result.stderr)
                self.assertIn("48..108", result.stderr)


if __name__ == "__main__":
    unittest.main()
