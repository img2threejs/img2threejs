"""Standalone evidence boundaries for method hits and legacy turntable coverage."""

import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from forge.tests.test_procedural_knowledge import section
from forge.tests.test_turntable_gate import _blob, write_rgb_png

ROOT = Path(__file__).resolve().parents[2]
REVIEW = "grimoire/review/procedural_evidence.md"
DECISIONS = "grimoire/intake/procedural_decisions.md"


class ProceduralEvidenceScope(unittest.TestCase):
    def test_captured_views_require_manual_hash_comparison(self):
        captured = section(ROOT / REVIEW, "Captured views")
        _, marker, check = captured.partition("**Check:**")
        self.assertTrue(marker, "missing Captured views check")
        check = " ".join(check.split())
        self.assertIn("the stock turntable gate does not detect copied captures", check)
        self.assertIn("Compare the file hashes yourself and reject a repeated image as pose evidence", check)

    def test_standalone_search_hits_are_methods_not_object_evidence(self):
        entry = section(ROOT / "SKILL.md", "Single-image procedural entry")
        step = re.search(r"^2\. (.*?)(?=^\d+\. |\Z)", entry, re.M | re.S)
        self.assertIsNotNone(step, "missing standalone local-spec-search step")
        search = " ".join(step.group(1).split())
        self.assertIn("At `local-spec-search`,", search)
        self.assertIn(f"[Hits are methods, not object evidence]({DECISIONS})", search)

        evidence = " ".join(section(ROOT / REVIEW, "Evidence classes").split())
        self.assertIn("Estimating from a method needs at least one directly relevant observed row on the same image",
                      evidence)

    def test_stock_turntable_checks_angle_labels_not_capture_identity(self):
        azimuths = [0, 90, 180, 270]
        with tempfile.TemporaryDirectory() as directory:
            paths = [Path(directory) / f"{angle}.png" for angle in azimuths]
            write_rgb_png(paths[0], 64, 64, _blob(16, 16, 48, 48))
            for path in paths[1:]:
                shutil.copyfile(paths[0], path)
            self.assertEqual(len({hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}), 1)

            command = [sys.executable, "-B", str(ROOT / "forge/stage4_review/turntable_gate.py"), "--json"]
            for count, exit_code in ((4, 0), (3, 1)):
                with self.subTest(missing=azimuths[count:]):
                    args = [arg for angle, path in zip(azimuths[:count], paths)
                            for arg in ("--capture", f"{angle}={path}")]
                    result = subprocess.run(command + args, capture_output=True, text=True, timeout=10)
                    self.assertEqual(result.returncode, exit_code, result.stderr or result.stdout)
                    report = json.loads(result.stdout)
                    self.assertEqual(report["missingAzimuths"], azimuths[count:])
                    self.assertEqual(report["covered"], count == 4)
                    self.assertEqual(report["passed"], count == 4)
                    self.assertEqual([view["azimuth"] for view in report["angles"]], azimuths[:count])
                    for view in report["angles"]:
                        self.assertTrue(view["segmented"], view)
                        self.assertGreater(view["areaFraction"], 0)
