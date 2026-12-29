"""A stored `sculptPipeline.completedPasses` is a cache of reviewHistory and must not read as fact.

Issue #119: a spec could list passes that the ledger never credited; strict quality still passed,
the generator still wrote a factory, and the STATUS line repeated the claim.
"""

from __future__ import annotations

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

FORGE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(FORGE / "_shared"), str(FORGE / "stage2_spec"), str(FORGE / "stage3_build")]

from feature_acceptance_policy import feature_targets_for_pass  # noqa: E402
from status_banner import emit_status  # noqa: E402
from validate_sculpt_spec import validate_spec  # noqa: E402

FIXTURE = FORGE / "tests" / "fixtures" / "reference_target_conformance_spec.json"
CLAIM = "sculptPipeline.completedPasses"
VISUAL_CLAIMS = [
    "blockout", "structural-pass", "form-refinement", "material-pass",
    "surface-pass", "lighting-pass", "interaction-pass",
]


def scaffold() -> dict:
    return json.loads(FIXTURE.read_text(encoding="utf-8"))


def credit(spec: dict, pass_id: str) -> dict:
    layers = spec["selfCorrectLoop"]["visualAcceptance"]["requiredLayerScores"]
    return {
        "passId": pass_id, "action": "continue", "estimatedFidelity": 0.9, "summary": "matches",
        "mapStrippedRender": "stripped.png",
        "visualEvidence": {"renderScreenshot": "render.png", "comparisonImage": "compare.png"},
        "aiVisionScore": 0.9, "visualAcceptanceThreshold": 0.7,
        "layerScores": {layer: 0.9 for layer in layers},
        "featureReviews": [{"id": t["id"], "score": 0.95} for t in feature_targets_for_pass(spec, pass_id)],
    }


def claim_warnings(spec: dict) -> list[str]:
    return [item for item in validate_spec(spec)[1] if item.startswith("quality:") and CLAIM in item]


def banner(spec: dict) -> str:
    stream = io.StringIO()
    emit_status(spec, stream=stream)
    return stream.getvalue()


class CompletedPassesLedgerTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.path = self.root / "spec.json"

    def run_tool(self, tool: str, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(FORGE / tool), *args], capture_output=True, text=True, timeout=60)

    def write(self, spec: dict) -> None:
        self.path.write_text(json.dumps(spec), encoding="utf-8")

    def strict(self) -> subprocess.CompletedProcess:
        return self.run_tool("stage2_spec/validate_sculpt_spec.py", str(self.path), "--strict-quality")

    def sync(self) -> subprocess.CompletedProcess:
        return self.run_tool("stage3_build/orchestrate_passes.py", "sync", str(self.path), "--in-place")

    def stored(self) -> dict:
        return json.loads(self.path.read_text(encoding="utf-8"))

    # ---- claims the ledger does not support

    def test_empty_ledger_claim_fails_strict_and_generation_until_synced(self) -> None:
        spec = scaffold()
        spec["sculptPipeline"].update(completedPasses=VISUAL_CLAIMS, currentPass="optimization-pass")
        self.write(spec)
        factory = self.root / "model.ts"
        generate = ("stage3_build/generate_threejs_factory.py", str(self.path), "--out", str(factory))

        plain = self.run_tool("stage2_spec/validate_sculpt_spec.py", str(self.path))
        self.assertEqual(plain.returncode, 0, plain.stdout)
        strict = self.strict()
        self.assertEqual(strict.returncode, 1, strict.stdout)
        self.assertIn("the ledger credits no pass", strict.stdout)
        self.assertNotEqual(self.run_tool(*generate).returncode, 0)
        self.assertFalse(factory.exists())

        self.assertEqual(self.sync().returncode, 0)
        self.assertEqual(self.stored()["sculptPipeline"]["completedPasses"], [])
        self.assertEqual(self.strict().returncode, 0)
        self.assertEqual(self.run_tool(*generate).returncode, 0)

    def test_partly_credited_claim_names_only_the_uncredited_passes(self) -> None:
        spec = scaffold()
        spec["reviewHistory"] = [credit(spec, "blockout")]
        spec["sculptPipeline"]["completedPasses"] = ["blockout", "structural-pass", "form-refinement"]
        warnings = claim_warnings(spec)
        self.assertEqual(len(warnings), 1)
        self.assertIn("claims structural-pass, form-refinement but the ledger credits blockout;", warnings[0])

    def test_review_that_failed_its_gate_does_not_support_a_claim(self) -> None:
        spec = scaffold()
        spec["reviewHistory"] = [{**credit(spec, "blockout"), "aiVisionScore": 0.4}]
        spec["sculptPipeline"]["completedPasses"] = ["blockout"]
        self.assertEqual(len(claim_warnings(spec)), 1)

    def test_out_of_order_credit_does_not_support_a_claim(self) -> None:
        spec = scaffold()
        spec["reviewHistory"] = [{**credit(spec, "structural-pass"), "outOfSequence": True}]
        spec["sculptPipeline"]["completedPasses"] = ["structural-pass"]
        self.assertEqual(len(claim_warnings(spec)), 1)

    def test_stale_pass_order_cannot_vouch_for_a_claim(self) -> None:
        spec = scaffold()
        spec["reviewHistory"] = [credit(spec, "structural-pass")]
        spec["sculptPipeline"].update(passOrder=["structural-pass"], completedPasses=["structural-pass"])
        self.assertEqual(len(claim_warnings(spec)), 1)

    def test_sync_removes_a_claim_even_when_it_reports_a_ledger_disagreement(self) -> None:
        spec = scaffold()
        spec["reviewHistory"] = [credit(spec, "blockout"), credit(spec, "form-refinement")]
        spec["sculptPipeline"]["completedPasses"] = ["blockout", "structural-pass", "form-refinement"]
        self.write(spec)
        result = self.sync()
        self.assertEqual(result.returncode, 1)
        self.assertIn("ledger disagreement", result.stderr)
        self.assertIn("removed uncredited completedPasses", result.stderr)
        self.assertEqual(self.stored()["sculptPipeline"]["completedPasses"], ["blockout"])
        self.assertEqual(self.stored()["reviewHistory"], spec["reviewHistory"])
        self.assertEqual(self.strict().returncode, 0)

    def test_sync_replaces_a_claim_that_is_not_a_list(self) -> None:
        for claim in ("form-refinement", {"form-refinement": True}):
            with self.subTest(claim=claim):
                spec = scaffold()
                spec["reviewHistory"] = [credit(spec, "blockout"), credit(spec, "form-refinement")]
                spec["sculptPipeline"]["completedPasses"] = claim
                self.write(spec)
                self.assertEqual(self.sync().returncode, 1)
                self.assertEqual(self.stored()["sculptPipeline"]["completedPasses"], ["blockout"])
                self.assertEqual(self.strict().returncode, 0)

    def test_sync_clears_a_claim_when_build_passes_are_malformed(self) -> None:
        for value in (None, 7):
            with self.subTest(buildPasses=value):
                spec = {**scaffold(), "buildPasses": value}
                spec["sculptPipeline"]["completedPasses"] = ["blockout"]
                self.write(spec)
                result = self.sync()
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(self.stored()["sculptPipeline"]["completedPasses"], [])

    def test_status_line_reports_the_ledger_not_the_stored_claim(self) -> None:
        spec = scaffold()
        spec["sculptPipeline"].update(
            completedPasses=VISUAL_CLAIMS + ["optimization-pass"], currentPass="complete",
            blockedReason="all build passes completed",
        )
        self.assertEqual(banner(spec), "STATUS pass=blockout completed=0 blocked=none next=forge/next.py <spec>\n")
        self.write(spec)
        for tool in ("next.py", "report.py"):
            with self.subTest(tool=tool):
                self.assertIn("STATUS pass=blockout completed=0 ", self.run_tool(tool, str(self.path)).stdout)

    # ---- what must stay the same

    def test_scaffold_and_its_status_line_are_unchanged(self) -> None:
        spec = scaffold()
        self.write(spec)
        self.assertEqual(self.strict().returncode, 0)
        reason = spec["sculptPipeline"]["blockedReason"]
        self.assertEqual(banner(spec), f"STATUS pass=blockout completed=0 blocked={reason} next=forge/next.py <spec>\n")

    def test_append_review_credit_and_forced_out_of_order_entry_stay_valid(self) -> None:
        self.write(scaffold())
        for pass_id in ("blockout", "form-refinement"):
            entry = credit(self.stored(), pass_id)
            result = self.run_tool(
                "stage4_review/append_review.py", str(self.path), "--pass-id", pass_id, "--fidelity", "0.9",
                "--action", "continue", "--summary", "ok", "--render-screenshot", "render.png",
                "--comparison-image", "compare.png", "--ai-vision-score", "0.9", "--map-stripped-render", "m.png",
                "--layer-scores-json", json.dumps(entry["layerScores"]),
                "--feature-reviews-json", json.dumps(entry["featureReviews"]),
                "--force-out-of-order", "--in-place",
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(self.stored()["sculptPipeline"]["completedPasses"], ["blockout"])
            self.assertEqual(self.strict().returncode, 0)
        self.assertIn("STATUS pass=structural-pass completed=1 ", banner(self.stored()))
        before = self.path.read_bytes()
        self.assertEqual(self.sync().returncode, 1)
        self.assertEqual(self.path.read_bytes(), before)

    def test_unsynced_credit_is_still_only_an_advisory_warning(self) -> None:
        spec = scaffold()
        spec["reviewHistory"] = [credit(spec, "blockout")]
        self.write(spec)
        self.assertEqual(claim_warnings(spec), [])
        self.assertTrue(any(CLAIM in item for item in validate_spec(spec)[1]))
        self.assertEqual(self.strict().returncode, 0)

    def test_malformed_build_passes_are_reported_not_raised(self) -> None:
        for value in (None, 7):
            with self.subTest(buildPasses=value), contextlib.redirect_stdout(io.StringIO()):
                spec = {**scaffold(), "buildPasses": value}
                validate_spec(spec)
                self.assertIn("STATUS pass=blockout", banner(spec))


if __name__ == "__main__":
    unittest.main()
