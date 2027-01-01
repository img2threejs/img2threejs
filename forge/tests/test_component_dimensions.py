"""The size an author gives a part in `dimensions` reaches its geometry (#108).

`new_sculpt_spec.py` writes `"scale": [1, 1, 1]` into every component, and that key used to win over
`dimensions` by being there: every part came out one unit wide while `--strict-quality` passed.
[1, 1, 1] still means "do not resize" where the grimoire asks for it: on shapes drawn in finished units.

The defect and the approach are from pull request #110 by atishfadte.
"""

from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for path in ("_shared", "stage2_spec", "stage3_build", "tests"):
    sys.path.insert(0, str(ROOT / "forge" / path))

from generate_threejs_factory import generate, scale_vector  # noqa: E402
from test_stand_proud_emission import PROUD, spec as proud_spec  # noqa: E402
from validate_sculpt_spec import scale_triple  # noqa: E402

# What one unit of these two shapes measures, from their THREE constructors in the generator.
RING, TUBE = 0.45, 0.08
TORUS = (2 * (RING + TUBE), 2 * (RING + TUBE), 2 * TUBE)
CAPSULE = (0.7, 1.4, 0.7)
SIZE = {"width": 0.52, "height": 0.22, "depth": 0.2, "units": "relative"}


def size(primitive: str = "box", scale=(1, 1, 1), dimensions=SIZE, **component) -> tuple[float, ...]:
    """The factors a part of this kind is baked with. For a shape of 1 x 1 x 1 they are its size."""
    transform = {} if scale is None else {"scale": list(scale) if isinstance(scale, tuple) else scale}
    part = {"id": "part", "primitive": primitive, "dimensions": dimensions, **component}
    factors = scale_triple(part, transform)
    assert scale_vector(part, transform) == ", ".join(map(str, factors)), "both readers use one rule"
    return factors


