"""Offline CLI acceptance, with independent synthetic capture controls."""
from copy import deepcopy
import io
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
                    elif defect == "strobe" and 0.70 <= at <= 0.88:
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
                    "beats": {name: f"Synthetic pixels for {name}; test record, not a production review." for name in BEATS}})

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
            "ramp": (True, lambda t: round(20 + 200 * (1 - abs(2 * (((t - .8) * 7.5) % 1) - 1)))),
            "sine": (True, lambda t: round(120 - 100 * math.cos(2 * math.pi * 5 * (t - .8)))),
            "double": (False, lambda t: 225 if t < .866 or .933 <= t < 1 else 40),
            "single": (False, lambda t: 230 if t < .866 else 40),
            "dark": (False, lambda t: 28 + (5 if t < 1 else 0)),
            "local": (False, lambda t: 220 if int(round(t * 30)) % 2 else 20),
        }
        for fps in (30, 60):
            for name, (full_strobe, level) in cases.items():
                with self.subTest(fps=fps, effect=name):
                    def effect(at, phase, x, y, subject, steel, look):
                        if phase == "end" or (name == "local" and x >= 14):
                            return look
                        baseline = level(.8) if name in ("ramp", "sine") else 40
                        return (level(at) if .8 <= at < 1.4 else baseline,) * 3
                    frames = self.capture(f"{name}-{fps}", fps=fps, effect=effect)
                    result, report, _ = self.review(frames)
                    self.assert_exit(1, result)
                    hard = {"strobing", "clipped-white", "black-frame", "end-residue"}
                    self.assertEqual({"strobing"} if full_strobe else set(),
                                     hard & {f["code"] for f in load(report)["flags"]})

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
