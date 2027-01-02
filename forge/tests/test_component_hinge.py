from __future__ import annotations

import copy
import json
import math
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "forge" / "_shared"))
sys.path.insert(0, str(ROOT / "forge" / "stage2_spec"))
sys.path.insert(0, str(ROOT / "forge" / "stage3_build"))

import generate_threejs_factory as generator  # noqa: E402
from validate_sculpt_spec import validate_spec  # noqa: E402

CARTON = json.loads((ROOT / "forge/tests/fixtures/hinged_carton.json").read_text(encoding="utf-8"))
IDENTITY = (0.0, 0.0, 0.0, 1.0)


def carton() -> tuple[dict, dict[str, dict]]:
    spec = copy.deepcopy(CARTON)
    return spec, {component["id"]: component for component in spec["componentTree"]}


def multiply(a, b):
    ax, ay, az, aw = a
    bx, by, bz, bw = b
    return (aw * bx + ax * bw + ay * bz - az * by, aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw, aw * bw - ax * bx - ay * by - az * bz)


def conjugate(q):
    return (-q[0], -q[1], -q[2], q[3])


def rotate(q, point):
    return multiply(multiply(q, (*point, 0.0)), conjugate(q))[:3]


def euler(x, y, z):
    """three.js 'XYZ' order."""
    result = IDENTITY
    for axis, angle in enumerate((x, y, z)):
        q = [0.0, 0.0, 0.0, math.cos(angle / 2)]
        q[axis] = math.sin(angle / 2)
        result = multiply(result, q)
    return result


class EmittedScene:
    """Executes the Group statements of an emitted factory, so tests can measure positions.

    CI's unit job has no three package; tests/hinge-kinematics.test.mjs runs the same fixture
    against the real one. A hinge statement this does not understand is an error, never skipped.
    """

    NUMBER = r"-?[\d.]+(?:e[-+]?\d+)?"

    def __init__(self, source: str) -> None:
        self.groups: dict[str, dict] = {"root": {"position": (0.0,) * 3, "quaternion": IDENTITY, "parent": None}}
        self.nodes = {"root": "root"}
        self.hinges: dict[str, str] = {}
        body = source[source.index("const nodes: Record"):source.index("root.userData.sculptRuntime")]
        for line in map(str.strip, body.splitlines()):
            if not self._run(line) and re.match(r"(const )?hinge(Frame|Mount)?_\w+[ .]", line):
                if ".name = " not in line and ".userData." not in line:
                    raise AssertionError(f"unexecuted hinge statement: {line}")

    def _run(self, line: str) -> bool:
        if match := re.fullmatch(r"const (\w+) = new THREE\.Group\(\);", line):
            self.groups[match[1]] = {"position": (0.0,) * 3, "quaternion": IDENTITY, "parent": None}
        elif match := re.fullmatch(r"(\w+)\.(position|quaternion|rotation)\.set\(([^)]*)\);", line):
            values = tuple(float(value) for value in match[3].split(","))
            if match[1] in self.groups:
                field = "position" if match[2] == "position" else "quaternion"
                self.groups[match[1]][field] = euler(*values) if match[2] == "rotation" else values
        elif match := re.fullmatch(rf"(\w+)\.rotation\.y = ({self.NUMBER});", line):
            self.groups[match[1]]["quaternion"] = euler(0, float(match[2]), 0)
        elif match := re.fullmatch(r"(\w+)\.quaternion\.copy\((\w+)\.quaternion\)\.invert\(\);", line):
            self.groups[match[1]]["quaternion"] = conjugate(self.groups[match[2]]["quaternion"])
        elif match := re.fullmatch(
            r"(\w+)\.position\.copy\((\w+)\.position\)\.negate\(\)\.applyQuaternion\((\w+)\.quaternion\);", line
        ):
            negated = tuple(-value for value in self.groups[match[2]]["position"])
            self.groups[match[1]]["position"] = rotate(self.groups[match[3]]["quaternion"], negated)
        elif match := re.fullmatch(r'\(nodes\["([^"]+)"\] \?\? root\)\.add\((\w+)\);', line):
            self.groups[match[2]]["parent"] = self.nodes.get(match[1], "root")
        elif (match := re.fullmatch(r"(\w+)\.add\((\w+)\);", line)) and match[2] in self.groups:
            self.groups[match[2]]["parent"] = match[1]
        elif match := re.fullmatch(r'(nodes|hinges)\["([^"]+)"\] = (\w+);', line):
            getattr(self, match[1])[match[2]] = match[3]
        else:
            return False
        return True

    def fold(self, component_id: str, degrees: float) -> None:
        self.groups[self.hinges[component_id]]["quaternion"] = euler(0, math.radians(degrees), 0)

    def world(self, component_id: str, point) -> tuple[float, ...]:
        group = self.groups[self.nodes[component_id]]
        while group:
            point = tuple(p + q for p, q in zip(group["position"], rotate(group["quaternion"], point)))
            group = self.groups.get(group["parent"])
        return point


