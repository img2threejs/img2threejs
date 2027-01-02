"""A drawn part is built from its own drawing, or validation says why not; and it faces outwards."""

from __future__ import annotations

import copy
import json
import math
import re
import sys
import unittest
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
for _part in ("_shared", "stage2_spec", "stage3_build"):
    sys.path.insert(0, str(ROOT / _part))

from derive_geometry import derive_lathe_profile  # noqa: E402
from generate_threejs_factory import generate  # noqa: E402
from validate_sculpt_spec import validate_spec  # noqa: E402

CONE = [[0, -0.5], [0.3, -0.5], [0.1, 0.5], [0, 0.5]]
SLEEVE = [[0.2, -0.5], [0.3, -0.5], [0.3, 0.5], [0.2, 0.5], [0.2, -0.5]]
DRAWINGS: dict[str, tuple[str, dict[str, Any]]] = {
    "lathe": ("latheProfile", {"points": CONE, "segments": 24}),
    "extrude": ("profile2D", {"points": [[0, 0], [0, 0.1], [0.2, 0]], "depth": 0.1}),
    "ground-blade": ("bladeSpec", {"stations": [[0, 0.08, -0.09], [0.5, 0.08, -0.1], [0.88, 0, 0]]}),
    "tapered-sweep": ("taperedSweep", {"stations": [
        {"position": [0, 0, 0], "rx": 0.1, "rz": 0.1}, {"position": [0, 0.5, 0], "rx": 0, "rz": 0}]}),
}


def part_spec(primitive: str, descriptor: dict[str, Any] | None = None, **fields: Any) -> dict[str, Any]:
    """The strict-clean conformance fixture with one more part, which needs no attachment."""
    spec = json.loads((ROOT / "tests/fixtures/reference_target_conformance_spec.json").read_text(encoding="utf-8"))
    part = copy.deepcopy(next(item for item in spec["componentTree"] if item["id"] == "latch"))
    part.pop("attachment", None)
    part.pop("dimensions", None)
    notes = {key: value for key, value in (part.get("geometryDescriptor") or {}).items() if isinstance(value, str)}
    part.update({"id": "pot", "name": "Pot", "role": "ornament", "primitive": primitive,
                 "transform": {"position": [0, 0, 0], "rotation": [0, 0, 0], "scale": [1, 1, 1]},
                 "geometryDescriptor": {**notes, **(descriptor or {})}, **fields})
    spec["componentTree"].append(part)
    return spec


def reports(spec: dict[str, Any]) -> tuple[list[str], list[str]]:
    errors, warnings = validate_spec(spec)
    return [line for line in errors if "'pot'" in line], [line for line in warnings if "'pot'" in line]


class DrawnShape(unittest.TestCase):
    def assert_default_is_reported(self, spec: dict[str, Any], *words: str) -> None:
        errors, warnings = reports(spec)
        self.assertEqual(errors, [])
        self.assertEqual(len(warnings), 1, warnings)
        self.assertTrue(warnings[0].startswith("quality:"), warnings)
        for word in ("built-in default", *words):
            self.assertIn(word, warnings[0])

    def test_a_missing_drawing_fails_strict_quality(self) -> None:
        for primitive, (block, _) in DRAWINGS.items():
            with self.subTest(primitive=primitive):
                self.assert_default_is_reported(part_spec(primitive), f"geometryDescriptor.{block} is missing")
        self.assert_default_is_reported(part_spec("lathe", {"latheProfile": None}), "latheProfile is missing")
        self.assert_default_is_reported(
            part_spec("instanced-cluster", {"baseGeometry": "lathe"}), "latheProfile is missing")

    def test_a_drawing_in_the_wrong_place_is_named(self) -> None:
        drawing = DRAWINGS["lathe"][1]
        for descriptor, fields, found in (
            ({"profile": drawing}, {}, "geometryDescriptor.profile"),
            ({"lathe_profile": drawing}, {}, "geometryDescriptor.lathe_profile"),
            ({"profile2D": drawing}, {}, "geometryDescriptor.profile2D"),
            ({"points": CONE}, {}, "geometryDescriptor.points"),
            ({}, {"latheProfile": drawing}, "latheProfile beside geometryDescriptor"),
        ):
            with self.subTest(found=found):
                self.assert_default_is_reported(
                    part_spec("lathe", descriptor, **fields), f"(found {found},", "[radius, y]")

    def test_an_unusable_drawing_is_an_error(self) -> None:
        sweep = DRAWINGS["tapered-sweep"][1]["stations"]
        plate = DRAWINGS["extrude"][1]
        for primitive, block, problem in (
            ("lathe", CONE, "at least two [radius, y] points"),
            ("lathe", {"outline": CONE}, "found outline instead of points"),
            ("lathe", {"points": []}, "at least two"),
            ("lathe", {"points": [{"x": 0.1, "y": 0}, {"x": 0.1, "y": 0.3}]}, "[radius, y]"),
            ("lathe", {"points": [[0.1, 0], [math.nan, 1]]}, "at least two"),
            ("lathe", {"points": [[-0.1, 0], [-0.1, 0.3]]}, "radius above 0"),
            ("lathe", {"points": [[0.1, 0.2]] * 3}, "the same place"),
            ("extrude", {**plate, "points": plate["points"][:2]}, "at least three"),
            ("extrude", {**plate, "points": [[0, 0], [1, 1], [2, 2]]}, "on one line"),
            ("extrude", {**plate, "depth": "0.1"}, "depth is not a number"),
            ("ground-blade", {"stations": [[0, 0.1], [1, 0.1]]}, "[x, spineY, edgeY]"),
            ("ground-blade", {"stations": [[0, 0.1, 0], [0, 0.2, 0]]}, "the same place"),
            ("tapered-sweep", {"stations": sweep[:1]}, "at least two stations"),
            ("tapered-sweep", {"stations": [{"position": s["position"], "radius": 0.1} for s in sweep]}, "rx and rz"),
            ("tapered-sweep", {"stations": [{**s, "rx": 0, "rz": 0} for s in sweep]}, "0 at every station"),
        ):
            with self.subTest(primitive=primitive, block=block):
                errors, _ = reports(part_spec(primitive, {DRAWINGS[primitive][0]: block}))
                self.assertEqual(len(errors), 1, errors)
                self.assertIn(f"geometryDescriptor.{DRAWINGS[primitive][0]} cannot be built", errors[0])
                self.assertIn(problem, errors[0])

    def test_an_extrude_without_a_positive_depth_is_reported(self) -> None:
        for depth, words in (({}, "1 unit thick"), ({"depth": -0.1}, "inside out")):
            profile = {"points": DRAWINGS["extrude"][1]["points"], **depth}
            errors, warnings = reports(part_spec("extrude", {"profile2D": profile}))
            self.assertEqual((errors, len(warnings)), ([], 1))
            self.assertIn(words, warnings[0])

    def test_usable_drawings_and_parts_drawn_otherwise_stay_clean(self) -> None:
        for primitive, (block, drawing) in DRAWINGS.items():
            with self.subTest(primitive=primitive):
                self.assertEqual(reports(part_spec(primitive, {block: drawing})), ([], []))
        joint = {"parentId": "root", "parentSocket": "s", "localStart": [0, 0, 0], "localEnd": [0, 0.3, 0],
                 "contactType": "embedded", "embedDepth": 0.01, "gapTolerance": 0.002, "baseRadius": 0.02}
        sdf = {"primitives": [{"id": "ball", "type": "sphere", "center": [0, 0, 0], "radius": 0.2}], "resolution": 16,
               "bounds": {"min": [-1, -1, -1], "max": [1, 1, 1]}}
        for name, spec in {
            "a straight tube between two endpoints": part_spec("tube", attachment=joint),
            "an sdf labelled lathe": part_spec("lathe", {"sdf": sdf}, topologyClass="implicit"),
            "a box": part_spec("box"),
            "a bare disc": part_spec("lathe", {"latheProfile": {"points": [[0, 0], [0.3, 0]]}}),
            "a flat extrude": part_spec("extrude", {"profile2D": {**DRAWINGS["extrude"][1], "depth": 0}}),
        }.items():
            with self.subTest(name):
                self.assertEqual(reports(spec), ([], []))


