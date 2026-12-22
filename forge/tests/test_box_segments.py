#!/usr/bin/env python3
"""Contracts for shape-derived box segment counts.

A unit box is exactly represented by 1 segment per axis. `hero` emitted 12x12x12
for every box regardless of shape -- 6 faces x 144 quads x 2 = 1,728 triangles
where the silhouette needs 12 -- and a flat box has no curvature for the extra
quads to describe, so they shade identically to the single quad they subdivide.

These tests pin the count to the spec: 1 for a flat box (`edgeTreatment.type`
`'none'`), `edgeTreatment.segments` when a bevel asks for one, capped by the
tier so `performanceBudget.targetTriangles` stays the budget knob. A box whose
descriptor says nothing about edges keeps the tier count, because dropping it to
1 would make `performanceBudget` a no-op for the primitive it matters most for.

Run: python3 forge/tests/test_box_segments.py
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "_shared"), str(ROOT / "stage3_build")]

from generate_threejs_factory import box_segments, geometry_for  # noqa: E402
from subdivision import TESSELLATION_TIERS  # noqa: E402

HERO = TESSELLATION_TIERS["hero"]
LOW = TESSELLATION_TIERS["low"]


def box_triangles(segments_per_axis: int) -> int:
    """three.js BoxGeometry triangle count: 6 faces x n x n quads x 2 triangles."""
    return 6 * segments_per_axis * segments_per_axis * 2


def component_with_edge(edge_type: str | None, segments: int | None = None) -> dict:
    descriptor: dict = {}
    if edge_type is not None:
        edge: dict = {"type": edge_type, "bevelRadius": 0.02}
        if segments is not None:
            edge["segments"] = segments
        descriptor["edgeTreatment"] = edge
    return {"primitive": "box", "geometryDescriptor": descriptor}


class BoxSegmentsTest(unittest.TestCase):
    def test_a_box_without_a_descriptor_keeps_the_tier_count(self) -> None:
        self.assertEqual(box_segments({}, HERO), HERO["BOX_SEGMENTS"])

    def test_a_missing_component_keeps_the_tier_count(self) -> None:
        self.assertEqual(box_segments(None, HERO), HERO["BOX_SEGMENTS"])

    def test_a_non_dict_descriptor_is_ignored(self) -> None:
        self.assertEqual(box_segments({"geometryDescriptor": "box"}, HERO), HERO["BOX_SEGMENTS"])

    def test_edge_treatment_none_needs_one_segment(self) -> None:
        self.assertEqual(box_segments(component_with_edge("none", 1), HERO), 1)

    def test_an_unknown_edge_type_keeps_the_tier_count(self) -> None:
        self.assertEqual(box_segments(component_with_edge("sparkle", 8), HERO), HERO["BOX_SEGMENTS"])

    def test_a_declared_edge_treatment_uses_its_own_segment_count(self) -> None:
        for edge_type in ("bevel", "chamfer", "rounded"):
            with self.subTest(edge_type=edge_type):
                self.assertEqual(box_segments(component_with_edge(edge_type, 4), HERO), 4)

    def test_the_tier_still_caps_the_declared_count(self) -> None:
        self.assertEqual(box_segments(component_with_edge("rounded", 40), HERO), HERO["BOX_SEGMENTS"])

    def test_a_low_tier_caps_the_declared_count_lower(self) -> None:
        self.assertEqual(box_segments(component_with_edge("rounded", 4), LOW), 1)

    def test_a_missing_segment_count_falls_back_to_one(self) -> None:
        self.assertEqual(box_segments(component_with_edge("rounded"), HERO), 1)

    def test_non_integer_and_non_positive_counts_fall_back_to_one(self) -> None:
        for bad in (0, -3, 2.5, "4", True):
            with self.subTest(segments=bad):
                component = component_with_edge("rounded")
                component["geometryDescriptor"]["edgeTreatment"]["segments"] = bad
                self.assertEqual(box_segments(component, HERO), 1)

    def test_subdivision_gets_the_same_coarse_cage(self) -> None:
        # The Catmull-Clark path already emits `new THREE.BoxGeometry(1, 1, 1)`
        # and lets the subdivider round the cage, so a subdivided box is not a
        # reason to raise the count here either.
        self.assertEqual(box_segments(component_with_edge("none", 1), HERO), 1)
        self.assertEqual(
            geometry_for("box", {}, True, HERO),
            "new THREE.BoxGeometry(1, 1, 1, 1, 1, 1)",
        )

    def test_the_flat_box_triangle_budget_drops_by_144x(self) -> None:
        # The measured claim from the report: 1,728 triangles -> 12.
        self.assertEqual(box_triangles(12), 1728)
        self.assertEqual(box_triangles(box_segments(component_with_edge("none", 1), HERO)), 12)


class GeometryForBoxTest(unittest.TestCase):
    def test_a_flat_box_emits_one_segment(self) -> None:
        self.assertEqual(
            geometry_for("box", component_with_edge("none", 1), False, HERO),
            "new THREE.BoxGeometry(1, 1, 1, 1, 1, 1)",
        )

    def test_a_box_without_a_descriptor_emits_the_tier_count(self) -> None:
        self.assertEqual(
            geometry_for("box", {}, False, HERO),
            "new THREE.BoxGeometry(1, 1, 1, 12, 12, 12)",
        )

    def test_a_rounded_box_emits_its_declared_segments(self) -> None:
        self.assertEqual(
            geometry_for("box", component_with_edge("rounded", 3), False, HERO),
            "new THREE.BoxGeometry(1, 1, 1, 3, 3, 3)",
        )

    def test_the_default_tier_is_hero(self) -> None:
        self.assertEqual(
            geometry_for("box", component_with_edge("rounded", 40)),
            "new THREE.BoxGeometry(1, 1, 1, 12, 12, 12)",
        )

    def test_other_primitives_keep_their_tier_segments(self) -> None:
        self.assertEqual(
            geometry_for("sphere", {}, False, HERO),
            "new THREE.SphereGeometry(0.5, 64, 40)",
        )
        self.assertEqual(
            geometry_for("plane-card", {}, False, HERO),
            "new THREE.PlaneGeometry(1, 1, 24, 24)",
        )


if __name__ == "__main__":
    unittest.main()
