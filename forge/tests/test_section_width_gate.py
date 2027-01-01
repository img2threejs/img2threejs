"""A body whose plan view does not vary the way the spec says must not pass (#38)."""

from __future__ import annotations

import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FORGE = ROOT / "forge"
GATE = FORGE / "stage4_review" / "section_width_gate.py"
sys.path[:0] = [str(FORGE / "_shared"), str(FORGE / "stage2_spec"), str(FORGE / "stage4_review")]

from make_comparison_sheet import create_sheet, read_png, write_png_rgb  # noqa: E402
from validate_sculpt_spec import validate_spec  # noqa: E402

STATIONS = [(0.05, 0.30), (0.18, 0.375), (0.45, 0.352), (0.74, 0.385), (0.95, 0.318)]
TAPERED = [(0.0, 0.26), *STATIONS, (1.0, 0.27)]
# The shape in the report: rounded ends, one width between the axles.
STADIUM = [(0.0, 0.20), (0.05, 0.31), (0.12, 0.385), (0.88, 0.385), (0.95, 0.31), (1.0, 0.20)]
BOX = [(0.0, 0.4), (1.0, 0.4)]


def body(outline, name="car-body", scale=1.0, yaw=0.0, axes=(0, 1, 2)):
    """A closed prism with this plan outline (position, full width), 1 long and 0.25 high."""
    vertices, indices = [], []
    for at, width in outline:
        for y, z in ((0, -width / 2), (0, width / 2), (0.25, width / 2), (0.25, -width / 2)):
            point = [0.0, 0.0, 0.0]
            for axis, value in zip(axes, (at - 0.5, y, z)):
                point[axis] = value * scale
            x, y, z = point
            c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
            vertices.append([c * x + s * z + 7, y, -s * x + c * z - 3])
    for ring in range(len(outline) - 1):
        for k in range(4):
            a, b = 4 * ring + k, 4 * ring + (k + 1) % 4
            indices += [a, b, a + 4, b, b + 4, a + 4]
    last = 4 * (len(outline) - 1)
    indices += [0, 2, 1, 0, 3, 2, last, last + 1, last + 2, last, last + 2, last + 3]
    return {"id": name, "name": name, "vertices": vertices, "indices": indices}


def declaration(stations=STATIONS, **fields):
    return {"along": "x", "across": "z", "confidence": 0.5,
            "stations": [{"at": at, "width": width} for at, width in stations], **fields}


def spec(declared=None):
    component = {"id": "body", "name": "car-body", "primitive": "box"}
    if declared is not None:
        component["sectionWidths"] = declared
    return {"componentTree": [component]}


