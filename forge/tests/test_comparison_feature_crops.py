#!/usr/bin/env python3
"""A feature crop must show the same place in the reference and in the render as the sheet does (#165)."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

FORGE = Path(__file__).resolve().parents[1]
SCRIPT = FORGE / "stage4_review" / "make_comparison_sheet.py"
sys.path.insert(0, str(FORGE / "stage4_review"))
from make_comparison_sheet import read_png, write_png_rgb  # noqa: E402

PANEL, GUTTER, HEADER = 240, 6, 28
GREY = (230, 230, 230)


def coded(path, width, height):
    """Every pixel names its own coordinates: red is x, green is y."""
    write_png_rgb(path, width, height, [(x, y, 7) for y in range(height) for x in range(width)])


class ComparisonFeatureCropsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.ref, self.render, self.out = (self.dir / name for name in ("ref.png", "render.png", "cmp.png"))

    def sheet(self, ref_size, render_size, *features, json_output=True):
        coded(self.ref, *ref_size)
        coded(self.render, *render_size)
        args = [sys.executable, str(SCRIPT), "--reference", str(self.ref), "--render", str(self.render),
                "--out", str(self.out), "--panel-width", str(PANEL), "--panel-height", str(PANEL),
                "--gutter", str(GUTTER)]
        for feature in features:
            args += ["--feature", feature]
        return subprocess.run(args + (["--json"] if json_output else []), capture_output=True, text=True)

    def halves(self, path, top):
        """(reference pixel, render pixel) pairs at the same place of the left and right picture."""
        width, height, pixels = read_png(path)
        half = (width - 3 * GUTTER) // 2
        for y in range(top, height - GUTTER):
            for x in range(GUTTER, GUTTER + half):
                yield pixels[y * width + x][:3], pixels[y * width + x + half + GUTTER][:3]

    def crop(self, *sizes_and_feature):
        result = self.sheet(*sizes_and_feature)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)["featureCrops"][0]

    def test_crop_pairs_the_same_pixels_as_the_sheet(self):
        for ref_size, render_size in (
            ((240, 135), (240, 135)), ((240, 135), (120, 68)), ((240, 135), (160, 120)),
            ((240, 135), (200, 200)), ((100, 160), (240, 180)), ((120, 120), (90, 160)),
        ):
            with self.subTest(reference=ref_size, render=render_size):
                box = (round(ref_size[0] * 0.45), round(ref_size[1] * 0.4), 20, 12)
                crop = self.crop(ref_size, render_size, "hole=%d,%d,%d,%d" % box)
                on_sheet = {}
                for (rx, ry, rb), (sx, sy, sb) in self.halves(self.out, GUTTER + HEADER):
                    if rb == 7 and sb == 7:
                        on_sheet.setdefault((rx, ry), (sx, sy))
                seen = set()
                for (rx, ry, rb), (sx, sy, sb) in self.halves(Path(crop["image"]), GUTTER):
                    self.assertEqual((rb, sb), (7, 7))
                    seen.add((rx, ry))
                    if (rx, ry) in on_sheet:
                        # Neighbouring samples only: one panel pixel, or one pixel of either image.
                        step = 1 + max(render_size[0] / ref_size[0], render_size[1] / ref_size[1])
                        self.assertLessEqual(abs(sx - on_sheet[rx, ry][0]), step)
                        self.assertLessEqual(abs(sy - on_sheet[rx, ry][1]), step)
                self.assertEqual(seen, {(x, y) for x in range(box[0], box[0] + box[2])
                                        for y in range(box[1], box[1] + box[3])})
                self.assertTrue(seen & set(on_sheet))

    def test_feature_near_the_end_of_a_wide_image_can_be_cropped(self):
        crop = self.crop((240, 60), (120, 30), "tip=220,20,20,10")
        self.assertEqual(crop["renderBox"], [110.0, 10.0, 10.0, 5.0])
        self.assertEqual(crop["renderCoverage"], 1.0)

    def test_feature_mapping_uses_the_rounded_fitted_raster(self):
        # The reference starts at panel y=52 and the render starts at y=69,
        # so reference y=17 aligns with the render's first row.
        crop = self.crop((240, 135), (239, 101), "edge=40,17,20,10")
        self.assertEqual(crop["referenceBox"], [40.0, 17.0, 20.0, 10.0])
        self.assertEqual(crop["renderBox"], [39.83, 0.0, 19.92, 10.0])
        self.assertEqual(crop["renderCoverage"], 1.0)

    def test_fractions_name_the_same_box_as_pixels(self):
        pixels = self.crop((200, 100), (200, 100), "a=50,20,40,30")
        fractions = self.crop((200, 100), (200, 100), "a=0.25,0.2,0.2,0.3")
        self.assertEqual(pixels["referenceBox"], [50.0, 20.0, 40.0, 30.0])
        self.assertEqual(fractions, pixels)

    def test_part_missing_from_the_render_is_grey_and_reported(self):
        crop = self.crop((240, 240), (120, 60), "end=50,50,20,20")
        self.assertEqual(crop["renderCoverage"], 0.5)
        renders = {render for _, render in self.halves(Path(crop["image"]), GUTTER)}
        self.assertIn(GREY, renders)

    def test_sheet_is_the_same_with_and_without_features(self):
        plain = self.sheet((240, 135), (200, 200))
        self.assertNotIn("featureCrops", json.loads(plain.stdout))
        self.assertEqual([path.name for path in self.dir.glob("cmp*")], ["cmp.png"])
        before = self.out.read_bytes()
        both = self.sheet((240, 135), (200, 200), "a=100,40,20,20", "b=120,60,20,20", json_output=False)
        self.assertEqual(self.out.read_bytes(), before)
        self.assertEqual([Path(line).name for line in both.stdout.split()], ["cmp.png", "cmp.a.png", "cmp.b.png"])

    def test_bad_boxes_are_refused(self):
        for features, message in (
            (["a=230,0,20,20"], "does not lie inside"), (["a=0,0,0,20"], "does not lie inside"),
            (["a=nan,0,2,2"], "does not lie inside"), (["a=0,0,20"], "is not ID="), (["../a=0,0,2,2"], "is not ID="),
            (["a=0,0,2,2", "a=4,4,2,2"], "its own ID"), (["a=0,0,20,20"], "outside the render"),
        ):
            with self.subTest(features=features):
                result = self.sheet((240, 240), (120, 60), *features)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(message, result.stderr)
                self.assertEqual(list(self.dir.glob("cmp.*.png")), [])


if __name__ == "__main__":
    unittest.main()
