#!/usr/bin/env python3
"""Two pictures that look the same must measure the same, whatever colour is stored where nothing shows."""
from __future__ import annotations

import math
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for part in ("_shared", "stage1_intake", "stage4_review"):
    sys.path.insert(0, str(ROOT / part))

from check_reference_admission import check_admission  # noqa: E402
from divine_eye import evaluate, load_luma  # noqa: E402
from image_hash import phash_from_image, to_grayscale_downsampled  # noqa: E402
from interior_difference import compare  # noqa: E402
from objectness import descriptor  # noqa: E402

SIDE = 128
SUBJECT = (200, 60, 30)
HIDDEN = {"black": (0, 0, 0), "white": (255, 255, 255), "green": (0, 255, 0)}


def write_png(path: Path, pixel_fn, channels: int = 4) -> Path:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    raw = b"".join(b"\0" + b"".join(bytes(pixel_fn(x, y)) for x in range(SIDE)) for y in range(SIDE))
    header = struct.pack(">IIBBBBB", SIDE, SIDE, 8, {3: 2, 4: 6}[channels], 0, 0, 0)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
    return path


def disc_alpha(x: int, y: int, radius: float = 40.0) -> int:
    """A disc whose edge fades over four pixels."""
    return round(255 * max(0.0, min(1.0, (radius + 2 - math.hypot(x - 63.5, y - 63.5)) / 4)))


def shaded(x: int, y: int) -> tuple[int, int, int]:
    return SUBJECT[0] - x // 3, SUBJECT[1] + y // 6, SUBJECT[2]


class HiddenColourTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.dir = Path(folder.name)

        def cut_out(hidden):
            return lambda x, y: (*(shaded(x, y) if disc_alpha(x, y) else hidden), disc_alpha(x, y))

        def on_white(x, y):
            alpha = disc_alpha(x, y) / 255
            return tuple(round(channel * alpha + 255 * (1 - alpha)) for channel in shaded(x, y))

        self.cut_outs = {name: write_png(self.dir / f"{name}.png", cut_out(colour)) for name, colour in HIDDEN.items()}
        self.on_white = write_png(self.dir / "on-white.png", on_white, channels=3)

    def same_for_all(self, measure):
        results = {name: measure(path) for name, path in self.cut_outs.items()}
        for name, result in results.items():
            with self.subTest(hidden=name):
                self.assertEqual(result, results["white"])
        return results["white"]

    def test_luma_grid(self) -> None:
        grid = self.same_for_all(lambda path: load_luma(path, 64))
        self.assertEqual(grid, load_luma(self.on_white, 64))

    def test_objectness(self) -> None:
        self.assertEqual(self.same_for_all(descriptor), descriptor(self.on_white))

    def test_admission_hash(self) -> None:
        value = self.same_for_all(lambda path: check_admission(path)["provenance"]["pHash"])
        self.assertEqual(value, check_admission(self.on_white)["provenance"]["pHash"])

    def test_duplicate_check_on_parts_cut_from_one_photo(self) -> None:
        def photo(x, y):
            wave = math.sin(x / 11) * math.cos(y / 17)
            return round(120 + 80 * wave), round(110 + 60 * math.sin(y / 9)), round(100 + 70 * math.cos((x + y) / 20))

        def left(x, y):
            return 15 < x < 50 and 20 < y < 110

        def right(x, y):
            return 65 < x < 120 and 45 < y < 80

        def cut(name, part, keep_photo):
            return write_png(self.dir / name, lambda x, y: (
                *(photo(x, y) if keep_photo or part(x, y) else (0, 0, 0)), 255 if part(x, y) else 0))

        known = check_admission(cut("left.png", left, True))
        self.assertTrue(known["admitted"], known["reasons"])
        against = [known["provenance"]["pHash"]]
        other = check_admission(cut("right.png", right, True), against_hashes=against)
        self.assertTrue(other["admitted"], other["reasons"])
        again = check_admission(cut("left-again.png", left, False), against_hashes=against)
        self.assertFalse(again["admitted"])
        self.assertIn("duplicate", again["reasons"][0])

    def test_divine_eye_verdict(self) -> None:
        def verdict(path):
            result = evaluate(path, self.on_white)
            return result["verdict"], result["fidelity"], result["signals"]

        self.assertEqual(self.same_for_all(verdict)[0], "pass")

    def test_a_right_render_passes_on_any_plain_backdrop(self) -> None:
        for name, page in {"black": (0, 0, 0), "grey": (128, 128, 128), "cream": (250, 240, 220)}.items():
            def on_page(x, y):
                alpha = disc_alpha(x, y) / 255
                return tuple(round(c * alpha + back * (1 - alpha)) for c, back in zip(shaded(x, y), page))

            render = write_png(self.dir / f"on-{name}.png", on_page, channels=3)
            with self.subTest(backdrop=name):
                result = self.same_for_all(lambda path: evaluate(path, render)["signals"])
                self.assertGreater(result["edgeOverlap"], 0.9)
                self.assertEqual(evaluate(self.cut_outs["black"], render)["verdict"], "pass")
                self.assertEqual(evaluate(render, self.cut_outs["green"])["verdict"], "pass")

    def test_interior_difference(self) -> None:
        for name, path in self.cut_outs.items():
            with self.subTest(hidden=name):
                # 24 cells: some lie across the outline, so they hold see-through pixels too.
                self.assertEqual(compare(self.cut_outs["white"], path, grid=24)["interiorDifference"], 0.0)

    def test_a_different_shape_still_fails(self) -> None:
        bar = write_png(self.dir / "bar.png", lambda x, y: (*SUBJECT, 255 if 10 < x < 118 and 54 < y < 74 else 0))
        for path in self.cut_outs.values():
            self.assertEqual(evaluate(path, bar)["verdict"], "reject")


