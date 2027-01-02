#!/usr/bin/env python3
"""The review gates must not pass pictures whose background was counted as the subject, or frames of another shape."""

import contextlib
import io
import json
import random
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "stage4_review"))
import diagnose_render  # noqa: E402
import diagnose_render_multi_angle as multi_angle  # noqa: E402
import render_bridge  # noqa: E402
from calibrate_eye import run_corpus  # noqa: E402
from correction_loop import decide  # noqa: E402
from divine_eye import evaluate  # noqa: E402
from fit_params import FitConfig, FitInputError, divine_eye_correction_history, fit_against_divine_eye  # noqa: E402

SUBJECT = (200, 60, 30)
WHITE, GREY, BLACK, PALE, CREAM = (255,) * 3, (128,) * 3, (0,) * 3, (0xEC, 0xF1, 0xF4), (250, 240, 220)
TINTED = {"beige": (225, 205, 175), "wood": (150, 105, 70), "blue": (60, 110, 180), "navy": (26, 26, 46),
          "sky": (135, 206, 235), "near-black": (10, 10, 14)}


def disc(radius=0.3, squash=1.0):
    """`radius` is a share of the height; `squash` stretches the disc along x."""
    return lambda x, y, w, h: ((x + 0.5 - w / 2) / squash) ** 2 + (y + 0.5 - h / 2) ** 2 <= (radius * h) ** 2


def box(margin):
    return lambda x, y, w, h: margin <= x < w - margin and margin <= y < h - margin


def bar(width):
    return lambda x, y, w, h: abs(x + 0.5 - w / 2) <= width / 2 and 0.2 * h <= y < 0.8 * h


def nothing(x, y, w, h):
    return False


class Pictures(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.dir = Path(scratch.name)
        self.count = 0

    def picture(self, shape, background=WHITE, size=(120, 120), subject=SUBJECT, backdrop=None):
        """`background` is one colour, RGB or RGBA; `backdrop(x, y, w, h)` paints an uneven one instead."""
        w, h = size
        rows = bytearray()
        for y in range(h):
            rows.append(0)
            for x in range(w):
                colour = subject if shape(x, y, w, h) else backdrop(x, y, w, h) if backdrop else background
                rows += bytes(colour if len(colour) == 4 else (*colour, 255))

        def chunk(tag, data):
            return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

        self.count += 1
        path = self.dir / f"{self.count}.png"
        path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
                         + chunk(b"IDAT", zlib.compress(bytes(rows))) + chunk(b"IEND", b""))
        return path

    def assertUnusable(self, reference, render, where):
        result = diagnose_render.run_tier1(reference, render)
        self.assertFalse(result["passed"])
        self.assertIn(f"in the {where} the background was counted as part of the subject", result["failures"][0])
        self.assertIn("transparent PNG", result["failures"][0])


