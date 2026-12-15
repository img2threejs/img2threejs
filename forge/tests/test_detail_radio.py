"""Exercise the editable radio's actual Python-to-ES-module descriptor."""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
import subprocess
import sys
import unittest


ROOT = Path(__file__).resolve().parents[2]
STUDY = ROOT / "grimoire/build/studies/radio_parts.py"


def generate(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-B", str(STUDY), *args], text=True, capture_output=True,
        env={**os.environ, "PYTHONPATH": str(ROOT / "forge/stage2_spec")},
        timeout=10, check=False,
    )


def inside_clockwise(loop: list[list[float]], x: float, y: float) -> bool:
    return all((bx - ax) * (y - ay) < (by - ay) * (x - ax)
               for (ax, ay), (bx, by) in zip(loop, loop[1:] + loop[:1]))


class RadioDetailTest(unittest.TestCase):
    def read_parts(self, *args: str) -> tuple[str, dict]:
        result = generate(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.startswith("export default {"))
        self.assertTrue(result.stdout.endswith("};\n"))
        return result.stdout, json.loads(result.stdout.removeprefix("export default ")[:-2])

    def test_deterministic_module_and_isolated_flute_edit(self) -> None:
        default, rest = self.read_parts()
        self.assertEqual(default, self.read_parts("--flutes", "40")[0])
        for count in (20, 56):
            with self.subTest(count=count):
                _, edited = self.read_parts("--flutes", str(count))
                flutes = edited["tuner"].pop("flutes")
                self.assertEqual(flutes["count"], count)
                self.assertEqual({**flutes, "count": 40}, rest["tuner"]["flutes"])
                self.assertEqual({**edited, "tuner": {**edited["tuner"], "flutes": rest["tuner"]["flutes"]}}, rest)
                radial, axial, width = flutes["instanceScale"]
                pitch = flutes["placement"]["radius"] / 2
                self.assertGreater(math.tau * (pitch - radial / 2) / count - width, 0.5)
                self.assertGreater(axial, 1)
                self.assertEqual(flutes["placement"]["startAngleDeg"], 90)

    def test_invalid_edits_emit_no_module(self) -> None:
        for value in ("19", "57", "20.5", "NaN", "inf", "-inf", "1e999"):
            with self.subTest(value=value):
                result = generate(f"--flutes={value}")
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertIn("--flutes", result.stderr)

    def test_cabinet_returns_extend_beyond_the_registered_face(self) -> None:
        _, parts = self.read_parts()
        cabinet, grille = parts["cabinet"], parts["grille"]
        datum = parts["scaleReference"]["units"]
        self.assertEqual(datum, 140)
        shell = cabinet["shell"]
        returns = cabinet["returns"]
        left, right = returns["lateral"]
        self.assertGreater(left, right)
        self.assertGreater(right, 1)
        self.assertGreater(shell["depth"] + returns["aft"], 40)
        self.assertGreater(returns["crown"], 0.25)
        self.assertLess(returns["crown"], 1)
        shell_bottom = min(y for _, y in shell["points"])
        grille_bottom = min(y for _, y in grille["edge"]["points"])
        self.assertGreater(grille_bottom - shell_bottom, 4)
        self.assertEqual(grille["faceZ"], 19.4)

    def test_perforated_field_fits_frame_with_real_bore_and_backing_depth(self) -> None:
        _, parts = self.read_parts()
        grille = parts["grille"]
        columns, rows = grille["counts"]
        px, py = grille["pitch"]
        self.assertEqual((columns, rows), (64, 43))
        for x in (-columns * px / 2, columns * px / 2):
            for y in (grille["bottom"], grille["bottom"] + rows * py):
                self.assertTrue(inside_clockwise(grille["edge"]["points"], x, y))
        mouth, throat = grille["boreRadii"]
        self.assertGreater(mouth, throat)
        self.assertGreater(throat, 0.25)
        self.assertLess(2 * mouth, min(px, py))
        depth = grille["edge"]["depth"]
        bevel = grille["punchBevel"]
        self.assertGreater(depth - bevel, 0.22)
        self.assertGreater(bevel, 0.08)
        # Inscribed radii of the actual 12-sided punch, not its ideal circles.
        # At the bevel, throat and exit the projected intervals must overlap:
        # only their intersection can see through to the separate backing.
        mouth, throat = (r * math.cos(math.pi / 12) for r in (mouth, throat))
        for x, y in ((-52, 29), (53, -36)):
            with self.subTest(position=(x, y)):
                slope = math.hypot(x + 90.869, y - 233.438) / (303.538 - grille["faceZ"])
                limits = [(-mouth, mouth), (slope * bevel - throat, slope * bevel + throat),
                          (slope * depth - throat, slope * depth + throat)]
                self.assertGreater(min(b for _, b in limits) - max(a for a, _ in limits), 0.49)
        back = grille["faceZ"] - depth
        self.assertGreater(back - grille["backingZ"], 0.8)
        self.assertGreater(parts["cabinet"]["backDoor"]["depth"], 0.5)
        vents = parts["cabinet"]["vents"]
        centers = [tuple(sum(p[k] for p in hole) / len(hole) for k in (0, 1)) for hole in vents["holes"]]
        self.assertEqual(len(centers), 10)
        self.assertTrue(all(inside_clockwise(vents["points"], x, y) for x, y in centers))
        self.assertTrue(all(abs(x) > 20 and y > 7 for x, y in centers))

    def test_dial_stack_and_collar_leave_clearances_at_any_tuner_angle(self) -> None:
        _, parts = self.read_parts()
        dial, tuner = parts["dial"], parts["tuner"]
        self.assertGreater(dial["glassZ"] - dial["printZ"], 0.75)
        for x, y in dial["opening"]["points"]:
            self.assertTrue(inside_clockwise(dial["bezel"]["points"], x, y))
        points = tuner["collar"]["points"]
        self.assertEqual(points[0], points[-1])
        radii, stations = zip(*points)
        stem_radii, stem_stations = zip(*tuner["stem"]["points"])
        self.assertGreater(min(radii) - max(stem_radii), 0.25)
        self.assertGreater(min(stem_radii) - tuner["axleRadius"], 0.12)
        self.assertLess(tuner["turnZ"] + min(stem_stations), tuner["collarZ"] + max(stations))
        self.assertGreater(tuner["turnZ"] - (tuner["collarZ"] + max(stations)), 0.12)
        dial_bottom = dial["center"][1] + min(y for _, y in dial["bezel"]["points"])
        self.assertGreater(dial_bottom - (tuner["center"][1] + max(radii)), 0.35)
        self.assertGreater(max(radii) - tuner["openingRadius"], 1.5)
        self.assertGreater(tuner["travel"][1] - tuner["travel"][0], 95)

    def test_tuner_center_is_crowned_inside_its_recessed_roll(self) -> None:
        _, parts = self.read_parts()
        tuner = parts["tuner"]
        face_roll = tuner["faceRoll"]
        for outer, inner in zip(face_roll, face_roll[1:]):
            self.assertGreater(outer[0], inner[0])
        recesses = [depth for _, depth in face_roll]
        self.assertLess(face_roll[-1][0], 2.5)
        self.assertGreater(recesses[-1], 0.35)
        self.assertGreater(max(recesses) - recesses[-1], 0.25)
        self.assertLess(max(recesses), tuner["crownDepth"] / 4)


if __name__ == "__main__":
    unittest.main()