class VisibleColourTest(unittest.TestCase):
    def grey(self, *pixel: int) -> float:
        return to_grayscale_downsampled(32, 32, [pixel] * 1024)[5][5]

    def test_opaque_colour_is_read_as_stored(self) -> None:
        for value in (0, 1, 77, 254, 255):
            self.assertAlmostEqual(self.grey(value, value, value, 255), value, places=9)

    def test_half_transparent_colour_is_mixed_with_white(self) -> None:
        self.assertAlmostEqual(self.grey(0, 0, 0, 51), 204.0, places=9)
        self.assertAlmostEqual(self.grey(0, 0, 0, 0), 255.0, places=9)

    def test_a_visible_difference_still_changes_the_hash(self) -> None:
        def picture(box, alpha):
            return [(*SUBJECT, 255 if box(i % 64, i // 64) else alpha) for i in range(4096)]

        upright = phash_from_image(64, 64, picture(lambda x, _y: 20 < x < 30, 0))
        lying = phash_from_image(64, 64, picture(lambda _x, y: 20 < y < 30, 0))
        self.assertNotEqual(upright, lying)


class NoSubjectReasonTest(unittest.TestCase):
    def reasons(self, subject: int, fill=(245, 245, 245)) -> str:
        with tempfile.TemporaryDirectory() as folder:
            path = write_png(Path(folder) / "picture.png",
                             lambda x, y: SUBJECT if x < subject and y < subject else fill, channels=3)
            verdict = check_admission(path)
        self.assertFalse(verdict["admitted"])
        return " ".join(verdict["reasons"])

    def test_an_empty_or_nearly_empty_picture_is_not_said_to_lack_a_background(self) -> None:
        for subject in (0, 10):
            with self.subTest(subject=subject):
                self.assertIn("no subject found", self.reasons(subject))
                self.assertNotIn("no background", self.reasons(subject))

    def test_a_picture_without_background_keeps_its_reason(self) -> None:
        self.assertIn("no background to segment against", self.reasons(0, fill=(60, 110, 180)))


if __name__ == "__main__":
    unittest.main(verbosity=2)
