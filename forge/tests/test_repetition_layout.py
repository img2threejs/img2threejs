#!/usr/bin/env python3
"""Repeated parts stand where the spec puts them, and what the factory cannot place is named.

The factory builds one layout, a ring about the parent's pivot. Anything else used to put every copy
on one point, or build none, and strict quality passed. The ring tests run the emitted block under
node with a small stand-in for the three.js maths, so they need no install.
"""

from __future__ import annotations

import json
import math
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

FORGE = Path(__file__).resolve().parents[1]
for folder in ("_shared", "stage2_spec", "stage3_build"):
    sys.path.insert(0, str(FORGE / folder))

from detail_shapes import radial_grip  # noqa: E402
from generate_threejs_factory import generate  # noqa: E402
from validate_sculpt_spec import validate_spec  # noqa: E402

FIXTURE = FORGE / "tests" / "fixtures" / "reference_target_conformance_spec.json"
OLD_TURN = "_q.setFromUnitVectors(new THREE.Vector3(1, 0, 0), dir);"

THREE_MATHS = """
class Vector3 {
  constructor(x = 0, y = 0, z = 0) { Object.assign(this, { x, y, z }); }
  clone() { return new Vector3(this.x, this.y, this.z); }
  copy(v) { return Object.assign(this, { x: v.x, y: v.y, z: v.z }); }
  multiplyScalar(s) { this.x *= s; this.y *= s; this.z *= s; return this; }
  normalize() { return this.multiplyScalar(1 / (Math.hypot(this.x, this.y, this.z) || 1)); }
  crossVectors(a, b) {
    return this.copy({ x: a.y * b.z - a.z * b.y, y: a.z * b.x - a.x * b.z, z: a.x * b.y - a.y * b.x });
  }
  applyQuaternion(q) {
    const t = new Vector3().crossVectors(q, this).multiplyScalar(2), u = new Vector3().crossVectors(q, t);
    return this.copy({ x: this.x + q.w * t.x + u.x, y: this.y + q.w * t.y + u.y, z: this.z + q.w * t.z + u.z });
  }
}
class Quaternion {
  set(x, y, z, w) {
    const l = Math.hypot(x, y, z, w);
    return Object.assign(this, { x: x / l, y: y / l, z: z / l, w: w / l });
  }
  setFromAxisAngle(a, t) { const s = Math.sin(t / 2); return this.set(a.x * s, a.y * s, a.z * s, Math.cos(t / 2)); }
  setFromUnitVectors(a, b) {
    const r = a.x * b.x + a.y * b.y + a.z * b.z + 1, c = new Vector3().crossVectors(a, b);
    if (r >= 1e-8) return this.set(c.x, c.y, c.z, r);
    return Math.abs(a.x) > Math.abs(a.z) ? this.set(-a.y, a.x, 0, 0) : this.set(0, -a.z, a.y, 0);
  }
  multiply(b) {
    const a = { ...this };
    return this.set(
      a.w * b.x + a.x * b.w + a.y * b.z - a.z * b.y, a.w * b.y - a.x * b.z + a.y * b.w + a.z * b.x,
      a.w * b.z + a.x * b.y - a.y * b.x + a.z * b.w, a.w * b.w - a.x * b.x - a.y * b.y - a.z * b.z);
  }
}
class Matrix4 { compose(p, q, s) { return Object.assign(this, { p, q, s }); } }
class Shape { translate() { return this; } }
class InstancedMesh {
  constructor(g, m, count) { this.count = count; this.instanceMatrix = {}; this.copies = []; }
  setMatrixAt(i, { p, q }) {
    const turned = (x, y, z) => Object.values(new Vector3(x, y, z).applyQuaternion(q));
    this.copies[i] = { p: Object.values(p), x: turned(1, 0, 0), y: turned(0, 1, 0), z: turned(0, 0, 1) };
  }
}
const THREE = { Vector3, Quaternion, Matrix4, InstancedMesh, MeshStandardMaterial: class {},
  BoxGeometry: Shape, ConeGeometry: Shape, SphereGeometry: Shape };
"""


def spec_with(**system) -> dict:
    def part(part_id, level, parent):
        return {
            "id": part_id, "name": part_id, "level": level, "role": "body", "primitive": "box", "parent": parent,
            "material": "clay", "transform": {"position": [0, 0, 0], "rotation": [0, 0, 0], "scale": [1, 1, 1]},
        }

    return {
        "targetName": "Wheel", "schemaVersion": "2.1", "suitability": "pass", "coordinateFrame": {},
        "silhouette": {}, "proceduralStrategy": [], "materials": [{"id": "clay"}],
        "componentTree": [part("hub", "macro", None), part("rim", "meso", "hub")],
        "repetitionSystems": [{
            "id": "teeth", "parent": "hub", "level": "macro", "count": 8, "primitive": "box", "material": "clay",
            "instanceScale": [0.3, 0.1, 0.05], "placement": {"mode": "radial", "axis": [0, 1, 0], "radius": 2},
            **system,
        }],
    }