class Tier1BackgroundTest(Pictures):
    def test_a_wrong_or_missing_subject_on_a_tinted_backdrop_fails(self):
        for name, colour in TINTED.items():
            reference = self.picture(disc(), colour)
            for label, shape in (("same", disc()), ("wrong", bar(20)), ("missing", nothing)):
                with self.subTest(backdrop=name, subject=label):
                    self.assertUnusable(reference, self.picture(shape, colour), "reference and the render")

    def test_the_failure_names_the_picture_at_fault(self):
        white, navy = self.picture(disc()), self.picture(disc(), TINTED["navy"])
        self.assertUnusable(white, navy, "render")
        self.assertUnusable(navy, white, "reference")

    def test_an_uneven_backdrop_that_fills_the_edge_fails(self):
        def wall_and_floor(x, y, w, h):
            return TINTED["blue"] if y < 0.94 * h else (235, 235, 235)

        def spotlight(x, y, w, h):
            far = min(1.0, ((x - w / 2) ** 2 + (y - h / 2) ** 2) ** 0.5 / (0.7 * w))
            return (int(120 - 100 * far),) * 3

        for backdrop in (wall_and_floor, spotlight):
            with self.subTest(backdrop=backdrop.__name__):
                pair = [self.picture(shape, backdrop=backdrop) for shape in (disc(), bar(20))]
                self.assertUnusable(*pair, "reference and the render")

    def test_a_picture_without_any_background_fails(self):
        filled = self.picture(box(0))
        self.assertUnusable(filled, filled, "reference and the render")
        see_through = self.picture(box(0), subject=(*SUBJECT, 200))
        self.assertUnusable(see_through, see_through, "reference and the render")

    def test_plain_backdrops_still_pass(self):
        for background in (WHITE, GREY, BLACK, PALE, CREAM, (32, 32, 32), (0, 0, 0, 0), (*TINTED["navy"], 0)):
            with self.subTest(background=background):
                picture = self.picture(disc(), background)
                result = diagnose_render.run_tier1(picture, picture)
                self.assertEqual((result["passed"], result["maskWarnings"]), (True, []))

    def test_a_subject_that_covers_over_nine_tenths_of_the_frame_still_passes(self):
        # render_capture.md asks for about 98% of the width, so coverage alone must not fail a picture.
        for background, subject in ((WHITE, SUBJECT), (WHITE, (120, 120, 120)), ((0, 0, 0, 0), SUBJECT),
                                    ((255, 255, 255, 0), WHITE)):
            with self.subTest(background=background, subject=subject):
                picture = self.picture(box(2), background, subject=subject)
                result = diagnose_render.run_tier1(picture, picture)
                self.assertTrue(result["passed"], result["failures"])
                self.assertTrue(result["maskWarnings"][0].startswith("reference: image is not clearly isolated"))

    def test_a_subject_cut_off_by_the_frame_still_passes(self):
        def bust(x, y, w, h):
            return y > 0.3 * h and abs(x + 0.5 - w / 2) < (y / h) ** 2 * 0.6 * w

        picture = self.picture(bust, subject=(40, 70, 160))
        self.assertTrue(diagnose_render.run_tier1(picture, picture)["passed"])

    def test_a_bust_that_fills_the_lower_corners_still_passes(self):
        def bust(x, y, w, h):
            return (x + 0.5 - w / 2) ** 2 + (y - 0.35 * h) ** 2 <= (0.2 * h) ** 2 or y >= 0.7 * h

        for background in (BLACK, (15, 15, 15), (40, 40, 40), GREY, WHITE):
            reference = self.picture(bust, background, subject=(190, 130, 100))
            with self.subTest(background=background):
                right = self.picture(bust, background, subject=(185, 125, 95))
                self.assertEqual(diagnose_render.run_tier1(reference, right)["failures"], [])
                self.assertFalse(diagnose_render.run_tier1(reference, self.picture(disc(), background))["passed"])

    def test_a_noisy_backdrop_at_the_edge_of_a_tint_fails(self):
        def speckled(x, y, w, h):
            return (100, 90, 82) if (x * 7 + y * 13) % 5 < 3 else (100, 90, 88)

        picture = self.picture(disc(), backdrop=speckled)
        self.assertUnusable(picture, picture, "reference and the render")

        grain = random.Random(1)

        def grainy(x, y, w, h):
            return (255, 255, 255) if x == y == 0 else tuple(round(c + grain.gauss(0, 12)) for c in (200, 185, 166))

        picture = self.picture(disc(), backdrop=grainy)
        self.assertUnusable(picture, picture, "reference and the render")

    def test_a_black_coat_on_a_tinted_backdrop_fails(self):
        """The mask is then the backdrop and the subject is the hole in it."""
        def coat(x, y, w, h):
            return y >= 0.5 * h

        for name in ("beige", "wood", "blue", "sky"):
            picture = self.picture(coat, TINTED[name], subject=(15, 15, 15))
            with self.subTest(backdrop=name):
                self.assertUnusable(picture, picture, "reference and the render")

    def test_a_brownish_subject_on_grey_is_not_taken_for_the_backdrop(self):
        picture = self.picture(box(8), (150, 145, 140), subject=(165, 145, 130))
        self.assertTrue(diagnose_render.run_tier1(picture, picture)["passed"])

    def test_a_tiny_subject_keeps_its_own_reason(self):
        picture = self.picture(disc(0.05))
        failures = diagnose_render.run_tier1(picture, picture)["failures"]
        self.assertEqual(len(failures), 1)
        self.assertIn("under 3.5% of the frame", failures[0])


