"""Geometry and data-contract tests for the procedural detail constructors."""

import json
import math
import struct
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "stage2_spec"))
from detail_shapes import radial_grip, shoulder_plate, stepped_sleeve


def signed_area(loop):
    return sum(x * v - y * u for (x, y), (u, v) in zip(loop, loop[1:] + loop[:1])) / 2


def at_height(loop, y):
    return sorted(
        x + (u - x) * (y - h) / (k - h)
        for (x, h), (u, k) in zip(loop, loop[1:])
        if min(h, k) < y < max(h, k)
    )


class DetailShapesTest(unittest.TestCase):
    def assert_invalid(self, author, args, cases):
        for field, value in cases:
            with self.subTest(field=field, value=repr(value) if type(value) is not int else "integer"):
                with self.assertRaisesRegex(ValueError, field):
                    author(**(args | {field: value}))

    def test_sleeve_axis_section_rim_shoulders_and_continuous_bore(self):
        section = stepped_sleeve(y0=-2, bands=[(2, 4), (3, 5)], bore=2, chamfer=0.125, segments=64)
        self.assertEqual(set(section), {"points", "segments"})
        self.assertEqual(section["segments"], 64)
        points = section["points"]
        self.assertEqual(points, [
            [4, -1], [4, -0.125], [4.125, 0], [4.875, 0], [5, 0.125],
            [5, 2.875], [4.875, 3], [2.125, 3], [2, 2.875], [2, -1.875],
            [2.125, -2], [3.875, -2], [4, -1.875], [4, -1],
        ])
        self.assertEqual(signed_area(points), 13 - 2 * 0.125**2)
        facets = [(u - x, v - y) for (x, y), (u, v) in zip(points, points[1:]) if u != x and v != y]
        self.assertEqual(len(facets), 6)
        self.assertTrue(all(abs(dx) == abs(dy) == 0.125 for dx, dy in facets))
        for y, wall in [(-1.9375, [2.0625, 3.9375]), (-1.5, [2, 4]),
                        (0.5, [2, 5]), (2.9375, [2.0625, 4.9375])]:
            self.assertEqual(at_height(points, y), wall)
        reversed_step = stepped_sleeve(y0=0, bands=[(2, 5), (3, 4)], bore=2, chamfer=0.125)
        self.assertEqual(at_height(reversed_step["points"], 2 - 0.0625), [2, 4.9375])
        self.assertEqual(at_height(reversed_step["points"], 2 + 0.0625), [2, 4.0625])

    def test_sleeve_measured_inner_diameter_preserves_outer_stations(self) -> None:
        for diameter in (3.0, 4.5):
            with self.subTest(diameter=diameter):
                points = stepped_sleeve(
                    y0=-3, bands=[(3, 6), (4, 7)], bore=diameter / 2, chamfer=0.25,
                )["points"]
                for height, outer_radius in ((-1, 6), (2, 7)):
                    inner, outer = at_height(points, height)
                    self.assertEqual(2 * inner, diameter)
                    self.assertEqual(outer, outer_radius)

    def test_sleeve_near_local_zero_preserves_small_bevels_in_float32(self) -> None:
        points = stepped_sleeve(y0=0, bands=[(2, 4)], bore=2, chamfer=0.01)["points"]
        point32 = struct.Struct("ff")
        rounded = [point32.unpack(point32.pack(*point)) for point in points]
        inner, outer = at_height(rounded, 0.005)
        self.assertAlmostEqual(inner, 2.005, places=6)
        self.assertAlmostEqual(outer, 3.995, places=6)

    def test_sleeve_rejects_bad_edges_tiny_webs_and_erased_bevels(self):
        args = dict(y0=0, bands=[(2, 4), (3, 5)], bore=2, chamfer=0.125)
        self.assert_invalid(stepped_sleeve, args, [
            ("bands", []), ("bands", [(1, 4)] * 25), ("bands", "24"), ("bands", 24),
            ("bands", range(10**30)), ("bands", [(2, 4, 5)]), ("bands", [None]), ("bands", [(0, 4)]),
            ("bands", [(True, 4)]), ("bands", [(2, 4), (3, 4)]), ("bands", [(2, 1)]),
            ("bands", [(2, 4), (3, 4.25)]), ("bands", [(0.255, 4)]),
            ("bore", 0), ("bore", 0.0001), ("bore", 0.001), ("bore", float("nan")),
            ("chamfer", 0), ("chamfer", 0.0002), ("chamfer", 0.5), ("chamfer", True),
            ("segments", 11), ("segments", 129), ("segments", 64.0), ("segments", True),
            ("y0", float("inf")), ("y0", 10**1000),
        ])
        with self.assertRaisesRegex(ValueError, r"y0|chamfer"):
            stepped_sleeve(y0=1_000_000, bands=[(2, 4)], bore=2, chamfer=0.01)
        with self.assertRaisesRegex(ValueError, r"bore|bands"):
            stepped_sleeve(y0=0, bands=[(0.01, 0.001)], bore=0.00095, chamfer=0.0001)

    def test_plate_tangent_trim_winding_and_reversal_carry_the_radii(self):
        corners = [(0, 0), (0, 6), (8, 6), (8, 0)]
        radii = [1, 0, 0.5, 0]
        kwargs = dict(depth=0.625, holes=[(4, 3, 1, 0.5)], arc_steps=2)
        plate = shoulder_plate(corners=corners, radii=radii, **kwargs)
        self.assertEqual(set(plate), {"points", "depth", "holes"})
        self.assertEqual(plate["depth"], 0.625)
        self.assertEqual(plate, shoulder_plate(corners=corners[::-1], radii=radii[::-1], **kwargs))
        points = plate["points"]
        self.assertEqual(points[0], [1, 0])
        self.assertAlmostEqual(points[1][0], 1 - math.sqrt(0.5))
        self.assertAlmostEqual(points[1][1], 1 - math.sqrt(0.5))
        self.assertEqual(points[2:5], [[0, 1], [0, 6], [7.5, 6]])
        self.assertEqual(points[6:], [[8, 5.5], [8, 0]])
        self.assertEqual(math.dist(points[2], points[3]), 5)
        self.assertAlmostEqual(signed_area(points), -(48 - 1.25 * (1 - math.sqrt(0.5))))
        hole = plate["holes"][0]
        self.assertEqual(len(hole), 16)
        self.assertEqual(hole[0], [5, 3])
        self.assertEqual(hole[4], [4, 3.5])
        self.assertEqual(hole[8], [3, 3])
        self.assertEqual(hole[12], [4, 2.5])
        self.assertAlmostEqual(signed_area(hole), 8 * 0.5 * math.sin(math.tau / 16))
        self.assertEqual(len(set(map(tuple, points))), len(points))
        self.assertEqual(len(set(map(tuple, hole))), len(hole))

    def test_plate_acute_corner_uses_angle_not_radius_as_tangent_distance(self):
        plate = shoulder_plate(corners=[(0, 0), (0, 6), (8, 0)], radii=[0, 0, 0.5], depth=1, arc_steps=1)
        entry, exit = plate["points"][2:]
        self.assertAlmostEqual(entry[0], 6.8)
        self.assertAlmostEqual(entry[1], 0.9)
        self.assertEqual(exit, [6.5, 0])
        self.assertAlmostEqual(math.dist(plate["points"][1], entry), 8.5)

    def test_plate_rejects_self_intersections_even_with_consistent_local_turns(self):
        ring = [(math.cos(i * math.tau / 5), math.sin(i * math.tau / 5)) for i in range(5)]
        pentagram = [ring[i] for i in (0, 2, 4, 1, 3)]
        for corners in [pentagram, pentagram[::-1], [(0, 0), (2, 2), (2, 0), (0, 2)],
                        [(0, 0), (2, 0), (2, 2), (1, 1), (0, 2)],
                        [(0, 0), (2, 0), (2, 0), (0, 2)], [(0, 0), (1, 0), (2, 0), (2, 2), (0, 2)]]:
            with self.subTest(corners=corners), self.assertRaisesRegex(ValueError, "corners"):
                shoulder_plate(corners=corners, radii=[0] * len(corners), depth=1)

    def test_plate_rejects_malformed_and_unresolvable_features(self):
        args = dict(corners=[(0, 0), (0, 4), (4, 4), (4, 0)], radii=[0] * 4, depth=0.5)
        self.assert_invalid(shoulder_plate, args, [
            ("corners", {}), ("corners", [None] * 4), ("corners", [(0, 0, 0)] * 4),
            ("corners", [(0, 0), (0, 4), (True, 4), (4, 0)]), ("corners", [(0, 0)] * 17),
            ("corners", [(0, 0), (0, 4), (10**1000, 4), (4, 0)]),
            ("radii", [0, 0]), ("radii", [0, -1, 0, 0]), ("radii", [0, True, 0, 0]),
            ("radii", [0, 0.001, 0, 0]), ("radii", [2.1, 2.1, 0, 0]),
            ("radii", [1.999, 1.999, 0, 0]), ("radii", float("nan")),
            ("depth", 0), ("depth", 0.001), ("depth", float("nan")), ("depth", True),
            ("depth", 1e100), ("arc_steps", 0), ("arc_steps", 13), ("arc_steps", 6.0),
            ("arc_steps", False), ("hole_steps", 7), ("hole_steps", 33), ("hole_steps", True),
            ("hole_steps", 16.0), ("holes", None), ("holes", "oval"), ("holes", [(2, 2, 1)]),
            ("holes", [(2, 2, False, 1)]), ("holes", [(2, 2, 1, -1)]),
            ("holes", [(2, 2, 1, 0.001)]), ("holes", [(2, 2, 1, 1)] * 97),
        ])
        with self.assertRaisesRegex(ValueError, r"corners|radii"):
            shoulder_plate(corners=[(1e6, 0), (1e6, 4), (1e6 + 4, 4), (1e6 + 4, 0)],
                           radii=[0.02] * 4, depth=0.5)
        with self.assertRaisesRegex(ValueError, "corners.*wide"):
            shoulder_plate(corners=[(0, 0), (1, 1), (0.5, 0.50001)], radii=[0, 0, 0], depth=0.5)

    def test_plate_holes_need_material_webs_and_fit_sampled_rounding_after_float32(self):
        args = dict(corners=[(0, 0), (0, 8), (8, 8), (8, 0)], radii=[2, 0, 0, 0], depth=1, arc_steps=1)
        self.assert_invalid(shoulder_plate, args, [
            ("holes", [(1, 1, 0.2, 0.2)]),  # inside the exact round, outside the sampled chord
            ("holes", [(6, 1, 1, 1)]),  # tangent to a straight edge
            ("holes", [(6, 1.004, 1, 1)]),  # inside, with less than 0.008 material web
            ("holes", [(3, 4, 1, 1), (4, 4, 1, 1)]),  # crossing
            ("holes", [(3, 4, 1, 1), (5, 4, 1, 1)]),  # touching
            ("holes", [(3, 4, 1, 1), (5.004, 4, 1, 1)]),  # nearly touching
            ("holes", [(3, 4, 1, 1), (3.1, 4.1, 0.2, 0.2)]),  # nested
        ])
        separated = shoulder_plate(**args, holes=[(3, 4, 1, 1), (5.02, 4, 1, 1)])
        self.assertAlmostEqual(min(p[0] for p in separated["holes"][1]) - 4, 0.02)
        with self.assertRaisesRegex(ValueError, r"holes.*float32"):
            shoulder_plate(corners=[(1e6, 0), (1e6, 4), (1e6 + 4.01, 4), (1e6 + 4.01, 0)],
                           radii=[0] * 4, depth=0.5, holes=[(1e6 + 3.75, 2, 0.25, 0.3)], hole_steps=8)
        with self.assertRaisesRegex(ValueError, r"holes.*float32"):
            shoulder_plate(corners=[(1e6, 0), (1e6, 4), (1e6 + 4, 4), (1e6 + 4, 0)],
                           radii=[0] * 4, depth=0.5, hole_steps=8,
                           holes=[(1e6 + 1.745, 2, 0.25, 0.3), (1e6 + 2.255, 2, 0.25, 0.3)])

    def test_plate_supports_staggered_holes_and_bounds_total_samples(self):
        args = dict(corners=[(0, 0), (0, 12), (32, 12), (32, 0)], radii=[0, 0, 0, 0], depth=0.5)
        staggered = [(2 + 4 * col + (2 if row == 1 else 0), 3 + 3 * row, 1, 0.65)
                     for row, width in enumerate((7, 6, 7)) for col in range(width)]
        plate = shoulder_plate(**args, holes=staggered, hole_steps=32)
        self.assertEqual([len(hole) for hole in plate["holes"]], [32] * 20)
        for (cx, cy, rx, ry), hole in zip(staggered, plate["holes"]):
            self.assertEqual(hole[0], [cx + rx, cy])
            self.assertAlmostEqual(signed_area(hole), 16 * rx * ry * math.sin(math.tau / 32))
        grid = [(1 + 2 * col, 1 + row * 2, 0.4, 0.4) for row in range(6) for col in range(16)]
        self.assertEqual(sum(map(len, shoulder_plate(**args, holes=grid)["holes"])), 1536)
        with self.assertRaisesRegex(ValueError, r"hole_steps|holes"):
            shoulder_plate(**args, holes=grid, hole_steps=17)

    def test_grip_layout_preserves_pivot_units_phase_and_exported_cost(self):
        args = dict(id="focus-grip", parent="focus-pivot", material="rubber.1", level="micro", count=96,
                    pitch_radius=10, radial_depth=1, axial_length=3, tangential_width=0.5, box_segments=4)
        grip = radial_grip(**args, phase_deg=-22.5, max_triangles=96 * 192)
        self.assertEqual(grip, {
            "id": "focus-grip", "parent": "focus-pivot", "material": "rubber.1", "level": "micro",
            "count": 96, "primitive": "box", "instanceScale": [1, 3, 0.5], "buildsGeometry": True,
            "placement": {"mode": "radial", "axis": [0, 1, 0], "radius": 20, "startAngleDeg": -22.5},
        })
        self.assertEqual(radial_grip(**args, max_triangles=100_000)["placement"]["startAngleDeg"], 0)
        with self.assertRaisesRegex(ValueError, r"max_triangles.*165888"):
            radial_grip(**(args | {"box_segments": 12}), max_triangles=100_000)
        with self.assertRaisesRegex(ValueError, "max_triangles"):
            radial_grip(**args, max_triangles=96 * 192 - 1)

    def test_grip_rejects_unsafe_names_collisions_and_invalid_inputs(self):
        args = dict(id="grip", parent="pivot", material="rubber", level="meso", count=96, pitch_radius=10,
                    radial_depth=1, axial_length=3, tangential_width=0.5, box_segments=1, max_triangles=100_000)
        self.assert_invalid(radial_grip, args, [
            ("id", "\nthrow Error()"), ("id", "grip\u2028throw"), ("id", "grip\u2029throw"),
            ("id", "grip\x00"), ("id", "grip/*"), ("id", "x//y"), ("id", False),
            ("parent", "  "), ("parent", "__proto__"), ("material", ""), ("material", {}),
            ("level", "ultra"), ("level", []), ("count", 2), ("count", 129), ("count", True),
            ("count", 3.0), ("pitch_radius", 0.5), ("pitch_radius", 10**1000),
            ("radial_depth", -1), ("radial_depth", 0.001), ("axial_length", float("inf")),
            ("axial_length", 0.001), ("tangential_width", 0), ("tangential_width", 0.65),
            ("tangential_width", 0.61),  # fits angularly; inadequate projected inner gap
            ("phase_deg", float("nan")), ("phase_deg", 1e200), ("phase_deg", True),
            ("box_segments", 2), ("box_segments", 4.0), ("box_segments", True),
            ("max_triangles", 0), ("max_triangles", 100_000.0), ("max_triangles", True),
        ])

    def test_json_rebuilds_are_identical_and_dimensions_edits_are_independent(self):
        def build(bore=2, port_x=4, phase=15):
            return {
                "latheProfile": stepped_sleeve(y0=0, bands=[(2, 4)], bore=bore, chamfer=0.125),
                "profile2D": shoulder_plate(corners=[(0, 0), (8, 0), (8, 6), (0, 6)],
                                            radii=[0.25] * 4, depth=1, holes=[(port_x, 3, 1, 1)]),
                "repetitionSystems": [radial_grip(id="grip", parent="pivot", material="mat", level="macro",
                                                  count=24, pitch_radius=6, radial_depth=0.5, axial_length=1,
                                                  tangential_width=0.2, phase_deg=phase, box_segments=1,
                                                  max_triangles=288)],
            }

        original = build()
        payload = json.dumps(original, allow_nan=False)
        self.assertEqual(payload, json.dumps(build(), allow_nan=False))
        self.assertEqual(original, json.loads(payload))
        edited = build(bore=2.5, port_x=4.5, phase=30)
        self.assertEqual(max(p[0] for p in edited["latheProfile"]["points"]), 4)
        self.assertEqual(min(p[0] for p in edited["latheProfile"]["points"]), 2.5)
        self.assertEqual(edited["profile2D"]["points"], original["profile2D"]["points"])
        self.assertEqual(edited["profile2D"]["holes"][0][0], [5.5, 3])
        self.assertEqual(edited["repetitionSystems"][0]["placement"]["startAngleDeg"], 30)
        original["latheProfile"]["points"][0][0] = 999
        original["profile2D"]["holes"][0][0][0] = 999
        original["repetitionSystems"][0]["placement"]["axis"][1] = 999
        self.assertEqual(payload, json.dumps(build(), allow_nan=False))
        pack = struct.Struct("f")
        rendered = [[pack.unpack(pack.pack(v))[0] for v in p] for p in edited["profile2D"]["points"]]
        self.assertLess(signed_area(rendered), 0)


if __name__ == "__main__":
    unittest.main()
