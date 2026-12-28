"""Offline CLI acceptance, with independent synthetic capture controls."""
from copy import deepcopy
from functools import lru_cache
import hashlib
import io
from itertools import product
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "vfx"
sys.path.insert(0, str(ROOT))
from forge.stage0_route.images import decode, png

BEATS = ("anticipation", "commitment", "contact", "consequence", "aftermath")
REQUEST = "Create a detailed thunder warhammer with a readable windup and a heavy impact."
NOTES = {
    "anticipation": "The head silhouette reads above the darker shaft.",
    "commitment": "Grip leads and the face crosses frame center.",
    "contact": "Lower edge sits against the lit floor.",
    "consequence": "Debris has cleared the front bevel.",
    "aftermath": "Hammer face is clean and the view is steady.",
}
KEYS = {"anticipation": .1, "commitment": .2, "contact": .3, "consequence": .4, "aftermath": 2.8, "end": 3}
SHORT_KEYS = {**KEYS, "aftermath": 1.9, "end": 2}


class Memory:
    """A capture file held in memory, so rate/phase tables do not touch the disk."""
    def __init__(self, data):
        self.data = data

    def read_bytes(self):
        return self.data


@lru_cache(maxsize=4096)
def encoded(width, height, channels, pixels):
    return Memory(png(width, height, channels, pixels))


def measured(look, *, fps=30, phase=0.0, size=(10, 6), keys=KEYS):
    """Run the real measurement on look(at, label, x, y, subject, clean) pixels."""
    from forge.vfx.review import measure

    width, height = size
    end = keys["end"]
    grid = {round((n + phase) / fps, 8) for n in range(math.ceil(end * fps))}
    labels = {at: label for label, at in keys.items()}
    points = [(x, y, width * .3 <= x < width * .7 and height * .3 <= y < height * .7)
              for y in range(height) for x in range(width)]
    base = [(150, 156, 168) if subject else (34, 40, 52) for _, _, subject in points]
    clean = encoded(width, height, 3, bytes(c for rgb in base for c in rgb))
    mask = encoded(width, height, 1, bytes(255 if subject else 0 for *_, subject in points))
    rows, paths = [], []
    for at in sorted({0, *labels, *(at for at in grid if 0 < at < end)}):
        label = labels.get(at)
        pixels = bytes(c for (x, y, subject), rgb in zip(points, base) for c in look(at, label, x, y, subject, rgb))
        row, files = {"at": at, "beauty": f"{at}.png"}, {"beauty": encoded(width, height, 3, pixels)}
        if label:
            row.update(clean="clean.png", subject="mask.png")
            files.update(clean=clean, subject=mask)
        rows.append(row)
        paths.append(files)
    return measure({"quality": "mobile", "frames": rows}, Path("frames.json"), keys, paths, hashlib.sha256())[0]


def flash_codes(report):
    return {f["code"] for f in report["flags"]} & {"strobing", "brief-flicker", "partial-flicker"}


def wave(shape, cycles):
    turn = cycles % 1
    if shape == "square":
        return 1.0 if turn < .5 else 0.0
    if shape == "sine":
        return .5 + .5 * math.sin(2 * math.pi * turn)
    return 1 - abs(2 * turn - 1)


