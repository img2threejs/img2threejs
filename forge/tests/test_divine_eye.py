#!/usr/bin/env python3
"""Tests for the Divine Eye deterministic ensemble (Plan 1.3 Phase 3 §3.1/§3.3)."""

from __future__ import annotations

import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "stage4_review"))

from divine_eye import (  # noqa: E402
    blowout_parity,
    edge_overlap,
    evaluate,
    flat_fraction,
    global_ssim,
    load_luma,
    tonal_parity,
)
from diagnose_render import mask_is_inverted, silhouette_iou  # noqa: E402

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def write_rgb_png(path: Path, w: int, h: int, pixel_fn) -> None:
    def chunk(tag: bytes, data: bytes) -> bytes:
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    raw = bytearray()
    for y in range(h):
        raw.append(0)
        for x in range(w):
            raw += bytes(pixel_fn(x, y, w, h))
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    path.write_bytes(PNG_SIGNATURE + chunk(b"IHDR", ihdr)
                     + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


def block(x0, y0, x1, y1, fg=(200, 40, 40), bg=(255, 255, 255)):
    return lambda x, y, w, h: fg if (x0 <= x < x1 and y0 <= y < y1) else bg


class SignalUnitTest(unittest.TestCase):
    def test_ssim_identical_is_one(self):
        a = [0.2, 0.8, 0.5, 0.1] * 16
        self.assertAlmostEqual(global_ssim(a, a), 1.0, places=5)

    def test_ssim_different_is_low(self):
        a = [0.0] * 64
        b = [1.0 if i % 2 else 0.0 for i in range(64)]
        self.assertLess(global_ssim(a, b), 0.5)

    def test_tonal_parity_identical_is_one(self):
        a = [i / 64 for i in range(64)]
        self.assertAlmostEqual(tonal_parity(a, a), 1.0, places=5)

    def test_tonal_parity_disjoint_is_low(self):
        dark = [0.02] * 64
        bright = [0.98] * 64
        self.assertLess(tonal_parity(dark, bright), 0.1)

    def test_blowout_parity_penalizes_extra_blown(self):
        ref = [0.5] * 64
        blown = [0.99] * 64
        self.assertLess(blowout_parity(ref, blown), 0.1)
        self.assertAlmostEqual(blowout_parity(ref, ref), 1.0, places=5)

    def test_flat_fraction_high_for_uniform(self):
        uniform = [0.5] * (16 * 16)
        self.assertGreater(flat_fraction(uniform, 16), 0.9)

    def test_edge_overlap_identical_is_one(self):
        # a vertical edge in the middle
        size = 32
        img = [0.0 if (i % size) < size // 2 else 1.0 for i in range(size * size)]
        self.assertAlmostEqual(edge_overlap(img, img, size), 1.0, places=5)


class DivineEyeIntegrationTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.ref = self.dir / "ref.png"
        write_rgb_png(self.ref, 200, 200, block(50, 50, 150, 150))

    def test_identical_passes_with_full_fidelity(self):
        r = evaluate(self.ref, self.ref)
        self.assertEqual(r["verdict"], "pass")
        self.assertEqual(r["action"], "continue")
        self.assertEqual(r["fidelity"], 1.0)
        self.assertEqual(r["hardGateFailures"], [])

    def test_wrong_scale_trips_hard_gate(self):
        # a much smaller subject → scale/IoU hard gate → reject + refine-code
        ren = self.dir / "small.png"
        write_rgb_png(ren, 200, 200, block(90, 90, 110, 110))
        r = evaluate(self.ref, ren)
        self.assertEqual(r["verdict"], "reject")
        self.assertEqual(r["action"], "refine-code")
        self.assertTrue(r["hardGateFailures"])

    def test_shifted_same_shape_is_rescued_by_objectness(self):
        # SAME-SIZE square translated to a corner (100x100 → 100x100, area & aspect identical) →
        # only the IoU hard gate trips (scale/aspect pass), and objectness (bg/pose/scale-invariant)
        # recognises the same shape → reconstruction-mode rescue. Soft fidelity is well below target
        # (misaligned pixels tank ssim/edge), so it routes to probe, never an auto-pass.
        ren = self.dir / "shifted.png"
        write_rgb_png(ren, 200, 200, block(0, 0, 100, 100))
        r = evaluate(self.ref, ren)
        self.assertTrue(r["hardGateFailures"])          # IoU still trips
        self.assertTrue(r["reconstructionModeSuspected"])
        self.assertEqual(r["action"], "probe")          # rescued, NOT refine-code
        self.assertNotEqual(r["verdict"], "pass")       # never auto-passes

    def test_different_shape_iou_fail_is_not_rescued(self):
        # a genuinely different shape (thin bar vs square) → low objectness → NO rescue,
        # stays a hard reject. Guards the rescue from masking real geometric failures.
        ren = self.dir / "wrongshape.png"
        write_rgb_png(ren, 200, 200, block(10, 92, 190, 108))  # thin horizontal bar
        r = evaluate(self.ref, ren)
        self.assertTrue(r["hardGateFailures"])
        self.assertFalse(r["reconstructionModeSuspected"])
        self.assertEqual(r["action"], "refine-code")

    def test_asymmetric_subject_not_penalized_when_matched(self):
        # an asymmetric L-shape compared to itself must still score fidelity 1.0
        # (symmetry is a parity signal, not an absolute one).
        def lshape(x, y, w, h):
            if (20 <= x < 60 and 20 <= y < 160) or (20 <= x < 140 and 120 <= y < 160):
                return (30, 120, 90)
            return (255, 255, 255)
        aref = self.dir / "l.png"
        write_rgb_png(aref, 180, 180, lshape)
        r = evaluate(aref, aref)
        self.assertEqual(r["fidelity"], 1.0)
        self.assertEqual(r["verdict"], "pass")


class DegenerateEvidenceTest(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def test_empty_union_is_not_a_perfect_match(self):
        self.assertEqual(silhouette_iou([False] * 16, [False] * 16), 0.0)

    def test_edge_overlap_no_edges_is_not_free_evidence(self):
        self.assertEqual(edge_overlap([0.5] * 64, [0.5] * 64, 8), 0.0)

    def test_tiny_disjoint_subjects_are_hard_rejected(self):
        ref = self.dir / "corner-a.png"
        render = self.dir / "corner-b.png"
        write_rgb_png(ref, 200, 200, block(10, 10, 40, 40))
        write_rgb_png(render, 200, 200, block(160, 160, 190, 190, fg=(30, 30, 220)))
        result = evaluate(ref, render)
        self.assertTrue(result["hardGateFailures"])
        self.assertTrue(result["maskWarnings"])
        self.assertNotEqual(result["verdict"], "pass")

    def test_mask_inversion_warning_is_explicit(self):
        self.assertTrue(mask_is_inverted(["foreground mask is tiny; material extraction is unreliable"]))
        self.assertFalse(mask_is_inverted(["image is not clearly isolated from background"]))


class SmallImageLumaTest(unittest.TestCase):
    """#171: a side shorter than the luma or edge grid must not leave cells at an invented zero."""

    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())

    def luma(self, w, h, pixel_fn, size):
        path = self.dir / f"{w}x{h}.png"
        write_rgb_png(path, w, h, pixel_fn)
        return load_luma(path, size)

    def test_flat_small_image_has_no_black_cells(self):
        for w, h in ((1, 1), (1, 80), (80, 1), (40, 40), (200, 40), (40, 200)):
            for size in (64, 96):
                with self.subTest(size=(w, h), grid=size):
                    for value in self.luma(w, h, lambda x, y, _w, _h: (255, 255, 255), size):
                        self.assertAlmostEqual(value, 1.0, places=9)

    def test_long_axis_is_averaged_when_the_other_is_small(self):
        for value in self.luma(128, 16, lambda x, y, _w, _h: (255 * (x % 2),) * 3, 64):
            self.assertAlmostEqual(value, 0.5, places=9)

    def test_same_scene_at_low_resolution_matches_on_every_grid_signal(self):
        ref, small = self.dir / "ref.png", self.dir / "small.png"
        write_rgb_png(ref, 160, 160, block(40, 40, 120, 120))
        write_rgb_png(small, 40, 40, block(10, 10, 30, 30))
        result = evaluate(ref, small)
        # Not the verdict: objectness samples the image its own way and stays low at 40 px.
        for signal in ("phashSimilarity", "ssim", "edgeOverlap", "blowoutParity", "flatRegionScore", "tonalParity"):
            self.assertGreater(result["signals"][signal], 0.95, signal)

    def test_a_pair_smaller_than_the_grids_never_passes(self):
        """Without the black cells a small render scores like a large one, its faults included."""
        sizes = {size: self.dir / f"{size}.png" for size in (40, 80, 92, 96, 160)}
        for size, path in sizes.items():
            write_rgb_png(path, size, size, block(size // 4, size // 4, size * 3 // 4, size * 3 // 4))
        for reference, render, small in ((160, 92, "render 92x92"), (80, 80, "reference 80x80 and render 80x80"),
                                         (80, 160, "reference 80x80"), (160, 40, "render 40x40")):
            with self.subTest(reference=reference, render=render):
                result = evaluate(sizes[reference], sizes[render])
                self.assertNotEqual(result["verdict"], "pass")
                self.assertTrue(result["resolutionWarning"].startswith(small), result["resolutionWarning"])
                self.assertEqual("capture the render larger" in result["resolutionWarning"], render < 96)
        for reference, render in ((160, 96), (96, 160)):
            result = evaluate(sizes[reference], sizes[render])
            self.assertEqual((result["verdict"], result["resolutionWarning"]), ("pass", None))
        # A wrong small render is still told to be fixed, not to be looked at.
        write_rgb_png(self.dir / "wrong.png", 80, 80, block(4, 30, 20, 50))
        self.assertEqual(evaluate(sizes[160], self.dir / "wrong.png")["verdict"], "reject")

    def test_images_at_or_above_the_grid_size_are_unchanged(self):
        def texture(x, y, _w, _h):
            return (x * 7 + y * y) % 256, (x * y + 3) % 256, (5 * y) % 256

        for w, h, size in ((64, 64, 64), (65, 90, 64), (96, 96, 96), (97, 130, 96)):
            with self.subTest(size=(w, h), grid=size):
                acc, cnt = [0.0] * (size * size), [0] * (size * size)
                for y in range(h):
                    for x in range(w):
                        r, g, b = texture(x, y, w, h)
                        cell = y * size // h * size + x * size // w
                        acc[cell] += (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0
                        cnt[cell] += 1
                self.assertEqual(self.luma(w, h, texture, size), [a / c for a, c in zip(acc, cnt)])


if __name__ == "__main__":
    unittest.main(verbosity=2)
