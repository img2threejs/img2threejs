"""Replay the real procedural checklist through creation of an editable spec skeleton."""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from forge._shared.workflow_state import mark_steps, new_state, status_payload
from forge.tests.test_domain_spec_contract import artifact
from forge.tests.test_reference_admission import _centered_block, write_rgb_png

ROOT = Path(__file__).resolve().parents[2]
AUTHORING_STEP = "spec-authoring"
ASSESSMENT_STEP = "pre-spec-assessment"
SPEC_SCRIPT = "forge/stage2_spec/new_sculpt_spec.py"
ASSESSMENT_SCRIPT = "forge/stage2_spec/new_pre_spec_assessment.py"
LEGACY_GENERIC_COMMAND = (
    f'python3 {SPEC_SCRIPT} "<name>" --image {{reference}} --assessment assessment.json'
    " --augmentation spec-augmentation.json --domain generic --out object-sculpt-spec.json"
)
ASSESSMENT_COMMAND = (
    f'python3 {ASSESSMENT_SCRIPT} "<name>" --image {{reference}} --domain {{domain}} --out assessment.json'
)
# The procedural scripts resolve their project root, and with it the spec-search cache, from their
# own location. Every run executes a disposable copy of just these parts, never the source checkout.
PACKAGE_PARTS = ("forge/_shared", "forge/stage1_intake", "forge/stage2_spec", "forge/stage3_build",
                 "forge/state.py", "forge/next.py", "docs/specs/vocabulary")
SEARCH_CACHE = Path(".cache/spec-search")
GAUGE_COLLECTION = "gauge_parts"
# Registered ids a parser would read as an option: a long-option collision, help, an apostrophe,
# braces and whitespace, an equals sign, and the bare end-of-options marker.
OPTION_LOOKING_IDS = ("-dial", "--out", "--help", "-gauge's {dial}  part", "-scale=2", "--")


def domain_words(domain_id):
    """The argv a setup row carries for `domain_id`; an option-looking id is bound to its flag."""
    return [f"--domain={domain_id}"] if domain_id.startswith("-") else ["--domain", domain_id]


def copy_package(source, target):
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    for part in PACKAGE_PARTS:
        if (source / part).is_dir():
            shutil.copytree(source / part, target / part, ignore=ignore)
        else:
            (target / part).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source / part, target / part)


def tree_bytes(root):
    """Every path under `root` with its bytes (None for a directory); empty when `root` is absent."""
    paths = sorted(root.rglob("*")) if root.is_dir() else []
    return {path.relative_to(root).as_posix(): None if path.is_dir() else path.read_bytes() for path in paths}


def set_tree_writable(root, writable):
    for path in [root, *root.rglob("*")]:
        path.chmod((0o755 if path.is_dir() else 0o644) if writable else (0o555 if path.is_dir() else 0o444))


def isolated_env(base):
    home = base / "home"
    home.mkdir()
    return {"HOME": str(home), "IMG2_HOME": str(home / "img2"), "PYTHONUTF8": "1"}


