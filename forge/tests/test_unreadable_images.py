#!/usr/bin/env python3
"""The measuring scripts answer a picture they cannot use with one line and exit 2, not a traceback."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "stage1_intake"))

from extract_hair_evidence import analyse_view  # noqa: E402
from extract_pbr_evidence import write_png_rgb  # noqa: E402

COMMANDS = {
    "stage1_intake/analyze_texture.py": lambda good, bad: [bad],
    "stage1_intake/extract_gradient_stops.py": lambda good, bad: [bad],
    "stage1_intake/extract_hair_evidence.py": lambda good, bad: [f"front={bad}"],
    "stage4_review/interior_difference.py": lambda good, bad: [good, bad],
    "stage4_review/objectness.py": lambda good, bad: ["--reference", good, "--render", bad],
}


class UnreadableImageTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)
        self.good = self.picture("good.png", 48, 48)

    def picture(self, name: str, width: int, height: int) -> Path:
        path = self.dir / name
        inside = lambda x, y: width // 4 <= x < 3 * width // 4 and height // 4 <= y < 3 * height // 4  # noqa: E731
        write_png_rgb(path, width, height, b"".join(
            bytes((150, 60, 30) if inside(x, y) else (255, 255, 255)) for y in range(height) for x in range(width)))
        return path

    def run_script(self, script: str, *args) -> subprocess.CompletedProcess:
        # With an empty PATH macOS does not find sips, whose own message would take the place of this one.
        return subprocess.run([sys.executable, str(ROOT / script), *map(str, args)], capture_output=True, text=True,
                              encoding="utf-8", timeout=60, env={**os.environ, "PATH": ""})

    def check(self, script: str, *args) -> str:
        result = self.run_script(script, *args)
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertRegex(result.stderr, r"\Aerror: [^\n]+\n\Z")
        return result.stderr

    def check_all(self, bad: Path) -> None:
        for script, args in COMMANDS.items():
            with self.subTest(script=script):
                self.assertIn(bad.name, self.check(script, *args(self.good, bad)))

    def test_missing_file(self) -> None:
        self.check_all(self.dir / "missing.png")

    def test_empty_file(self) -> None:
        (self.dir / "empty.png").write_bytes(b"")
        self.check_all(self.dir / "empty.png")

    def test_not_a_picture(self) -> None:
        (self.dir / "notes.txt").write_text("not a picture\n", encoding="utf-8")
        self.check_all(self.dir / "notes.txt")

    def test_cut_off_picture(self) -> None:
        (self.dir / "cut.png").write_bytes(self.good.read_bytes()[:60])
        self.check_all(self.dir / "cut.png")

    def test_a_spec_is_left_alone_when_the_crop_cannot_be_read(self) -> None:
        spec = self.dir / "spec.json"
        spec.write_text(json.dumps({"materials": [{"id": "body"}]}), encoding="utf-8")
        before = spec.read_bytes()
        self.check("stage1_intake/analyze_texture.py", self.dir / "missing.png",
                   "--spec", spec, "--material-id", "body", "--in-place")
        self.assertEqual(spec.read_bytes(), before)

    def test_a_good_picture_still_exits_0(self) -> None:
        for script, args in COMMANDS.items():
            with self.subTest(script=script):
                result = self.run_script(script, *args(self.good, self.good))
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertNotIn("error", result.stderr)

    def test_hair_in_a_picture_one_pixel_high(self) -> None:
        for width in (1, 200):
            with self.subTest(width=width):
                path = self.dir / f"{width}.png"
                write_png_rgb(path, width, 1, bytes((90, 40, 20)) * width)
                self.assertEqual(analyse_view(path, "front")["status"], "no-hair-skin-split")


if __name__ == "__main__":
    unittest.main(verbosity=2)