class MultiAngleBackgroundTest(Pictures):
    def run_cli(self, *views, as_json=True):
        arguments = ["--reference", str(views[0])] + [part for view in views[1:] for part in ("--orbit", str(view))]
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = multi_angle.main(arguments + ["--json"] * as_json)
        return code, json.loads(output.getvalue()) if as_json else output.getvalue()

    def test_a_flat_plane_on_a_tinted_backdrop_does_not_pass(self):
        for name, colour in TINTED.items():
            with self.subTest(backdrop=name):
                front, edge_on = self.picture(bar(70), colour), self.picture(bar(2), colour)
                code, result = self.run_cli(front, edge_on)
                self.assertEqual(code, 1)
                self.assertFalse(result["passed"])
                self.assertEqual(result["unsegmentedViews"], [str(front), str(edge_on)])
                # The areas do say "nothing collapsed"; that is why they are not enough.
                self.assertFalse(result["degenerate"])

    def test_one_unmeasured_orbit_view_is_enough_to_fail(self):
        front, side, bad = self.picture(disc()), self.picture(disc(0.28)), self.picture(disc(), TINTED["sky"])
        code, result = self.run_cli(front, side, bad)
        self.assertEqual(code, 1)
        self.assertEqual(result["unsegmentedViews"], [str(bad)])
        self.assertEqual([angle["segmented"] for angle in result["angles"]], [True, False])

    def test_the_summary_says_what_to_do(self):
        front, side = self.picture(disc(), TINTED["navy"]), self.picture(disc(0.1), WHITE)
        code, text = self.run_cli(front, side, as_json=False)
        self.assertEqual(code, 1)
        self.assertIn(f"UNSEGMENTED {front}:", text)
        self.assertIn("plain white or neutral grey", text)
        # A ratio to a reference that was not measured is no evidence of a collapse.
        self.assertTrue(text.rstrip().endswith("verdict: GATE FAILURE, not measured"))

    def test_plain_backdrops_keep_their_verdicts(self):
        for background in (WHITE, BLACK, GREY, (0, 0, 0, 0)):
            with self.subTest(background=background):
                front = self.picture(bar(70), background)
                solid = self.run_cli(front, self.picture(bar(60), background))
                flat = self.run_cli(front, self.picture(bar(2), background))
                self.assertEqual((solid[0], solid[1].get("unsegmentedViews", [])), (0, []))
                self.assertEqual((flat[0], flat[1]["degenerate"], flat[1].get("unsegmentedViews", [])), (1, True, []))

    def test_a_box_framed_to_the_edge_still_passes(self):
        view = self.picture(box(2))
        self.assertEqual(self.run_cli(view, view)[0], 0)

    def test_the_render_bridge_follows_the_verdict(self):
        hero = self.picture(disc())
        manifest = self.dir / "manifest.json"
        for orbit, expected in ((self.picture(disc(0.28)), 0), (self.picture(bar(2), TINTED["navy"]), 1)):
            captures = [{"id": "hero", "role": "hero", "status": "recorded", "path": hero.name},
                        {"id": "side", "role": "orbit", "status": "recorded", "path": orbit.name}]
            manifest.write_text(json.dumps({"schemaVersion": 1, "kind": "threejs-render-bridge",
                                            "reference": {"path": hero.name}, "captures": captures}))
            with self.subTest(expected=expected), contextlib.redirect_stdout(io.StringIO()):
                code = render_bridge.main(["diagnose", "--manifest", str(manifest), "--out", str(self.dir / "out.json")])
                self.assertEqual(code, expected)