class HingeKinematicsTests(unittest.TestCase):
    def scene(self, spec: dict) -> EmittedScene:
        return EmittedScene(generator.generate(spec, "blockout"))

    def assertPoint(self, actual, expected, label="") -> None:
        for got, want in zip(actual, expected, strict=True):
            self.assertAlmostEqual(got, want, places=12, msg=f"{label}: {actual} != {expected}")

    def test_closed_pose_matches_the_same_spec_without_hinges(self) -> None:
        spec, components = carton()
        hinged = self.scene(spec)
        for component in components.values():
            component.pop("hinge", None)
        plain = self.scene(spec)
        self.assertEqual(sorted(hinged.hinges), ["cover", "flap", "spine"])
        self.assertEqual(plain.hinges, {})
        for component_id in components:
            for point in ((0, 0, 0), (1, 1.5, 0.05), (-0.3, 0.7, -0.2)):
                self.assertPoint(hinged.world(component_id, point), plain.world(component_id, point), component_id)

    def test_single_fold_keeps_the_crease_and_swings_the_far_edge(self) -> None:
        scene = self.scene(carton()[0])
        for degrees in (-180, -90, -37, 0, 15, 90):
            scene.fold("spine", degrees)
            angle = math.radians(degrees)
            for y in (-1.5, 0, 1.5):
                self.assertPoint(scene.world("spine", (-0.3, y, 0)), (-1, y, 0), "crease")
                self.assertPoint(scene.world("spine", (0.3, y, 0)),
                                 (-1 + 0.6 * math.sin(angle), y, 0.6 * math.cos(angle)), "far edge")
            self.assertPoint(scene.world("back", (1, 1.5, 0.05)), (1, 1.5, 0.05), "back panel")

    def test_two_hinge_chain_composes(self) -> None:
        scene = self.scene(carton()[0])
        for spine, cover in ((0, 0), (-90, 0), (0, -90), (-20, -65), (40, -110), (-90, -90)):
            scene.fold("spine", spine)
            scene.fold("cover", cover)
            alpha, phi = math.radians(spine), math.radians(spine + cover)
            seam = (-1 + 0.6 * math.sin(alpha), 0, 0.6 * math.cos(alpha))
            self.assertPoint(scene.world("spine", (0.3, 0, 0)), seam, "spine side of the seam")
            self.assertPoint(scene.world("cover", (-1, 0, 0)), seam, "cover side of the seam")
            self.assertPoint(scene.world("cover", (1, 0, 0)),
                             (seam[0] + 2 * math.cos(phi), 0, seam[2] - 2 * math.sin(phi)), "cover edge")
        # Both creases at a quarter turn: back, spine and cover lie in one plane.
        self.assertPoint(scene.world("cover", (1, 0, 0)), (-3.6, 0, 0), "open flat")

    def test_rest_angle_is_the_built_fold_angle(self) -> None:
        spec, components = carton()
        components["flap"]["hinge"]["restAngleDeg"] = 35
        scene = self.scene(spec)
        angle = math.radians(35)
        self.assertPoint(scene.world("flap", (0, 0, 0.25)), (0, 1.5, 0.6), "crease")
        self.assertPoint(scene.world("flap", (0, 0, -0.25)),
                         (0, 1.5 + 0.5 * math.sin(angle), 0.6 - 0.5 * math.cos(angle)), "edge")

    def test_frame_aligns_local_y_with_any_axis(self) -> None:
        for delta in ((0, 1, 0), (0, -1, 0), (1, 0, 0), (0, 0, -1), (1, 2, -3), (1e-7, -1, 1e-7),
                      (1e-9, -1, 0), (-3e-4, -1, 2e-4), (0, -1e-5, 0)):
            quaternion = generator.hinge_frame_quaternion({"axisStart": [0, 0, 0], "axisEnd": list(delta)})
            length = math.hypot(*delta)
            self.assertPoint(rotate(quaternion, (0, 1, 0)), [value / length for value in delta], str(delta))


