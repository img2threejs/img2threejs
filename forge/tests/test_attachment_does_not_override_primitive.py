from __future__ import annotations

import copy
import json
import math
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "forge" / "_shared"))
sys.path.insert(0, str(ROOT / "forge" / "stage2_spec"))
sys.path.insert(0, str(ROOT / "forge" / "stage3_build"))

import generate_threejs_factory as generator  # noqa: E402
import validate_sculpt_spec as validator  # noqa: E402

HOOK_SPINE = [[0.0, 0.0, 0.0], [-0.12, 0.06, 0.0], [-0.24, 0.02, 0.0], [-0.30, -0.12, 0.0]]
AUTHORED_PATHS = {
    "curve-sweep": {"curveSweep": {
        "spine": HOOK_SPINE,
        "crossSection": {"points": [[-0.03, -0.03], [0.03, -0.03], [0.03, 0.03], [-0.03, 0.03]]},
    }},
    "tube": {"tubePath": {"points": HOOK_SPINE, "radius": 0.03}},
}


def spec_with(primitive: str, topology: str) -> dict:
    """One child part that declares BOTH a primitive and an attachment contract.

    This is the ordinary case, not an exotic one: the structural pass requires an attachment on
    every child appendage, so any head, ear, limb or tail that is not itself a cylinder arrives
    here.
    """
    return {
        "targetName": "Attachment Primitive",
        "targetId": "attachment-primitive",
        "schemaVersion": "2.1",
        "materials": [{"id": "base", "name": "Base", "baseColor": "#808080"}],
        "buildPasses": [{"id": "blockout", "acceptance": []}],
        "suitability": "pass",
        "coordinateFrame": {"front": "+Z", "up": "+Y", "scaleReference": "unit"},
        "silhouette": {"boundingShape": "test", "symmetry": "bilateral"},
        "proceduralStrategy": ["blockout"],
        "componentTree": [
            {
                "id": "body",
                "name": "Body",
                "level": "macro",
                "role": "body",
                "primitive": "ellipsoid",
                "topologyClass": "continuous-sculpt",
                "topologyRationale": "test",
                "parent": None,
                "material": "base",
                "dimensions": {"width": 1.0, "height": 0.6, "depth": 1.4, "units": "relative"},
                "transform": {"position": [0, 0.5, 0], "rotation": [0, 0, 0]},
            },
            {
                "id": "part",
                "name": "Part",
                "level": "macro",
                "role": "head",
                "primitive": primitive,
                "topologyClass": topology,
                "topologyRationale": "test",
                "parent": "body",
                "material": "base",
                "dimensions": {"width": 0.9, "height": 0.7, "depth": 0.8, "units": "relative"},
                "transform": {"position": [0, 0.4, 0.6], "rotation": [0, 0, 0]},
                "attachment": {
                    "parentSocket": "neck",
                    "localStart": [0.0, -0.35, -0.4],
                    "localEnd": [0.0, 0.35, 0.4],
                    "contactType": "embed",
                    "embedDepth": 0.2,
                    "gapTolerance": 0.004,
                    "confidence": 0.9,
                },
            },
        ],
    }