class GenericAuthoring(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # A cold stand-in installation indexes core_3d into its own root once; each test copies it.
        scratch = tempfile.TemporaryDirectory()
        cls.addClassCleanup(scratch.cleanup)
        base = Path(scratch.name).resolve()
        cls.installed = base / "installed"
        copy_package(ROOT, cls.installed)
        subprocess.run([sys.executable, "-B", cls.installed / "forge/stage1_intake/search_specs.py", "occlusion"],
                       cwd=base, env=isolated_env(base), capture_output=True, check=True, timeout=60)
        cls.warm_cache = tree_bytes(cls.installed / SEARCH_CACHE)

    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        base = Path(scratch.name).resolve()
        self.root = base / "install"
        shutil.copytree(self.installed, self.root)
        self.env = isolated_env(base)
        self.img2_home = Path(self.env["IMG2_HOME"])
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
            [sys.executable, "-B", self.root / script, *args], cwd=self.work, env=self.env,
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

    def prepare_assessment(self, profile="generic", *, finish_setup=True, displayed=False):
        self.init(profile)
        self.mark("image-analysis", "Centered red block on a white background")
        self.mark("reference-suitability", "Conditional: the silhouette is clear; depth is unknown")
        self.run_cli("forge/stage1_intake/check_reference_admission.py", self.reference,
                     "--out", "admission.json", "--probe-out", "probe.json")
        self.mark("reference-admission", "admission.json")
        search = self.run_cli("forge/stage1_intake/search_specs.py", "occlusion", "--json")
        (self.work / "search.json").write_text(search.stdout, encoding="utf-8")
        self.mark("local-spec-search", "search.json")
        if displayed:
            self.run_displayed(self.displayed_command(ASSESSMENT_STEP), ASSESSMENT_SCRIPT)
        else:
            self.run_cli(ASSESSMENT_SCRIPT, self.name, "--image", self.reference,
                         *domain_words(profile or "generic"), "--complexity", "simple", "--out", "assessment.json")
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
        # A legacy row comes from a state written before integrity records existed (#175).
        state.pop("integrity", None)
        self.write_json(self.state_file, state)

    def displayed_command(self, step=AUTHORING_STEP):
        saved = self.state_file.read_bytes()
        status = json.loads(self.run_cli("forge/state.py", "status", "--json").stdout)
        self.assertEqual(status["currentStep"], step)
        self.assertEqual(status["status"], "active")
        self.assertEqual(status["loop"], {"passCount": 0, "maxPerPass": 2, "totalCount": 0, "maxTotal": 4})
        command = status["nextCommand"]
        for script, args in (("forge/state.py", ("status",)), ("forge/next.py", ())):
            with self.subTest(script=script):
                result = self.run_cli(script, *args, "--state", self.state_file)
                self.assertIn(f"next command: {command}", result.stdout.splitlines())
        self.assertEqual(self.state_file.read_bytes(), saved, "reporting must not rewrite pre-spec state")
        return command

    def parse_command(self, command):
        try:
            return shlex.split(command)
        except ValueError as exc:
            self.fail(f"displayed command is not one shell line: {command!r} ({exc})")

    def run_displayed(self, command, script, *, exit_code=0):
        # Parsed into argv and run without a shell: only the "<name>" placeholder is substituted.
        argv = self.parse_command(command)
        self.assertEqual(argv[:3], ["python3", script, "<name>"])
        return self.run_cli(script, self.name, *argv[3:], exit_code=exit_code)

    def author(self, command, *, exit_code=0):
        return self.run_displayed(command, SPEC_SCRIPT, exit_code=exit_code)

    def install_domain(self, domain_id, *, collection=None):
        plugin = self.img2_home / "plugins" / "fixture-plugin"
        plugin.mkdir(parents=True)
        declaration = {"id": domain_id, **({"specCollection": collection} if collection else {})}
        self.write_json(plugin / "domain.json", declaration)
        if collection:
            record = {
                "record_id": "fixture.gauge.bezel", "collection": collection, "domain": "fixture", "kind": "method",
                "entity": "gauge bezel", "title": "Gauge bezel ring", "aliases": ["bezel"],
                "content": "Fit the bezel as a ring before the dial face.", "constraints": [], "measurements": [],
                "source_refs": [{"path": "records.jsonl"}], "evidence_refs": [],
                "observation_status": "unverified", "confidence": 0,
                "assumptions": ["Synthetic fixture card; not object evidence."],
            }
            (plugin / "records.jsonl").write_text(json.dumps(record) + "\n", encoding="utf-8")
            self.write_json(plugin / "spec_search_profile.json", {"collections": {collection: {
                "source_roots": [], "optional_source_roots": [], "distilled_records": ["records.jsonl"],
                "documentation": "records.jsonl", "cache": f"{SEARCH_CACHE.as_posix()}/{collection}.json"}}})
        registry = self.img2_home / "plugins.json"
        self.write_json(registry, {"version": 1, "plugins": [{"id": "fixture-plugin"}]})
        return registry

    def assert_selected_domain_round_trips(self, domain_id, *, displayed=True):
        self.install_domain(domain_id, collection=GAUGE_COLLECTION)
        assessment = self.prepare_assessment(domain_id, displayed=displayed)
        self.assertEqual(self.read_json(self.state_file)["profile"], domain_id)
        search = assessment["localSpecSearch"]
        self.assertEqual((search["collection"], search["index"]["status"]), (GAUGE_COLLECTION, "rebuilt"),
                         "the assessment must search the selected domain's own collection")
        self.assertTrue((self.root / SEARCH_CACHE / f"{GAUGE_COLLECTION}.json").is_file())
        command = self.displayed_command()
        error = self.author(command, exit_code=2)
        self.assertIn(f"--domain {domain_id} is resolved but the augmentation artifact", error.stderr)
        self.assertFalse(self.spec.exists())
        self.write_json(self.augmentation, {"kind": "spec-augmentation-v1",
                                            "provenance": {"provider": domain_id, "version": "1.0.0"},
                                            "specSections": {"fixtureSection": {"part": "bezel"}}})
        self.author(command)
        spec = self.read_json(self.spec)
        self.assertEqual(spec["preSpecAssessment"]["objectClass"]["domain"], domain_id)
        self.assertEqual(spec["fixtureSection"], {"part": "bezel"})
        self.assertEqual(spec["specAugmentation"]["provider"], domain_id)
        self.assertEqual(self.parse_command(command)[5:], [
            "--assessment", "assessment.json", "--augmentation", self.augmentation.name,
            *domain_words(domain_id), "--out", self.spec.name,
        ])

    def publish_testdomain_augmentation(self):
        self.write_json(self.augmentation, artifact(specSections={"fixtureSection": {"part": "test-block"}}))

    def assert_authors_generic_spec(self, assessment):
        before = self.augmentation.read_bytes() if self.augmentation.exists() else None
        self.author(self.displayed_command())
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
        after = self.read_json(self.state_file)
        # Each save chains a new integrity record (#175); compare everything else.
        self.assertEqual(after.pop("integrity")["seq"], before.pop("integrity")["seq"] + 1)
        self.assertEqual(after, before)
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
        self.assertEqual(self.displayed_command(), custom.format(reference=shlex.quote(str(self.reference))))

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
        command = self.displayed_command()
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
        self.assertEqual(self.displayed_command(),
                         LEGACY_GENERIC_COMMAND.format(reference=shlex.quote(str(self.reference))))
        registry.unlink()
        saved = self.state_file.read_bytes()
        for script, args in (("forge/state.py", ("status", "--json")), ("forge/next.py", ())):
            with self.subTest(script=script):
                error = self.run_cli(script, *args, "--state", self.state_file, exit_code=2)
                self.assertIn("no installed provider serves profile 'testdomain'", error.stderr)
        self.assertEqual(self.state_file.read_bytes(), saved)
        self.assertFalse(self.spec.exists())

    def test_padded_domain_reaches_assessment_and_authoring_intact(self):
        self.assert_selected_domain_round_trips(" gauge-part ")

    def test_domain_with_an_apostrophe_and_spaces_reaches_assessment_and_authoring_intact(self):
        self.assert_selected_domain_round_trips(" gauge's  part ")

    def test_a_dash_led_domain_reaches_assessment_and_authoring_intact(self):
        self.assert_selected_domain_round_trips("-dial")

    def test_the_authoring_row_binds_a_dash_led_domain_after_a_bound_assessment(self):
        # The assessment runs on the bound control spelling; only the displayed authoring row is replayed.
        self.assert_selected_domain_round_trips("-dial", displayed=False)

    def test_a_domain_named_like_the_out_option_reaches_assessment_and_authoring_intact(self):
        self.assert_selected_domain_round_trips("--out")

    def test_a_domain_named_like_the_help_option_reaches_assessment_and_authoring_intact(self):
        self.assert_selected_domain_round_trips("--help")

    def test_a_dash_led_domain_with_quote_braces_and_spaces_reaches_assessment_and_authoring_intact(self):
        self.assert_selected_domain_round_trips("-gauge's {dial}  part")

    def test_a_dash_led_domain_with_an_equals_sign_reaches_assessment_and_authoring_intact(self):
        self.assert_selected_domain_round_trips("-scale=2")

    def test_the_two_dash_domain_reaches_assessment_and_authoring_intact(self):
        self.assert_selected_domain_round_trips("--")

    def test_both_tools_bind_a_dash_led_id_given_with_equals(self):
        # The control: `--domain=-dial` already binds in both tools, while some argparse releases
        # hand `--domain=--` back as [] instead of the literal two-dash id.
        for domain_id in ("-dial", "--"):
            with self.subTest(domain=domain_id):
                shutil.rmtree(self.img2_home, ignore_errors=True)
                (self.work / "assessment.json").unlink(missing_ok=True)
                self.install_domain(domain_id, collection=GAUGE_COLLECTION)
                bound = f"--domain={domain_id}"
                self.run_cli(ASSESSMENT_SCRIPT, self.name, "--complexity", "simple", bound, "--out", "assessment.json")
                self.assertEqual(self.read_json("assessment.json")["localSpecSearch"]["collection"], GAUGE_COLLECTION)
                error = self.run_cli(SPEC_SCRIPT, self.name, "--augmentation", self.augmentation.name, bound,
                                     "--out", self.spec.name, exit_code=2)
                self.assertIn(f"--domain {domain_id} is resolved but the augmentation artifact", error.stderr)
                self.assertFalse(self.spec.exists())

    def test_both_tools_refuse_a_missing_domain_and_keep_ordinary_and_omitted_selection(self):
        self.install_domain("gauge-part", collection=GAUGE_COLLECTION)
        tools = ((ASSESSMENT_SCRIPT, ("--complexity", "simple")),
                 (SPEC_SCRIPT, ("--augmentation", self.augmentation.name)))
        for script, extra in tools:
            for words in (("--domain",), ("--domain", "-dial")):
                with self.subTest(script=script, refused=words):
                    before = tree_bytes(self.work)
                    result = self.run_cli(script, self.name, *extra, "--out", "refused.json", *words, exit_code=2)
                    self.assertIn("argument --domain: expected one argument", result.stderr)
                    self.assertEqual(tree_bytes(self.work), before, "a refused command must not write")

        self.run_cli(ASSESSMENT_SCRIPT, self.name, "--complexity", "simple", "--domain", "gauge-part",
                     "--out", "selected.json")
        self.assertEqual(self.read_json("selected.json")["localSpecSearch"]["collection"], GAUGE_COLLECTION)
        self.run_cli(ASSESSMENT_SCRIPT, self.name, "--complexity", "simple", "--out", "omitted.json")
        self.assertEqual(self.read_json("omitted.json")["localSpecSearch"]["collection"], "core_3d")

        self.run_cli(SPEC_SCRIPT, self.name, "--augmentation", self.augmentation.name, "--out", "omitted-spec.json")
        omitted = self.read_json("omitted-spec.json")
        self.assertNotIn("domain", omitted["preSpecAssessment"]["objectClass"])
        self.assertNotIn("fixtureSection", omitted)
        self.write_json(self.augmentation, {"kind": "spec-augmentation-v1",
                                            "provenance": {"provider": "gauge-part", "version": "1.0.0"},
                                            "specSections": {"fixtureSection": {"part": "bezel"}}})
        self.run_cli(SPEC_SCRIPT, self.name, "--augmentation", self.augmentation.name, "--domain", "gauge-part",
                     "--out", "selected-spec.json")
        selected = self.read_json("selected-spec.json")
        self.assertEqual(selected["preSpecAssessment"]["objectClass"]["domain"], "gauge-part")
        self.assertEqual(selected["fixtureSection"], {"part": "bezel"})

    def test_setup_commands_carry_the_selected_id_as_one_literal_argument(self):
        for domain_id in ("generic", "testdomain", " gauge-part ", " gauge's  part ", "gauge {part}",
                          *OPTION_LOOKING_IDS):
            with self.subTest(domain=domain_id):
                shutil.rmtree(self.img2_home, ignore_errors=True)
                if domain_id != "generic":
                    self.install_domain(domain_id)
                with mock.patch.dict(os.environ, {"IMG2_HOME": str(self.img2_home)}):
                    state = new_state(str(self.reference), profile=domain_id)
                rows = [row["id"] for row in state["checklist"] if row["scope"] == "setup"]
                for step, script in ((ASSESSMENT_STEP, ASSESSMENT_SCRIPT), (AUTHORING_STEP, SPEC_SCRIPT)):
                    mark_steps(state, rows[rows.index(state["currentStep"]):rows.index(step)],
                               status="done", evidence=["setup.json"])
                    argv = self.parse_command(status_payload(state)["nextCommand"])
                    self.assertEqual(argv[:3], ["python3", script, "<name>"])
                    if domain_id == "generic" and step == AUTHORING_STEP:
                        self.assertNotIn("--domain", argv)
                    elif domain_id.startswith("-"):
                        # Bound to its flag, so neither parser can read the id as an option.
                        self.assertNotIn("--domain", argv)
                        self.assertEqual([word for word in argv if word.startswith("--domain")],
                                         domain_words(domain_id))
                    else:
                        self.assertEqual(argv[argv.index("--domain") + 1], domain_id)
                if " " not in domain_id and "{" not in domain_id and domain_id.startswith("-"):
                    # A safe option-looking token is bound with `=` and otherwise left unquoted.
                    commands = {row["id"]: row["command"] for row in state["checklist"]}
                    self.assertEqual(commands[ASSESSMENT_STEP],
                                     ASSESSMENT_COMMAND.replace(" {domain}", f"={domain_id}"))
                    self.assertEqual(commands[AUTHORING_STEP],
                                     LEGACY_GENERIC_COMMAND.replace(" generic", f"={domain_id}"))
                elif " " not in domain_id and "{" not in domain_id:
                    # A safe single-token id keeps its established, unquoted command text.
                    commands = {row["id"]: row["command"] for row in state["checklist"]}
                    self.assertEqual(commands[ASSESSMENT_STEP], ASSESSMENT_COMMAND.replace("{domain}", domain_id))
                    if domain_id == "testdomain":
                        established = LEGACY_GENERIC_COMMAND.replace("generic", domain_id)
                        self.assertEqual(commands[AUTHORING_STEP], established)

    def test_a_cold_installation_indexes_into_itself_not_the_source_checkout(self):
        checkout_cache = tree_bytes(ROOT / SEARCH_CACHE)
        shutil.rmtree(self.root / SEARCH_CACHE.parts[0])
        self.assertEqual(tree_bytes(self.root / SEARCH_CACHE), {})
        assessment = self.prepare_assessment()
        self.assertEqual(tree_bytes(self.root / SEARCH_CACHE), self.warm_cache,
                         "a cold stand-in installation must build its own cache")
        self.assert_authors_generic_spec(assessment)
        self.assertEqual(tree_bytes(ROOT / SEARCH_CACHE), checkout_cache, "tests must never write the source checkout")

    def test_a_read_only_warm_installation_is_never_written(self):
        checkout_cache = tree_bytes(ROOT / SEARCH_CACHE)
        installed = tree_bytes(self.root)
        cache = SEARCH_CACHE.as_posix()
        self.assertEqual({path: data for path, data in installed.items() if path.startswith(f"{cache}/")},
                         {f"{cache}/{path}": data for path, data in self.warm_cache.items()})
        self.addCleanup(set_tree_writable, self.root, True)
        set_tree_writable(self.root, False)
        assessment = self.prepare_assessment()
        self.assertEqual(assessment["localSpecSearch"]["index"]["status"], "hit")
        self.assert_authors_generic_spec(assessment)
        self.assertEqual(tree_bytes(self.root), installed, "a run must not write the installation")
        self.assertEqual(tree_bytes(ROOT / SEARCH_CACHE), checkout_cache, "tests must never write the source checkout")