class HingeEmissionTests(unittest.TestCase):
    def test_a_spec_without_a_hinge_emits_nothing_about_hinges(self) -> None:
        spec, components = carton()
        for component in components.values():
            component.pop("hinge", None)
        source = generator.generate(spec, "blockout")
        self.assertNotRegex(source, r"hinges|hingeFrame|hingeMount|__hinge|\"hinge\"")
        self.assertIn('(nodes["back"] ?? root).add(node_spine_1);', source)
        self.assertIn("{ nodes, meshes, sockets, colliders, destructionGroups } satisfies", source)
        components["spine"]["hinge"] = None
        self.assertNotIn("hinges", generator.generate(spec, "blockout"))

    def test_the_runtime_type_carries_hinges_before_the_hinged_part_is_built(self) -> None:
        spec, components = carton()
        for component_id in ("spine", "cover", "flap"):
            components[component_id]["level"] = "meso"
        source = generator.generate(spec, "blockout")
        self.assertIn("hinges: Record<string, THREE.Object3D>;", source)
        self.assertIn("destructionGroups, hinges } satisfies", source)
        self.assertEqual(EmittedScene(source).hinges, {})


class HingeValidationTests(unittest.TestCase):
    def errors(self, hinge) -> list[str]:
        spec, components = carton()
        components["spine"]["hinge"] = hinge
        return [error for error in validate_spec(spec)[0] if "hinge" in error]

    def test_valid_hinges_pass(self) -> None:
        for hinge in (None, {"axisStart": [0, 0, 0], "axisEnd": [0, 1, 0]},
                      {"axisStart": [-1, -1.5, 0], "axisEnd": [-1, 1.5, 0], "restAngleDeg": -90.5}):
            self.assertEqual(self.errors(hinge), [])

    def test_unusable_hinges_are_refused(self) -> None:
        good = {"axisStart": [0, 0, 0], "axisEnd": [0, 1, 0]}
        for hinge, message in (
            ("left edge", "must be an object"),
            ({"axisEnd": [0, 1, 0]}, "axisStart must be three finite numbers"),
            ({**good, "axisEnd": [0, 1]}, "axisEnd must be three finite numbers"),
            ({**good, "axisEnd": [0, "1", 0]}, "axisEnd must be three finite numbers"),
            ({**good, "axisEnd": [0, True, 0]}, "axisEnd must be three finite numbers"),
            ({**good, "axisEnd": [0, math.nan, 0]}, "axisEnd must be three finite numbers"),
            ({**good, "axisStart": [math.inf, 0, 0]}, "axisStart must be three finite numbers"),
            ({**good, "axisStart": [10**400, 0, 0]}, "axisStart must be three finite numbers"),
            ({"axisStart": [-1e308, 0, 0], "axisEnd": [1e308, 0, 0]}, "too far apart"),
            ({**good, "axisEnd": [0, 0, 0]}, "coincide"),
            ({**good, "axisEnd": [0, 1e-9, 0]}, "coincide"),
            ({**good, "restAngleDeg": "90"}, "restAngleDeg must be a finite number"),
            ({**good, "restAngleDeg": None}, "restAngleDeg must be a finite number"),
            ({**good, "restAngleDeg": math.inf}, "restAngleDeg must be a finite number"),
            ({**good, "restAngle": 90}, "unknown field(s) restAngle"),
        ):
            with self.subTest(hinge=hinge):
                errors = self.errors(hinge)
                self.assertEqual(len(errors), 1, errors)
                self.assertIn(message, errors[0])

    def test_generate_refuses_a_bad_hinge(self) -> None:
        spec, components = carton()
        components["spine"]["hinge"]["axisEnd"] = components["spine"]["hinge"]["axisStart"]
        with self.assertRaisesRegex(ValueError, "coincide"):
            generator.generate(spec, "blockout")

    def test_a_hinge_cannot_carry_a_skinned_part_but_can_move_an_unskinned_one(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "figure.json"
            subprocess.run([sys.executable, str(ROOT / "forge/stage2_spec/new_sculpt_spec.py"), "Figure",
                            "--character", "--out", str(path)], check=True, capture_output=True)
            template = json.loads(path.read_text(encoding="utf-8"))
        hinge = {"axisStart": [0, 0, 0], "axisEnd": [1, 0, 0]}

        def errors(component_id: str, domain: str = "character") -> list[str]:
            spec = copy.deepcopy(template)
            spec["preSpecAssessment"]["objectClass"]["primaryDomain"] = domain
            next(c for c in spec["componentTree"] if c["id"] == component_id)["hinge"] = hinge
            return [error for error in validate_spec(spec)[0] if "hinge" in error]

        self.assertEqual(len(errors("head")), 1)
        self.assertIn("'head' hinge cannot move 'head'", errors("head")[0])
        self.assertEqual(len(errors("root")), 1)
        self.assertRegex(errors("root")[0], "'root' hinge cannot move '.+': that part is skinned")
        self.assertEqual(errors("ear-l"), [])
        # The object track emits no skeleton, so there the same hinge does move the part.
        self.assertEqual(errors("head", "object"), [])


if __name__ == "__main__":
    unittest.main()