class AttachmentDoesNotOverridePrimitive(unittest.TestCase):
    def _emit(self, primitive: str, topology: str) -> str:
        return generator.generate(spec_with(primitive, topology), "blockout")

    def test_an_ellipsoid_with_an_attachment_does_not_take_the_endpoint_geometry_path(self):
        """The endpoint binding is what selects the geometry, so that is what is asserted.

        The emitted geometry line is a ternary carrying both branches, so grepping for
        `CylinderGeometry` proves nothing either way — what decides which branch runs is whether
        the endpoint is null. For a non-attachment primitive it is statically null.
        """
        source = self._emit("ellipsoid", "continuous-sculpt")
        self.assertIn("const endpoint_part_1 = makeAttachmentEndpoint(null);", source)
        self.assertNotIn("const endpoint_part_1 = makeAttachmentEndpoint(attachment_part_1);",
                         source)
        self.assertIn("SphereGeometry", source)

    def test_a_tapered_sweep_with_an_attachment_keeps_its_swept_geometry(self):
        source = self._emit("tapered-sweep", "continuous-sculpt")
        self.assertIn("const endpoint_part_1 = makeAttachmentEndpoint(null);", source)
        self.assertIn("buildTaperedSweepGeometry", source)

    def test_a_cylinder_with_an_attachment_still_derives_geometry_from_its_endpoints(self):
        """Negative control: the endpoint path is not removed, only scoped.

        A cylinder, cone or capsule IS an attachment shape, and so is a tube or curve-sweep that
        authors no path of its own: deriving its radius and length from the measured endpoints is
        the whole point of the contract.
        """
        source = self._emit("cylinder", "assembled-solid")
        self.assertIn("const endpoint_part_1 = makeAttachmentEndpoint(attachment_part_1);", source)

    def test_every_attachment_primitive_still_takes_the_endpoint_path(self):
        for primitive, topology in (("cylinder", "assembled-solid"), ("cone", "assembled-solid"),
                                    ("capsule", "assembled-solid"), ("tube", "continuous-sculpt"),
                                    ("curve-sweep", "continuous-sculpt")):
            with self.subTest(primitive=primitive):
                source = self._emit(primitive, topology)
                self.assertIn(
                    "const endpoint_part_1 = makeAttachmentEndpoint(attachment_part_1);", source
                )

    def _authored(self, primitive: str) -> dict:
        spec = spec_with(primitive, "continuous-sculpt")
        spec["componentTree"][1]["geometryDescriptor"] = AUTHORED_PATHS[primitive]
        return spec

    def test_an_attached_part_that_authors_its_path_keeps_it(self):
        """Issue #111: a hammer's hooked claw shipped as a straight rod.

        Strict quality requires an attachment on every child curve-sweep and tube, so the endpoint
        path was not an odd corner -- it was the only thing such a part could ever become.
        """
        for primitive, builder in (("curve-sweep", "buildCurveSweepGeometry"), ("tube", "buildTubeGeometry")):
            with self.subTest(primitive=primitive):
                source = generator.generate(self._authored(primitive), "blockout")
                self.assertIn("const endpoint_part_1 = makeAttachmentEndpoint(null);", source)
                self.assertNotIn("const attachment_part_1 =", source)
                self.assertRegex(source, r": " + builder + r"\(\{.*-0\.3, -0\.12")
                # Placed and sized like every other authored shape, not at attachment.localStart.
                self.assertIn("node_part_1.position.set(0.0, 0.4, 0.6);", source)
                self.assertIn("mesh_part_1Geometry.scale(0.9, 0.7, 0.8);", source)
                self.assertIn('"parentSocket": "neck"', source)

    def test_another_primitives_path_does_not_disable_the_endpoints(self):
        """A leftover curveSweep on a cylinder describes nothing, so the cylinder stays one."""
        spec = spec_with("cylinder", "assembled-solid")
        spec["componentTree"][1]["geometryDescriptor"] = AUTHORED_PATHS["curve-sweep"]
        source = generator.generate(spec, "blockout")
        self.assertIn("const endpoint_part_1 = makeAttachmentEndpoint(attachment_part_1);", source)

    def _path_warnings(self, spec: dict) -> list[str]:
        _errors, warnings = validator.validate_spec(spec)
        return [w for w in warnings if "curveSweep" in w or "tubePath" in w]

    def _joined(self, primitive: str) -> dict:
        """A correct spec: the path starts at the joint and is written in finished units."""
        spec = self._authored(primitive)
        part = spec["componentTree"][1]
        part["transform"].update(position=list(part["attachment"]["localStart"]), scale=[1, 1, 1])
        return spec

    def test_a_correct_attached_path_is_not_reported(self):
        for primitive in AUTHORED_PATHS:
            with self.subTest(primitive=primitive):
                self.assertEqual(self._path_warnings(self._joined(primitive)), [])

    def test_a_path_that_cannot_be_built_is_reported_and_falls_back(self):
        sweep = AUTHORED_PATHS["curve-sweep"]["curveSweep"]
        same = [HOOK_SPINE[1]] * 3
        line = {"points": [[-0.3, -0.1], [0, 0], [0.3, 0.1]]}
        for primitive, bad, reason in (
            ("curve-sweep", {**sweep, "spine": [[0, 0, 0]]}, "at least two"),
            ("curve-sweep", {"spine": HOOK_SPINE}, "crossSection of at least three"),
            ("tube", {"points": [[0, 0], [1, 1]]}, "at least two"),
            # These have enough points, but the mesh would have no volume.
            ("curve-sweep", {**sweep, "spine": same}, "the same point"),
            ("tube", {"points": same, "radius": 0.03}, "the same point"),
            ("curve-sweep", {**sweep, "crossSection": {"points": [[0.1, 0.1]] * 4}}, "enclose no area"),
            ("curve-sweep", {**sweep, "crossSection": line}, "enclose no area"),
            ("tube", {"points": HOOK_SPINE, "radius": 0}, "not a positive number"),
            ("curve-sweep", {**sweep, "spine": [[0, 0, 0], [math.nan, 0, 0], [1, 0, 0]]}, "at least two"),
        ):
            with self.subTest(primitive=primitive, block=bad):
                spec = self._joined(primitive)
                part = spec["componentTree"][1]
                block_name = validator.AUTHORED_PATH_FIELDS[primitive][0]
                part["geometryDescriptor"] = {block_name: bad}
                warnings = self._path_warnings(spec)
                self.assertEqual(len(warnings), 1, warnings)
                self.assertIn("straight cylinder", warnings[0])
                self.assertIn(reason, warnings[0])
                self.assertIn("const endpoint_part_1 = makeAttachmentEndpoint(attachment_part_1);",
                              generator.generate(spec, "blockout"))

    def test_repeated_points_and_unusual_sections_still_build(self):
        """Negative control: only a path or section with no extent at all is refused."""
        sweep = AUTHORED_PATHS["curve-sweep"]["curveSweep"]
        bow_tie = {"points": [[-0.1, -0.1], [0.1, 0.1], [0.1, -0.1], [-0.1, 0.1]]}
        for primitive, block in (
            ("curve-sweep", {**sweep, "spine": [HOOK_SPINE[0], HOOK_SPINE[0], *HOOK_SPINE[1:], HOOK_SPINE[-1]]}),
            ("curve-sweep", {**sweep, "closed": True}),
            # Signed area zero, yet two real lobes; and a sliver that is thin but not flat.
            ("curve-sweep", {**sweep, "crossSection": bow_tie}),
            ("curve-sweep", {**sweep, "crossSection": {"points": [[-0.1, 0], [0.1, 0], [0, 0.001]]}}),
            ("tube", {"points": HOOK_SPINE}),
            ("tube", {"points": HOOK_SPINE, "radius": None}),
            ("tube", {"points": HOOK_SPINE, "radius": 0.001}),
        ):
            with self.subTest(primitive=primitive, block=block):
                spec = self._joined(primitive)
                spec["componentTree"][1]["geometryDescriptor"] = {validator.AUTHORED_PATH_FIELDS[primitive][0]: block}
                self.assertEqual(self._path_warnings(spec), [])
                self.assertIn("const endpoint_part_1 = makeAttachmentEndpoint(null);",
                              generator.generate(spec, "blockout"))

    def test_a_path_resized_by_dimensions_is_reported(self):
        """Endpoints ignore `dimensions`; an authored path is multiplied by them unless scale is set."""
        for primitive in AUTHORED_PATHS:
            with self.subTest(primitive=primitive):
                spec = self._joined(primitive)
                part = spec["componentTree"][1]
                del part["transform"]["scale"]
                warnings = self._path_warnings(spec)
                self.assertEqual(len(warnings), 1, warnings)
                self.assertIn("no transform.scale", warnings[0])
                self.assertIn("[0.9, 0.7, 0.8]", warnings[0])
                self.assertIn("set transform.scale to [1, 1, 1]", warnings[0])
                self.assertIn("mesh_part_1Geometry.scale(0.9, 0.7, 0.8);", generator.generate(spec, "blockout"))
                # Either answer is the author's, and neither is second-guessed.
                part["transform"]["scale"] = [0.9, 0.7, 0.8]
                self.assertEqual(self._path_warnings(spec), [])
                del part["transform"]["scale"]
                part["dimensions"] = {"width": 1, "height": 1.02, "depth": 1, "units": "relative"}
                self.assertEqual(self._path_warnings(spec), [])
        spec = spec_with("tube", "continuous-sculpt")
        self.assertEqual(self._path_warnings(spec), [], "a straight member is not resized by dimensions")

    def test_a_path_placed_away_from_its_joint_is_reported(self):
        """The endpoints used to place the part, so transform.position could hold anything."""
        start, end = ([0.0, -0.35, -0.4], [0.0, 0.35, 0.4])
        for primitive in AUTHORED_PATHS:
            for position in ([0, 0, 0], [(a + b) / 2 + 0.01 for a, b in zip(start, end)], [0.8, -0.35, -0.4]):
                with self.subTest(primitive=primitive, position=position):
                    spec = self._joined(primitive)
                    spec["componentTree"][1]["transform"]["position"] = position
                    warnings = self._path_warnings(spec)
                    self.assertEqual(len(warnings), 1, warnings)
                    self.assertIn("set transform.position to the joint", warnings[0])
                    self.assertEqual("leaves transform.position at zero" in warnings[0], not any(position))

    def test_a_path_is_measured_where_it_is_placed(self):
        """Whatever the path's own frame, a transform that brings it to the joint is correct."""
        spec = self._joined("curve-sweep")
        part = spec["componentTree"][1]
        sweep, start = AUTHORED_PATHS["curve-sweep"]["curveSweep"], part["attachment"]["localStart"]

        def warnings_for(spine: list, **transform) -> list[str]:
            part["geometryDescriptor"] = {"curveSweep": {**sweep, "spine": spine}}
            part["transform"] = {"rotation": [0, 0, 0], "scale": [1, 1, 1], **transform}
            return self._path_warnings(spec)

        # Written in the parent's frame, the path starts at the joint and a zero position is correct.
        in_parent = [[a + b for a, b in zip(point, start)] for point in HOOK_SPINE]
        self.assertEqual(warnings_for(in_parent, position=[0, 0, 0]), [])
        # The same path, stored at a quarter of its size, is only right at the scale that restores it.
        small = [[item / 4 for item in point] for point in in_parent]
        self.assertEqual(warnings_for(small, position=[0, 0, 0], scale=[4, 4, 4]), [])
        self.assertEqual(len(warnings_for(small, position=[0, 0, 0])), 1)
        # Turned about its far end: the matrix is Three.js Matrix4.makeRotationFromEuler, order XYZ.
        x, y, z = rotation = [0.4, -0.7, 1.1]
        a, b, c, d, e, f = (math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z))
        matrix = [[c * e, -c * f, d],
                  [a * f + b * e * d, a * e - b * f * d, -b * c],
                  [b * f - a * e * d, b * e + a * f * d, a * c]]
        far = [10.0, -4.0, 6.0]
        turned = [sum(m * v for m, v in zip(row, far)) for row in matrix]
        position = [s - t for s, t in zip(start, turned)]
        line = [far, [12.0, -4.0, 6.0]]
        self.assertEqual(warnings_for(line, position=position, rotation=rotation), [])
        self.assertEqual(len(warnings_for(line, position=position)), 1)

    def test_a_joint_on_the_side_of_a_path_or_inside_a_ring_is_accepted(self):
        """Negative controls for the placement check."""
        spec = self._joined("tube")
        part = spec["componentTree"][1]
        part["attachment"]["embedDepth"] = 0.001
        # The joint is halfway between two path points, at the tube's surface.
        part["geometryDescriptor"] = {"tubePath": {"points": [[-0.2, 0.08, 0], [0.2, 0.08, 0]], "radius": 0.08}}
        self.assertEqual(self._path_warnings(spec), [])
        # A collar anchored at its centre; the same arc left open has no such centre.
        ring = [[0.3, 0, 0], [0, 0, 0.3], [-0.3, 0, 0], [0, 0, -0.3]]
        part["geometryDescriptor"] = {"tubePath": {"points": ring, "radius": 0.02, "closed": True}}
        self.assertEqual(self._path_warnings(spec), [])
        part["geometryDescriptor"]["tubePath"] = {"points": [*ring, ring[0]], "radius": 0.02}
        self.assertEqual(self._path_warnings(spec), [])
        part["geometryDescriptor"]["tubePath"]["points"] = ring
        self.assertEqual(len(self._path_warnings(spec)), 1)

    def test_a_path_beside_other_geometry_is_ignored(self):
        """An SDF or a visual hull is the geometry, so a path left beside it says nothing about the part."""
        spec = self._authored("tube")
        part = spec["componentTree"][1]
        part["geometryDescriptor"] = {**AUTHORED_PATHS["tube"], "visualHull": {}}
        self.assertEqual(self._path_warnings(spec), [])
        self.assertIsNone(validator.authored_attachment_path("tube", part["geometryDescriptor"]))
        part["topologyClass"] = "implicit"
        part["geometryDescriptor"] = {**AUTHORED_PATHS["tube"], "sdf": {"primitives": []}}
        self.assertEqual(self._path_warnings(spec), [])

    def test_an_unattached_authored_path_is_neither_checked_nor_emitted_differently(self):
        for primitive in AUTHORED_PATHS:
            with self.subTest(primitive=primitive):
                spec = copy.deepcopy(self._authored(primitive))
                del spec["componentTree"][1]["attachment"]
                self.assertEqual(self._path_warnings(spec), [])
                source = generator.generate(spec, "blockout")
                self.assertIn("  const attachment_part_1 = null;\n"
                              "  const endpoint_part_1 = makeAttachmentEndpoint(attachment_part_1);", source)

    def test_subdividing_an_attached_authored_path_is_not_budgeted_as_a_cylinder(self):
        for primitive in AUTHORED_PATHS:
            with self.subTest(primitive=primitive):
                spec = self._authored(primitive)
                spec["componentTree"][1]["geometryDescriptor"] = {
                    **AUTHORED_PATHS[primitive], "subdivide": {"iterations": 1}}
                errors, _warnings = validator.validate_spec(spec)
                self.assertTrue(any("cannot statically budget" in e and primitive in e for e in errors), errors)
                self.assertTrue(any("built along that path" in e and "remove subdivide" in e for e in errors), errors)
                del spec["componentTree"][1]["attachment"]
                errors, _warnings = validator.validate_spec(spec)
                self.assertTrue(any("cannot statically budget" in e for e in errors), errors)
                self.assertFalse(any("attachment cylinder" in e for e in errors), errors)

    def test_an_implicit_component_is_placed_by_its_transform_not_its_attachment(self):
        """An implicit part must still declare a `primitive`, and the fixture's is `capsule`.

        That put it in ATTACHMENT_PRIMITIVES, so a head authored at y 0.705 was emitted at its
        attachment's localStart — y -0.195, inside the body — and the model rendered with no head.
        """
        spec = spec_with("capsule", "implicit")
        part = spec["componentTree"][1]
        part["geometryDescriptor"] = {"sdf": {
            "primitives": [{"id": "ball", "type": "sphere", "radius": 0.3,
                            "transform": {"position": [0, 0, 0]}}],
            "operations": [],
            "resolution": 16,
            "bounds": {"min": [-0.5, -0.5, -0.5], "max": [0.5, 0.5, 0.5]},
        }}
        source = generator.generate(spec, "blockout")
        self.assertIn("polygonizeSdf", source)
        self.assertIn("const endpoint_part_1 = makeAttachmentEndpoint(null);", source)
        self.assertIn("node_part_1.position.set(0.0, 0.4, 0.6);", source)

    def test_a_non_attachment_primitive_still_carries_its_attachment_contract(self):
        """The contract survives; only the geometry override goes.

        It ships on `userData.sculptComponent`, which is what `attachment_anchor.py` reads. The
        local `const attachment_*` binding is emitted only where the endpoint path consumes it,
        because an unused local would not survive the project's typecheck.
        """
        source = self._emit("ellipsoid", "continuous-sculpt")
        self.assertIn('"parentSocket": "neck"', source)
        self.assertIn('"contactType": "embed"', source)
        self.assertIn('"gapTolerance": 0.004', source)

    def test_the_part_keeps_its_authored_dimensions(self):
        """An endpoint-derived part is not re-scaled; an authored one must be.

        The scale call is guarded by `if (!endpoint)`, so this is the other half of the same fact:
        with the endpoint statically null the authored dimensions reach the vertex data.
        """
        source = self._emit("ellipsoid", "continuous-sculpt")
        self.assertIn("mesh_part_1Geometry.scale(0.9, 0.7, 0.8);", source)


