"""Opt-in end-to-end smoke test for the optional vision adapter.

The other vision tests only read files, so a breaking change in transformers would pass them. This one runs the real
adapter against the real weights. It needs the isolated environment and a completed ``prefetch``:

    uv sync --project integrations/vision --python 3.11
    python3 forge/stage1_intake/run_vision_adapter.py prefetch
    IMG2THREEJS_VISION_SMOKE=1 python3 -m unittest discover -s forge/tests -p 'test_optional_vision_adapter_smoke.py'

Without ``IMG2THREEJS_VISION_SMOKE=1`` it skips. With it, a missing environment or cache is a failure, not a skip.
Set ``IMG2THREEJS_VISION_HF_CACHE`` to use a Hugging Face cache outside ``runtime/vision/huggingface``.
"""

from __future__ import annotations

import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
ADAPTER = ROOT / "forge" / "stage1_intake" / "run_vision_adapter.py"
IMAGE = Path(__file__).resolve().parent / "fixtures" / "vision_smoke.png"
IMAGE_SIZE = [256, 256]
# The fixture is one ball on a floor: a disc of radius 64 centred at (128, 124), about 12,900 pixels.
BALL_POINTS = ("--point", "128", "128", "--point", "100", "120")
BALL_PIXELS = (11_000, 15_000)
MINIMUM_PREDICTED_IOU = 0.85


def png_size(path: Path) -> list[int]:
    header = path.read_bytes()[:24]
    if header[:8] != b"\x89PNG\r\n\x1a\n":
        raise AssertionError(f"{path} is not a PNG")
    return list(struct.unpack(">II", header[16:24]))


@unittest.skipUnless(
    os.environ.get("IMG2THREEJS_VISION_SMOKE") == "1",
    "set IMG2THREEJS_VISION_SMOKE=1 to run the real vision adapter",
)
class OptionalVisionAdapterSmokeTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.out = Path(directory.name)

    def run_adapter(self, *arguments: str) -> dict:
        completed = subprocess.run(
            [sys.executable, str(ADAPTER), *arguments],
            capture_output=True,
            text=True,
            timeout=600,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr[-4000:])
        return json.loads(completed.stdout)

    def cache_arguments(self) -> list[str]:
        cache = os.environ.get("IMG2THREEJS_VISION_HF_CACHE")
        return ["--hf-cache", cache] if cache else []

    def test_health(self) -> None:
        payload = self.run_adapter("health")
        self.assertEqual(payload["status"], "ok")
        self.assertNotEqual(payload["packages"]["transformers"], "missing")

    def test_segment_finds_the_ball(self) -> None:
        mask = self.out / "mask.png"
        payload = self.run_adapter("segment", str(IMAGE), *BALL_POINTS, "--out", str(mask), *self.cache_arguments())
        self.assertGreater(payload["predictedIou"], MINIMUM_PREDICTED_IOU)
        self.assertGreater(payload["foregroundPixels"], BALL_PIXELS[0])
        self.assertLess(payload["foregroundPixels"], BALL_PIXELS[1])
        self.assertEqual(png_size(mask), IMAGE_SIZE)

    def test_depth_matches_the_input_size(self) -> None:
        depth = self.out / "depth.png"
        payload = self.run_adapter("depth", str(IMAGE), "--out", str(depth), *self.cache_arguments())
        self.assertEqual(png_size(depth), IMAGE_SIZE)
        nearest_to_zero, largest = payload["rawRange"]
        self.assertGreater(largest, nearest_to_zero, "a flat depth map carries no evidence")


if __name__ == "__main__":
    unittest.main()
