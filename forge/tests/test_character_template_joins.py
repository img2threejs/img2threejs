"""The built-in character holds together: measured where its parts meet, at several proportions.

Each part of the template was correct alone, and the figure still came apart: the mouth hung in
front of the face, the legs started below the pelvis, and the shoulders were bare skin outside the
shirt. These tests place every part in model space from the spec and measure the joints.

Pure Python 3.10+ stdlib. Lengths are in head units (HU).
"""

from __future__ import annotations

import math
import sys
import unittest
from pathlib import Path

_FORGE = Path(__file__).resolve().parents[1]
for path in (_FORGE, _FORGE / "stage2_spec", _FORGE / "stage3_build"):
    sys.path.insert(0, str(path))

from generate_threejs_factory import generate, stand_proud_ring_stack  # noqa: E402
from new_sculpt_spec import (  # noqa: E402
    apply_character_template, derive_character_rig, make_character_component_tree, make_spec,
)

HU = 0.28
SEAM = 0.02 / HU                 # geometry_patterns.md: 0.02 world units
FACE_REACH = 0.08                # how far a face feature may stand out, as a share of head height
MEASURED_HEADS = 6.78            # the reference behind the "narrow" ratios, from the silhouette test


def measured(heads, ratios, face):
    return {"styleHeads": heads,
            "proportions": dict(zip(("torso", "legs", "shoulderWidth", "hipWidth"), ratios)),
            "faceLandmarks": dict(zip(("eyeLine", "noseBase", "mouthLine", "eyeSpacing"), face))}


FIGURES = {                      # torso, legs, shoulderWidth, hipWidth
    "default": None,
    "adult": (2.6, 3.6, 2.0, 1.4),
    "child": (1.8, 2.3, 1.5, 1.2),
    "three heads": (1.0, 0.85, 1.2, 1.0),
    "wide hips": (2.2, 3.4, 1.8, 2.3),
    "broad shoulders": (2.6, 3.8, 3.0, 1.6),
    "narrow": (1.584, 3.384, 1.552, 1.712),
    # With a measured head: heads tall, then where the eyes, nose and mouth are and how far apart the eyes.
    "measured, two heads": measured(2.2, (0.5, 0.45, 1.1, 0.9), (0.66, 0.76, 0.84, 0.4)),
    "measured, three heads": measured(3, (1.0, 0.85, 1.2, 1.0), (0.62, 0.74, 0.82, 0.36)),
    "measured, adult": measured(7.5, (2.6, 3.6, 2.0, 1.4), (0.47, 0.68, 0.80, 0.24)),
    "measured, small head": measured(10, (2.2, 3.6, 2.3, 1.7), (0.4, 0.6, 0.75, 0.2)),
    "measured, big head": measured(3, (2.2, 3.6, 2.3, 1.7), (0.5, 0.75, 0.85, 0.3)),
    "measured, low wide eyes": measured(4, (1.4, 1.3, 1.3, 1.1), (0.75, 0.83, 0.92, 0.5)),
    "measured, long face": measured(6, (2.0, 2.7, 1.8, 1.4), (0.4, 0.8, 0.92, 0.5)),
    "measured, short face": measured(6, (2.0, 2.7, 1.8, 1.4), (0.5, 0.55, 0.59, 0.1)),
}


def turned(point, rotation):
    """Three.js Euler XYZ: the vertex is turned about z, then y, then x."""
    x, y, z = point
    a, b, c = rotation
    x, y = x * math.cos(c) - y * math.sin(c), x * math.sin(c) + y * math.cos(c)
    x, z = x * math.cos(b) + z * math.sin(b), -x * math.sin(b) + z * math.cos(b)
    return x, y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a)