class AttachedPartSize(unittest.TestCase):
    """An attached cylinder, cone or capsule takes its thickness from `dimensions`.

    Without `attachment.baseRadius` it used to be a rod of radius 0.06 tapering to 0.033, whatever size it
    declared, behind a passing strict-quality run that had demanded the attachment.
    """

    WHEEL = {"radius": 0.2, "height": 0.08}

    def _spec(self, primitive, dimensions, start, end, rotation=(0, 0, 0), **attachment) -> dict:
        spec = spec_with(primitive, "assembled-solid")
        part = spec["componentTree"][1]
        part["dimensions"] = dimensions
        part["transform"]["rotation"] = list(rotation)
        part["attachment"].update(localStart=start, localEnd=end, embedDepth=0.005, **attachment)
        return spec

    def _built(self, *args, **kwargs) -> tuple:
        """(radius at localStart, radius at localEnd, factor on the part's own Z) the factory is given."""
        source = generator.generate(self._spec(*args, **kwargs), "blockout")
        self.assertIn("const endpoint_part_1 = makeAttachmentEndpoint(attachment_part_1);", source)
        attachment = json.loads(re.search(r"const attachment_part_1 = (.*);", source).group(1))
        oval = re.search(r"^  mesh_part_1Geometry\.scale\(1, 1, (.*)\);", source, re.M)
        return attachment.get("baseRadius"), attachment.get("endRadius"), float(oval.group(1)) if oval else 1.0

    def _warnings(self, *args, **kwargs) -> list[str]:
        _, warnings = validator.validate_spec(self._spec(*args, **kwargs))
        return [item for item in warnings if "'part' is built" in item or "'part' already points" in item]

    def test_dimensions_give_the_thickness(self):
        along_z = ([0.3, -0.2, 0.39], [0.3, -0.2, 0.47])
        up = ([0, 0, 0], [0, 0.4, 0])
        box = {"width": 0.2, "height": 0.4, "depth": 0.2}
        for label, primitive, dimensions, ends, expected in (
            ("wheel by radius", "cylinder", self.WHEEL, along_z, (0.2, 0.2, 1)),
            ("wheel by width", "cylinder", {"width": 0.4, "height": 0.08, "depth": 0.4}, along_z, (0.2, 0.2, 1)),
            ("width alone is round", "cylinder", {"width": 0.1}, up, (0.05, 0.05, 1)),
            ("length for height", "cylinder", {"width": 0.1, "length": 0.4}, up, (0.05, 0.05, 1)),
            ("cone ends in a point", "cone", box, up, (0.1, 0, 1)),
            ("capsule", "capsule", box, up, (0.1, 0.1, 1)),
            ("oval section", "cylinder", {"width": 0.1, "height": 0.4, "depth": 0.04}, up, (0.05, 0.05, 0.4)),
        ):
            with self.subTest(label):
                self.assertEqual(self._built(primitive, dimensions, *ends), expected)
                self.assertEqual(self._warnings(primitive, dimensions, *ends), [])

    def test_dimensions_written_as_the_box_in_the_parents_frame(self):
        """Taking `width` for the thickness would turn each of these bars into a drum."""
        for label, sizes, end, expected in (
            ("bar along X", (0.5, 0.05, 0.04), [0.5, 0, 0], (0.025, 0.025, 0.8)),
            ("bar along -Z", (0.05, 0.04, 0.5), [0, 0, -0.5], (0.025, 0.025, 0.8)),
            ("wheel on an X axle", (0.08, 0.4, 0.4), [0.08, 0, 0], (0.2, 0.2, 1)),
            ("strut in the XY plane", (0.3, 0.4, 0.04), [0.3, 0.4, 0], (0.02, 0.02, 1)),
            ("strut in the XZ plane", (0.3, 0.04, 0.4), [0.3, 0, -0.4], (0.02, 0.02, 1)),
        ):
            with self.subTest(label):
                dimensions = dict(zip(("width", "height", "depth"), sizes))
                self.assertEqual(self._built("cylinder", dimensions, [0, 0, 0], end), expected)
                self.assertEqual(self._warnings("cylinder", dimensions, [0, 0, 0], end), [])

    def _section(self, sizes, end, **attachment):
        part = self._spec("cylinder", dict(zip(("width", "height", "depth"), sizes)), [0, 0, 0], list(end),
                          **attachment)["componentTree"][1]
        section, problem = validator._read_attached_size(part)
        return section and tuple(round(size, 3) for size in section), problem

    def test_a_leaning_rod_is_read_from_its_box_at_every_angle(self):
        """The box of a leaning rod holds the lean too, so no side of it is the thickness."""
        for degrees in range(0, 91, 5):
            x, y = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
            end = (0.5 * x, 0.5 * y, 0)
            full = [round(size, 3) for size in (0.5 * x + 0.04 * y, 0.5 * y + 0.04 * x, 0.04)]
            for label, sizes in (("its box", full), ("its length in width", (0.5, 0.04, 0.04)),
                                 ("its own frame", (0.04, 0.5, 0.04))):
                with self.subTest(label, degrees=degrees):
                    self.assertEqual(self._section(sizes, end), ((0.04, 0.04), None))

    def test_a_rod_that_leans_along_all_three_axes(self):
        self.assertEqual(self._section((0.33, 0.52, 0.33), (0.3, -0.5, 0.3)), ((0.033, 0.033), None))
        for sizes, end in (((0.3, 0.8, 0.2), (0.3, -0.8, 0.2)), ((0.3, 0.5, 0.3), (0.3, -0.5, 0.3))):
            with self.subTest(sizes=sizes):  # Only the run is written down, so nothing says how thick it is.
                section, problem = self._section(sizes, end)
                self.assertIsNone(section)
                self.assertIn("does not say how thick it is", problem)

    def test_a_splayed_leg_keeps_its_own_thickness(self):
        """Its drop is written as the height, a little less than its length, as people do."""
        for splay in (0.02, 0.03, 0.04, 0.06, 0.1, 0.15):
            with self.subTest(splay=splay):
                self.assertEqual(self._section((0.05, 0.7, 0.05), (splay, -0.7, splay)), ((0.05, 0.05), None))

    def test_an_oval_limb_that_swings_stays_oval(self):
        for end in ((0.05, -0.4, 0), (0.15, -0.4, 0), (0, -0.4, 0.11)):
            with self.subTest(end=end):
                self.assertEqual(self._section((0.16, 0.4, 0.1), end), ((0.16, 0.1), None))

    def test_a_wheel_with_its_endpoints_too_far_apart_is_still_a_wheel(self):
        section, problem = self._section((0.4, 0.08, 0.4), (0, 0, 0.35))
        self.assertEqual(section, (0.4, 0.4))
        self.assertIn("dimensions say 0.08", problem)

    def test_a_round_part_stays_round_when_its_endpoints_are_a_little_off(self):
        for length in (0.07, 0.08, 0.09, 0.1):
            for end in ((0, 0, length), (length, 0, 0), (0, -length, 0)):
                with self.subTest(length=length, end=end):
                    self.assertEqual(self._section((0.1, 0.08, 0.1), end), ((0.1, 0.1), None))

    def test_sizes_under_other_names(self):
        for label, dimensions, end, expected in (
            ("no depth", {"width": 0.5, "height": 0.05}, (0.5, 0, 0), (0.05, 0.05)),
            ("length beside height, X", {"length": 0.5, "width": 0.06, "height": 0.03}, (0.5, 0, 0), (0.03, 0.06)),
            ("length beside height, Z", {"length": 0.5, "width": 0.06, "height": 0.03}, (0, 0, 0.5), (0.06, 0.03)),
            ("a height beyond any number", {"height": 10**400, "length": 0.5, "width": 0.1}, (0, 0.5, 0), (0.1, 0.1)),
            ("unusable height", {"height": "tall", "length": 0.5, "width": 0.1}, (0, 0.5, 0), (0.1, 0.1)),
            ("radius is never a side of a box", {"radius": 0.2, "height": 0.08}, (0, 0, 0.4), (0.4, 0.4)),
        ):
            with self.subTest(label):
                part = self._spec("cylinder", dimensions, [0, 0, 0], list(end))["componentTree"][1]
                self.assertEqual(validator.attached_section(part), expected)
                validator.validate_attached_size("part", part, [])

    def test_an_oval_part_keeps_its_width_along_x_when_it_hangs(self):
        """setFromUnitVectors turns a hanging, leaning part round its own axis; the factory turns it back."""
        oval = {"width": 0.06, "height": 0.5, "depth": 0.02}
        for end in ([0, 0.5, 0], [0.02, 0.5, 0.02], [0, -0.5, 0], [0.02, -0.5, 0.02], [-0.03, -0.5, 0], [0, -0.5, 0.03]):
            source = generator.generate(self._spec("cylinder", oval, [0, 0, 0], end), "blockout")
            twist = re.search(r"^  mesh_part_1Geometry\.rotateY\((.*)\);", source, re.M)
            angle = float(twist.group(1)) if twist else 0.0
            length = math.hypot(*end)
            x, y, z = (step / length for step in end)
            # The part's own X: turned by the twist about Y, then by the rotation that takes +Y to (x, y, z).
            own = (math.cos(angle), 0.0, -math.sin(angle))
            if y < -0.999999:
                wide = (-own[0], 0.0, own[2])
            else:
                axis, k = (z, 0.0, -x), 1 / (1 + y)
                cross = (axis[1] * own[2] - axis[2] * own[1], axis[2] * own[0] - axis[0] * own[2],
                         axis[0] * own[1] - axis[1] * own[0])
                dot = sum(a * b for a, b in zip(axis, own))
                wide = tuple(own[i] * y + cross[i] + axis[i] * dot * k for i in range(3))
            with self.subTest(end=end):
                self.assertGreater(abs(wide[0]), 0.99)

    def test_a_very_thin_oval_keeps_its_wide_side(self):
        for width, depth, expected in ((0.002, 0.02, (0.005, 0.005, 2)), (0.02, 0.002, (0.01, 0.01, 0.5))):
            built = self._built("cylinder", {"width": width, "height": 0.3, "depth": depth}, [0, 0, 0], [0, 0.3, 0])
            self.assertEqual(built, expected)

    def test_a_small_part_with_a_deep_contact_is_still_read_by_its_box(self):
        bar = {"width": 0.05, "height": 0.01, "depth": 0.01}
        self.assertEqual(self._built("cylinder", bar, [0, 0, 0], [0.05, 0, 0], overlap=0.04), (0.005, 0.005, 1))

    def test_an_authored_radius_or_no_size_keeps_the_old_output(self):
        """Negative control: these parts are emitted exactly as before."""
        box = {"width": 0.1, "height": 0.5, "depth": 0.1}
        for label, primitive, dimensions, radii in (
            ("both radii", "capsule", box, {"baseRadius": 0.08, "endRadius": 0.05}),
            ("base radius alone", "cylinder", box, {"baseRadius": 0.08}),
            ("no dimensions", "cylinder", {}, {}),
            ("the scaffold's 1, 1, 1", "cylinder", {"width": 1.0, "height": 1.0, "depth": 1.0}, {}),
            ("height alone", "cylinder", {"height": 0.5}, {}),
            ("unfilled zeros", "cylinder", {"width": 0, "height": 0.5, "depth": 0}, {}),
            ("tube without a path", "tube", box, {}),
        ):
            with self.subTest(label):
                built = self._built(primitive, dimensions, [0, 0, 0], [0, -0.5, 0], **radii)
                self.assertEqual(built, (radii.get("baseRadius"), radii.get("endRadius"), 1))

    def test_an_authored_end_radius_is_kept(self):
        box = {"width": 0.1, "height": 0.5, "depth": 0.1}
        self.assertEqual(self._built("cone", box, [0, 0, 0], [0, 0.5, 0], endRadius=0.02), (0.05, 0.02, 1))

    def test_endpoints_that_do_not_match_the_height_are_reported(self):
        """The ends of a row of rivets, written as the ends of one rivet."""
        rivet = ("cylinder", {"width": 0.018, "height": 0.006, "depth": 0.018}, [-0.39, 0, 0], [0.39, 0, 0])
        self.assertEqual(self._built(*rivet), (0.009, 0.009, 1))
        (warning,) = self._warnings(*rivet)
        self.assertIn("is built 0.78 long", warning)
        self.assertIn("dimensions say 0.006", warning)
        self.assertFalse(warning.startswith("quality:"), "a passing strict-quality spec must not start to fail")
        self.assertEqual(self._warnings(*rivet, baseRadius=0.009), [], "the author sized it by the attachment")

    def test_a_rotation_that_repeats_the_endpoints_is_reported(self):
        quarter = math.pi / 2
        z_axle, x_axle = ([0, 0, 0], [0, 0, 0.08]), ([0, 0, 0], [0.08, 0, 0])
        for label, ends, rotation, radii, count in (
            ("laid on Z twice", z_axle, (quarter, 0, 0), {}, 1),
            ("laid on -Z", z_axle, (-quarter, 0, 0), {}, 1),
            ("laid on X twice", x_axle, (0, 0, quarter), {}, 1),
            ("with its own radius", z_axle, (quarter, 0, 0), {"baseRadius": 0.2, "endRadius": 0.2}, 1),
            ("no rotation", z_axle, (0, 0, 0), {}, 0),
            ("a pose", z_axle, (0.5, 0, 0), {}, 0),
            ("a limb that hangs, raised sideways", ([0, 0, 0], [0, -0.08, 0]), (0, 0, quarter), {}, 0),
        ):
            with self.subTest(label):
                found = self._warnings("cylinder", self.WHEEL, *ends, rotation=rotation, **radii)
                self.assertEqual(len(found), count, found)
                self.assertFalse([item for item in found if item.startswith("quality:")])

    def test_an_implicit_part_is_left_alone(self):
        spec = self._spec("capsule", self.WHEEL, [0, 0, 0], [0, 0, 0.5], rotation=(math.pi / 2, 0, 0))
        part = spec["componentTree"][1]
        part["topologyClass"] = "implicit"
        part["geometryDescriptor"] = {"sdf": {"primitives": []}}
        self.assertIsNone(validator.attached_section(part))
        warnings: list[str] = []
        validator.validate_attached_size("part", part, warnings)
        self.assertEqual(warnings, [])

    def test_the_character_template_keeps_its_radii(self):
        from new_sculpt_spec import make_character_component_tree  # noqa: PLC0415

        straight = [
            part for part in make_character_component_tree(None, True)
            if part["primitive"] in validator.STRAIGHT_PRIMITIVES and part.get("attachment")
        ]
        self.assertGreater(len(straight), 8)
        for part in straight:
            self.assertIsNone(validator.attached_section(part), part["id"])
            warnings: list[str] = []
            validator.validate_attached_size(part["id"], part, warnings)
            self.assertEqual(warnings, [])


if __name__ == "__main__":
    unittest.main()