class AuthoredSize(unittest.TestCase):
    def test_dimensions_win_over_the_scale_every_scaffold_writes(self) -> None:
        for primitive in ("box", "sphere", "ellipsoid", "cylinder", "cone", "plane-card", "instanced-cluster"):
            for scale in ((1, 1, 1), (1.0, 1.0, 1.0), None):
                with self.subTest(primitive=primitive, scale=scale):
                    self.assertEqual(size(primitive, scale), (0.52, 0.22, 0.2))
        self.assertEqual(size("cylinder", dimensions={"radius": 0.05, "length": 1.1}), (0.1, 1.1, 0.1))

    def test_a_ball_or_ring_given_by_its_radius_is_as_high_as_it_is_wide(self) -> None:
        for primitive in ("sphere", "ellipsoid"):
            for scale in ((1, 1, 1), None):
                self.assertEqual(size(primitive, scale, {"radius": 0.1}), (0.2, 0.2, 0.2))
        ring = size("torus", dimensions={"radius": 0.53})
        self.assertEqual(ring, (1.0, 1.0, 1.0), "a ring without a depth keeps its proportion")
        self.assertEqual(size("sphere", dimensions={"radius": 0.1, "height": 0.3}), (0.2, 0.3, 0.2))
        self.assertEqual(size("cylinder", dimensions={"radius": 0.1}), (0.2, 1.0, 0.2))

    def test_a_ring_and_a_capsule_measure_what_dimensions_say(self) -> None:
        """Neither is 1 x 1 x 1 before it is scaled, so the sizes cannot be used as factors."""
        wanted = (0.6, 0.5, 0.05)
        dimensions = dict(zip(("width", "height", "depth"), wanted))
        for primitive, unit, descriptor in (
            ("torus", TORUS, {}), ("capsule", CAPSULE, {}),
            ("torus", (2 * RING * 1.1, 2 * RING * 1.1, 2 * RING * 0.1), {"torusTubeRatio": 0.1}),
            ("instanced-cluster", TORUS, {"baseGeometry": "torus"}),
        ):
            for scale in ((1, 1, 1), None):
                with self.subTest(primitive=primitive, descriptor=descriptor, scale=scale):
                    factors = size(primitive, scale, dimensions, geometryDescriptor=descriptor)
                    for factor, one, want in zip(factors, unit, wanted):
                        self.assertAlmostEqual(factor * one, want, places=4)
        true_size = dict(zip(("width", "height", "depth"), CAPSULE))
        self.assertEqual(size("capsule", dimensions=true_size), (1.0, 1.0, 1.0))
        self.assertEqual(size("torus", (2, 2, 2), dimensions), (2.0, 2.0, 2.0), "an authored scale is a factor")

    def test_dimensions_nobody_filled_in_change_no_shape(self) -> None:
        """The scaffold writes 1, 1, 1 there as well. A ring of 1 x 1 x 1 would be stretched six times."""
        for dimensions in ({}, {"units": "relative"}, {"width": 1, "height": 1, "depth": 1, "units": "relative"}):
            for primitive in ("torus", "capsule", "box"):
                for scale in ((1, 1, 1), None):
                    self.assertEqual(size(primitive, scale, dimensions), (1.0, 1.0, 1.0))
        self.assertEqual(size("sphere", dimensions={"radius": 1}), (2.0, 2.0, 2.0), "a radius of 1 is a size")

    def test_a_card_may_have_no_depth(self) -> None:
        for scale in ((1, 1, 1), None):
            self.assertEqual(size("plane-card", scale, {"width": 0.4, "height": 0.2, "depth": 0}), (0.4, 0.2, 1.0))

    def test_an_authored_scale_still_wins(self) -> None:
        for scale in ((3.0, 1.0, 0.2), (1, 1, 2), (2, 2, 2), (0.999, 1, 1)):
            self.assertEqual(size(scale=scale), tuple(map(float, scale)))

    def test_unusable_dimensions_leave_the_part_at_one_unit(self) -> None:
        for dimensions in (None, {}, {"units": "relative"}, {**SIZE, "depth": 0}, {**SIZE, "width": -1},
                           {**SIZE, "height": "0.2"}, {**SIZE, "height": float("nan")}, {**SIZE, "width": True}):
            with self.subTest(dimensions=dimensions):
                self.assertEqual(size(dimensions=dimensions), (1.0, 1.0, 1.0))

    def test_a_shape_drawn_in_finished_units_is_not_resized(self) -> None:
        for primitive, block in (("extrude", "profile2D"), ("ground-blade", "bladeSpec"), ("lathe", "latheProfile"),
                                 ("tube", "tubePath"), ("curve-sweep", "curveSweep"), ("tapered-sweep", "taperedSweep")):
            with self.subTest(primitive=primitive):
                self.assertEqual(size(primitive, geometryDescriptor={block: {}}), (1.0, 1.0, 1.0))
                self.assertEqual(size(primitive, None, geometryDescriptor={block: {}}), (0.52, 0.22, 0.2))
                # Without its block the placeholder shape is built, which is not 1 x 1 x 1 either.
                self.assertEqual(size(primitive), (1.0, 1.0, 1.0))
                # A block that another primitive reads says nothing about this one.
                self.assertEqual(size("box", geometryDescriptor={block: {}}), (0.52, 0.22, 0.2))
        self.assertEqual(size("sphere", geometryDescriptor={"visualHull": {}}), (1.0, 1.0, 1.0))
        self.assertEqual(size("sphere", geometryDescriptor={"sdf": {}}, topologyClass="implicit"), (1.0, 1.0, 1.0))
        for surface in ({"topologyClass": "implicit", "geometryDescriptor": {"sdf": {}}},
                        {"geometryDescriptor": {"visualHull": {}}}):
            for primitive in ("capsule", "torus"):   # the primitive is a label here, its size does not count
                self.assertEqual(size(primitive, **surface), (1.0, 1.0, 1.0))
                self.assertEqual(size(primitive, None, **surface), (0.52, 0.22, 0.2))
            self.assertEqual(size("sphere", None, {"radius": 0.3}, **surface), (0.6, 1.0, 0.6))
            self.assertEqual(size("torus", None, {"width": 0.6, "height": 0.6}, **surface), (0.6, 0.6, 1.0))
        # Without the topology class the block is not built: the part is a plain sphere.
        self.assertEqual(size("sphere", geometryDescriptor={"sdf": {}}), (0.52, 0.22, 0.2))