class Figure:
    """The parts of one tree in model space, in head units."""

    def __init__(self, ratios=None, accessories=False):
        anatomy = ratios if isinstance(ratios, dict) else None
        if isinstance(ratios, tuple):
            anatomy = {"proportions": dict(zip(("torso", "legs", "shoulderWidth", "hipWidth"), ratios))}
        self.tree = make_character_component_tree(anatomy, accessories)
        self.parts = {c["id"]: c for c in self.tree}

    def origin(self, part_id):
        total = [0.0, 0.0, 0.0]
        while part_id and part_id != "root":
            part = self.parts[part_id]
            total = [t + v / HU for t, v in zip(total, part["transform"]["position"])]
            part_id = part["parent"]
        return total

    def size(self, part_id):
        return [v / HU for v in self.parts[part_id]["transform"]["scale"]]

    def segment(self, part_id):
        """(start, end, start radius, end radius) of a part authored with an attachment."""
        contract = self.parts[part_id]["attachment"]
        base = self.origin(self.parts[part_id]["parent"])
        start, end = ([b + v / HU for b, v in zip(base, contract[key])] for key in ("localStart", "localEnd"))
        return start, end, contract["baseRadius"] / HU, contract["endRadius"] / HU

    def outside(self, part_id, point):
        """Distance of a point outside an ellipsoid part, along the ray from its centre. Negative inside."""
        centre = self.origin(part_id)
        offset = [p - c for p, c in zip(point, centre)]
        reach = math.hypot(*(o / (s / 2) for o, s in zip(offset, self.size(part_id))))
        return math.hypot(*offset) * (1 - 1 / reach)

    def surface(self, part_id):
        """Points on a face feature: the corners and edge middles of a box, else an even net."""
        part, size, centre = self.parts[part_id], self.size(part_id), self.origin(part_id)
        if part["primitive"] == "box":
            unit = [(x, y, z) for x in (-.5, 0, .5) for y in (-.5, .5) for z in (-.5, .5)]
        else:
            unit = [(.5 * math.cos(v) * math.cos(u), .5 * math.sin(v), .5 * math.cos(v) * math.sin(u))
                    for v in (math.pi * (i / 12 - .5) for i in range(13))
                    for u in (math.pi * j / 12 for j in range(24))]
        sdf = part["geometryDescriptor"].get("sdf")
        if sdf:                                     # the socket: what the carve leaves of the shell
            shell, carve = sdf["primitives"]
            unit = [[2 * shell["radius"] / HU * v for v in p] for p in unit]
            unit = [p for p in unit if math.dist(p, [v / HU for v in carve["center"]]) >= carve["radius"] / HU]
            size = (1, 1, 1)
        rotation = part["transform"]["rotation"]
        return [[c + v for c, v in zip(centre, turned([a * s for a, s in zip(p, size)], rotation))] for p in unit]


def rim(centre, axis_end, radius, steps=24):
    """The flat end of a round segment at `centre`, facing along centre -> axis_end."""
    axis = [b - a for a, b in zip(centre, axis_end)]
    axis = [v / math.hypot(*axis) for v in axis]
    side = [1 - axis[0] ** 2, -axis[0] * axis[1], -axis[0] * axis[2]]
    side = [v / math.hypot(*side) for v in side]
    up = [axis[1] * side[2] - axis[2] * side[1], axis[2] * side[0] - axis[0] * side[2],
          axis[0] * side[1] - axis[1] * side[0]]
    return [[c + radius * (math.cos(a) * s + math.sin(a) * u) for c, s, u in zip(centre, side, up)]
            for a in (2 * math.pi * k / steps for k in range(steps))]