class SectionWidthGateTests(unittest.TestCase):
    def run_gate(self, the_spec, meshes, *flags):
        with tempfile.TemporaryDirectory() as tmp:
            for name, payload in (("spec.json", the_spec), ("meshes.json", {"meshes": meshes, "skipped": []})):
                (Path(tmp) / name).write_text(json.dumps(payload))
            result = subprocess.run(
                [sys.executable, "-B", str(GATE), "--spec", f"{tmp}/spec.json", "--geometry", f"{tmp}/meshes.json",
                 "--json", *flags], capture_output=True, text=True, check=False)
        report = json.loads(result.stdout) if result.returncode in (0, 1) and result.stdout else {}
        return result.returncode, report, result.stderr

    def assert_gate(self, code, the_spec, meshes, *flags):
        actual, report, stderr = self.run_gate(the_spec, meshes, *flags)
        self.assertEqual(actual, code, report.get("failures") or stderr)
        return report

    def test_a_constant_width_body_fails_and_the_tapered_one_passes(self):
        report = self.assert_gate(1, spec(declaration()), [body(STADIUM)])
        self.assertTrue(any("at 0.45: built width 0.385" in line for line in report["failures"]), report["failures"])
        built = self.assert_gate(0, spec(declaration()), [body(TAPERED)])["components"][0]["stations"]
        for row in built:
            self.assertAlmostEqual(row["built"], row["declared"], places=6)

    def test_a_constant_width_inside_the_tolerance_everywhere_still_fails(self):
        declared = declaration([(0.2, 0.385), (0.5, 0.355), (0.8, 0.385)])
        report = self.assert_gate(1, spec(declared), [body([(0.0, 0.37), (1.0, 0.37)])])
        self.assertEqual(len(report["failures"]), 1)
        self.assertIn("built width goes 0.370 to 0.370", report["failures"][0])
        self.assert_gate(0, spec(declared), [body([(0.0, 0.385), (0.2, 0.385), (0.5, 0.36), (0.8, 0.385), (1.0, 0.385)])])

    def test_half_of_a_declared_change_is_enough_and_less_is_not(self):
        declared = declaration([(0.2, 0.40), (0.5, 0.36), (0.8, 0.40)])
        for middle, code in ((0.379, 0), (0.381, 1)):   # of the change of 0.04: a little over half, a little under
            with self.subTest(middle=middle):
                outline = [(0.0, 0.40), (0.2, 0.40), (0.5, middle), (0.8, 0.40), (1.0, 0.40)]
                self.assert_gate(code, spec(declared), [body(outline)], "--tolerance", "0.09")

    def test_scale_position_and_orientation_do_not_change_the_verdict(self):
        along_z = declaration(along="z", across="x")
        upright = declaration(along="y", across="x")
        for scale in (0.01, 40.0):
            with self.subTest(scale=scale):
                self.assert_gate(0, spec(declaration()), [body(TAPERED, scale=scale)])
                self.assert_gate(1, spec(declaration()), [body(STADIUM, scale=scale)])
        for name, declared, options in (("along z", along_z, {"axes": (2, 1, 0)}), ("upright", upright, {"axes": (1, 2, 0)})):
            with self.subTest(name):
                self.assert_gate(0, spec(declared), [body(TAPERED, **options)])
                self.assert_gate(1, spec(declared), [body(STADIUM, **options)])
        self.assert_gate(0, spec(declaration()), [body(TAPERED, yaw=30)], "--yaw", "30")
        self.assert_gate(1, spec(declaration()), [body(STADIUM, yaw=30)], "--yaw", "30")

    def test_a_body_split_over_meshes_is_measured_as_one(self):
        half = len(TAPERED) // 2 + 1
        front, rear = body(TAPERED[:half], "nose"), body(TAPERED[half - 1:], "tail")
        mirror = body([(0.3, 0.6), (0.35, 0.6)], "mirrors")
        declared = spec(declaration(meshes=["nose", "Tail"]))
        self.assert_gate(0, declared, [front, rear, mirror])
        report = self.assert_gate(1, declared, [front, mirror])
        self.assertEqual(report["unmeasuredComponents"], ["body"])

    def test_a_declared_body_that_was_not_exported_is_not_a_pass(self):
        report = self.assert_gate(1, spec(declaration()), [body(TAPERED, "something-else")])
        self.assertEqual(report["unmeasuredComponents"], ["body"])
        self.assertEqual(report["components"], [])
        self.assertIn("no exported mesh named car-body or body", report["failures"][0])

    def test_names_outside_ascii_are_not_mixed_up(self):
        the_spec = spec(declaration())
        the_spec["componentTree"][0].update(id="\u8eca\u4f53", name="\u8eca\u4f53")
        meshes = [body(TAPERED, "\u8eca\u4f53"), body(BOX, "\u5c4b\u6839", scale=3)]
        self.assert_gate(0, the_spec, meshes)
        self.assert_gate(1, the_spec, meshes[1:])

    def test_a_body_meant_to_keep_one_width_passes(self):
        self.assert_gate(0, spec(declaration([(0.1, 0.4), (0.5, 0.4), (0.9, 0.4)])), [body(BOX)])

    def test_without_a_declaration_nothing_is_checked(self):
        report = self.assert_gate(0, spec(), [body(STADIUM), body(BOX, "wheel", scale=0.15)])
        self.assertEqual((report["components"], report["failures"]), ([], []))

    def test_unusable_input_is_an_error_not_a_verdict(self):
        good = [body(TAPERED)]
        for bad in (declaration(STATIONS[:2]), declaration(STATIONS[::-1]), declaration([(0, 0.3), (0.5, 0.3), (1, 0.3)]),
                    declaration(across="x"), declaration(confidence=None), declaration(meshes=[]), [],
                    declaration(mesh=["car-body", "nose"]), declaration(acros="z"),
                    declaration([(0.1, 0.3), (0.5, 10 ** 400), (0.9, 0.3)]),
                    {**declaration(), "stations": [{"at": a / 4, "width": 0.3, "wdith": 0.2} for a in (1, 2, 3)]}):
            with self.subTest(bad=bad):
                code, _, stderr = self.run_gate(spec(bad), good)
                self.assertEqual(code, 2)
                self.assertIn("sectionWidths", stderr)
        self.assertEqual(self.run_gate(spec(declaration()), [])[0], 2)
        broken = body(TAPERED)
        broken["vertices"][0][2] = math.nan
        self.assertEqual(self.run_gate(spec(declaration()), [broken])[0], 2)
        broken["vertices"][0][2] = 10 ** 400
        self.assertEqual(self.run_gate(spec(declaration()), [broken])[0], 2)
        self.assertEqual(self.run_gate(spec(declaration()), good, "--tolerance", "nan")[0], 2)

    def test_the_validator_checks_the_field_and_ignores_its_absence(self):
        fixture = FORGE / "tests/fixtures/reference_target_conformance_spec.json"
        plain = json.loads(fixture.read_text())
        before = validate_spec(plain)
        plain["componentTree"][0]["sectionWidths"] = declaration()
        self.assertEqual(validate_spec(plain), before)
        plain["componentTree"][0]["sectionWidths"] = declaration(STATIONS[:2])
        self.assertEqual(len(validate_spec(plain)[0]), len(before[0]) + 1)


class TopRenderPanelTests(unittest.TestCase):
    def test_the_top_view_is_added_whole_and_the_sheet_without_it_is_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            square, top = Path(tmp) / "square.png", Path(tmp) / "top.png"
            write_png_rgb(square, 40, 40, [(90, 90, 90)] * 1600)
            # Red nose, blue tail: a centre crop would lose both.
            write_png_rgb(top, 60, 20, ([(255, 0, 0)] * 5 + [(200, 200, 200)] * 50 + [(0, 0, 255)] * 5) * 20)
            plain, sheet = Path(tmp) / "plain.png", Path(tmp) / "sheet.png"
            without = create_sheet(square, square, plain, 128, 128, 6)
            with_top = create_sheet(square, square, sheet, 128, 128, 6, top)
            self.assertEqual(without["layout"], "left=reference,right=render")
            self.assertNotIn("topRender", without)
            self.assertIn("top-down", with_top["layout"])
            width, height, pixels = read_png(sheet)
            plain_width, plain_height, _ = read_png(plain)
            self.assertEqual((width, height), (plain_width + 384 + 6, plain_height))
            row = pixels[(height // 2) * width:(height // 2 + 1) * width]
            self.assertEqual(row[plain_width][:3], (255, 0, 0))
            self.assertEqual(row[plain_width + 383][:3], (0, 0, 255))


if __name__ == "__main__":
    unittest.main()