class EmittedFactory(unittest.TestCase):
    def test_the_documented_flow_builds_parts_of_the_authored_size(self) -> None:
        """The steps of the issue: scaffold a spec, fill in the parts, validate, generate."""
        def run(script: str, *args: object) -> subprocess.CompletedProcess:
            return subprocess.run([sys.executable, str(ROOT / "forge" / script), *map(str, args)],
                                  capture_output=True, text=True, encoding="utf-8", check=False)

        with tempfile.TemporaryDirectory() as folder:
            spec_path, out = Path(folder, "spec.json"), Path(folder, "model.ts")
            self.assertEqual(run("stage2_spec/new_sculpt_spec.py", "Hammer", "--out", spec_path).returncode, 0)
            spec = json.loads(spec_path.read_text(encoding="utf-8"))
            head = spec["componentTree"][0]
            self.assertEqual(head["transform"]["scale"], [1, 1, 1])
            head["dimensions"].update(SIZE)
            handle = {**copy.deepcopy(head), "id": "handle", "name": "Handle", "primitive": "cylinder", "parent": head["id"]}
            handle["dimensions"].update(width=0.1, height=1.1, depth=0.1)
            handle["transform"]["position"] = [0, -0.6, 0]
            spec["componentTree"].append(handle)
            spec_path.write_text(json.dumps(spec), encoding="utf-8")
            built = run("stage3_build/generate_threejs_factory.py", spec_path,
                        "--out", out, "--allow-nonstrict")
            self.assertEqual(built.returncode, 0, built.stderr)
            source = out.read_text(encoding="utf-8")
        self.assertIn("Geometry.scale(0.52, 0.22, 0.2);", source)
        self.assertIn("Geometry.scale(0.1, 1.1, 0.1);", source)
        self.assertNotIn("Geometry.scale(1.0, 1.0, 1.0);", source)

    def test_hair_stands_proud_of_the_head_that_is_built(self) -> None:
        """The surface that hair is pushed off is scaled by hand, so it must follow the same rule."""
        plain = proud_spec(hair_extra={"standProud": PROUD})
        scaffolded = proud_spec(hair_extra={"standProud": PROUD}, head_extra={"transform": {"scale": [1, 1, 1]}})
        surface, again = ([line for line in generate(spec, "blockout").splitlines() if '"rings":' in line]
                          for spec in (plain, scaffolded))
        self.assertTrue(surface)
        self.assertEqual(again, surface)

    def test_hair_stands_proud_of_a_capsule_as_it_is_built(self) -> None:
        """Its rings were those of a ball: too wide, and short of both ends."""
        from generate_threejs_factory import stand_proud_ring_stack  # noqa: PLC0415

        rings = stand_proud_ring_stack({"primitive": "capsule"})
        self.assertEqual((rings[0][0], rings[-1][0]), (-CAPSULE[1] / 2, CAPSULE[1] / 2))
        self.assertAlmostEqual(2 * max(ring[1] for ring in rings), CAPSULE[0])
        for y, rx, rz, _ in rings:
            cap = max(0.0, abs(y) - 0.35)
            self.assertAlmostEqual(rx, max(0.35 ** 2 - cap ** 2, 1e-8) ** 0.5, places=5)
            self.assertEqual(rx, rz)

    def test_skin_weights_follow_the_part_that_is_built(self) -> None:
        """How far a bone reaches comes from the width of its part, in whichever field that stands."""
        from generate_threejs_factory import _rig_weight_function_lines  # noqa: PLC0415

        def reach(primitive: str = "cylinder", **part) -> str:
            spec = {"componentTree": [{"id": "arm", "primitive": primitive, **part}]}
            bone = {"id": "arm", "jointPos": [0, 0, 0], "tipPos": [0, 1, 0], "parent": None}
            return "\n".join(_rig_weight_function_lines(spec, [bone]))

        thin = {"width": 0.08, "height": 0.3, "depth": 0.06}
        authored = reach(transform={"scale": [0.08, 0.3, 0.06]})
        self.assertEqual(reach(dimensions=thin, transform={"scale": [1, 1, 1]}), authored)
        self.assertEqual(reach(dimensions=thin), authored)
        self.assertEqual(reach("capsule", dimensions=thin), authored, "the width of the part, not its factor")
        self.assertNotEqual(reach(transform={"scale": [1, 1, 1]}), authored)
        unknown = reach(transform={"scale": [0.05, 1, 0.05]})     # the smallest reach, as before
        for dimensions in (None, {}, {"height": 0.3}, {"confidence": 0.5}):
            self.assertEqual(reach(dimensions=dimensions), unknown, dimensions)

    def test_the_eye_sockets_of_the_character_keep_their_size(self) -> None:
        from new_sculpt_spec import make_character_component_tree  # noqa: PLC0415

        for part in make_character_component_tree():
            self.assertEqual(scale_triple(part, part["transform"]), tuple(map(float, part["transform"]["scale"])), part["id"])


if __name__ == "__main__":
    unittest.main()
