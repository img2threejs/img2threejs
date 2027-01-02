"""A measured head changes the built-in character: how many heads tall it is, and where the face sits.

The character contract asks for `styleHeads` and `faceLandmarks`, and the validator warns when they are
missing, but the template ignored both without a word: a careful measurement changed nothing. That the
parts still join at the new proportions is checked in test_character_template_joins.py.

Pure Python 3.10+ stdlib. Lengths are in head units (HU).
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_FORGE = Path(__file__).resolve().parents[1]
for path in (_FORGE, _FORGE / "stage2_spec", _FORGE / "stage4_review", _FORGE / "tests"):
    sys.path.insert(0, str(path))

from humanoid_proportions import derive_anatomy  # noqa: E402
from make_comparison_sheet import write_png_rgb  # noqa: E402
from new_sculpt_spec import (  # noqa: E402
    apply_character_template, character_template_notes, make_character_component_tree, make_pre_spec_assessment,
    make_spec,
)
from test_character_template_joins import Figure  # noqa: E402

RATIOS = {"torso": 2.6, "legs": 3.6, "shoulderWidth": 2.0, "hipWidth": 1.4}
CHIBI = {"torso": 1.0, "legs": 0.85, "shoulderWidth": 1.2, "hipWidth": 1.0}
FACE = {"eyeLine": 0.62, "noseBase": 0.74, "mouthLine": 0.82, "eyeSpacing": 0.36}


class Measured(Figure):
    """The finished figure as somebody would measure it on a picture of it."""

    def top(self) -> float:
        return self.origin("hair")[1] + self.size("hair")[1] / 2

    def head_height(self) -> float:
        return self.top() - (self.origin("head")[1] - self.size("head")[1] / 2)

    def heads_tall(self) -> float:
        sole = self.origin("foot-l")[1] - self.size("foot-l")[1] / 2
        return (self.top() - sole) / self.head_height()

    def face(self) -> dict:
        def line(y):
            return (self.top() - y) / self.head_height()

        inner = self.origin("eye-l")[0] - self.size("eye-l")[0] / 2
        return {"eyeLine": line(self.origin("eye-l")[1]),
                "noseBase": line(min(p[1] for p in self.surface("nose"))),
                "mouthLine": line(self.origin("mouth")[1]),
                "eyeSpacing": 2 * inner / self.size("hair")[0]}


def tree(anatomy) -> str:
    return json.dumps(make_character_component_tree(anatomy, True))


class MeasuredHead(unittest.TestCase):
    def test_the_figure_is_as_many_heads_tall_as_measured(self) -> None:
        for heads, ratios in ((2.2, {**CHIBI, "torso": 0.5, "legs": 0.45}), (3, CHIBI), (6.5, RATIOS),
                              (7.5, RATIOS), (8, RATIOS), (3, {}), (3, RATIOS)):
            with self.subTest(heads=heads, ratios=ratios):
                figure = Measured({"styleHeads": heads, "proportions": ratios})
                self.assertAlmostEqual(figure.heads_tall(), heads, delta=0.01)

    def test_the_measured_body_is_kept(self) -> None:
        plain, sized = Figure({"proportions": RATIOS}), Figure({"proportions": RATIOS, "styleHeads": 7.5})
        for part_id in ("pelvis", "abdomen", "chest", "clavicle-l", "upper-arm-l", "hand-r", "thigh-l", "foot-r"):
            self.assertEqual(plain.parts[part_id], sized.parts[part_id])
        self.assertLess(sized.size("head")[1], plain.size("head")[1])

    def test_the_face_sits_where_it_was_measured(self) -> None:
        for face in (FACE, {"eyeLine": 0.47, "noseBase": 0.68, "mouthLine": 0.80, "eyeSpacing": 0.24},
                     {"eyeLine": 0.4, "noseBase": 0.8, "mouthLine": 0.92, "eyeSpacing": 0.5}):
            for heads in (0, 3, 7.5):
                with self.subTest(face=face, heads=heads):
                    drawn = Measured({"styleHeads": heads, "faceLandmarks": face}).face()
                    for key, value in face.items():
                        self.assertAlmostEqual(drawn[key], value, delta=0.01, msg=key)

    def test_both_sides_mirror_and_brows_ears_and_glasses_go_with_the_eyes(self) -> None:
        plain, moved = Figure(None, True), Figure({"faceLandmarks": FACE}, True)
        drop = moved.origin("eye-l")[1] - plain.origin("eye-l")[1]
        self.assertLess(drop, -0.05)
        for name in ("eye", "eye-cavity", "brow", "ear", "glasses-frame", "lens"):
            left, right = moved.origin(f"{name}-l"), moved.origin(f"{name}-r")
            self.assertAlmostEqual(left[0], -right[0], places=6, msg=name)
            self.assertAlmostEqual(left[1] - plain.origin(f"{name}-l")[1], drop, places=6, msg=name)
        low = Figure({"faceLandmarks": {"eyeLine": 0.8, "noseBase": 0.86, "mouthLine": 0.91}}, True)
        for figure in (plain, low):     # the bridge stays as close to the skull below it
            _, y, z = (a - b for a, b in zip(figure.origin("glasses-bridge"), figure.origin("head")))
            half = [v / 2 for v in figure.size("head")]
            gap = (z - half[2] * (1 - (y / half[1]) ** 2) ** 0.5) / figure.size("head")[2]
            self.assertAlmostEqual(gap, 0.012, delta=0.02)

    def test_one_measured_line_leaves_the_others_where_they_were(self) -> None:
        plain, moved = Measured(None), Measured({"faceLandmarks": {"mouthLine": 0.88}})
        self.assertAlmostEqual(moved.face()["mouthLine"], 0.88, delta=0.01)
        for part_id in ("nose", "eye-l", "brow-r", "ear-l", "hair", "head"):
            for value, was in zip(moved.origin(part_id) + moved.size(part_id),
                                  plain.origin(part_id) + plain.size(part_id)):
                self.assertAlmostEqual(value, was, places=6, msg=part_id)

    def test_an_unmeasured_line_makes_room_for_the_measured_ones(self) -> None:
        """A face without a nose: the default nose line is 0.70, too close under eyes at 0.68."""
        for face in ({"eyeLine": 0.68, "mouthLine": 0.86}, {"eyeLine": 0.66}, {"mouthLine": 0.7}, {"noseBase": 0.55},
                     {"noseBase": 0.82}, {"eyeLine": 0.75, "mouthLine": 0.9}):
            with self.subTest(face=face):
                anatomy = {"styleHeads": 3, "proportions": CHIBI, "faceLandmarks": face}
                drawn = Measured(anatomy).face()
                for key, value in face.items():
                    self.assertAlmostEqual(drawn[key], value, delta=0.01, msg=key)
                self.assertLess(drawn["eyeLine"] + 0.03, drawn["noseBase"])
                self.assertLess(drawn["noseBase"] + 0.03, drawn["mouthLine"])
                notes = character_template_notes(anatomy)
                self.assertIn(f"face placed by {', '.join(face)}.", notes[0])
                self.assertIn("not measured, placed to fit the measured", notes[1])

    def test_no_measured_line_is_dropped_because_of_an_unmeasured_one(self) -> None:
        """Every line alone and every pair that leaves room for the rest, over the whole range."""
        from new_sculpt_spec import _DEFAULT_LINES, _face_lines, _lines_fit  # noqa: PLC0415

        steps = [round(0.4 + 0.01 * i, 2) for i in range(53)]
        faces = [{key: value} for key, low, high in (("eyeLine", 0.4, 0.83), ("noseBase", 0.45, 0.88), ("mouthLine", 0.49, 0.92))
                 for value in steps if low <= value <= high]
        for first, second, gap, low, high in (("eyeLine", "noseBase", 0.05, 0.4, 0.88), ("noseBase", "mouthLine", 0.04, 0.45, 0.92),
                                              ("eyeLine", "mouthLine", 0.09, 0.4, 0.92)):
            faces += [{first: a, second: b} for a in steps for b in steps if low <= a and b <= high and round(b - a, 2) >= gap]
        self.assertGreater(len(faces), 2000)
        for face in faces:
            placed, _ = _face_lines({"faceLandmarks": face})
            self.assertEqual({key: placed.get(key) for key in face}, face)
            self.assertTrue(_lines_fit({**_DEFAULT_LINES, **placed}), (face, placed))

    def test_canon_proportions_make_a_whole_figure(self) -> None:
        """derive_anatomy() gave widths as fractions of height, and the template reads head units."""
        figure = Measured(derive_anatomy(8))
        self.assertAlmostEqual(figure.heads_tall(), 8, delta=0.01)
        self.assertGreater(figure.size("chest")[0], figure.size("head")[0])


class Unmeasured(unittest.TestCase):
    """What must stay the same, and what must be said."""

    def test_an_unfilled_assessment_gives_the_same_figure(self) -> None:
        skeleton = make_pre_spec_assessment("Person")["anatomy"]
        nulls = {"styleHeads": None, "faceLandmarks": dict.fromkeys((*FACE, "hairline", "earTop"))}
        for anatomy in ({}, skeleton, nulls):
            self.assertEqual(tree(anatomy), tree(None))
            self.assertEqual(len(character_template_notes(anatomy)), 1)
        self.assertEqual(tree({"proportions": RATIOS, "faceLandmarks": {"hairline": 0.2}}), tree({"proportions": RATIOS}))

    def test_values_that_make_no_sense_are_named_and_not_used(self) -> None:
        for anatomy, named in (
            ({"styleHeads": 0.13}, "styleHeads"), ({"styleHeads": -7}, "styleHeads"), ({"styleHeads": "7.5"}, "styleHeads"),
            ({"styleHeads": True}, "styleHeads"), ({"styleHeads": float("nan")}, "styleHeads"),
            ({"styleHeads": 750}, "styleHeads"),
            ({"faceLandmarks": {"eyeLine": 0.08, "noseBase": 0.1, "mouthLine": 0.12}}, "eyeLine"),   # of the image
            ({"faceLandmarks": {"eyeLine": 0.8, "noseBase": 0.6, "mouthLine": 0.5}}, "eyeLine"),     # from the chin
            ({"faceLandmarks": {"eyeLine": [0.5, 0.5]}}, "eyeLine"), ({"faceLandmarks": {"eyeSpacing": 30}}, "eyeSpacing"),
            ({"proportions": {"torso": "2.6"}}, "torso"), ({"faceLandmarks": [0.5, 0.7]}, "faceLandmarks"),
        ):
            with self.subTest(anatomy=anatomy):
                self.assertEqual(tree(anatomy), tree(None))
                notes = character_template_notes(anatomy)
                self.assertEqual(len(notes), 2, notes)
                self.assertIn(named, notes[1])
        close = character_template_notes({"faceLandmarks": {"eyeLine": 0.5, "noseBase": 0.54, "mouthLine": 0.6}})
        self.assertIn("at least 0.05 below the eyes", close[1])
        impossible = {"torso": 0.5, "legs": 0.5, "shoulderWidth": 1.2, "hipWidth": 1.0}
        self.assertEqual(tree({"styleHeads": 12, "proportions": impossible}), tree({"proportions": impossible}))

    def test_a_head_count_the_ratios_do_not_support_is_said(self) -> None:
        self.assertIn("does not fit", character_template_notes({"styleHeads": 3, "proportions": RATIOS})[1])
        self.assertIn("torso 2.2 (not measured, the default)", character_template_notes({"styleHeads": 3})[1])
        self.assertNotIn("not measured", character_template_notes({"styleHeads": 3, "proportions": RATIOS})[1])
        self.assertEqual(len(character_template_notes({"styleHeads": 7.5, "proportions": RATIOS})), 1)
        self.assertEqual(len(character_template_notes({"styleHeads": 3, "proportions": CHIBI})), 1)

    def test_the_landmark_tool_does_not_pass_a_guess_off_as_a_measurement(self) -> None:
        """It wrote 6.0 heads by default, and a five-head figure then got the head of a six-head one."""
        with tempfile.TemporaryDirectory() as folder:
            image, out = Path(folder, "a.png"), Path(folder, "a.json")
            write_png_rgb(image, 40, 80, [(128, 128, 128)] * 3200)
            for extra, expected in (([], None), (["--style-heads", "5"], 5)):
                run = subprocess.run([sys.executable, str(_FORGE / "stage1_intake/extract_landmarks.py"), str(image),
                                      "--out", str(out), "--overlay", str(Path(folder, "o.png")), "--force", *extra],
                                     capture_output=True, text=True)
                self.assertEqual(run.returncode, 0, run.stderr)
                anatomy = json.loads(out.read_text(encoding="utf-8"))["anatomy"]
                self.assertEqual(anatomy["styleHeads"], expected)
                self.assertEqual(tree(anatomy) == tree(None), expected is None)

    def test_a_ratio_that_is_a_fraction_of_height_is_said(self) -> None:
        notes = character_template_notes({"proportions": {**RATIOS, "shoulderWidth": 0.25}})
        self.assertIn("shoulderWidth 0.25", notes[1])

    def test_measurements_that_stay_unread_are_listed(self) -> None:
        notes = character_template_notes({
            "styleHeads": 7.5, "proportions": {**RATIOS, "headUnit": 0.13},
            "faceLandmarks": {**FACE, "hairline": 0.1, "earTop": 0.5, "earBottom": None},
            "pose": {"jointAngles": {"head": [0, 20, 0], "root": [0, 0, 0], "neck": [10, 0, 0]}},
        })
        self.assertEqual(len(notes), 2, notes)
        self.assertIn("proportions.headUnit, faceLandmarks.hairline, faceLandmarks.earTop, pose.jointAngles.head.", notes[1])
        for used in ("styleHeads", *FACE):
            self.assertIn(used, notes[0])

    def test_the_command_uses_the_measurement_and_prints_the_notes(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            assessment, out = Path(folder, "a.json"), Path(folder, "s.json")
            anatomy = {"applies": True, "styleHeads": 3, "proportions": CHIBI, "faceLandmarks": {**FACE, "hairline": 0.1}}
            assessment.write_text(json.dumps({"preSpecAssessment": {"anatomy": anatomy}}), encoding="utf-8")
            run = subprocess.run([sys.executable, str(_FORGE / "stage2_spec/new_sculpt_spec.py"), "Person", "--character",
                                  "--assessment", str(assessment), "--out", str(out)], capture_output=True, text=True)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("does not read faceLandmarks.hairline", run.stderr)
            spec = json.loads(out.read_text(encoding="utf-8"))
        expected = apply_character_template(make_spec("Person", None), anatomy)
        self.assertEqual(spec["componentTree"], json.loads(json.dumps(expected["componentTree"])))
        self.assertNotEqual(spec["componentTree"], json.loads(json.dumps(make_character_component_tree(
            {"proportions": CHIBI}))))


if __name__ == "__main__":
    unittest.main()