class TemplateJoins(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.figures = {(name, accessories): Figure(ratios, accessories)
                       for name, ratios in FIGURES.items() for accessories in (False, True)}

    def each(self, check) -> None:
        for (name, accessories), figure in self.figures.items():
            with self.subTest(figure=name, accessories=accessories):
                check(figure)

    def test_every_face_feature_sits_on_the_face(self) -> None:
        def check(figure: Figure) -> None:
            for part_id in ("nose", "mouth", "brow-l", "brow-r", "ear-l", "ear-r",
                            "eye-l", "eye-r", "eye-cavity-l", "eye-cavity-r"):
                off = [figure.outside("head", p) / figure.size("head")[1] for p in figure.surface(part_id)]
                self.assertLess(min(off), -0.01, f"{part_id} does not reach into the head")
                self.assertLess(max(off), FACE_REACH, f"{part_id} stands out of the face")

        self.each(check)

    def test_the_whole_back_of_a_flat_feature_is_in_the_face(self) -> None:
        """A flat bar on a round face can touch at one end and hang free at the other."""
        def check(figure: Figure) -> None:
            for part_id in ("mouth", "brow-l", "brow-r"):
                for part_x in (0, 1, 2):            # left end, middle, right end
                    end = figure.surface(part_id)[part_x * 4:part_x * 4 + 4]
                    self.assertLess(min(figure.outside("head", p) for p in end), 0, f"{part_id} end {part_x} floats")

        self.each(check)

    def test_the_neck_runs_from_the_chest_into_the_head(self) -> None:
        def check(figure: Figure) -> None:
            start, end, _, radius = figure.segment("neck")
            self.assertLess(max(figure.outside("head", p) for p in rim(end, start, radius)), 0)
            self.assertLess(start[1], figure.segment("chest")[1][1])

        self.each(check)

    def test_each_thigh_starts_inside_the_pelvis(self) -> None:
        def check(figure: Figure) -> None:
            for side in "lr":
                hip, knee, radius, _ = figure.segment(f"thigh-{side}")
                self.assertLess(max(figure.outside("pelvis", p) for p in rim(hip, knee, radius)), 0)

        self.each(check)

    def test_limb_segments_run_into_each_other(self) -> None:
        def check(figure: Figure) -> None:
            for side in "lr":
                for upper, lower in (("upper-arm", "forearm"), ("thigh", "shin")):
                    start, end, _, end_radius = figure.segment(f"{upper}-{side}")
                    joint, _, start_radius, _ = figure.segment(f"{lower}-{side}")
                    self.assertGreaterEqual(math.dist(start, end) - math.dist(start, joint), SEAM - 1e-3, upper)
                    self.assertGreaterEqual(end_radius, start_radius, f"the {lower} is thicker than what it leaves")
                for limb, box in (("forearm", "hand"), ("shin", "foot")):
                    start, end, _, radius = figure.segment(f"{limb}-{side}")
                    centre, size = figure.origin(f"{box}-{side}"), figure.size(f"{box}-{side}")
                    self.assertGreaterEqual(centre[1] + size[1] / 2 - end[1], SEAM - 5e-3, box)
                    for point in rim(end, start, radius):
                        for axis in (0, 2):
                            self.assertLess(abs(point[axis] - centre[axis]), size[axis] / 2 + 1e-3,
                                            f"the {limb} sticks out of the {box}")

        self.each(check)

    def test_the_shoulder_is_one_covered_ball(self) -> None:
        """No skin between shirt and sleeve, and the arm's flat top is inside the ball in any pose."""
        def check(figure: Figure) -> None:
            for side in "lr":
                clavicle, arm = figure.parts[f"clavicle-{side}"], figure.parts[f"upper-arm-{side}"]
                self.assertEqual({clavicle["material"], arm["material"]}, {figure.parts["chest"]["material"]})
                joint, _, radius, _ = figure.segment(f"upper-arm-{side}")
                self.assertEqual(clavicle["primitive"], "tapered-sweep")
                stations = clavicle["geometryDescriptor"]["taperedSweep"]["stations"]
                root, scale = figure.origin(f"clavicle-{side}"), figure.size(f"clavicle-{side}")
                centres = [[r + s * v for r, s, v in zip(root, scale, st["position"])] for st in stations]
                for centre, station in zip(centres[1:], stations[1:]):
                    self.assertGreater(math.hypot(math.dist(centre, joint), station["rx"] * scale[0]), radius)
                self.assertLess(math.dist(centres[1], joint), 1e-3)
                self.assertGreater(math.dist(centres[-1], joint), radius)
                self.assertLess(stations[-1]["rx"], 1e-6, "the ball is open")

        self.each(check)

    def test_the_shoulder_slopes_down_from_the_neck(self) -> None:
        """A flat bar from neck to shoulder is the cliff the silhouette test is about."""
        def check(figure: Figure) -> None:
            for side in "lr":
                root, joint, root_radius, joint_radius = figure.segment(f"clavicle-{side}")
                self.assertGreater((root[1] + root_radius) - (joint[1] + joint_radius), 0.05)
                base, _, neck_radius, _ = figure.segment("neck")
                self.assertGreater(root[1], base[1])
                self.assertLess(math.hypot(root[0], root[2] - base[2]), neck_radius, "the flat end shows")

        self.each(check)

    def test_the_torso_is_one_outline_and_not_a_barrel(self) -> None:
        def check(figure: Figure) -> None:
            rings = {}
            for part_id in ("abdomen", "chest"):
                part, size = figure.parts[part_id], figure.size(part_id)
                self.assertEqual(part["primitive"], "lathe")
                self.assertLess(size[2], size[0] * 0.85, f"{part_id} is as deep as it is wide")
                points = part["geometryDescriptor"]["latheProfile"]["points"]
                self.assertEqual((points[0][0], points[-1][0]), (0, 0), f"{part_id} is open")
                rings[part_id] = [(y, r * size[0], r * size[2]) for r, y in points[2:-2]]
                # What a garment standing proud of this part is pushed out from.
                self.assertEqual(stand_proud_ring_stack(part), [[y, r, r, 0.0] for r, y in points[2:-2]])
            for below, above in zip(rings["abdomen"][-1][1:], rings["chest"][0][1:]):
                self.assertAlmostEqual(below, above, places=3)
            widest = max(rings["chest"], key=lambda ring: ring[1])
            self.assertGreater(widest[0], 0.4, "the waist is the widest line of the chest")
            self.assertLess(rings["chest"][-1][1], widest[1])
            pelvis = figure.size("pelvis")
            self.assertGreater(rings["abdomen"][0][1], pelvis[0] / 2 - 1e-3, "the pelvis sticks out of the shirt")
            self.assertGreater(rings["abdomen"][0][2], pelvis[2] / 2 - 1e-3)

        self.each(check)

    def test_the_ends_of_the_torso_keep_a_hard_edge(self) -> None:
        """LatheGeometry averages normals at a ring that a lid and the wall share, which shades a dark line there."""
        for part_id in ("abdomen", "chest"):
            points = Figure().parts[part_id]["geometryDescriptor"]["latheProfile"]["points"]
            self.assertEqual((points[1], points[-2]), (points[2], points[-3]), part_id)

    def test_the_figure_is_as_tall_as_its_measured_ratios(self) -> None:
        figure = Figure(FIGURES["narrow"])
        top = figure.origin("hair")[1] + figure.size("hair")[1] / 2
        sole = figure.origin("foot-l")[1] - figure.size("foot-l")[1] / 2
        self.assertAlmostEqual((top - sole) / MEASURED_HEADS, 1, delta=0.03)

    def test_the_chest_graphic_lies_on_the_chest(self) -> None:
        def check(figure: Figure) -> None:
            if "shirt-decal" not in figure.parts:
                return
            chest, card = figure.origin("chest"), figure.origin("shirt-decal")
            self.assertAlmostEqual(card[2] - chest[2], figure.size("chest")[2] / 2, delta=0.05)
            self.assertLess(figure.size("shirt-decal")[0], figure.size("chest")[0])

        self.each(check)


class TemplateUnchanged(unittest.TestCase):
    """What must stay the same."""

    def test_parts_hierarchy_and_skin(self) -> None:
        figure = Figure()
        self.assertEqual(len(figure.tree), 61)
        self.assertEqual(figure.parts["clavicle-l"]["parent"], "chest")
        for part_id in ("neck", "head", "nose", "forearm-l", "hand-r"):
            self.assertEqual(figure.parts[part_id]["material"], "skin")

    def test_a_segment_past_its_joint_does_not_move_the_bone(self) -> None:
        for figure in (Figure(ratios) for ratios in FIGURES.values()):
            bones = {b["id"]: b for b in derive_character_rig(figure.tree)["bones"]}
            self.assertEqual(len(bones), 49)
            for upper, lower in (("upper-arm-l", "forearm-l"), ("thigh-r", "shin-r"), ("neck", "head"),
                                 ("abdomen", "chest"), ("chest", "neck"), ("clavicle-l", "upper-arm-l")):
                self.assertEqual(bones[upper]["tipPos"], bones[lower]["jointPos"])

    def test_the_factory_is_generated_with_a_pose_and_accessories(self) -> None:
        spec = make_spec("Person", None)
        apply_character_template(spec, {"pose": {"jointAngles": {"leftShoulder": [0, 0, 0.5]}}}, True)
        source = generate(spec, "blockout")
        for emitted in ("buildLatheGeometry(", "buildTaperedSweepGeometry("):
            self.assertTrue(emitted in source, f"no {emitted} in the factory")


if __name__ == "__main__":
    unittest.main()