def without(key) -> dict:
    spec = spec_with()
    del spec["repetitionSystems"][0][key]
    return spec


def ring(axis, **more) -> dict:
    return {"placement": {"mode": "radial", "axis": axis, "radius": 2}, **more}


def block(spec, pass_id="blockout") -> str:
    generated = generate(spec, pass_id)
    if "// repetition system:" not in generated:
        return ""
    body = generated.split("// repetition system:", 1)[1].split("\n", 1)[1]
    return body.split("parent.add(cluster);\n  }", 1)[0] + "parent.add(cluster);\n  }"


def cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


class RingTurnTest(unittest.TestCase):
    def copies(self, spec) -> list[dict]:
        node = shutil.which("node")
        if node is None:
            self.fail("node is required to run the emitted ring")
        script = (
            f"{THREE_MATHS}\nconst nodes = {{}}, materialMap = {{}}, options = {{}};\n"
            f"const root = {{ add(c) {{ console.log(JSON.stringify(c.copies)); }} }};\n{block(spec)}"
        )
        done = subprocess.run([node, "-"], input=script, capture_output=True, text=True, timeout=30)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout)

    def assertVector(self, actual, expected, message):
        self.assertLess(math.dist(actual, expected), 1e-6, f"{message}: {actual} is not {expected}")

    def test_every_copy_keeps_its_length_along_the_axis(self):
        # local X is the depth outward, Y the length along the axis, Z the width, as radial_grip writes them.
        for axis in ([0, 1, 0], [1, 0, 0], [-1, 0, 0], [1, 1, 0]):
            unit = [value / math.hypot(*axis) for value in axis]
            copies = self.copies(spec_with(**ring(axis)))
            self.assertEqual(len(copies), 8)
            for index, one in enumerate(copies):
                with self.subTest(axis=axis, copy=index):
                    self.assertVector(one["x"], one["p"], "faces outward at distance 1")
                    self.assertVector(one["y"], copies[0]["y"], "same way up as the first")
                    self.assertAlmostEqual(abs(sum(a * b for a, b in zip(one["y"], unit))), 1, places=6)

    def test_an_uneven_shape_about_z_is_never_turned_over(self):
        for index, one in enumerate(self.copies(spec_with(**ring([0, 0, 1], count=4, primitive="cone")))):
            with self.subTest(copy=index):
                self.assertVector(one["y"], cross([0, 0, 1], one["p"]), "every cone points the same way round")

    def test_rings_that_were_right_keep_their_code(self):
        for name, system in {
            "box about Y": ring([0, 1, 0]), "box about Z": ring([0, 0, 1]), "box about -Z": ring([0, 0, -1]),
            "cone about Z, none facing -X": ring([0, 0, 1], count=3, primitive="cone"),
            "round rivets about X": ring([1, 0, 0], primitive="sphere", instanceScale=[0.1, 0.1, 0.1]),
        }.items():
            with self.subTest(name):
                emitted = block(spec_with(**system))
                self.assertIn(OLD_TURN, emitted)
                self.assertNotIn("_first", emitted)


class PassTest(unittest.TestCase):
    def test_a_ring_waits_for_the_pass_that_builds_its_parent(self):
        spec = spec_with(parent="rim")
        self.assertEqual(block(spec, "blockout"), "")
        self.assertIn('nodes["rim"]', block(spec, "structural-pass"))
        self.assertIn('nodes["hub"]', block(spec_with(), "blockout"))

    def test_a_system_declared_flat_builds_nothing(self):
        for flat in ({"buildsGeometry": False}, {"realization": "map-only"}):
            with self.subTest(flat):
                self.assertEqual(block(spec_with(**flat)), "")
        self.assertTrue(block(spec_with(buildsGeometry=True)))