class FrameShapeTest(Pictures):
    def test_a_stretched_subject_in_a_stretched_frame_fails(self):
        circle = self.picture(disc())
        ellipse = self.picture(disc(squash=2.0), size=(240, 120))
        for reference, render in ((ellipse, circle), (circle, ellipse)):
            result = diagnose_render.run_tier1(reference, render)
            # On the square grid the two outlines are the same.
            self.assertGreater(result["checks"]["silhouetteIoU"], 0.95)
            self.assertFalse(result["passed"])
            self.assertIn("aspect-ratio delta", result["failures"][0])
            self.assertIn("240x120", result["frameShapeWarning"])
            self.assertNotEqual(evaluate(reference, render)["verdict"], "pass")

    def test_the_right_subject_in_another_frame_is_told_why_it_fails(self):
        result = diagnose_render.run_tier1(self.picture(disc(), size=(240, 120)), self.picture(disc()))
        self.assertLess(result["checks"]["aspectRatioDelta"], 0.03)
        self.assertFalse(result["passed"])
        self.assertIn("width-to-height ratio", result["frameShapeWarning"])

    def test_the_tolerance_is_two_percent(self):
        square = self.picture(disc(), size=(200, 200))
        for size, warned in (((200, 198), False), ((200, 196), True), ((194, 200), True), ((100, 100), False)):
            with self.subTest(size=size):
                result = diagnose_render.run_tier1(square, self.picture(disc(), size=size))
                self.assertEqual(result["frameShapeWarning"] is not None, warned)
                self.assertTrue(result["passed"], result["failures"])

    def test_frames_of_one_shape_give_the_same_numbers_as_before(self):
        for frame in ((160, 90), (1023, 767)):
            self.assertEqual(diagnose_render.proportion_delta((0, 0, 100, 50), (0, 0, 90, 70), frame, frame),
                             diagnose_render.proportion_delta((0, 0, 100, 50), (0, 0, 90, 70)))


class DivineEyeEvidenceTest(Pictures):
    def test_an_identical_pair_on_a_tinted_backdrop_goes_to_a_look_instead_of_a_pass(self):
        picture = self.picture(disc(), TINTED["beige"])
        result = evaluate(picture, picture)
        self.assertEqual((result["verdict"], result["action"]), ("low-confidence", "probe"))
        self.assertIn("in the reference and the render the background", result["evidenceWarning"])
        self.assertEqual(run_corpus([{"reference": picture, "render": picture}])["rows"][0]["evidenceWarning"],
                         result["evidenceWarning"])
        decision = decide(divine_eye_correction_history([result]))
        self.assertEqual(decision["action"], "request-input")
        self.assertIn("counted as part of the subject", decision["reason"])

    def test_a_plain_backdrop_still_passes(self):
        picture = self.picture(disc())
        result = evaluate(picture, picture)
        self.assertEqual((result["verdict"], result.get("evidenceWarning")), ("pass", None))

    def test_a_fit_on_unusable_pictures_says_so(self):
        config = FitConfig(max_iterations=1, max_evaluations=2)
        good, tinted = self.picture(disc()), self.picture(disc(), TINTED["navy"])
        with self.assertRaisesRegex(FitInputError, "counted as part of the subject"):
            fit_against_divine_eye((0.0,), ((-1.0, 1.0),), lambda _p: tinted, tinted, config=config)
        # One candidate that fills the frame is a bad candidate, not a reason to stop.
        filled = self.picture(box(0))
        fitted = fit_against_divine_eye((0.0,), ((-1.0, 1.0),), lambda p: good if p[0] == 0.0 else filled, good,
                                        config=config)
        self.assertEqual(fitted.fit_result.parameters, (0.0,))


if __name__ == "__main__":
    unittest.main(verbosity=2)
