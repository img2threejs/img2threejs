"""Offline CLI acceptance, with independent synthetic capture controls."""
from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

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

    def capture(self, defect=None, shift=0, width=40, height=24):
        folder = self.tmp / (defect or f"clean-{shift}")
        folder.mkdir(exist_ok=True)
        keys = {beat["sample"]: beat["id"] for beat in self.plan["beats"]}
        keys[self.plan["duration"]] = "end"
        cadence = {round(n / 30, 8) for n in range(46)}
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

    def review(self, frames, visual=None):
        plan = save(self.tmp / "vfx-plan.json", self.plan)
        report = frames.parent / "report.json"
        sheet = frames.parent / "contact.png"
        args = [plan, "--frames", frames, "--out", report, "--sheet", sheet, "--brief", self.brief,
                "--catalogue", FIXTURES / "catalogue.json"]
        if visual is not None:
            args += ["--visual-review", visual]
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


if __name__ == "__main__":
    unittest.main()
