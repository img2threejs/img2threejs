#!/usr/bin/env python3
"""CLI error handling tests for probe_image.py."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL = Path(__file__).resolve().parents[2]
PROBE = SKILL / "forge" / "stage1_intake" / "probe_image.py"


class ProbeImageCliTest(unittest.TestCase):
    def run_probe(self, path: Path) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(PROBE), str(path)],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_directory_argument_is_a_usage_error(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_probe(Path(directory))

        self.assertEqual(result.returncode, 2)
        self.assertIn("is not a file", result.stderr)
        self.assertNotIn("Traceback (most recent call last)", result.stderr)

    def test_missing_path_is_a_usage_error(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            result = self.run_probe(Path(directory) / "missing.png")

        self.assertEqual(result.returncode, 2)
        self.assertIn("does not exist", result.stderr)
        self.assertNotIn("Traceback (most recent call last)", result.stderr)


if __name__ == "__main__":
    unittest.main()
