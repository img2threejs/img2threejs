"""Release copy and the standalone diagnostics it describes."""

import json
import math
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from forge.tests.test_multi_angle import _centered_block, write_rgb_png
from forge.tests.test_part_collision_morphs_lod import box

ROOT = Path(__file__).resolve().parents[2]


def first_unreleased_entry():
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    unreleased = text.split("## [Unreleased]\n", 1)[1].split("\n## ", 1)[0]
    return " ".join(re.split(r"(?m)^- ", unreleased, maxsplit=2)[1].split())


def readme_entry():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    return " ".join(text.split("A request for an editable", 1)[1].split("For a plugin workflow", 1)[0].split())


FIT_SUBJECTS = r"(?:fastener fit|continuous clearance)"
RECIPE_LIMIT = r"\buse manual checks and static samples, not verified fastener fit or continuous clearance\b"


def fit_or_clearance_verified(text):
    """Return verify/verifies/verified claims about fit or clearance that no explicit denial precedes."""
    text = " ".join(text.split())
    return [match.group(0) for match in re.finditer(rf"(?i)\bverif(?:y|ies|ied) {FIT_SUBJECTS}\b", text)
            if not re.search(r"(?i)(?:\b(?:not|never|no|cannot)|n't)$", text[:match.start()].rstrip())]


def rotate_contact(mesh):
    cz, sz = math.cos(math.radians(2)), math.sin(math.radians(2))
    cx, sx = math.cos(math.radians(41.4)), math.sin(math.radians(41.4))
    vertices = []
    for x, y, z in mesh["vertices"]:
        y_z = x * sz + y * cz
        vertices.append([x * cz - y * sz, y_z * cx - z * sx, y_z * sx + z * cx])
    return {**mesh, "vertices": vertices}


class ReleaseNotes(unittest.TestCase):
    def assert_claims(self, entry, claims):
        for claim, pattern in claims.items():
            with self.subTest(claim=claim):
                self.assertTrue(re.search(pattern, entry, re.I), f"Missing release boundary: {claim}")

    def test_changelog_does_not_sell_manual_recipes_as_verifiers(self):
        entry = first_unreleased_entry()
        self.assert_claims(entry, {
            "manual fastener registration, not measured fit": r"manual fastener registration.*independent datum.*not .*fit",
            "no registration or sweep verifier": r"no (?:bundled )?registration or sweep verifier",
            "--allow omits both directions of the studied pair": r"\bstudied pair in both directions\b[^.]*`--allow` omits both\b",
            "static samples do not establish continuous clearance": r"static samples? (?:do|does) not (?:establish|prove) continuous clearance",
            "flush contact can be flagged; depth is only a bounding-box estimate": r"flush contact can be flagged.*bounding-box (?:estimate|diagnostic)",
            "legacy collapse is whole-view and can flag a thin plate": r"0\.15 whole-view collapse ratio can flag a real thin plate",
            "retrieval limits and run note are operator instructions": r"retrieval limits.*run note.*operator instructions",
        })
        self.assertNotRegex(
            entry, r"(?i)\bflush contact (?:always(?: fails)?|stays a failure|fails) at depth `?0\b",
            "Flush contact can be flagged, but zero diagnostic depth is not a universal outcome.",
        )

    def test_readme_distinguishes_lookup_from_domain_readiness(self):
        self.assert_claims(readme_entry(), {
            "unrelated preflight failures do not block standalone init/next": r"unrelated domain preflight failures.*do not block standalone `init` or `next`",
            "selected domain stays blocked; no generic fallback": r"requested domain.*preflight.*never falls back to generic",
            "bundled generic default vs explicit search collection": r"generic lookup uses bundled `core_3d`.*explicit `--collection`.*only the search corpus",
        })

    def test_readme_does_not_claim_verified_fit_or_clearance(self):
        entry = readme_entry()
        self.assert_claims(entry, {"manual recipes are not verified fit or clearance": RECIPE_LIMIT})
        self.assertNotRegex(
            entry,
            rf"(?i)(?<!\bnot )\bverified {FIT_SUBJECTS}\b|\b{FIT_SUBJECTS} (?:is|are) verified\b",
            "Manual checks and static samples do not verify fit or continuous clearance.",
        )
        self.assertEqual(fit_or_clearance_verified(entry), [],
                         "Manual checks and static samples do not verify fit or continuous clearance.")

    def test_fit_or_clearance_guard_separates_denials_from_claims(self):
        entry = readme_entry()
        limit = "not verified fastener fit or continuous clearance"
        self.assertIn(limit, entry)
        for denial in ("do not verify fastener fit or continuous clearance.",
                       "do not\n  verify fastener\n  fit or continuous clearance."):
            with self.subTest(denial=denial):
                self.assertEqual(fit_or_clearance_verified(f"{entry} Recipes {denial}"), [])
        swapped = entry.replace(limit, "verify fastener fit and continuous clearance")
        self.assertNotRegex(swapped, rf"(?i){RECIPE_LIMIT}")
        self.assertEqual(fit_or_clearance_verified(swapped), ["verify fastener fit"])
        for verb in ("verify", "verifies", "verified"):
            with self.subTest(appended=verb):
                appended = f"{entry} The recipes {verb} fastener fit and continuous clearance."
                self.assertEqual(fit_or_clearance_verified(appended), [f"{verb} fastener fit"])

    def test_readme_reports_unavailable_checks_as_not_measured(self):
        self.assert_claims(readme_entry(), {
            "unavailable checks are reported as not measured": r"\breport unavailable checks as `?not measured\b",
        })