def save(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")
    return path


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


class DirectorTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)
        self.plan = load(FIXTURES / "thunder-hammer.json")
        self.spec = save(self.tmp / "sculpt.json", {
            "preSpecAssessment": {"objectClass": {"primaryType": "warhammer"}},
            "componentTree": [
                {"id": "head", "role": "head", "actionProfile": {"sockets": [
                    {"id": "strike", "localPosition": [0, -0.3, 0]},
                    {"id": "neck", "localPosition": [0, 0, 0]},
                    {"id": "crown", "localPosition": [0, 0.3, 0]}]}},
                {"id": "shaft", "role": "grip", "actionProfile": {"sockets": [
                    {"id": "grip", "localPosition": [0, -0.7, 0]}]}},
            ],
            "materials": [{"id": "steel", "name": "Dark steel", "baseColor": "#33373a"}],
        })
        self.brief = self.tmp / "weapon-brief.json"
        self.evidence = save(self.tmp / "observations.json", {
            "massFeel": {"value": "Head-heavy", "source": "inferred", "evidence": "Head-to-shaft ratio"},
            "motifs": [{"value": "Etched zigzag on the face", "source": "observed", "evidence": "Reference center panel"}],
            "requiredSockets": {"head:charge": "Emit from the etched inlay"},
        })

    def cli(self, script, *args):
        runner = (
            "import runpy,sys\n"
            "def local_only(event,args):\n"
            " if event.startswith('socket.'): raise RuntimeError('network forbidden in VFX director')\n"
            "sys.addaudithook(local_only)\n"
            "sys.argv=sys.argv[1:]\n"
            "runpy.run_path(sys.argv[0],run_name='__main__')\n"
        )
        return subprocess.run([sys.executable, "-IB", "-c", runner, str(ROOT / "forge" / "vfx" / script),
                               *map(str, args)], cwd=self.tmp, env={}, text=True, capture_output=True)

    def assert_exit(self, code, result):
        self.assertEqual(code, result.returncode, result.stdout + result.stderr)

    def make_brief(self, *args):
        return self.cli("brief.py", self.spec, "--request", REQUEST, "--out", self.brief, *args)

    def plan_cli(self, *args):
        return self.cli("plan.py", *args, "--brief", self.brief, "--catalogue", FIXTURES / "catalogue.json")

    def test_brief_records_provenance_and_explicit_missing_socket(self):
        result = self.make_brief("--evidence", self.evidence)
        self.assert_exit(0, result)
        brief = load(self.brief)
        self.assertEqual("warhammer", brief["class"]["value"])
        self.assertEqual("inferred", brief["class"]["source"])
        self.assertEqual("observed", brief["motifs"][0]["source"])
        self.assertEqual("Head-heavy", brief["massFeel"]["value"])
        self.assertEqual("#33373a", brief["materials"][0]["baseColor"])
        self.assertEqual("head", brief["strikingPart"]["value"])
        self.assertEqual("shaft", brief["grip"]["value"])
        self.assertEqual("head", brief["sockets"]["head:strike"]["component"])
        self.assertEqual([{"anchor": "head:charge", "purpose": "Emit from the etched inlay"}], brief["socketTasks"])
        self.assertEqual(REQUEST, brief["request"])

    def test_thunder_hammer_plan_is_created_and_validated(self):
        self.assert_exit(0, self.make_brief())
        out = self.tmp / "vfx-plan.json"
        self.assert_exit(0, self.plan_cli("create", save(self.tmp / "draft.json", self.plan), "--out", out))
        self.assertEqual(self.plan, load(out))
        result = self.plan_cli("validate", out)
        self.assert_exit(0, result)
        self.assertEqual(1600, json.loads(result.stdout)["peakCosts"]["mobile"]["particles"])

    def test_invalid_plans_are_refused(self):
        self.assert_exit(0, self.make_brief())

        def move_all(plan):
            for cue in plan["cues"]:
                cue["at"] = 0.6

        controls = {
            "unknown-module": lambda p: p["cues"][0].update(module="thunder"),
            "missing-anchor": lambda p: p["cues"][0].update(anchor="head:missing"),
            "absent-anchor": lambda p: p["cues"][0].pop("anchor"),
            "over-budget": lambda p: p["budgets"]["mobile"].update(particles=1599),
            "tier-cap": lambda p: p["budgets"]["mobile"].update(debris=31),
            "no-anticipation": lambda p: p["beats"].pop(0),
            "all-at-once": move_all,
            "weak-finisher": lambda p: p["hits"][0].update(strength=0.95),
            "invalid-param": lambda p: p["cues"][1]["params"].update(branches=13),
            "bool-is-not-int": lambda p: p["cues"][1]["params"].update(branches=True),
            "unknown-parameter": lambda p: p["cues"][1]["params"].update(bolts=2),
            "trail-endpoint": lambda p: p["cues"][-1]["trailSockets"].update(tip="head:neck"),
        }
        codes = {"unknown-parameter": "invalid-param", "bool-is-not-int": "invalid-param",
                 "absent-anchor": "missing-anchor", "tier-cap": "over-budget", "trail-endpoint": "missing-anchor"}
        for name, change in controls.items():
            with self.subTest(name=name):
                plan = deepcopy(self.plan)
                change(plan)
                out = self.tmp / "rejected.json"
                result = self.plan_cli("create", save(self.tmp / "broken.json", plan), "--out", out)
                self.assert_exit(1, result)
                self.assertIn(codes.get(name, name), result.stderr)
                self.assertFalse(out.exists())

    def test_unresolved_brief_tasks_block_plan_validation(self):
        self.assert_exit(0, self.make_brief("--evidence", self.evidence))
        result = self.plan_cli("validate", FIXTURES / "thunder-hammer.json")
        self.assert_exit(1, result)
        self.assertIn("socketTasks", result.stderr)

    def capture(self, defect=None, shift=0, width=40, height=24, *, fps=30, effect=None):
        folder = self.tmp / (defect or f"clean-{shift}")
        folder.mkdir(exist_ok=True)
        keys = {beat["sample"]: beat["id"] for beat in self.plan["beats"]}
        keys[self.plan["duration"]] = "end"
        cadence = {round(n / fps, 8) for n in range(round(self.plan["duration"] * fps) + 1)}
        rows = []
        for idx, at in enumerate(sorted(keys.keys() | cadence)):
            phase = keys.get(at)
            center = int(width * (0.3 if at < 0.4 else 0.5 if at < 0.6 else 0.68))
            mask, clean, beauty = bytearray(), bytearray(), bytearray()
            for y in range(height):
                for x in range(width):
                    subject = abs(x - center) < width / 9 and height / 4 < y < height * 0.75
                    steel = (145, 154 + shift, 166) if subject else (31, 40, 55)
                    look = steel
                    if 0.59 <= at < 0.70 and not subject and y > height * 0.58:
                        look = (132, 160, 215)
                    if phase == "contact" and defect == "white":
                        look = (255, 255, 255)
                    elif phase == "contact" and defect == "black":
                        look = (0, 0, 0)
                    elif defect == "strobe" and 0.70 <= at <= 1.01:
                        level = 28 if int(round(at * 30)) % 2 else 200
                        look = (level, level, level)
                    elif phase == "end" and defect == "residue":
                        look = (230, 125, 185)
                    elif phase == "aftermath" and defect == "hidden" and subject:
                        look = (31, 40, 55)
                    if effect:
                        look = effect(at, phase, x, y, subject, steel, look)
                    clean.extend(steel)
                    beauty.extend(look)
                    mask.append(255 if subject else 0)
            row = {"at": at, "beauty": f"{idx}.png"}
            (folder / row["beauty"]).write_bytes(png(width, height, 3, beauty))
            if phase:
                row.update(clean=f"{idx}-clean.png", subject=f"{idx}-subject.png")
                (folder / row["clean"]).write_bytes(png(width, height, 3, clean))
                (folder / row["subject"]).write_bytes(png(width, height, 1, mask))
            rows.append(row)
        return save(folder / "frames.json", {"quality": "mobile", "frames": rows})

    def review_args(self, frames, visual=None):
        plan = save(self.tmp / "vfx-plan.json", self.plan)
        report = frames.parent / "report.json"
        sheet = frames.parent / "contact.png"
        args = [plan, "--frames", frames, "--out", report, "--sheet", sheet, "--brief", self.brief,
                "--catalogue", FIXTURES / "catalogue.json"]
        if visual is not None:
            args += ["--visual-review", visual]
        return args, report, sheet

    def review(self, frames, visual=None):
        args, report, sheet = self.review_args(frames, visual)
        return self.cli("review.py", *args), report, sheet

    def visual(self, report):
        return save(report.parent / "visual.json", {"captureSha256": load(report)["captureSha256"],
                    "reviewer": "synthetic-test-control", "decision": "pass",
                    "beats": NOTES})

    def test_metrics_flag_visual_defects(self):
        self.assert_exit(0, self.make_brief())
        for defect, expected in {"white": "clipped-white", "black": "black-frame", "strobe": "strobing",
                                 "residue": "end-residue", "hidden": "subject-obscured"}.items():
            with self.subTest(defect=defect):
                frames = self.capture(defect)
                result, report, _ = self.review(frames)
                self.assert_exit(1, result)
                self.assertIn(expected, {f["code"] for f in load(report)["flags"]})
                result, _, _ = self.review(frames, self.visual(report))
                self.assert_exit(1, result)
                self.assertEqual("blocked", load(report)["status"])

    def test_clean_requires_fresh_visual_evidence_on_every_beat(self):
        self.assert_exit(0, self.make_brief())
        frames = self.capture()
        result, report, sheet = self.review(frames)
        self.assert_exit(1, result)
        measured = load(report)
        self.assertEqual([], measured["flags"])
        self.assertEqual("blocked", measured["status"])
        self.assertEqual("missing", measured["visual"]["status"])
        self.assertGreater(measured["contactContrastGain"], 0.02)
        self.assertGreater(measured["beats"]["commitment"]["motionFromPrevious"], 0.01)
        self.assertEqual(0, measured["end"]["residue"])
        self.assertGreater(decode(sheet.read_bytes())[0], 40)
        visual = self.visual(report)
        incomplete = load(visual)
        incomplete["beats"].pop("contact")
        result, _, _ = self.review(frames, save(self.tmp / "incomplete.json", incomplete))
        self.assert_exit(1, result)
        result, _, _ = self.review(frames, visual)
        self.assert_exit(0, result)
        self.assertEqual("pass", load(report)["status"])
        self.assertNotIn("epic", result.stdout + report.read_text(encoding="utf-8"))
        alternative = self.capture(shift=10)
        result, new_report, _ = self.review(alternative, visual)
        self.assert_exit(1, result)
        self.assertEqual("stale", load(new_report)["visual"]["status"])

    def test_review_rejects_sparse_capture_instead_of_approving_unseen_strobes(self):
        self.assert_exit(0, self.make_brief())
        frames = self.capture()
        value = load(frames)
        value["frames"] = [row for row in value["frames"] if "clean" in row]
        result, _, _ = self.review(save(frames, value))
        self.assert_exit(2, result)
        self.assertIn("sampling-gap", result.stderr)

    def test_iteration_uses_model_selection_and_stops_at_bound(self):
        self.assert_exit(0, self.make_brief())
        original = self.capture()
        candidate = self.capture(shift=10)
        for frames in (original, candidate):
            _, report, _ = self.review(frames)
            self.assert_exit(0, self.review(frames, self.visual(report))[0])
        record = self.tmp / "iterations.json"
        start = ["init", record, "--baseline", original.parent / "report.json", "--max-rounds", 1,
                 "--weakness", "Contact lacks floor weight"]
        self.assert_exit(0, self.cli("iterate.py", *start))
        append = ["record", record, "--after", candidate.parent / "report.json", "--beat", "contact",
                  "--change", "Increase the visible yaw of the face at contact",
                  "--before-evidence", "Face contacts edge first at 0.64s",
                  "--after-evidence", "Face is flatter at 0.64s but floor still weightless",
                  "--choice", "revert", "--weakness", "Contact lacks floor weight"]
        self.assert_exit(0, self.cli("iterate.py", *append))
        receipt = load(record)
        self.assertEqual("limit", receipt["status"])
        self.assertEqual(0, receipt["bestRound"])
        self.assertEqual("Contact lacks floor weight", receipt["remainingWeakness"])
        self.assertEqual("contact", receipt["rounds"][0]["beat"])
        result = self.cli("iterate.py", *append)
        self.assert_exit(1, result)
        self.assertEqual(receipt, load(record))


    def test_strobe_ramps_sine_and_natural_flash_controls(self):
        self.assert_exit(0, self.make_brief())
        cases = {
            "ramp": ({"strobing"}, .8, lambda t: round(20 + 200 * (1 - abs(2 * (((t - .8) * 7.5) % 1) - 1)))),
            "sine": ({"strobing"}, .4, lambda t: round(120 - 100 * math.cos(2 * math.pi * 5 * (t - .8)))),
            # Exactly three flashes: reviewable, still blocked here because no reason is supplied.
            "short-sine": ({"brief-flicker"}, .8, lambda t: round(120 - 100 * math.cos(2 * math.pi * 5 * (t - .8)))),
            "double": (set(), .8, lambda t: 225 if t < .866 or .933 <= t < 1 else 40),
            "single": (set(), .8, lambda t: 230 if t < .866 else 40),
            "dark": (set(), .8, lambda t: 28 + (5 if t < 1 else 0)),
            "local": ({"partial-flicker"}, .8, lambda t: 220 if int(round(t * 30)) % 2 else 20),
        }
        for fps in (30, 60):
            for name, (expected, start, level) in cases.items():
                with self.subTest(fps=fps, effect=name):
                    def effect(at, phase, x, y, subject, steel, look):
                        if phase == "end" or (name == "local" and x >= 14):
                            return look
                        baseline = level(.8) if name in ("ramp", "sine", "short-sine") else 40
                        return (level(at) if start <= at < 1.4 else baseline,) * 3
                    frames = self.capture(f"{name}-{fps}", fps=fps, effect=effect)
                    result, report, _ = self.review(frames)
                    self.assert_exit(1, result)
                    codes = {"strobing", "brief-flicker", "partial-flicker", "clipped-white", "black-frame", "end-residue"}
                    self.assertEqual(expected, codes & {f["code"] for f in load(report)["flags"]})

    def test_accepts_specific_soft_flags_only_for_the_current_capture(self):
        self.assert_exit(0, self.make_brief())

        def relight(at, phase, x, y, subject, steel, look):
            return tuple(channel + 55 for channel in steel) if phase == "contact" and subject else look

        def dim_contact(at, phase, x, y, subject, steel, look):
            return steel if phase == "contact" else look

        def hold_pose(at, phase, x, y, subject, steel, look):
            # Commitment beauty matches anticipation. Its FX-off weapon is at the later pose.
            if phase == "commitment":
                return (145, 154, 166) if abs(x - 12) < 40 / 9 and 6 < y < 18 else (31, 40, 55)
            return look

        cases = [
            ("relight", relight, {"subject-obscured": "At 0.64s the blue strike lights the head; both bevels remain visible."}),
            ("contrast", dim_contact, {"weak-contact-contrast": "At 0.64s the face reads against the floor without a light burst."}),
            ("hold", hold_pose, {
                "weak-motion": "The weapon holds the same image pose until the grip releases.",
                "subject-obscured": "The head remains readable to the left in the held commitment pose.",
                # The FX-off weapon is elsewhere, so its outline is absent where the mask expects it.
                "subject-hidden": "Mask follows the later pose; the held silhouette sits left of it.",
                "weak-contact-contrast": "At 0.64s the bright rim remains sharp against the floor."}),
        ]
        for name, effect, reasons in cases:
            with self.subTest(effect=name):
                frames = self.capture(name, effect=effect)
                result, report, _ = self.review(frames)
                self.assert_exit(1, result)
                flags = {flag["code"] for flag in load(report)["flags"]}
                target = {"relight": "subject-obscured", "contrast": "weak-contact-contrast", "hold": "weak-motion"}
                self.assertIn(target[name], flags)
                self.assertLessEqual(flags, reasons.keys())
                reasons = {code: reasons[code] for code in flags}
                visual = self.visual(report)
                record = load(visual)
                for invalid in ({code: "  " for code in reasons}, {**reasons, "strobing": "Do not waive safety flags."}):
                    self.assert_exit(1, self.review(frames, save(visual, {**record, "acceptedFlags": invalid}))[0])
                record["acceptedFlags"] = reasons
                self.assert_exit(0, self.review(frames, save(visual, record))[0])
                self.assertEqual(reasons, load(report)["acceptedFlags"])
                updated = self.cli("iterate.py", "init", frames.parent / "rounds.json", "--baseline", report,
                                   "--max-rounds", 1, "--weakness", "")
                self.assert_exit(0, updated)
                record["captureSha256"] = "0" * 64
                self.assert_exit(1, self.review(frames, save(visual, record))[0])
                self.assertEqual({}, load(report)["acceptedFlags"])

        for defect, flag in (("white", "clipped-white"), ("black", "black-frame"),
                             ("residue", "end-residue"), ("strobe", "strobing")):
            with self.subTest(hard=defect):
                frames = self.capture(defect)
                _, report, _ = self.review(frames)
                v = self.visual(report)
                record = {**load(v), "acceptedFlags": {flag: "At contact this event looks intentional to me."}}
                self.assert_exit(1, self.review(frames, save(v, record))[0])
                self.assertEqual({}, load(report)["acceptedFlags"])

    def test_colour_only_residue_and_comparison_aliases_are_rejected(self):
        self.assert_exit(0, self.make_brief())

        def blue(at, phase, x, y, subject, steel, look):
            return (steel[0], steel[1], 255) if phase == "end" else look

        frames = self.capture("blue", effect=blue)
        _, report, _ = self.review(frames)
        with self.subTest(key="colour"):
            self.assertIn("end-residue", {f["code"] for f in load(report)["flags"]})
        source = load(frames)
        for key in ("clean", "subject"):
            with self.subTest(key=key):
                manifest = deepcopy(source)
                end = manifest["frames"][-1]
                end[key] = f"./{end['beauty']}"
                result, _, _ = self.review(save(frames, manifest))
                self.assert_exit(2, result)
                self.assertIn("distinct", result.stderr)

    def test_visual_evidence_rejects_short_or_repeated_observations(self):
        self.assert_exit(0, self.make_brief())
        frames = self.capture()
        _, report, _ = self.review(frames)
        visual = self.visual(report)
        valid = load(visual)
        for notes in ({**valid["beats"], "contact": "x"},
                      {b: "The head is visible in the center of this frame." for b in BEATS},
                      {**valid["beats"], "contact": f"  {valid['beats']['commitment'].upper()}! "}):
            with self.subTest(notes=notes):
                self.assert_exit(1, self.review(frames, save(visual, {**valid, "beats": notes}))[0])
                self.assertEqual("incomplete", load(report)["visual"]["status"])

    def test_unchanged_capture_reuses_measurements_but_edits_force_decode(self):
        from forge.vfx import review

        self.assert_exit(0, self.make_brief())
        frames = self.capture()
        _, report, sheet = self.review(frames)
        visual = self.visual(report)
        old = load(report)
        args, _, _ = self.review_args(frames, visual)
        with patch.object(sys, "argv", ["review.py", *map(str, args)]), redirect_stdout(io.StringIO()):
            with patch.object(review, "decode", side_effect=AssertionError("decoded unchanged capture")):
                self.assertEqual(0, review.main())
            self.assertEqual(old["samples"], load(report)["samples"])
            self.assertEqual(old["captureSha256"], load(report)["captureSha256"])
            save(report, {**load(report), "flags": [{"code": "black-frame", "at": .6, "value": 1}]})
            with patch.object(review, "decode", wraps=review.decode) as decoder:
                self.assertEqual(0, review.main())
                self.assertTrue(decoder.called)
            sheet.write_bytes(b"not the measured sheet")
            with patch.object(review, "decode", wraps=review.decode) as decoder:
                self.assertEqual(0, review.main())
                self.assertTrue(decoder.called)
            old_bytes = (frames.parent / load(frames)["frames"][1]["beauty"]).read_bytes()
            width, height, channels, pixels = decode(old_bytes)
            pixels[0] += 1
            (frames.parent / load(frames)["frames"][1]["beauty"]).write_bytes(png(width, height, channels, pixels))
            with patch.object(review, "decode", wraps=review.decode) as decoder:
                self.assertEqual(1, review.main())
                self.assertTrue(decoder.called)
            self.assertEqual("stale", load(report)["visual"]["status"])
            self.assertNotEqual(old["captureSha256"], load(report)["captureSha256"])

    def test_plan_requires_real_windows_staged_contact_and_cost(self):
        self.assert_exit(0, self.make_brief())
        for case in ("short-beat", "pileup", "epsilon-stagger", "zero-cost-contact"):
            with self.subTest(case=case):
                plan = deepcopy(self.plan)
                if case == "short-beat":
                    plan["beats"][-1].update(at=1.499, sample=1.499)
                elif case == "pileup":
                    for cue in plan["cues"]:
                        if cue["at"] >= .6:
                            cue["at"] = .6
                elif case == "epsilon-stagger":
                    for index, cue in enumerate(plan["cues"]):
                        if cue["at"] >= .6:
                            cue["at"] = .6 + index * .000001
                else:
                    for cue in plan["cues"]:
                        if cue["id"] == "branch":
                            cue.update(module="camera-fx", params={}, cost={tier: {} for tier in plan["budgets"]})
                result = self.plan_cli("validate", save(self.tmp / "bad.json", plan))
                self.assert_exit(1, result)
                self.assertIn({"short-beat": "beat-spacing", "pileup": "all-at-once", "epsilon-stagger": "all-at-once",
                               "zero-cost-contact": "weak-finisher"}[case], result.stderr)

    def test_brief_schema_catches_observation_typos_and_impossible_mounts(self):
        obs = load(self.evidence)
        for changes, message in (
            ({"motif": obs["motifs"]}, "unknown field(s): motif"),
            ({"massFeel": {**obs["massFeel"], "source": "observed"}}, "massFeel: physical weight is inferred"),
            ({"bindings": {"strike": "absent:strike"}}, "component 'absent' is not in componentTree"),
            ({"requiredSockets": {"ghost:inlay": "test mount"}}, "component 'ghost' is not in componentTree"),
        ):
            with self.subTest(changes=changes):
                result = self.make_brief("--evidence", save(self.evidence, {**obs, **changes}))
                self.assert_exit(1, result)
                self.assertIn(message, result.stderr)
        self.spec = save(self.spec, {**load(self.spec), "materials": None})
        result = self.make_brief()
        self.assert_exit(1, result)
        self.assertIn("materials: expected a sculpt material array", result.stderr)
        self.assertNotIn("Traceback", result.stderr)

    def test_plan_schema_catches_typos_missing_fields_and_scene_mount_bypass(self):
        self.assert_exit(0, self.make_brief())
        for case in ("hitstop", "parms", "missing-at", "missing-budget", "weapon-mount"):
            with self.subTest(case=case):
                plan = deepcopy(self.plan)
                if case == "hitstop":
                    plan["hitstop"] = plan["hitStop"]
                elif case == "parms":
                    plan["cues"][0]["parms"] = plan["cues"][0]["params"]
                elif case == "missing-at":
                    plan["beats"][1].pop("at")
                elif case == "missing-budget":
                    plan.pop("budgets")
                else:
                    plan["sceneAnchors"]["rune"] = "on the head"
                    plan["cues"][0]["anchor"] = "rune"
                result = self.plan_cli("validate", save(self.tmp / "bad.json", plan))
                self.assert_exit(1, result)
                self.assertIn({"hitstop": "unknown field(s): hitstop", "parms": "unknown field(s): parms",
                               "missing-at": "commitment.at", "missing-budget": "budgets: expected",
                               "weapon-mount": "world-space"}[case], result.stderr)

    def test_outputs_cannot_overwrite_any_input_or_each_other(self):
        self.assert_exit(0, self.make_brief())
        draft = save(self.tmp / "draft.json", self.plan)
        frames = self.capture()
        args, report, sheet = self.review_args(frames)
        self.assert_exit(1, self.cli("review.py", *args))
        visual = self.visual(report)
        args, _, _ = self.review_args(frames, visual)
        beauty = frames.parent / load(frames)["frames"][0]["beauty"]
        alias = self.tmp / "alias.png"
        alias.symlink_to(beauty)
        hardlink = self.tmp / "hardlink.png"
        os.link(beauty, hardlink)
        shared_output = self.tmp / "shared.json"
        cases = [
            ("brief.py", [self.spec, "--request", REQUEST, "--out", self.spec], self.spec),
            ("brief.py", [self.spec, "--request", REQUEST, "--evidence", self.evidence, "--out", self.evidence], self.evidence),
            ("plan.py", ["create", draft, "--brief", self.brief, "--catalogue", FIXTURES / "catalogue.json",
                         "--out", draft], draft),
            ("review.py", [*args, "--out", args[0]], args[0]),
            ("review.py", [*args, "--out", visual], visual),
            ("review.py", [*args, "--sheet", alias], beauty),
            ("review.py", [*args, "--sheet", hardlink], beauty),
            ("review.py", [*args, "--sheet", shared_output, "--out", shared_output], shared_output),
            ("iterate.py", ["record", report, "--after", report, "--beat", "contact", "--choice", "keep",
                            "--change", "Change", "--before-evidence", "Before", "--after-evidence", "After",
                            "--weakness", "Weakness"], report),
        ]
        for script, options, protected in cases:
            with self.subTest(script=script, path=protected.name):
                before = protected.read_bytes() if protected.exists() else None
                result = self.cli(script, *options)
                after = protected.read_bytes() if protected.exists() else None
                if after != before:
                    # Keep subsequent subcases independent even on the original unsafe implementation.
                    if before is None:
                        protected.unlink()
                    else:
                        protected.write_bytes(before)
                self.assert_exit(2, result)
                self.assertIn("output path", result.stderr)
                self.assertEqual(before, after)

    def test_iteration_rejects_report_reuse_mutation_forgery_and_discarded_pass(self):
        self.assert_exit(0, self.make_brief())
        paths = []
        for name, shift in (("pass", 0), ("refine", 4)):
            frames = self.capture(shift=shift)
            _, report, _ = self.review(frames)
            visual = self.visual(report)
            save(visual, {**load(visual), "decision": name})
            self.assert_exit(0 if name == "pass" else 1, self.review(frames, visual)[0])
            paths.append(report)
        passed, blocked = paths

        def init(record, baseline, weakness="Still look at the floor"):
            return self.cli("iterate.py", "init", record, "--baseline", baseline,
                            "--max-rounds", 2, "--weakness", weakness)

        def append(record, after, choice="revert"):
            return self.cli("iterate.py", "record", record, "--after", after, "--beat", "contact",
                            "--change", "Tighten contact", "--before-evidence", "Loose contact",
                            "--after-evidence", "Tight contact", "--choice", choice, "--weakness", "Look again")

        for case in ("reused", "tampered", "discarded", "forged"):
            with self.subTest(case=case):
                record = self.tmp / f"{case}-record.json"
                baseline = save(self.tmp / f"{case}.json", load(passed if case in ("reused", "tampered") else blocked))
                if case == "forged":
                    save(baseline, {**load(passed), "flags": [{"code": "black-frame", "at": .6, "value": 1}]})
                    result = init(record, baseline, "")
                    unchanged = not record.exists()
                else:
                    self.assert_exit(0, init(record, baseline))
                    starting_record = load(record)
                    if case == "reused":
                        save(baseline, load(blocked))
                        result = append(record, baseline)
                    elif case == "tampered":
                        save(baseline, {**load(baseline), "contactContrastGain": 42})
                        result = append(record, blocked)
                    else:
                        result = append(record, passed)
                    unchanged = load(record) == starting_record
                self.assert_exit(1, result)
                self.assertTrue(unchanged)

    def test_steady_full_frame_strobes_are_hard_stops_at_any_rate_and_phase(self):
        shown = 0
        for shape, hz, fps, step, (low, high) in product(
                ("square", "sine", "ramp"), (3.2, 3.5, 4, 5, 7.5, 10, 12), (24, 30, 60, 120), range(4),
                ((20, 220), (60, 180))):
            if (low, step % 2) == (60, 1) or fps == 120 and step % 2:
                continue  # half the phases for the slower repeats
            levels = {}

            def look(at, label, x, y, subject, clean):
                if not .5 <= at < 1.8:
                    return clean
                value = levels[at] = round(low + (high - low) * wave(shape, hz * (at - .5) + step / 4 + .06))
                return (value,) * 3

            report = measured(look, fps=fps, phase=step / 4, size=(3, 3), keys=SHORT_KEYS)
            if max(levels.values()) - min(levels.values()) < 60:
                continue  # these samples show no flash; nothing can be measured from them
            shown += 1
            with self.subTest(shape=shape, hz=hz, fps=fps, phase=step, levels=(low, high)):
                self.assertIn("strobing", flash_codes(report))
        self.assertGreater(shown, 320)

    def test_short_natural_bursts_need_a_reason_but_never_hit_the_hard_stop(self):
        cases = {
            "single": ((0,), set()),
            "double": ((0, .12), set()),
            "triple": ((0, .1, .2), {"brief-flicker"}),
            "irregular triple": ((0, .1, .32), {"brief-flicker"}),
            "charge then double": ((0, .2, .32), {"brief-flicker"}),
            "four strokes": ((0, .1, .2, .3), {"strobing"}),
            "two doubles far apart": ((0, .12, 1.3, 1.42), set()),
        }
        for (name, (starts, expected)), fps, step in product(cases.items(), (24, 30, 60, 120), range(4)):
            with self.subTest(name=name, fps=fps, phase=step):
                def look(at, label, x, y, subject, clean):
                    return (205,) * 3 if any(0 <= at - .7 - s < .05 - 1e-7 for s in starts) else clean
                self.assertEqual(expected, flash_codes(measured(look, fps=fps, phase=step / 4, size=(3, 3))))

    def test_three_per_second_is_the_reviewable_limit(self):
        for fps in (24, 30, 60, 120):
            with self.subTest(fps=fps):
                def look(at, label, x, y, subject, clean):
                    return (220 if (3 * (at - .5) + 1e-6) % 1 < .5 else 20,) * 3 if .5 <= at < 2.5 else clean
                self.assertEqual({"brief-flicker"}, flash_codes(measured(look, fps=fps, size=(4, 4))))

    def test_colour_strobes_and_partial_or_opposite_phase_flicker(self):
        white, dark = (220,) * 3, (20,) * 3

        def swap(a, b, area=lambda x, y: True, flip=lambda x, y: False):
            return lambda on, x, y: (a if on != flip(x, y) else b) if area(x, y) else None

        cases = {
            "red/green equal luma": (swap((255, 0, 0), (0, 75, 0)), {"strobing"}),
            "saturated red/blue": (swap((255, 0, 0), (0, 0, 255)), {"strobing"}),
            "saturated red on black": (swap((255, 0, 0), (0, 0, 0)), {"strobing"}),
            "blue on black": (swap((0, 0, 255), (0, 0, 0)), {"strobing"}),
            "magenta/green": (swap((255, 0, 255), (0, 102, 0)), {"strobing"}),
            "red/grey equal luma": (swap((255, 0, 0), (54, 54, 54)), {"strobing"}),
            "steady saturated red": (swap((255, 0, 0), (235, 0, 0)), set()),
            "one tenth of the frame": (swap(white, dark, lambda x, y: x < 1), set()),
            "three tenths": (swap(white, dark, lambda x, y: x < 3), {"partial-flicker"}),
            "half": (swap(white, dark, lambda x, y: x < 5), {"partial-flicker"}),
            "half, red/blue": (swap((255, 0, 0), (0, 0, 255), lambda x, y: x < 5), {"partial-flicker"}),
            "two fifths in opposite phase": (
                swap(white, dark, lambda x, y: x < 2 or x >= 8, lambda x, y: x < 5), {"partial-flicker"}),
            "whole frame in opposite halves": (swap(white, dark, flip=lambda x, y: x < 5), {"strobing"}),
        }
        for (name, (pick, expected)), (hz, fps) in product(cases.items(), ((4, 30), (10, 30), (10, 60))):
            with self.subTest(name=name, hz=hz, fps=fps):
                def look(at, label, x, y, subject, clean):
                    return (pick((hz * (at - .5) + .05) % 1 < .5, x, y) if .5 <= at < 2.5 else None) or clean
                report = measured(look, fps=fps)
                self.assertEqual(expected, flash_codes(report))

    def test_weapon_edge_contrast_separates_a_lit_weapon_from_a_buried_one(self):
        def smoke(x, y, scale=1):
            return tuple(max(0, min(255, round(90 + scale * (45 * math.sin(x * .7 + y * .3) + 30 * math.sin(y * .9 - x * .2)) + c)))
                         for c in (30, 12, 0))

        def bolt(x, y):
            return (250, 252, 255) if abs(x - 20 - 2 * (y % 3)) < 1 else None

        cases = {
            "flat fog near the weapon's own brightness": (True, lambda x, y, s, c: (118,) * 3),
            "bright flat fog": (True, lambda x, y, s, c: (230,) * 3),
            "weapon missing": (True, lambda x, y, s, c: (34, 40, 52)),
            "textured smoke": (True, lambda x, y, s, c: smoke(x, y)),
            "strong textured smoke": (True, lambda x, y, s, c: smoke(x, y, 1.4)),
            "fog with a bolt drawn over it": (True, lambda x, y, s, c: bolt(x, y) or (118,) * 3),
            "near-opaque white wash": (True, lambda x, y, s, c: tuple(round(v * .03 + 240 * .97) for v in c)),
            "FX-off": (False, lambda x, y, s, c: c),
            "lit by its own lightning": (False, lambda x, y, s, c: tuple(min(255, v + 80) for v in c) if s else c),
            "dark silhouette on a bright burst": (False, lambda x, y, s, c: (20, 24, 30) if s else (225, 230, 240)),
            "same brightness, different colour": (False, lambda x, y, s, c: (190, 40, 40) if s else (40, 82, 60)),
            "in front of textured smoke": (False, lambda x, y, s, c: c if s else smoke(x, y)),
            "thin haze": (False, lambda x, y, s, c: tuple(round(v * .4 + 118 * .6) for v in c)),
        }
        for name, (hidden, effect) in cases.items():
            with self.subTest(name=name):
                report = measured(lambda at, label, x, y, s, c: effect(x, y, s, c) if label == "contact" else c,
                                  fps=24, size=(48, 30))
                found = {f["where"]: f["value"] for f in report["flags"] if f["code"] == "subject-hidden"}
                self.assertEqual({"contact"} if hidden else set(), found.keys())
                value = report["beats"]["contact"]["subjectVisibility"]
                self.assertEqual(hidden, value < .25, value)
                self.assertAlmostEqual(1, report["beats"]["commitment"]["subjectVisibility"], places=3)
                if not hidden:
                    self.assertGreater(value, .5)

    def test_mostly_buried_weapon_is_reviewable_and_shows_its_visibility(self):
        def bury(at, label, x, y, subject, clean):
            if label == "contact":  # only the top quarter of the weapon clears the smoke
                return clean if y < 12 else (118,) * 3
            return tuple(min(255, v + 80) for v in clean) if label == "consequence" and subject else clean

        report = measured(bury, fps=24, size=(48, 30))
        found = {f["where"]: f for f in report["flags"] if f["code"].startswith("subject")}
        self.assertEqual({"contact": "subject-obscured", "consequence": "subject-obscured"},
                         {where: f["code"] for where, f in found.items()})
        self.assertLess(found["contact"]["visibility"], .6)
        self.assertGreater(found["consequence"]["visibility"], .9)

    def test_hidden_contact_cannot_be_waived_and_other_beats_need_their_own_reasons(self):
        self.assert_exit(0, self.make_brief())

        def wall(labels):
            return lambda at, phase, x, y, subject, steel, look: (118, 120, 124) if phase in labels else look

        def flags_at(report, code):
            return {f["where"] for f in load(report)["flags"] if f["code"] == code}

        frames = self.capture("contact-fog", effect=wall({"contact"}))
        _, report, _ = self.review(frames)
        self.assertEqual({"contact"}, flags_at(report, "subject-hidden"))
        visual = self.visual(report)
        reasons = {}
        for flag in load(report)["flags"]:
            reasons.setdefault(flag["code"], {})[flag["where"]] = f"Edge {len(reasons)} glows {flag['code']} beside the crater"
        self.assert_exit(1, self.review(frames, save(visual, {**load(visual), "acceptedFlags": reasons}))[0])
        reasons.pop("subject-hidden")
        self.assert_exit(1, self.review(frames, save(visual, {**load(visual), "acceptedFlags": reasons}))[0])
        self.assertEqual("pass", load(report)["visual"]["status"])

        frames = self.capture("two-beats", effect=wall({"consequence", "aftermath"}))
        _, report, _ = self.review(frames)
        self.assertEqual({"consequence", "aftermath"}, flags_at(report, "subject-hidden"))
        self.assertEqual({"subject-hidden"}, {f["code"] for f in load(report)["flags"]})
        visual = self.visual(report)
        sentence = "Dust covers the head while the floor breaks."
        each = {"consequence": sentence, "aftermath": "The last smoke bank still crosses the shaft."}
        for name, accepted, code in (
                ("one sentence", sentence, 1), ("one beat named", {"consequence": sentence}, 1),
                ("same sentence twice", {"consequence": sentence, "aftermath": f"At 1.28s {sentence}"}, 1),
                ("unmeasured beat", {**each, "contact": "The bright rim remains sharp."}, 1), ("each beat", each, 0)):
            with self.subTest(name=name):
                result = self.review(frames, save(visual, {**load(visual), "acceptedFlags": {"subject-hidden": accepted}}))[0]
                self.assert_exit(code, result)
        self.assertEqual({"subject-hidden": each}, load(report)["acceptedFlags"])
        self.assert_exit(0, self.cli("iterate.py", "init", self.tmp / "two.json", "--baseline", report,
                                     "--max-rounds", 1, "--weakness", ""))

    def test_brief_burst_passes_only_with_a_reason(self):
        self.assert_exit(0, self.make_brief())

        def triple(at, phase, x, y, subject, steel, look):
            return (205,) * 3 if any(s <= at < s + .05 for s in (.9, 1.0, 1.1)) else look

        frames = self.capture("triple", effect=triple)
        _, report, _ = self.review(frames)
        # The floor also flashes at contact, so that part of the frame flashes four times in a second.
        self.assertEqual({"brief-flicker", "partial-flicker"}, {f["code"] for f in load(report)["flags"]})
        visual = self.visual(report)
        self.assert_exit(1, self.review(frames, visual)[0])
        reason = {"brief-flicker": "Three lightning strokes, then the sky stays dark."}
        self.assert_exit(1, self.review(frames, save(visual, {**load(visual), "acceptedFlags": reason}))[0])
        reason["partial-flicker"] = "The lit floor joins the strokes once at the hit."
        self.assert_exit(0, self.review(frames, save(visual, {**load(visual), "acceptedFlags": reason}))[0])

    def test_clean_or_mask_cannot_reuse_any_beauty_frame(self):
        self.assert_exit(0, self.make_brief())
        frames = self.capture()
        source = load(frames)
        folder = frames.parent
        previous = source["frames"][-2]["beauty"]
        (folder / "link.png").symlink_to(previous)
        os.link(folder / previous, folder / "hard.png")
        for role, name in product(("clean", "subject"), (previous, "link.png", "hard.png")):
            with self.subTest(role=role, name=name):
                manifest = deepcopy(source)
                manifest["frames"][-1][role] = name
                result, _, _ = self.review(save(frames, manifest))
                self.assert_exit(2, result)
                self.assertIn("beauty", result.stderr)

    def test_24_fps_times_rounded_to_six_digits_are_accepted(self):
        self.assert_exit(0, self.make_brief())
        frames = self.capture(fps=24)
        manifest = load(frames)
        keyed = {b["sample"] for b in self.plan["beats"]} | {1.5}
        for row in manifest["frames"]:
            row["at"] = row["at"] if row["at"] in keyed else round(row["at"], 6)
        self.assertEqual("", self.review(save(frames, manifest))[0].stderr)

    def test_iteration_rejects_edited_measurements_and_recycled_captures(self):
        self.assert_exit(0, self.make_brief())
        reports = {}
        for name, shift, defect in (("base", 0, None), ("next", 6, None), ("white", 0, "white")):
            frames = self.capture(defect, shift=shift)
            _, report, _ = self.review(frames)
            visual = self.visual(report)
            if name != "white":
                save(visual, {**load(visual), "decision": "refine"})
            self.review(frames, visual)
            reports[name] = report

        def init(name, baseline):
            return self.cli("iterate.py", "init", self.tmp / name, "--baseline", baseline, "--max-rounds", 4,
                            "--weakness", "Contact is light")

        def append(name, after):
            return self.cli("iterate.py", "record", self.tmp / name, "--after", after, "--beat", "contact",
                            "--change", "Lower the pose", "--before-evidence", "Floating", "--after-evidence", "Lower",
                            "--choice", "revert", "--weakness", "Contact is light")

        forged = load(reports["white"])
        forged.update(flags=[], status="pass")
        for name, edit in (("flags", {}), ("value", {"contactContrastGain": .9})):
            with self.subTest(forged=name):
                result = init(f"{name}.json", save(self.tmp / f"forged-{name}.json", {**forged, **edit}))
                self.assert_exit(1, result)
                self.assertIn("measurement", result.stderr)
        self.assert_exit(0, init("rounds.json", reports["base"]))
        self.assert_exit(0, append("rounds.json", reports["next"]))
        hard = self.tmp / "hard-link.json"
        os.link(reports["next"], hard)
        for name, path in (("hard link", hard), ("copy", save(self.tmp / "copy.json", load(reports["next"])))):
            with self.subTest(recycled=name):
                self.assert_exit(1, append("rounds.json", path))
        self.assertEqual(1, len(load(self.tmp / "rounds.json")["rounds"]))

    def test_notes_need_content_beyond_filler_and_work_without_spaces(self):
        self.assert_exit(0, self.make_brief())
        frames = self.capture()
        _, report, _ = self.review(frames)
        visual = self.visual(report)
        valid = load(visual)
        chinese = dict(zip(BEATS, ("锤头轮廓在暗色手柄上方清晰可见", "握柄先动而锤面穿过画面中央", "下缘贴着被照亮的地面裂口",
                                   "碎石已经离开正面的斜边位置", "锤面干净并且镜头保持稳定")))
        vietnamese = dict(zip(BEATS, ("Đầu búa hiện rõ phía trên cán", "Tay cầm dẫn mặt búa qua giữa khung",
                                      "Cạnh dưới nằm sát nền sáng", "Đá vụn đã rời cạnh trước", "Mặt búa sạch và máy quay đứng yên")))
        cases = (
            ("filler", {**NOTES, "contact": "aaaa bbbb cccc"}, 1),
            ("one repeated word", {**NOTES, "contact": "good good good good"}, 1),
            ("only the beat name changes", {b: f"{b} looks good here" for b in BEATS}, 1),
            ("only the time changes", {b: f"At {i}.5s the weapon looks good" for i, b in enumerate(BEATS)}, 1),
            ("repeated character", {**NOTES, "contact": "锤" * 12}, 1),
            ("too short without spaces", {**NOTES, "contact": "锤头清楚"}, 1),
            ("chinese", chinese, 0), ("vietnamese", vietnamese, 0))
        for name, notes, code in cases:
            with self.subTest(name=name):
                self.assert_exit(code, self.review(frames, save(visual, {**valid, "beats": notes}))[0])

    def test_visual_record_problems_are_named(self):
        self.assert_exit(0, self.make_brief())
        frames = self.capture()
        _, report, _ = self.review(frames)
        visual = self.visual(report)
        valid = load(visual)
        valid.pop("acceptedFlags", None)
        for change, message in (({"acceptedFlag": {}}, "unknown field(s): acceptedFlag"),
                                ({"beats": {**NOTES, "contact": "x"}}, "contact"),
                                ({"acceptedFlags": {"strobing": "Three natural strokes and calm"}}, "strobing")):
            with self.subTest(change=change):
                result, _, _ = self.review(frames, save(visual, {**valid, **change}))
                self.assert_exit(1, result)
                self.assertIn(message, result.stdout + result.stderr)
                self.assertEqual("incomplete", load(report)["visual"]["status"])

    def test_plan_stagger_ignores_free_cues_and_counts_effects_live_at_contact(self):
        self.assert_exit(0, self.make_brief())
        free = {tier: {} for tier in self.plan["budgets"]}

        def cue(plan, name):
            return next(row for row in plan["cues"] if row["id"] == name)

        def pileup(plan):
            for row in plan["cues"]:
                if row["at"] >= .6:
                    row["at"] = .6

        def padded_pileup(plan):
            pileup(plan)
            plan["cues"].append({"id": "pad", "at": 1.3, "module": "camera-fx", "anchor": "ground", "params": {}, "cost": free})

        def charged_pileup(plan):
            pileup(plan)
            cue(plan, "charge")["params"]["duration"] = .6

        def early_bolt(plan):
            cue(plan, "branch").update(at=.57)
            plan["cues"].remove(cue(plan, "dust"))

        def spent_bolt(plan):
            cue(plan, "branch").update(at=.5, params={"duration": .1})

        def rounded(plan):
            plan["beats"][2].update(sample=.61)
            plan["beats"][3].update(at=.6333)
            cue(plan, "fracture").update(at=.6333)
            plan["cues"].remove(cue(plan, "dust"))
            plan["hitStop"]["duration"] = .0333

        for case, change, message in (("free cue after a pileup", padded_pileup, "all-at-once"),
                                      ("charge spanning a pileup", charged_pileup, "all-at-once"),
                                      ("bolt over before contact", spent_bolt, "weak-finisher"),
                                      ("bolt one frame early, live at contact", early_bolt, None),
                                      ("times rounded to four digits", rounded, None)):
            with self.subTest(case=case):
                plan = deepcopy(self.plan)
                change(plan)
                result = self.plan_cli("validate", save(self.tmp / "plan.json", plan))
                self.assert_exit(1 if message else 0, result)
                self.assertIn(message or "", result.stderr)

    def test_document_lists_every_flag_and_whether_it_can_be_accepted(self):
        import re
        from forge.vfx import review

        document = (ROOT / "docs" / "vfx-director.md").read_text(encoding="utf-8")
        rows = dict(re.findall(r"(?m)^\| `([a-z-]+)` \| .* \| ([^|]+) \|$", document))
        source = Path(review.__file__).read_text(encoding="utf-8")
        self.assertEqual(set(re.findall(r'(?:flag\(|yield )"([a-z-]+)"', source)), rows.keys())
        self.assertEqual(review.REVIEWABLE_FLAGS, {code for code, answer in rows.items() if answer != "No"})
        self.assertFalse(review.reviewable({"code": "subject-hidden", "where": "contact"}))

    def test_documented_hammer_inputs_form_one_valid_workflow(self):
        import re

        document = (ROOT / "docs" / "vfx-director.md").read_text(encoding="utf-8")

        def example(name):
            match = re.search(rf"(?m)^`{re.escape(name)}`:\n\n```json\n(.*?)\n```", document, re.S | re.M)
            self.assertIsNotNone(match, name)
            return json.loads(match.group(1))

        self.spec = save(self.spec, example("object-sculpt-spec.json"))
        self.assert_exit(0, self.make_brief("--evidence", save(self.evidence, example("observations.json"))))
        self.plan = example("draft.json")
        out = self.tmp / "vfx-plan.json"
        self.assert_exit(0, self.plan_cli("create", save(self.tmp / "draft.json", self.plan), "--out", out))
        # Run the documented manifest and visual record against generated images at those exact times.
        captures = self.capture()
        source = {row["at"]: row for row in load(captures)["frames"]}
        example_frames = example("frames.json")
        for row in example_frames["frames"]:
            for key in ("beauty", "clean", "subject"):
                if key in row:
                    (captures.parent / row[key]).write_bytes((captures.parent / source[row["at"]][key]).read_bytes())
        frames = save(captures, example_frames)
        result, report, _ = self.review(frames)
        self.assert_exit(1, result)
        record = example("visual.json")
        record["captureSha256"] = load(report)["captureSha256"]
        self.assert_exit(0, self.review(frames, save(self.tmp / "visual.json", record))[0])


if __name__ == "__main__":
    unittest.main()
