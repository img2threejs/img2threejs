"""Issue #136: a crop taken from inside a material must be measured, not masked away."""

from __future__ import annotations

import json
import random
import sys
import tempfile
import unittest
from argparse import Namespace
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "stage1_intake"))

import extract_pbr_evidence  # noqa: E402
from analyze_texture import analyze, main as analyze_texture_main  # noqa: E402
from delight_albedo import write_png_rgba  # noqa: E402
from extract_pbr_evidence import (  # noqa: E402
    build_foreground_mask,
    extract,
    main as extract_main,
    hex_to_rgb,
    read_png,
    srgb_luma,
    write_png_rgb,
)
from material_region_analysis import analyze_manifest, main as region_main  # noqa: E402

CREAM = (160, 156, 149)
NAVY = (22, 28, 58)
FOLD = (24, 24, 26)
WHITE = (246, 246, 246)
GRIP_LUMA = 40 / 255


def grip(x: int, y: int) -> tuple[int, int, int]:
    """Dark neutral rubber with ribs: close enough to grey for a wide tolerance to swallow."""
    return (28, 28, 28) if y % 10 < 3 else (45, 45, 45)


def paint(path: Path, width: int, height: int, colour_at, noise: float = 4.0) -> Path:
    rng = random.Random(7)
    data = bytearray()
    for y in range(height):
        for x in range(width):
            colour = colour_at(x, y)
            jitter = 0.0 if colour == WHITE else rng.gauss(0, noise)
            data.extend(max(0, min(255, round(value + jitter))) for value in colour)
    write_png_rgb(path, width, height, bytes(data))
    return path


def leather_crop(x: int, y: int) -> tuple[int, int, int]:
    """All material: cream leather, one dark fold, and a sliver of the navy panel beside it."""
    if x >= 88:
        return NAVY
    return FOLD if 60 < y < 68 and 20 < x < 70 else CREAM


def garment(x: int, y: int) -> tuple[int, int, int]:
    """A navy garment on white with a cream panel that touches none of the backdrop."""
    if not (40 <= x < 216 and 30 <= y < 226):
        return WHITE
    return leather_crop((x - 80), (y - 60)) if 80 <= x < 168 and 60 <= y < 206 else NAVY


class InteriorMaterialCropTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.tmp = Path(directory.name)

    def _extract(self, image: Path, **options) -> dict:
        report, _patch = extract(Namespace(
            image=image, out_dir=self.tmp / "maps", material_id="m", palette_size=5,
            target_threshold=0.7, url_prefix="", multi_view_reference=False, **{"size": 256, **options},
        ))
        return report

    def _albedo_luma(self, report: dict) -> float:
        _w, _h, pixels = read_png(Path(report["maps"]["albedo"]["path"]))
        return sum(srgb_luma(pixel[:3]) for pixel in pixels) / len(pixels)

    def _region(self, source: Path, bbox: tuple[int, int, int, int], **extra) -> dict:
        manifest = self.tmp / "regions.json"
        manifest.write_text(json.dumps({"regions": [{
            "componentId": "jacket", "regionId": "panel", "sourceImage": str(source),
            "bbox": dict(zip(("x", "y", "width", "height"), bbox)), "family": "leather", **extra,
        }]}), encoding="utf-8")
        return analyze_manifest(manifest, self.tmp / "analysis")["regions"][0]

    def _assert_flagged(self, region: dict, words: str) -> None:
        report = region["pbrReport"]
        self.assertFalse(report["ok"])
        self.assertLessEqual(report["confidence"], 0.6)
        self.assertNotEqual(region["assignment"]["status"], "proceed")
        self.assertTrue(any(words in warning for warning in report["warnings"]), report["warnings"])

    def _assert_same_as_the_crop_alone(self, photo: Path, bbox: tuple[int, int, int, int], luma: float) -> None:
        """Whatever surrounds it in the source, a region measures as its own opaque crop does."""
        region = self._region(photo, bbox)
        width, _height, pixels = read_png(photo)
        x0, y0, w, h = bbox
        alone = self.tmp / "alone.png"
        write_png_rgb(alone, w, h, bytes(
            value for y in range(y0, y0 + h) for x in range(x0, x0 + w) for value in pixels[y * width + x][:3]))
        expected = self._extract(alone, size=512)
        self.assertEqual(region["pbrReport"]["palette"], expected["palette"])
        self.assertEqual(region["pbrReport"]["verdict"], expected["verdict"])
        self.assertAlmostEqual(self._albedo_luma(region["pbrReport"]), luma, delta=0.05)

    def test_an_interior_crop_keeps_its_material(self) -> None:
        crop = paint(self.tmp / "crop.png", 94, 146, leather_crop)
        report = self._extract(crop, interior_crop=True)
        self.assertEqual(report["diagnostics"]["mask"]["foregroundCoverage"], 1.0)
        self.assertGreater(self._albedo_luma(report), 0.5)
        self.assertGreater(srgb_luma(hex_to_rgb(report["palette"][0])), 0.5)
        self.assertEqual(report["verdict"], "pass")

    def test_a_crop_that_lost_its_own_colour_is_warned_about(self) -> None:
        """A near-black albedo map of cream leather used to be reported without a word. The confidence stays
        as it was: for a whole image the tool cannot tell this from a small subject on a plain backdrop."""
        crop = paint(self.tmp / "crop.png", 94, 146, leather_crop)
        report = self._extract(crop)
        self.assertLess(self._albedo_luma(report), 0.25, "the fixture no longer reproduces the masking")
        self.assertIn("--interior-crop", report["maskNote"])
        self.assertIn(report["maskNote"], report["warnings"])
        self.assertEqual(report["verdict"], "pass", "only a region is stopped")

    def test_an_isolated_subject_is_masked_and_scored_as_before(self) -> None:
        photo = paint(self.tmp / "photo.png", 256, 256, garment)
        report = self._extract(photo)
        self.assertEqual(report["diagnostics"]["mask"]["mode"], "corner-background")
        self.assertAlmostEqual(report["diagnostics"]["mask"]["foregroundCoverage"], 176 * 196 / 256**2, places=2)
        self.assertFalse(any("--interior-crop" in warning for warning in report["warnings"]))
        self.assertTrue(report["ok"], report["warnings"])

    def test_an_interior_region_is_measured_whole_once_marked(self) -> None:
        photo = paint(self.tmp / "photo.png", 256, 256, garment)
        self._assert_flagged(self._region(photo, (80, 60, 94, 146)), "interiorCrop")
        region = self._region(photo, (80, 60, 94, 146), interiorCrop=True)
        self.assertEqual(region["pbrReport"]["diagnostics"]["mask"]["foregroundCoverage"], 1.0)
        self.assertGreater(self._albedo_luma(region["pbrReport"]), 0.5)
        self.assertEqual(region["pbrReport"]["verdict"], "pass")

    def test_a_loose_box_still_loses_its_backdrop_but_cannot_pass(self) -> None:
        photo = paint(self.tmp / "photo.png", 256, 256, garment)
        for bbox in ((30, 20, 50, 40), (0, 0, 80, 60)):
            with self.subTest(bbox=bbox):
                region = self._region(photo, bbox)
                self._assert_flagged(region, "tighter bbox")
                for colour in region["pbrReport"]["palette"]:
                    self.assertLess(srgb_luma(hex_to_rgb(colour)), 0.3, "the white backdrop reached the palette")

    def test_a_tight_box_on_even_material_passes_unmarked(self) -> None:
        photo = paint(self.tmp / "photo.png", 256, 256, garment)
        region = self._region(photo, (44, 34, 34, 180))
        self.assertEqual(region["pbrReport"]["maskNote"], "")
        self.assertEqual(region["pbrReport"]["verdict"], "pass")

    def test_a_close_up_source_needs_and_honours_interior_crop(self) -> None:
        close_up = paint(self.tmp / "close-up.png", 94, 146, leather_crop)
        self._assert_flagged(self._region(close_up, (0, 0, 94, 146)), "interiorCrop")
        region = self._region(close_up, (0, 0, 94, 146), interiorCrop=True)
        self.assertEqual(region["pbrReport"]["verdict"], "pass")
        self.assertGreater(self._albedo_luma(region["pbrReport"]), 0.5)
        with self.assertRaisesRegex(ValueError, "interiorCrop must be true or false"):
            self._region(close_up, (0, 0, 80, 60), interiorCrop="yes")

    def test_a_subject_that_covers_corners_is_not_taken_for_the_backdrop(self) -> None:
        """The corners of the source say nothing reliable here, so the region answers for itself."""
        photo = paint(self.tmp / "photo.png", 200, 200, lambda x, y: grip(x, y) if y > 60 else WHITE)
        self._assert_same_as_the_crop_alone(photo, (60, 90, 80, 80), GRIP_LUMA)

    def test_a_gradient_backdrop_is_not_followed_into_the_subject(self) -> None:
        photo = paint(self.tmp / "photo.png", 200, 200, lambda x, y: (
            grip(x, y) if 40 <= x < 160 and 40 <= y < 160 else (200 - y * 110 // 199,) * 3))
        self._assert_same_as_the_crop_alone(photo, (50, 50, 90, 90), GRIP_LUMA)

    def test_an_unconfirmed_mask_that_removed_part_of_a_region_cannot_pass(self) -> None:
        """A cream panel with a dark half, and nothing in the corners to say which half is meant."""
        photo = paint(self.tmp / "photo.png", 200, 200, lambda x, y: WHITE if y <= 60 else (
            CREAM if x < 80 or y < 90 or y > 160 else NAVY))
        self._assert_flagged(self._region(photo, (50, 80, 80, 90)), "dropped as background")

    def test_nothing_to_measure_is_an_error_and_a_speck_stops_only_a_region(self) -> None:
        path = self.tmp / "cutout.png"
        def cutout(box: int, colour_at=leather_crop) -> Path:
            write_png_rgba(path, 256, 256, b"".join(
                bytes((*colour_at(x, y), 255)) if x < box and y < box else bytes(4)
                for y in range(256) for x in range(256)))
            return path
        with self.assertRaisesRegex(ValueError, "no visible pixels"):
            self._extract(cutout(0))
        self.assertFalse((self.tmp / "maps" / "m_albedo.png").exists())
        with self.assertRaisesRegex(ValueError, "no visible pixels"):
            self._region(cutout(100), (120, 120, 64, 64))
        speck = self._extract(cutout(44, lambda x, y: grip(x, y) if x // 6 % 2 else CREAM))
        self.assertLess(speck["diagnostics"]["mask"]["foregroundCoverage"], 0.035)
        self.assertEqual(speck["verdict"], "pass", "a whole image is only warned about")
        self.assertEqual(speck["maskNote"], "under 3.5% of the image is visible, which is little to measure; crop closer to the subject")
        self.assertIn(speck["maskNote"], speck["warnings"])
        self.assertIn("under 3.5% of the image is visible", self._stderr(extract_main, path, "--out-dir", self.tmp / "out"))
        # 1000 of 28600 pixels is 3.497%, which a share rounded to four places calls 3.5%.
        write_png_rgba(self.tmp / "edge.png", 200, 143, b"".join(
            bytes((*(grip(i % 200, i // 200) if i % 200 // 6 % 2 else CREAM), 255)) if i < 1000 else bytes(4) for i in range(28600)))
        self._assert_flagged(self._region(self.tmp / "edge.png", (0, 0, 200, 143)), "under 3.5% of the region is visible")
        for mark in ({}, {"interiorCrop": True}):
            self._assert_flagged(self._region(path, (0, 0, 256, 256), **mark), "under 3.5% of the region is visible")
        whole = self._extract(cutout(100))
        self.assertEqual((whole["verdict"], whole["maskNote"]), ("pass", ""), "a normal cut-out has nothing to say")

    def test_a_speck_scores_as_it_did_before_the_warning(self) -> None:
        """A lower score would stop some whole images by the back door, without the cap."""
        stats = {"valueRange": 0.3, "heightP90Gradient": 0.01}
        def score(coverage: float) -> float:
            return extract_pbr_evidence.estimate_confidence(256, 256, {"foregroundCoverage": coverage}, stats, [], True)[0]
        self.assertEqual(score(0.03), score(0.85))
        self.assertLess(score(0.05), score(0.03))

    def test_cut_out_pixels_are_not_black_material(self) -> None:
        path = self.tmp / "disc.png"
        write_png_rgba(path, 64, 64, b"".join(
            bytes((214, 214, 214, 255)) if (x - 32) ** 2 + (y - 32) ** 2 < 900 else bytes(4)
            for y in range(64) for x in range(64)))
        result = analyze(path)
        self.assertEqual(result["stats"]["meanLum"], 214.0)
        self.assertEqual(set(result["palette"]), {"#D6D6D6"})

    def test_a_transparent_source_keeps_its_transparency(self) -> None:
        """The crop used to be written as RGB, which turned cut-out pixels into black material."""
        path = self.tmp / "cutout.png"
        write_png_rgba(path, 64, 64, b"".join(
            bytes((*CREAM, 255)) if x >= 32 else bytes(4) for _y in range(64) for x in range(64)))
        region = self._region(path, (0, 0, 64, 64))
        self.assertEqual(region["pbrReport"]["diagnostics"]["mask"]["foregroundCoverage"], 0.5)
        self.assertEqual(region["pbrReport"]["maskNote"], "")
        self.assertGreater(srgb_luma(hex_to_rgb(region["pbrReport"]["palette"][-1])), 0.5)

    def _rounded(self, radius: int, colour_at) -> Path:
        """A 200 x 200 picture with see-through rounded corners, at most 3% of it."""
        def outside(x: int, y: int) -> bool:
            dx, dy = max(radius - x, x - 199 + radius, 0), max(radius - y, y - 199 + radius, 0)
            return dx * dx + dy * dy > radius * radius
        path = self.tmp / "rounded.png"
        write_png_rgba(path, 200, 200, b"".join(
            bytes(4) if outside(x, y) else bytes((*colour_at(x, y), 255)) for y in range(200) for x in range(200)))
        return path

    def test_see_through_corners_do_not_hide_a_backdrop(self) -> None:
        """Black corners were taken for the background, so the grey around the subject passed as material."""
        for radius in (10, 34):
            with self.subTest(radius=radius):
                tile = self._rounded(radius, lambda x, y: FOLD if 50 <= x < 150 and 50 <= y < 150 else (150, 150, 152))
                self._assert_flagged(self._region(tile, (0, 0, 200, 200)), "#969698 runs round the edge of the region")

    def test_an_even_tile_with_see_through_corners_is_measured_whole(self) -> None:
        for colour in ((240, 240, 238), FOLD):
            with self.subTest(colour=colour):
                report = self._region(self._rounded(14, lambda x, y: colour), (0, 0, 200, 200))["pbrReport"]
                self.assertEqual(report["maskNote"], "")
                self.assertGreater(report["diagnostics"]["mask"]["foregroundCoverage"], 0.99, "all that is visible")
                self.assertEqual({hex_to_rgb(value) for value in report["palette"]}, {colour})
        striped = self._rounded(14, lambda x, y: FOLD if 80 < y < 120 and y % 10 < 3 else CREAM)
        self._assert_flagged(self._region(striped, (0, 0, 200, 200)), "interiorCrop")
        self.assertEqual(self._region(striped, (0, 0, 200, 200), interiorCrop=True)["pbrReport"]["verdict"], "pass")

    def _see_through(self, colour_at) -> Path:
        path = self.tmp / "see-through.png"
        write_png_rgba(path, 160, 160, b"".join(bytes(colour_at(x, y)) for y in range(160) for x in range(160)))
        return path

    def test_a_backdrop_in_a_region_stops_it_see_through_or_not(self) -> None:
        grey, blue, red, dark = (205, 205, 205), (60, 90, 200), (190, 30, 30), (70, 70, 74)
        def inside(x: int, y: int) -> bool:
            return 50 <= x < 110 and 40 <= y < 100
        for name, colour_at, words in (
            ("strip", lambda x, y: (*(red if inside(x, y) else grey), 255) if y < 150 else (0, 0, 0, 0), "dropped as background"),
            ("glass", lambda x, y: (*red, 200) if inside(x, y) else (*grey, 255), "86% of the region was dropped"),
            ("one solid pixel", lambda x, y: (*(red if inside(x, y) else grey), 255 if x == y == 80 else 200), "86% of the region was dropped"),
            ("one hole", lambda x, y: (*(dark if 32 <= x < 128 else grey), 0 if x == y == 80 else 255), "40% of the region was dropped"),
            ("solid subject, glass backdrop", lambda x, y: (*red, 255) if 50 <= x < 90 and 40 <= y < 80 else (*blue, 200), "#BE1E1E runs round"),
            ("coloured", lambda x, y: (*(red if inside(x, y) else blue), 255), "runs round the edge of the region"),
        ):
            with self.subTest(picture=name):
                picture = self._see_through(colour_at)
                self._assert_flagged(self._region(picture, (0, 0, 160, 160)), words)
        self.assertEqual(self._extract(picture)["maskNote"], "", "a whole image on a coloured backdrop has no note")

    def test_a_thin_margin_round_a_tight_box_passes(self) -> None:
        """The margin is the backdrop of the picture, and under a tenth of the region."""
        grey, blue, red = (205, 205, 205), (60, 90, 200), (190, 30, 30)
        for name, side, margin, backdrop, material in (
            ("grey, dropped", 160, 2, grey, red), ("grey, wide box", 400, 10, grey, red), ("grey, one pixel", 160, 1, grey, NAVY),
            ("coloured border, measured", 160, 2, blue, red), ("coloured, too thin to mask", 160, 1, blue, CREAM),
        ):
            with self.subTest(margin=name):
                photo = paint(self.tmp / "photo.png", side + 20, side + 20, lambda x, y: (
                    material if 10 + margin <= x < 10 + side - margin and 10 + margin <= y < 10 + side - margin else backdrop), noise=2)
                report = self._region(photo, (10, 10, side, side))["pbrReport"]
                self.assertEqual((report["maskNote"], report["verdict"]), ("", "pass"))
                measured = [hex_to_rgb(value) for value in report["palette"]]
                self.assertTrue(any(max(abs(a - b) for a, b in zip(value, material)) <= 12 for value in measured), measured)

    def test_a_soft_edge_neither_hides_nor_makes_a_backdrop(self) -> None:
        """Blurred, scaled and JPEG pictures blend the margin and what is inside it over a few pixels."""
        grey, blue, red, white = (205, 205, 205), (30, 60, 190), (190, 30, 30), (250, 250, 250)
        def framed(margin: tuple, inside: tuple, subject: tuple, radius: int, blend: tuple = (0.06, 0.3, 0.7, 0.94)):
            def colour_at(x: int, y: int) -> tuple[int, ...]:
                if (x - 80) ** 2 + (y - 80) ** 2 < radius ** 2:
                    return subject
                depth = min(x, y, 159 - x, 159 - y) - 1
                share = 0.0 if depth < 0 else blend[depth] if depth < len(blend) else 1.0
                return tuple(round(a + (b - a) * share) for a, b in zip(margin, inside))
            return self._region(paint(self.tmp / "photo.png", 160, 160, colour_at, noise=2), (0, 0, 160, 160))
        for margin, material in ((grey, red), (blue, CREAM)):
            report = framed(margin, material, material, 0)["pbrReport"]
            self.assertEqual((report["maskNote"], report["verdict"]), ("", "pass"))
        for name, arguments in (("second backdrop", (grey, blue, red, 40)), ("subject in the colour of the margin", (white, blue, white, 20, ()))):
            with self.subTest(picture=name):
                self._assert_flagged(framed(*arguments), "one of them may be a backdrop")

    def test_what_lies_inside_a_margin_is_judged_like_a_box_drawn_there(self) -> None:
        red, white = (190, 40, 35), (250, 250, 250)
        for name, backdrop, subject in (
            ("grey, subject stands on the edge", lambda y: (150, 150, 152), (50, 80, 150, 197)),
            ("grey gradient", lambda y: (220 - y // 4,) * 3, (60, 60, 140, 140)),
            ("blue, two pixels of it below and beside the subject", lambda y: (60, 95, 190), (5, 70, 195, 195)),
        ):
            with self.subTest(inside=name):
                x0, y0, x1, y1 = subject
                photo = paint(self.tmp / "photo.png", 200, 200, lambda x, y: white if not (3 <= x < 197 and 3 <= y < 197) else (
                    red if x0 <= x < x1 and y0 <= y < y1 else backdrop(y)), noise=2)
                self._assert_flagged(self._region(photo, (0, 0, 200, 200)), "without its thin margin:")

    def test_an_uneven_margin_round_a_long_box_passes(self) -> None:
        photo = paint(self.tmp / "photo.png", 60, 300, lambda x, y: (205, 205, 205) if x < 1 or y < 4 else NAVY, noise=0)
        self.assertEqual(self._region(photo, (0, 0, 60, 300))["pbrReport"]["maskNote"], "")

    def test_a_strip_of_backdrop_along_one_side_is_no_small_subject(self) -> None:
        photo = paint(self.tmp / "photo.png", 160, 160, lambda x, y: (60, 90, 200) if x < 3 else CREAM)
        self.assertEqual(self._region(photo, (0, 0, 160, 160))["pbrReport"]["maskNote"], "")

    def test_a_wide_coloured_border_is_still_stopped(self) -> None:
        photo = paint(self.tmp / "photo.png", 160, 160, lambda x, y: (
            (190, 30, 30) if 10 <= x < 150 and 10 <= y < 150 else (60, 90, 200)), noise=2)
        self._assert_flagged(self._region(photo, (0, 0, 160, 160)), "runs round the edge of the region")

    def test_a_margin_does_not_hide_a_second_backdrop(self) -> None:
        """The mask drops a grey margin and keeps a green one, and behind both is blue round a red subject."""
        for margin, kept in (((205, 205, 205), 0.93), ((30, 150, 60), 1.0)):
            with self.subTest(margin=margin):
                def framed(x: int, y: int) -> tuple[int, int, int]:
                    if not (3 <= x < 157 and 3 <= y < 157):
                        return margin
                    return (190, 30, 30) if 48 <= x < 112 and 48 <= y < 112 else (30, 60, 190)
                region = self._region(paint(self.tmp / "photo.png", 160, 160, framed, noise=2), (0, 0, 160, 160))
                self.assertAlmostEqual(region["pbrReport"]["diagnostics"]["mask"]["foregroundCoverage"], kept, places=2)
                self._assert_flagged(region, "one of them may be a backdrop")
                self._assert_flagged(region, "draw a tighter bbox")

    def test_a_cut_out_of_one_material_passes_unmarked(self) -> None:
        for name, shade in (("ribbed", lambda x, y: 1.0 if x % 12 < 8 else 0.7),
                            ("lit from one side", lambda x, y: max(0.3, 1.15 - ((x - 60) ** 2 + (y - 60) ** 2) ** 0.5 / 110))):
            with self.subTest(material=name):
                picture = self._see_through(lambda x, y: (*(round(value * shade(x, y)) for value in CREAM), 255)
                                            if (x - 80) ** 2 + (y - 80) ** 2 < 4900 else (0, 0, 0, 0))
                report = self._region(picture, (0, 0, 160, 160))["pbrReport"]
                self.assertEqual((report["maskNote"], report["verdict"]), ("", "pass"))

    def test_a_soft_shadow_beside_a_cut_out_is_not_its_material(self) -> None:
        def colour_at(x: int, y: int) -> tuple[int, int, int, int]:
            if (x - 70) ** 2 + (y - 70) ** 2 < 3600:
                return (*CREAM, 255)
            return (0, 0, 0, 120) if (x - 84) ** 2 + (y - 84) ** 2 < 6400 else (0, 0, 0, 0)
        report = self._region(self._see_through(colour_at), (0, 0, 160, 160))["pbrReport"]
        self.assertEqual((report["maskNote"], report["verdict"]), ("", "pass"))
        self.assertEqual({hex_to_rgb(value) for value in report["palette"]}, {CREAM})

    def test_a_region_with_a_subject_too_small_to_mask_is_stopped(self) -> None:
        """Under 3.5% the mask is given up and the backdrop is measured with the subject."""
        for side in (14, 36):
            with self.subTest(side=side):
                photo = paint(self.tmp / "photo.png", 200, 200, lambda x, y: (
                    (200, 30, 30) if 80 <= x < 80 + side and 80 <= y < 80 + side else (205, 205, 205)), noise=3)
                region = self._region(photo, (0, 0, 200, 200))
                self.assertEqual(region["pbrReport"]["diagnostics"]["mask"]["foregroundCoverage"], 1.0)
                self._assert_flagged(region, "too small to be measured alone")
                self._assert_flagged(region, 'set "interiorCrop": true')
                whole = self._extract(photo)
                self.assertIn("use --interior-crop", whole["maskNote"])
                self.assertIn(whole["maskNote"], whole["warnings"])
                self.assertEqual(whole["verdict"], "pass", "a whole image is only warned about")

    def test_grain_is_not_a_small_subject(self) -> None:
        """2% of scattered dark pixels, none of them part of a mark of nine, on an even material."""
        photo = paint(self.tmp / "photo.png", 200, 200, lambda x, y: FOLD if x % 7 == 3 and y % 7 == 3 else CREAM)
        for side in (200, 30):  # one pixel is over the share in the small box, and still no subject
            report = self._region(photo, (0, 0, side, side))["pbrReport"]
            self.assertEqual((report["maskNote"], report["diagnostics"]["mask"]["foregroundCoverage"]), ("", 1.0))

    def test_the_largest_mark_joins_diagonals_and_not_opposite_edges(self) -> None:
        rows = ("#...#", ".#...", "..#..", "....#", "#...#")
        self.assertEqual(extract_pbr_evidence.largest_mark(5, [cell == "#" for row in rows for cell in row]), 3)

    def test_the_finish_classifier_reads_the_same_pixels(self) -> None:
        crop = paint(self.tmp / "crop.png", 94, 146, leather_crop)
        self.assertGreater(analyze(crop, interior_crop=True)["stats"]["meanLum"], 130)

    def test_the_command_reads_the_same_pixels_with_and_without_a_spec(self) -> None:
        crop = paint(self.tmp / "crop.png", 94, 146, leather_crop)
        expected = analyze(crop, interior_crop=True)["palette"]
        self.assertNotEqual(expected, analyze(crop)["palette"])
        spec = self.tmp / "spec.json"
        spec.write_text(json.dumps({"materials": [{"id": "panel", "materialFamily": "coating"}]}), encoding="utf-8")
        outputs = []
        for extra in (["--json"], ["--spec", str(spec), "--material-id", "panel"]):
            with redirect_stdout(StringIO()) as out, redirect_stderr(StringIO()):
                self.assertEqual(analyze_texture_main([str(crop), "--interior-crop", *extra]), 0)
            outputs.append(json.loads(out.getvalue()))
        self.assertEqual(outputs[0]["palette"], expected)
        self.assertEqual(outputs[1]["texturePalette"], expected)

    def _striped(self, name: str, dark_columns: int) -> Path:
        """Light corners and `dark_columns` of 100 dark: the mask drops everything that is light."""
        return paint(self.tmp / name, 100, 100, lambda x, y: NAVY if 10 <= x < 10 + dark_columns else CREAM, noise=0)

    def _stderr(self, command, *arguments) -> str:
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()) as err:
            command([str(argument) for argument in arguments])
        return err.getvalue()

    def test_a_noticeable_loss_is_stated_even_when_the_evidence_passes(self) -> None:
        """Over half the picture survives, so the dominant-colour test is silent and the cream is gone."""
        crop = self._striped("crop.png", 60)
        report = self._extract(crop)
        self.assertTrue(report["ok"], "information must not stop a pass")
        self.assertEqual(report["maskNote"].split(";")[0], "40% of the image was dropped as background, average colour #A09C95")
        self.assertNotIn(report["maskNote"], report["warnings"])
        self.assertEqual(self._extract(self._striped("few.png", 88))["maskNote"].split("%")[0], "12")
        band = paint(self.tmp / "band.png", 100, 100, lambda x, y: WHITE if y < 4 or y > 95 else NAVY, noise=0)
        self.assertEqual(self._extract(band)["maskNote"], "", "8% is under the limit")

    def test_every_command_prints_the_note(self) -> None:
        crop = self._striped("crop.png", 60)
        out = self.tmp / "out"
        self.assertIn("average colour #A09C95", self._stderr(extract_main, crop, "--out-dir", out, "--size", 256))
        self.assertIn("average colour #A09C95", self._stderr(analyze_texture_main, crop))
        spec = self.tmp / "spec.json"
        spec.write_text(json.dumps({"materials": [{"id": "panel", "materialFamily": "coating"}]}), encoding="utf-8")
        self.assertIn("average colour #A09C95",
                      self._stderr(analyze_texture_main, crop, "--spec", spec, "--material-id", "panel"))
        self._region(crop, (0, 0, 100, 100))
        printed = self._stderr(region_main, "--manifest", self.tmp / "regions.json", "--out-dir", out,
                               "--out", self.tmp / "analysis.json")
        self.assertIn("region 'panel' mask: 40% of the region was dropped", printed)
        self.assertNotIn("--interior-crop", printed, "a manifest takes interiorCrop, not the flag")

    def test_a_region_may_lose_a_tenth_and_no_more(self) -> None:
        for dropped, stopped in ((8, False), (10, False), (12, True)):
            with self.subTest(dropped=dropped):
                photo = paint(self.tmp / "photo.png", 100, 100, lambda x, y: WHITE if (
                    y < dropped // 2 or y >= 100 - dropped // 2) else NAVY)
                report = self._region(photo, (0, 0, 100, 100))["pbrReport"]
                self.assertAlmostEqual(report["diagnostics"]["mask"]["foregroundCoverage"], 1 - dropped / 100)
                self.assertEqual(report["ok"], not stopped)
                self.assertEqual(bool(report["maskNote"]), stopped)

    def test_one_constant_decides_whether_a_doubt_stops_or_only_warns(self) -> None:
        crop = paint(self.tmp / "crop.png", 94, 146, leather_crop)
        warned = self._extract(crop)
        self.assertTrue(warned["ok"])
        self._assert_flagged(self._region(crop, (0, 0, 94, 146)), "interiorCrop")
        with mock.patch.object(extract_pbr_evidence, "MASK_DOUBT_STOPS", {"image"}):
            stopped = self._extract(crop)
            self.assertFalse(stopped["ok"])
            self.assertEqual(stopped["warnings"], warned["warnings"])
            self.assertTrue(self._region(crop, (0, 0, 94, 146))["pbrReport"]["ok"])

    def test_interior_crop_on_a_picture_with_a_backdrop_says_so(self) -> None:
        photo = paint(self.tmp / "photo.png", 256, 256, garment)
        report = self._extract(photo, interior_crop=True)
        self.assertIn("#F6F6F6 runs round the edge of the image", report["maskNote"])
        self.assertTrue(report["ok"], "information must not stop a pass")
        self.assertNotIn(report["maskNote"], report["warnings"])
        for name, colour_at in (
            ("leather", leather_crop),
            ("ribs", lambda x, y: CREAM if (x // 12) % 2 == 0 else NAVY),
            ("plain", lambda x, y: CREAM),
        ):
            with self.subTest(material=name):
                crop = paint(self.tmp / f"{name}.png", 94, 146, colour_at)
                self.assertEqual(self._extract(crop, interior_crop=True)["maskNote"], "")

    def test_the_messages_lead_to_a_box_that_passes(self) -> None:
        """One message asked for interiorCrop and the next one to drop it again, so an agent could go in circles."""
        def striped(x: int, y: int) -> tuple[int, int, int]:
            if not (20 <= x < 180 and 20 <= y < 180):
                return (230, 230, 230)
            return NAVY if y // 12 % 2 else (200, 200, 210)
        photo = paint(self.tmp / "photo.png", 200, 200, striped, noise=3)
        loose, inside = (17, 17, 166, 166), (30, 30, 140, 140)
        self._assert_flagged(self._region(photo, loose), 'if the region shows only this material, set "interiorCrop": true')
        note = self._region(photo, loose, interiorCrop=True)["pbrReport"]["maskNote"]
        self.assertTrue(note.endswith('keep "interiorCrop": true and draw the bbox fully inside the material'), note)
        report = self._region(photo, inside, interiorCrop=True)["pbrReport"]
        self.assertEqual((report["maskNote"], report["verdict"]), ("", "pass"))
        self._assert_flagged(self._region(photo, inside), 'set "interiorCrop": true')
        self.assertTrue(self._extract(photo, interior_crop=True)["maskNote"].endswith(
            "keep --interior-crop and crop fully inside the material"))

    def test_a_region_is_masked_no_more_often_than_it_is_measured(self) -> None:
        """Once for the finish and once for the maps. Cropping used to add a third pass over every pixel."""
        photo = paint(self.tmp / "photo.png", 256, 256, garment)
        # Every mask starts with the corner colour, whichever module asks for it.
        corners = extract_pbr_evidence.sample_corner_background
        with mock.patch.object(extract_pbr_evidence, "sample_corner_background", side_effect=corners) as masks:
            self._region(photo, (0, 0, 200, 200))
        self.assertEqual(masks.call_count, 2)

    def test_the_default_mask_is_unchanged(self) -> None:
        width, height, pixels = read_png(paint(self.tmp / "photo.png", 128, 128, garment))
        mask, diagnostics, _warnings = build_foreground_mask(width, height, pixels)
        self.assertEqual(diagnostics["mode"], "corner-background")
        self.assertEqual(mask[0], False)
        self.assertEqual(mask[100 * width + 60], True)


if __name__ == "__main__":
    unittest.main()