class NamedByTheValidatorTest(unittest.TestCase):
    def messages(self, spec) -> list[str]:
        errors, warnings = validate_spec(spec)
        return [text for text in errors + warnings if "repetitionSystems[" in text]

    def test_what_is_not_built_as_written_fails_strict_quality(self):
        pile = "all 8 copies stand on one point"
        cases = {
            "no count": (without("count"), "builds nothing: count is None"),
            "count 0": (spec_with(count=0), "builds nothing: count is 0"),
            "unknown level": (spec_with(level="detail"), "builds nothing: level 'detail'"),
            "unknown parent": (spec_with(parent="tyre"), "parent 'tyre' is not a component"),
            "unknown material": (spec_with(material="chrome"), "material 'chrome' is not in materials"),
            "no placement": (without("placement"), pile),
            "prose placement": (spec_with(placement="eight round the edge"), pile),
            "no radius": (spec_with(placement={"mode": "radial", "axis": [0, 1, 0]}), pile),
            "radius as text": (spec_with(placement={"radius": "2"}), pile),
            "negative radius": (spec_with(placement={"radius": -2}), pile),
            "radius 0, cubes": (spec_with(placement={"radius": 0}, instanceScale=[0.1, 0.1, 0.1]), pile),
            "two bars on each other": (
                spec_with(count=2, placement={"radius": 0}, instanceScale=[2, 0.1, 0.1]), "all 2 copies stand on one"),
            "radius 0, discs about Y": (
                spec_with(primitive="cylinder", placement={"radius": 0, "axis": [0, 1, 0]}, instanceScale=[1, 2, 1]), pile),
            "endless radius": (spec_with(placement={"radius": math.inf}), pile),
            "axis without a number": (spec_with(**ring([0, math.nan, 1])), "is not a direction"),
            "zero axis": (spec_with(**ring([0, 0, 0])), pile),
            "axis as text": (spec_with(**ring("+X")), "the ring is about +Z"),
            "row": (spec_with(placement={"mode": "linear", "axis": [1, 0, 0], "spacing": 0.3}), pile),
            "row with a radius": (spec_with(placement={"mode": "linear", "radius": 2}), "stand in a ring"),
            "grid": (spec_with(placement={"mode": "grid", "rows": 2, "columns": 4}), pile),
            "positions": (spec_with(placement={"mode": "explicit", "positions": [[0, 0, 0]] * 8}), pile),
            "path": (spec_with(placement={"mode": "path", "path": [[0, 0, 0], [1, 0, 0]]}), pile),
            "pair": (spec_with(count=2, placement={"mode": "mirror", "axis": [1, 0, 0]}), "all 2 copies stand on one"),
            "centre": (spec_with(placement={"radius": 2, "center": [0, 1, 0]}), "does not read placement.center"),
            "copied part": (spec_with(target="rim"), "does not read target"),
        }
        for name, (spec, expected) in cases.items():
            with self.subTest(name):
                messages = self.messages(spec)
                self.assertEqual(len(messages), 1, messages)
                self.assertIn(expected, messages[0])
                self.assertTrue(messages[0].startswith("quality: "), messages[0])

    def test_a_count_that_is_no_number_is_an_error_not_a_crash(self):
        spec = spec_with(count="eight")
        self.assertIn("repetitionSystems[0] 'teeth' count must be a whole number, not 'eight'", validate_spec(spec)[0])
        with self.assertRaisesRegex(ValueError, "spec validation failed"):
            generate(spec, "blockout")

    def test_what_is_built_or_declared_is_not_reported(self):
        grip = radial_grip(
            id="grip", parent="hub", material="clay", level="macro", count=8, pitch_radius=2, radial_depth=0.3,
            axial_length=1, tangential_width=0.1, box_segments=4, max_triangles=10_000,
        )
        for name, spec in {
            "ring": spec_with(), "ring by another name": spec_with(placement={"mode": "circular", "radius": 2}),
            "no mode, no axis": spec_with(placement={"radius": 2}), "radial_grip": spec_with(**grip),
            "bars through the hub": spec_with(placement={"radius": 0}, instanceScale=[2, 0.1, 0.1]),
            "crossed leaves": spec_with(
                count=3, primitive="plane-card", instanceScale=[1, 1, 1], placement={"radius": 0, "axis": [0, 1, 0]}),
            "round spokes": spec_with(
                count=3, primitive="cylinder", instanceScale=[0.05, 2, 0.05], placement={"radius": 0}),
            "star of two plates": spec_with(count=3, instanceScale=[1, 1, 0.1], placement={"radius": 0}),
            "zeros and the same count": spec_with(
                position=[0, 0, 0], placement={"radius": 2, "center": [0, 0, 0], "count": 8}),
            "one copy": spec_with(count=1, placement=None), "on the root": spec_with(parent="root"),
            "parts built one by one": spec_with(placement="left and right", elementComponentIds=["hub", "rim"]),
            "drawn on a map": spec_with(placement=None, buildsGeometry=False),
        }.items():
            with self.subTest(name):
                self.assertEqual(self.messages(spec), [])

    def test_the_rows_the_frozen_fixture_used_to_claim_are_named(self):
        """It listed these and passed strict quality, while each of them was a pile of boxes at the origin."""
        spec = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.assertEqual(self.messages(spec), [])
        spec["repetitionSystems"] = [
            {"id": name, "kind": kind, "count": count, "pitch": pitch, "axis": axis, "target": target,
             "realization": "Instance it along the lid.", "buildsGeometry": True, "instances": count}
            for name, kind, count, pitch, axis, target in (
                ("latchMirrorPair", "mirror-array", 2, 0.6, "+X", "latch"),
                ("lidRidgeArray", "linear-array", 3, 0.09, "+Z", "lidRidge"),
                ("lidFastenerRow", "linear-array", 4, 0.26, "+X", "lidFastener"),
            )
        ]
        self.assertEqual(len(self.messages(spec)), 3)


if __name__ == "__main__":
    unittest.main()
