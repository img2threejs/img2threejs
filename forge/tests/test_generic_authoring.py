"""Replay the real procedural checklist through creation of an editable spec skeleton."""

from __future__ import annotations

import json
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from forge._shared.workflow_state import mark_steps, new_state, status_payload
from forge.tests.test_domain_spec_contract import artifact
from forge.tests.test_reference_admission import _centered_block, write_rgb_png

ROOT = Path(__file__).resolve().parents[2]
AUTHORING_STEP = "spec-authoring"
SPEC_SCRIPT = "forge/stage2_spec/new_sculpt_spec.py"
LEGACY_GENERIC_COMMAND = (
    f'python3 {SPEC_SCRIPT} "<name>" --image {{reference}} --assessment assessment.json'
    " --augmentation spec-augmentation.json --domain generic --out object-sculpt-spec.json"
)


class GenericAuthoring(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        base = Path(scratch.name).resolve()
        home = base / "home"
        home.mkdir()
        self.img2_home = home / "img2"
        self.env = {"HOME": str(home), "IMG2_HOME": str(self.img2_home), "PYTHONUTF8": "1"}
        self.work = base / "authoring thử"
        self.work.mkdir()
        self.reference = self.work / "red block.png"
        write_rgb_png(self.reference, 200, 200, _centered_block(50, 50, 150, 150))
        self.name = "Red block thử"
        self.state_file = self.work / ".img2threejs/state.json"
        self.spec = self.work / "object-sculpt-spec.json"
        self.augmentation = self.work / "spec-augmentation.json"

    def run_cli(self, script, *args, exit_code=0):
        result = subprocess.run(
            [sys.executable, "-B", ROOT / script, *args], cwd=self.work, env=self.env,
            text=True, encoding="utf-8", capture_output=True, timeout=20,
        )
        self.assertEqual(result.returncode, exit_code, f"{result.args!r}\n{result.stdout}{result.stderr}")
        return result

    def read_json(self, name):
        return json.loads((self.work / name).read_text(encoding="utf-8"))

    def write_json(self, name, value):
        (self.work / name).write_text(json.dumps(value, ensure_ascii=False) + "\n", encoding="utf-8")

    def init(self, profile, *, state_file=None):
        profile_args = () if profile is None else ("--profile", f"procedural-{profile}")
        self.run_cli("forge/state.py", "init", *profile_args, "--state", state_file or self.state_file,
                     "--reference", self.reference, "--spec", self.spec.name,
                     "--max-per-pass", "2", "--max-total", "4")

    def mark(self, step, evidence):
        self.run_cli("forge/state.py", "mark", step, "--evidence", evidence)

    def prepare_assessment(self, profile="generic", *, finish_setup=True):
        self.init(profile)
        self.mark("image-analysis", "Centered red block on a white background")
        self.mark("reference-suitability", "Conditional: the silhouette is clear; depth is unknown")
        self.run_cli("forge/stage1_intake/check_reference_admission.py", self.reference,
                     "--out", "admission.json", "--probe-out", "probe.json")
        self.mark("reference-admission", "admission.json")
        search = self.run_cli("forge/stage1_intake/search_specs.py", "occlusion", "--json")
        (self.work / "search.json").write_text(search.stdout, encoding="utf-8")
        self.mark("local-spec-search", "search.json")
        self.run_cli("forge/stage2_spec/new_pre_spec_assessment.py", self.name, "--image", self.reference,
                     "--domain", profile or "generic", "--complexity", "simple", "--out", "assessment.json")
        assessment = self.read_json("assessment.json")
        assessment["preSpecAssessment"]["objectClass"].update(primaryDomain="object", primaryType="block")
        self.write_json("assessment.json", assessment)
        self.mark("pre-spec-assessment", "assessment.json")
        self.run_cli("forge/stage1_intake/build_detail_inventory.py", self.reference,
                     "--mode", "grid-3x3", "--out-dir", "detail-inventory", "--out", "di.json")
        self.mark("detail-inventory", "di.json")
        if finish_setup:
            self.skip_projection()
        return assessment

    def skip_projection(self, *, exit_code=0):
        return self.run_cli("forge/state.py", "mark", "projection-route", "--status", "skipped",
                            "--reason", "The synthetic block has a uniform color and no surface pattern",
                            exit_code=exit_code)

    def save_legacy_row(self, command=LEGACY_GENERIC_COMMAND, **fields):
        state = self.read_json(self.state_file)
        row = next(row for row in state["checklist"] if row["id"] == AUTHORING_STEP)
        row["command"] = command
        state.update(fields)
        self.write_json(self.state_file, state)

    def displayed_authoring_command(self):
        saved = self.state_file.read_bytes()
        status = json.loads(self.run_cli("forge/state.py", "status", "--json").stdout)
        self.assertEqual(status["currentStep"], AUTHORING_STEP)
        self.assertEqual(status["status"], "active")
        self.assertEqual(status["loop"], {"passCount": 0, "maxPerPass": 2, "totalCount": 0, "maxTotal": 4})
        command = status["nextCommand"]
        for script, args in (("forge/state.py", ("status",)), ("forge/next.py", ())):
            with self.subTest(script=script):
                result = self.run_cli(script, *args, "--state", self.state_file)
                self.assertIn(f"next command: {command}", result.stdout.splitlines())
        self.assertEqual(self.state_file.read_bytes(), saved, "reporting must not rewrite pre-spec state")
        return command

    def author(self, command, *, exit_code=0):
        argv = shlex.split(command)
        self.assertEqual(argv[:3], ["python3", SPEC_SCRIPT, "<name>"])
        return self.run_cli(SPEC_SCRIPT, self.name, *argv[3:], exit_code=exit_code)

    def publish_testdomain_augmentation(self):
        self.write_json(self.augmentation, artifact(specSections={"fixtureSection": {"part": "test-block"}}))

    def assert_authors_generic_spec(self, assessment):
        before = self.augmentation.read_bytes() if self.augmentation.exists() else None
        self.author(self.displayed_authoring_command())
        spec = self.read_json(self.spec)
        self.assertIsNone(spec.get("specAugmentation"), "generic must not pull unrelated augmentation")
        self.assertIsNone(spec.get("fixtureSection"))
        self.assertEqual(spec["targetName"], self.name)
        self.assertEqual(spec["sourceImage"], str(self.reference))
        self.assertEqual(spec["preSpecAssessment"]["objectClass"], assessment["preSpecAssessment"]["objectClass"])
        self.assertEqual(spec["localSpecSearch"], assessment["localSpecSearch"])
        if before is None:
            self.assertFalse(self.augmentation.exists())
        else:
            self.assertEqual(self.augmentation.read_bytes(), before)
        self.mark(AUTHORING_STEP, self.spec.name)
        status = json.loads(self.run_cli("forge/state.py", "status", "--json").stdout)
        self.assertEqual(status["currentStep"], "material-evidence")

    def test_plain_and_explicit_init_keep_the_legacy_authoring_row(self):
        plain = self.work / "plain.json"
        self.init(None, state_file=plain)
        self.init("generic")
        self.assertEqual(plain.read_bytes(), self.state_file.read_bytes())
        state = self.read_json(plain)
        self.assertEqual((state["profile"], state["currentStep"]), ("generic", "image-analysis"))
        row = next(row for row in state["checklist"] if row["id"] == AUTHORING_STEP)
        self.assertEqual(row["command"], LEGACY_GENERIC_COMMAND)

    def test_plain_generic_authors_after_a_real_setup_transition(self):
        self.assert_authors_generic_spec(self.prepare_assessment(None))

    def test_interrupted_setup_only_rewrites_the_stock_row_on_a_successful_transition(self):
        assessment = self.prepare_assessment(finish_setup=False)
        self.save_legacy_row()
        saved = self.state_file.read_bytes()
        status = json.loads(self.run_cli("forge/state.py", "status", "--json").stdout)
        self.assertEqual(status["currentStep"], "projection-route")
        self.assertIn("step=projection-route", self.run_cli("forge/next.py", "--state", self.state_file).stdout)
        rejected = self.run_cli("forge/state.py", "mark", "projection-route", AUTHORING_STEP,
                                "detail-inventory", "--evidence", "assessment.json", exit_code=2)
        self.assertIn("expected material-evidence, received detail-inventory", rejected.stderr)
        self.assertEqual(self.state_file.read_bytes(), saved)

        self.run_cli("forge/state.py", "mark", AUTHORING_STEP, "--status", "pending")
        before = self.read_json(self.state_file)
        row = next(row for row in before["checklist"] if row["id"] == AUTHORING_STEP)
        self.assertEqual(row["command"], LEGACY_GENERIC_COMMAND)
        self.skip_projection()
        before["currentStep"] = AUTHORING_STEP
        projection = next(row for row in before["checklist"] if row["id"] == "projection-route")
        projection.update(status="skipped", reason="The synthetic block has a uniform color and no surface pattern")
        row["command"] = LEGACY_GENERIC_COMMAND.replace(" --augmentation spec-augmentation.json --domain generic", "")
        self.assertEqual(self.state_file.read_bytes(), (json.dumps(before, indent=2, ensure_ascii=False) + "\n").encode())
        self.assert_authors_generic_spec(assessment)

    def test_near_match_rows_keep_their_commands_after_a_mark(self):
        custom = LEGACY_GENERIC_COMMAND.replace("spec-augmentation.json", "custom-augmentation.json")
        cases = (
            ("custom command", "generic", {}, {"command": custom}),
            ("other step id", "generic", {}, {"id": "custom-authoring"}),
            ("other scope", "generic", {}, {"scope": "pass"}),
            ("route decision", "generic", {"routeDecision": {}}, {}),
            ("route child", "generic", {"routeChild": None}, {}),
            ("other profile", "character", {}, {}),
        )
        for label, profile, fields, row_fields in cases:
            with self.subTest(label=label):
                state = new_state(str(self.reference), profile=profile)
                state.update(fields)
                row = next(row for row in state["checklist"] if row["id"] == AUTHORING_STEP)
                row["command"] = LEGACY_GENERIC_COMMAND
                row.update(row_fields)
                command = row["command"]
                setup = [entry for entry in state["checklist"] if entry["scope"] == "setup"]
                preceding = setup[:setup.index(row)] if row["scope"] == "setup" else setup
                mark_steps(state, [entry["id"] for entry in preceding], status="done", evidence=["setup.json"])
                self.assertEqual(state["currentStep"], row["id"])
                self.assertEqual(row["command"], command)
                self.assertEqual(status_payload(state)["nextCommand"],
                                 command.format(reference=shlex.quote(str(self.reference))))

    def test_routed_and_stopped_marks_leave_legacy_state_bytes_intact(self):
        self.prepare_assessment(finish_setup=False)
        for fields, exit_code, message in (
            ({"routeDecision": {}}, 3, "routing-only"),
            ({"routeChild": None}, 3, "routing-only"),
            ({"status": "stopped", "currentStep": "stopped", "stopReason": "request-input"}, 2, "hard-stopped"),
        ):
            with self.subTest(fields=fields):
                original = self.state_file.read_bytes()
                self.save_legacy_row(**fields)
                saved = self.state_file.read_bytes()
                result = self.skip_projection(exit_code=exit_code)
                self.assertIn(message, result.stdout + result.stderr)
                self.assertEqual(self.state_file.read_bytes(), saved)
                self.state_file.write_bytes(original)

    def test_fresh_generic_authors_without_an_augmentation(self):
        self.assert_authors_generic_spec(self.prepare_assessment())
        state = self.read_json(self.state_file)
        row = next(row for row in state["checklist"] if row["id"] == AUTHORING_STEP)
        self.assertNotIn("--augmentation", shlex.split(row["command"]),
                         "fresh state must not rely on the legacy presentation rule")

    def test_fresh_generic_ignores_unrelated_augmentation(self):
        assessment = self.prepare_assessment()
        self.publish_testdomain_augmentation()
        self.assert_authors_generic_spec(assessment)

    def test_legacy_generic_authors_without_an_augmentation(self):
        assessment = self.prepare_assessment()
        self.save_legacy_row()
        self.assert_authors_generic_spec(assessment)

    def test_legacy_generic_ignores_unrelated_augmentation(self):
        assessment = self.prepare_assessment()
        self.save_legacy_row()
        self.publish_testdomain_augmentation()
        self.assert_authors_generic_spec(assessment)

    def test_custom_legacy_authoring_row_is_not_rewritten(self):
        self.prepare_assessment()
        custom = LEGACY_GENERIC_COMMAND.replace("spec-augmentation.json", "custom-augmentation.json")
        self.save_legacy_row(custom)
        self.assertEqual(self.displayed_authoring_command(), custom.format(reference=shlex.quote(str(self.reference))))

    def test_stopped_legacy_state_never_suggests_authoring(self):
        self.prepare_assessment()
        self.save_legacy_row(status="stopped", currentStep="stopped", stopReason="request-input")
        saved = self.state_file.read_bytes()
        state = json.loads(self.run_cli("forge/state.py", "status", "--json", exit_code=3).stdout)
        self.assertIsNone(state["nextCommand"])
        result = self.run_cli("forge/next.py", "--state", self.state_file, exit_code=3)
        self.assertIn("STOP: request-input", result.stdout.splitlines())
        self.assertNotIn("next command:", result.stdout)
        self.assertEqual(self.state_file.read_bytes(), saved)
        self.assertFalse(self.spec.exists())

    def test_installed_domain_still_requires_and_applies_its_artifact(self):
        # Install the existing public augmentation contract's testdomain in the isolated registry.
        plugin = self.img2_home / "plugins" / "fixture-plugin"
        plugin.mkdir(parents=True)
        self.write_json(plugin / "domain.json", {"id": "testdomain"})
        registry = self.img2_home / "plugins.json"
        self.write_json(registry, {"version": 1, "plugins": [{"id": "fixture-plugin"}]})
        self.prepare_assessment("testdomain")
        command = self.displayed_authoring_command()
        self.assertEqual(shlex.split(command)[5:], [
            "--assessment", "assessment.json", "--augmentation", self.augmentation.name,
            "--domain", "testdomain", "--out", self.spec.name,
        ])
        error = self.author(command, exit_code=2)
        self.assertIn("--domain testdomain is resolved but the augmentation artifact", error.stderr)
        self.assertFalse(self.spec.exists(), "a missing domain recipe cannot fall back to a skeleton")
        self.publish_testdomain_augmentation()
        self.author(command)
        spec = self.read_json(self.spec)
        self.assertEqual(spec["fixtureSection"], {"part": "test-block"})
        self.assertEqual(spec["preSpecAssessment"]["objectClass"]["domain"], "testdomain")
        self.assertEqual(spec["specAugmentation"]["provider"], "testdomain")

        # A saved non-generic profile is not a generic job even with the precise old generic row.
        self.spec.unlink()
        self.save_legacy_row()
        self.assertEqual(self.displayed_authoring_command(),
                         LEGACY_GENERIC_COMMAND.format(reference=shlex.quote(str(self.reference))))
        registry.unlink()
        saved = self.state_file.read_bytes()
        for script, args in (("forge/state.py", ("status", "--json")), ("forge/next.py", ())):
            with self.subTest(script=script):
                error = self.run_cli(script, *args, "--state", self.state_file, exit_code=2)
                self.assertIn("no installed provider serves profile 'testdomain'", error.stderr)
        self.assertEqual(self.state_file.read_bytes(), saved)
        self.assertFalse(self.spec.exists())