class StaticDiagnostics(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.scratch = Path(scratch.name)

    def diagnostic(self, script, *args, exit_code):
        proc = subprocess.run(
            [sys.executable, "-B", str(ROOT / "forge/stage4_review" / script), *map(str, args), "--json"],
            cwd=self.scratch, capture_output=True, text=True, timeout=15, check=False,
        )
        self.assertEqual(proc.returncode, exit_code, proc.stderr or proc.stdout)
        return json.loads(proc.stdout)

    def sample(self, meshes, *args, exit_code):
        pose = self.scratch / "pose meshes.json"
        pose.write_text(json.dumps({"meshes": meshes}), encoding="utf-8")
        result = self.diagnostic("pairwise_penetration.py", pose, *args, exit_code=exit_code)
        self.assertEqual(result["meshCount"], 2)
        self.assertFalse(result["skippedMeshes"])
        return result

    def test_static_pair_gap_overlap_and_omission(self):
        fixed = box(0, 2, 0, 2, 0, 2, "fixed")
        gap = self.sample([fixed, box(3, 5, 0, 2, 0, 2, "moving")], exit_code=0)
        self.assertEqual((gap["pairs"], gap["failures"], gap["allowedPairs"]), ([], [], []))

        meshes = [fixed, box(1, 3, 0, 2, 0, 2, "moving")]
        overlap = self.sample(meshes, exit_code=1)
        self.assertEqual({(pair["a"], pair["b"]) for pair in overlap["pairs"]},
                         {("fixed", "moving"), ("moving", "fixed")})
        self.assertTrue(all(pair["sampledVertexCount"] > 0 for pair in overlap["pairs"]))
        self.assertTrue(any(pair["penetrating"] and pair["penetrationDepth"] > 0 for pair in overlap["pairs"]))

        omitted = self.sample(meshes, "--allow", "fixed,moving", exit_code=0)
        self.assertEqual((omitted["pairs"], omitted["failures"], omitted["allowedPairs"]),
                         ([], [], [["fixed", "moving"]]))

    def test_bounding_box_depth_is_not_physical_depth_at_flush_contact(self):
        # The shared face stays flush under this rigid rotation; only the sampler's frame changes.
        contact = [box(0, 2, 0, 2, 0, 2, "fixed"), box(2, 4, 0, 2, 0, 2, "moving")]
        axis_aligned = self.sample(contact, exit_code=1)
        rotated = self.sample([rotate_contact(mesh) for mesh in contact], exit_code=1)
        axis_flags = [pair["penetrationDepth"] for pair in axis_aligned["pairs"] if pair["penetrating"]]
        rotated_flags = [pair["penetrationDepth"] for pair in rotated["pairs"] if pair["penetrating"]]
        self.assertTrue(axis_flags and all(depth == 0 for depth in axis_flags), axis_aligned)
        self.assertTrue(any(depth > 0 for depth in rotated_flags), rotated)

    def test_legacy_view_ratio_can_flag_a_thin_solid_projection(self):
        # Ideal orthographic projections, not geometry readback or a rendered-model acceptance test.
        for name, width in (("front", 160), ("plate", 9), ("sheet", 0), ("block", 80)):
            x = 100 - width // 2
            write_rgb_png(self.scratch / f"{name}.png", 200, 200, _centered_block(x, 20, x + width, 180))
        result = self.diagnostic("diagnose_render_multi_angle.py", "--reference", "front.png",
                                 "--orbit", "plate.png", "--orbit", "sheet.png", "--orbit", "block.png",
                                 exit_code=1)
        self.assertEqual(result["collapseRatio"], 0.15)
        plate, sheet, block = result["angles"]
        self.assertGreater(plate["ratio"], sheet["ratio"])
        self.assertEqual([view["degenerate"] for view in (plate, sheet, block)], [True, True, False])