class OutwardFaces(unittest.TestCase):
    """The meshes themselves are measured in tests/outward-faces.test.mjs, which needs three."""

    def emitted_points(self, points: list[list[float]]) -> list[list[float]]:
        source = generate(part_spec("lathe", {"latheProfile": {"points": points}}), "optimization-pass")
        return json.loads(re.search(r": buildLatheGeometry\((\{.*\})\);", source).group(1))["points"]

    def test_a_lathe_profile_is_emitted_in_the_order_that_faces_outwards(self) -> None:
        open_wall = [[0.2, -0.5], [0.3, 0.5]]
        for up in (CONE, SLEEVE, open_wall):
            with self.subTest(points=up):
                self.assertEqual(self.emitted_points(up), up)
                self.assertEqual(self.emitted_points(up[::-1]), up)
        for flat in ([[0, 0], [0.3, 0]], [[0.3, 0], [0, 0]]):
            self.assertEqual(self.emitted_points(flat), flat)

    def test_only_a_mirrored_scale_turns_the_faces_round(self) -> None:
        for scale, mirrored in (
            ([1, 2, 3], False), ([-1, 2, 3], True), ([1, -2, 3], True), ([-1, -2, 3], False), ([-1, -2, -3], True),
            ([0, -1, 1], False),
        ):
            for primitive in ("box", "ground-blade"):
                source = generate(part_spec(primitive, transform={"scale": scale}), "optimization-pass")
                with self.subTest(scale=scale, primitive=primitive):
                    self.assertEqual(len(re.findall(r"^    reverseFaces\(\w+\.scale\(", source, re.M)), mirrored)
                    self.assertEqual(source.count("function reverseFaces("), mirrored)


class ProfileFromPicture(unittest.TestCase):
    def test_a_bottle_stands_upright_and_faces_outwards(self) -> None:
        width, height = 60, 100  # A neck 13 px wide above a body 41 px wide.
        mask = [abs(x - 30) <= (6 if y < 40 else 20) for y in range(height) for x in range(width)]
        points = derive_lathe_profile(mask, width, height, samples=11)["points"]
        self.assertEqual([points[0][0], points[-1][0]], [0.2, 0.06])
        self.assertEqual(points[0][1], -0.5)
        self.assertEqual([y for _, y in points], sorted(y for _, y in points))

    def test_a_lying_subject_still_runs_from_left_to_right(self) -> None:
        width, height = 100, 60
        mask = [abs(y - 30) <= (6 if x < 40 else 20) for y in range(height) for x in range(width)]
        profile = derive_lathe_profile(mask, width, height, samples=11)
        self.assertEqual(profile["axis"], "horizontal")
        self.assertEqual([profile["points"][0], profile["points"][-1][0]], [[0.06, -0.5], 0.2])


if __name__ == "__main__":
    unittest.main()
