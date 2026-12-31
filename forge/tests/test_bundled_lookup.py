"""Replay standalone search and assessment against disposable plugin registries."""

from __future__ import annotations

import contextlib
import errno
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from forge._shared import spec_search
from forge.stage1_intake import search_specs
from forge.stage2_spec import new_pre_spec_assessment
from forge.tests.test_procedural_knowledge import ROOT, write_png

SEARCH = "forge/stage1_intake/search_specs.py"
ASSESS = "forge/stage2_spec/new_pre_spec_assessment.py"
PROFILES = "forge/_shared/spec_search_profiles.json"
QUERY = "axial length coaxial rims ellipse stepped lathe profile"
AXIAL = "core.procedural.axial-fit"
PLUGIN = {"plugins": [{"id": "fixture"}]}
PLUGIN_COLLECTION = {
    "source_roots": ["specs"], "optional_source_roots": [], "distilled_records": [],
    "documentation": "specs/guide.md", "cache": ".cache/fixture.json",
}


def encode(value):
    return json.dumps(value).encode("utf-8")


FIXTURE_PLUGIN_FILES = {
    "plugins/fixture/domain.json": encode({"id": "fixture", "specCollection": "fixture"}),
    "plugins/fixture/spec_search_profile.json": encode({"collections": {"fixture": PLUGIN_COLLECTION}}),
    "plugins/fixture/specs/guide.md": b"# Fixture compass\n\nCalibrate the fixture compass.\n",
}


class BundledLookup(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="bundled lookup ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.profiles = json.loads((ROOT / PROFILES).read_bytes())

    def replay(self, name, registry=None, plugin_files=None):
        run = self.root / name
        project = run / "stock core"
        home = run / "img2 home"
        home.mkdir(parents=True)
        write_png(run / "source photo.png", 32, 24, lambda x, y: (x * 7, y * 9, 96))
        # Run unmodified CLI copies against the actual bundled profiles/corpus. Their project-relative
        # index is writable only in this replay; other imports still come from the source checkout.
        records = self.profiles["collections"]["core_3d"]["distilled_records"]
        for relative in (SEARCH, ASSESS, PROFILES, "forge/_shared/spec_search.py", "forge/_shared/console.py", *records):
            destination = project / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, destination)
        files = dict(plugin_files or {})
        if registry is not None:
            files["plugins.json"] = registry
        for relative, data in files.items():
            path = home / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)

        def check_registry():
            self.assertEqual(self.registry_bytes(home), registry)

        self.addCleanup(check_registry)
        return run, project, home

    @staticmethod
    def registry_bytes(home):
        registry = home / "plugins.json"
        return registry.read_bytes() if registry.exists() else None

    def cli(self, replay, script, *args, exit_code=0, generator="off"):
        run, project, home = replay
        program = (project if script in (SEARCH, ASSESS) else ROOT) / script
        env = dict(os.environ, HOME=str(run), IMG2_HOME=str(home), IMG2_TEXTURED_GENERATOR=generator,
                   PYTHONPATH=str(ROOT))
        result = subprocess.run([sys.executable, "-B", str(program), *args], cwd=run, env=env,
                                capture_output=True, text=True, timeout=15, check=False)
        if exit_code is not None:  # None: the caller inspects what was written before the exit code
            self.assertEqual(result.returncode, exit_code, result.stderr or result.stdout)
        self.assertNotIn("Traceback", result.stderr)
        return result

    def init(self, replay, *selection, state="state.json", exit_code=0, generator="off"):
        return self.cli(replay, "forge/state.py", "init", "--state", state, "--reference",
                        "source photo.png", *(selection or ("--profile", "procedural-generic")),
                        exit_code=exit_code, generator=generator)

    def search(self, replay, query=QUERY, collection="core_3d", *, exit_code=0):
        proc = self.cli(replay, SEARCH, query, "--collection", collection, "--limit", "3", "--snippet-chars",
                        "250", "--json", exit_code=exit_code)
        return json.loads(proc.stdout)

    def assess(self, replay, domain="generic", *, collection=None, query=QUERY, output="assessment.json",
               force=False, exit_code=0):
        selection = () if domain is None else ("--domain", domain)
        override = () if collection is None else ("--collection", collection)
        overwrite = ("--force",) if force else ()
        return self.cli(replay, ASSESS, "Stepped body", "--image", "source photo.png", *selection,
                        "--spec-query", query, "--out", output, *override, *overwrite, exit_code=exit_code)

    @staticmethod
    def snapshot(run):
        return {path.relative_to(run): path.read_bytes() if path.is_file() else None for path in run.rglob("*")}

    @staticmethod
    @contextlib.contextmanager
    def unreadable(target):
        """Refuse every read of `target` as an unreadable file would, on any host or user."""
        def refusing(original):
            def read(path, *args, **kwargs):
                if path == target:
                    raise PermissionError(errno.EACCES, os.strerror(errno.EACCES), str(path))
                return original(path, *args, **kwargs)
            return read

        with mock.patch.object(Path, "read_text", refusing(Path.read_text)), \
                mock.patch.object(Path, "read_bytes", refusing(Path.read_bytes)):
            yield

    def in_process(self, replay, module, *args, exit_code=0):
        """Run a stock CLI's own main() against the replay; its project-relative index stays in the replay."""
        run, project, home = replay
        out, err = io.StringIO(), io.StringIO()
        env = {"HOME": str(run), "IMG2_HOME": str(home), "IMG2_TEXTURED_GENERATOR": "off"}
        with mock.patch.dict(os.environ, env), mock.patch.object(module, "PROJECT_ROOT", project), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = module.main(list(args))
            except SystemExit as stopped:
                code = stopped.code
        self.assertEqual(code, exit_code, err.getvalue() or out.getvalue())
        return out.getvalue(), err.getvalue()

    @staticmethod
    def assessment_bundle(replay, output="assessment.json"):
        return json.loads((replay[0] / output).read_bytes())["localSpecSearch"]

    def assert_bundled_replay(self, replay, control=None):
        self.init(replay)
        self.cli(replay, "forge/next.py", "--state", "state.json")
        results = {}
        with self.subTest(cli="focused search"):
            result = self.search(replay)
            self.assertEqual(result["collection"], "core_3d")
            self.assertEqual(len(result["matches"]), 3)
            self.assertEqual(result["matches"][0]["record_id"], AXIAL)
            results["search"] = result["index"]["fingerprint"], result["matches"]
        with self.subTest(cli="pre-spec assessment"):
            self.assess(replay)
            bundle = json.loads((replay[0] / "assessment.json").read_bytes())["localSpecSearch"]
            self.assertEqual(bundle["collection"], "core_3d")
            self.assertEqual(len(bundle["matches"]), 3)
            self.assertEqual(bundle["matches"][0]["record_id"], AXIAL)
            results["assessment"] = bundle["index"]["fingerprint"], bundle["matches"]
            if "search" in results:
                self.assertEqual(results["search"][0], results["assessment"][0])
        if control is not None:
            for kind, actual in results.items():
                with self.subTest(comparison=kind):
                    self.assertEqual(actual, control[kind])
        return results

    def test_bundled_search_and_assessment_match_absent_registry(self):
        control = self.assert_bundled_replay(self.replay("absent registry"))
        cases = (
            ("array registry", b"[]", {}, "plugins.json"),
            ("malformed registry JSON", b"{", {}, "plugins.json"),
            ("undecodable registry", b"\xff", {}, "plugins.json"),
            ("scalar plugins", encode({"plugins": 1}), {}, "plugins.json"),
            ("scalar plugin row", encode({"plugins": [1]}), {}, "plugins.json"),
            ("non-string plugin ID", encode({"plugins": [{"id": 17}]}), {}, "plugins.json"),
            ("blank plugin ID", encode({"plugins": [{"id": ""}]}), {}, "plugins.json"),
            ("traversing plugin ID", encode({"plugins": [{"id": "../fixture"}]}), {}, "plugins.json"),
            ("invalid domain metadata", encode(PLUGIN), {"domain.json": b"[]"}, None),
            ("malformed search metadata", encode(PLUGIN), {"spec_search_profile.json": b"{"}, "spec_search_profile.json"),
            ("scalar search metadata", encode(PLUGIN), {"spec_search_profile.json": b"[]"}, "spec_search_profile.json"),
            ("invalid search collections", encode(PLUGIN), {"spec_search_profile.json": b'{"collections": []}'},
             "spec_search_profile.json"),
            ("invalid search collection row", encode(PLUGIN),
             {"spec_search_profile.json": encode({"collections": {"fixture": 1}})}, "spec_search_profile.json"),
            ("bundled name collision", encode(PLUGIN),
             {"spec_search_profile.json": encode({"collections": {"core_3d": PLUGIN_COLLECTION}})},
             "spec_search_profile.json"),
        )
        for name, registry, files, invalid_source in cases:
            with self.subTest(registry=name):
                replay = self.replay(name, registry, {f"plugins/fixture/{key}": value for key, value in files.items()})
                self.assert_bundled_replay(replay, control)
                if invalid_source:
                    with self.subTest(cli="requested plugin search"):
                        denied = self.search(replay, collection="fixture", exit_code=3)
                        self.assertEqual(denied["error"]["code"], "profile_failure")
                        self.assertIn(invalid_source, denied["error"]["message"])

    @unittest.skipUnless(os.name == "posix" and os.geteuid() != 0, "requires Unix permission enforcement")
    def test_unreadable_registry_does_not_block_bundled_lookup(self):
        control = self.assert_bundled_replay(self.replay("absent registry"))
        replay = self.replay("unreadable registry", encode(PLUGIN))
        registry = replay[2] / "plugins.json"
        mode = registry.stat().st_mode & 0o777
        registry.chmod(0)
        try:
            with self.assertRaises(PermissionError):
                registry.read_bytes()
            self.assert_bundled_replay(replay, control)
            denied = self.search(replay, collection="fixture", exit_code=3)
            self.assertEqual(denied["error"]["code"], "profile_failure")
            self.assertIn("plugins.json", denied["error"]["message"])
            self.assertEqual(registry.stat().st_mode & 0o777, 0)
        finally:
            registry.chmod(mode)

    def test_simulated_unreadable_registry_keeps_bundled_lookup_and_typed_refusal(self):
        # The chmod replay above needs a host that enforces it; this one holds on every host and user.
        control = self.assert_bundled_replay(self.replay("absent registry"))
        replay = self.replay("simulated unreadable registry", encode(PLUGIN), FIXTURE_PLUGIN_FILES)
        run, _, home = replay
        registry = home / "plugins.json"
        before = self.snapshot(run)
        with self.unreadable(registry):
            for read in (registry.read_bytes, registry.read_text):
                with self.assertRaises(PermissionError):
                    read()
            _, stderr = self.in_process(replay, new_pre_spec_assessment, "Stepped body", "--domain", "fixture",
                                        "--out", str(run / "fixture.json"), exit_code=2)
        self.assertIn("cannot resolve assessment domain 'fixture'", stderr)
        self.assertIn("cannot read the plugin registry", stderr)
        self.assertIn("plugins.json", stderr)
        self.assertEqual(self.snapshot(run), before)
        with self.unreadable(registry):
            with self.subTest(cli="focused search"):
                found = json.loads(self.in_process(replay, search_specs, QUERY, "--collection", "core_3d", "--limit",
                                                   "3", "--snippet-chars", "250", "--json")[0])
                self.assertEqual((found["collection"], found["index"]["fingerprint"], found["matches"]),
                                 ("core_3d", *control["search"]))
            for label, selection in (("absent", ()), ("generic", ("--domain", "generic"))):
                with self.subTest(cli="pre-spec assessment", domain=label):
                    output = run / f"{label}.json"
                    self.in_process(replay, new_pre_spec_assessment, "Stepped body", "--image",
                                    str(run / "source photo.png"), *selection, "--spec-query", QUERY,
                                    "--out", str(output))
                    bundle = json.loads(output.read_bytes())["localSpecSearch"]
                    self.assertEqual((bundle["collection"], bundle["index"]["fingerprint"], bundle["matches"]),
                                     ("core_3d", *control["assessment"]))
            with self.subTest(cli="requested plugin search"):
                stdout, stderr = self.in_process(replay, search_specs, QUERY, "--collection", "fixture", "--json",
                                                 exit_code=3)
                denied = json.loads(stdout)
                self.assertEqual(denied["error"]["code"], "profile_failure")
                self.assertIn("plugins.json", denied["error"]["message"])
                self.assertIn("unable to read UTF-8 profile", stderr)
        self.assertEqual(registry.read_bytes(), encode(PLUGIN))

    def test_selected_plugin_collection_is_used_instead_of_bundled(self):
        control = self.assert_bundled_replay(self.replay("absent registry"))
        replay = self.replay("valid plugin", encode(PLUGIN), {
            "plugins/fixture/domain.json": encode({"id": "fixture", "specCollection": "fixture",
                                                   "setupAnchorBefore": "image-analysis",
                                                   "setupSteps": [["review-domain", "Read the fixture guide"]]}),
            "plugins/fixture/spec_search_profile.json": encode({"collections": {"fixture": PLUGIN_COLLECTION}}),
            "plugins/fixture/specs/guide.md": b"# Fixture compass\n\nCalibrate the fixture compass.\n",
        })
        self.assert_bundled_replay(replay, control)
        started = self.init(replay, "--profile", "procedural-fixture", state="fixture-state.json")
        self.assertIn("review-domain", started.stdout)
        selected = self.search(replay, "fixture compass", "fixture")
        self.assertEqual(selected["matches"][0]["file_path"], "specs/guide.md")
        self.assess(replay, "fixture", query="fixture compass", output="fixture-assessment.json")
        bundle = json.loads((replay[0] / "fixture-assessment.json").read_bytes())["localSpecSearch"]
        self.assertEqual(bundle["collection"], "fixture")
        self.assertEqual(bundle["index"]["fingerprint"], selected["index"]["fingerprint"])
        self.assertEqual(bundle["matches"][0]["record_id"], selected["matches"][0]["record_id"])
        self.assertNotEqual(bundle["index"]["fingerprint"], control["search"][0])

    def test_active_domain_assessment_refuses_damage_without_writes_then_resumes_after_repair(self):
        declaration = "plugins/fixture/domain.json"
        cases = (
            ("broken declaration", declaration, b"[]", "domain.json"),
            ("broken registry", "plugins.json", b"[]", "plugins.json"),
            ("unregistered plugin", "plugins.json", encode({"plugins": []}),
             "no installed provider serves profile 'fixture'"),
        )
        for label, relative, damaged, diagnostic in cases:
            with self.subTest(damage=label):
                replay = self.replay(label, encode(PLUGIN), {
                    declaration: encode({"id": "fixture", "specCollection": "fixture"}),
                    "plugins/fixture/spec_search_profile.json": encode({"collections": {"fixture": PLUGIN_COLLECTION}}),
                    "plugins/fixture/specs/guide.md": b"# Fixture compass\n\nCalibrate the fixture compass.\n",
                })
                run, _, home = replay
                self.init(replay, "--profile", "procedural-fixture")
                domain = json.loads((run / "state.json").read_bytes())["profile"]
                self.assertEqual(domain, "fixture")
                self.assess(replay, domain, query="fixture compass")
                first = self.assessment_bundle(replay)
                self.assertEqual(first["collection"], "fixture")
                self.assertEqual(first["matches"][0]["file_path"], "specs/guide.md")

                path = home / relative
                approved = path.read_bytes()
                path.write_bytes(damaged)
                try:
                    for output, force in (("new/assessment.json", False), ("assessment.json", True)):
                        with self.subTest(force=force):
                            before = self.snapshot(run)
                            denied = self.assess(replay, domain, query="fixture compass", output=output,
                                                 force=force, exit_code=2)
                            self.assertEqual(denied.stdout, "")
                            self.assertIn("cannot resolve assessment domain 'fixture'", denied.stderr)
                            self.assertIn("restore", denied.stderr)
                            self.assertIn(diagnostic, denied.stderr)
                            self.assertEqual(self.snapshot(run), before)
                finally:
                    path.write_bytes(approved)

                self.assess(replay, domain, query="fixture compass", force=True)
                repaired = self.assessment_bundle(replay)
                self.assertEqual((repaired["collection"], repaired["index"]["fingerprint"], repaired["matches"]),
                                 (first["collection"], first["index"]["fingerprint"], first["matches"]))

    def test_selected_domain_with_an_unusable_collection_refuses_and_keeps_its_receipt(self):
        control = self.assert_bundled_replay(self.replay("absent registry"))
        replay = self.replay("unusable declared collection", encode(PLUGIN), FIXTURE_PLUGIN_FILES)
        run, _, home = replay
        declaration = home / "plugins" / "fixture" / "domain.json"
        approved = declaration.read_bytes()
        self.assess(replay, "fixture", query="fixture compass")
        first = self.assessment_bundle(replay)
        self.assertEqual(first["collection"], "fixture")
        self.assertEqual(first["matches"][0]["file_path"], "specs/guide.md")
        receipt = (run / "assessment.json").read_bytes()
        unusable = ([], {}, None, False, 0, "", ["fixture"], {"fixture": 1}, True, 1, " ", " \t", "\n", "\x00")
        for index, value in enumerate(unusable):
            with self.subTest(collection=repr(value)):
                declaration.write_bytes(encode({"id": "fixture", "specCollection": value}))
                for output, force in (("new/assessment.json", False), ("assessment.json", True)):
                    with self.subTest(force=force):
                        before = self.snapshot(run)
                        denied = self.assess(replay, "fixture", query="fixture compass", output=output,
                                             force=force, exit_code=None)
                        try:
                            # The receipt is inspected first: an exit 0 that rewrote it is the defect.
                            self.assertFalse((run / "new").exists())
                            self.assertEqual((run / "assessment.json").read_bytes(), receipt)
                            self.assertEqual(self.snapshot(run), before)
                        finally:  # a write that got through must not leak into the next case
                            shutil.rmtree(run / "new", ignore_errors=True)
                            (run / "assessment.json").write_bytes(receipt)
                        self.assertEqual(denied.returncode, 2, denied.stderr or denied.stdout)
                        self.assertNotIn("Traceback", denied.stderr)
                        self.assertEqual(denied.stdout, "")
                        self.assertIn("cannot resolve assessment domain 'fixture'", denied.stderr)
                        self.assertIn("domain.json", denied.stderr)
                        self.assertIn("specCollection", denied.stderr)
                        self.assertNotIn("local spec search failed", denied.stderr)
                with self.subTest(selection="explicit collection"):
                    self.assess(replay, "fixture", collection="fixture", query="fixture compass",
                                output=f"explicit-{index}.json")
                    self.assertEqual(self.assessment_bundle(replay, f"explicit-{index}.json")["collection"],
                                     "fixture")
                with self.subTest(selection="unrelated generic lookup"):
                    found = self.search(replay)
                    self.assertEqual((found["collection"], found["index"]["fingerprint"], found["matches"]),
                                     ("core_3d", *control["search"]))
                    for label, domain in (("omitted", None), ("generic", "generic")):
                        self.assess(replay, domain, output=f"{label}-{index}.json")
                        bundle = self.assessment_bundle(replay, f"{label}-{index}.json")
                        self.assertEqual((bundle["collection"], bundle["index"]["fingerprint"], bundle["matches"]),
                                         ("core_3d", *control["assessment"]))
        declaration.write_bytes(approved)
        self.assess(replay, "fixture", query="fixture compass", force=True)
        repaired = self.assessment_bundle(replay)
        self.assertEqual((repaired["collection"], repaired["index"]["fingerprint"], repaired["matches"]),
                         (first["collection"], first["index"]["fingerprint"], first["matches"]))
        # A missing field is still a valid declaration that selects the bundled corpus.
        declaration.write_bytes(encode({"id": "fixture"}))
        self.assess(replay, "fixture", output="no-collection.json")
        bundle = self.assessment_bundle(replay, "no-collection.json")
        self.assertEqual((bundle["collection"], bundle["matches"][0]["record_id"]), ("core_3d", AXIAL))

    def test_blank_domain_declaration_refuses_init_without_writes(self):
        relative = "plugins/fixture/domain.json"
        approved = {"id": "fixture", "specCollection": "fixture", "setupAnchorBefore": "image-analysis",
                    "setupSteps": [["review-domain", "Read the fixture guide"]]}
        replay = self.replay("blank declared domain", encode(PLUGIN), {
            **FIXTURE_PLUGIN_FILES, relative: encode(approved),
        })
        run, _, home = replay
        self.init(replay, "--domain", "fixture")
        baseline = json.loads((run / "state.json").read_bytes())
        self.assertEqual((baseline["profile"], baseline["currentStep"]), ("fixture", "review-domain"))
        self.assess(replay, "fixture", query="fixture compass")
        first = self.assessment_bundle(replay)
        self.assertEqual((first["collection"], first["matches"][0]["file_path"]), ("fixture", "specs/guide.md"))
        receipt = (run / "assessment.json").read_bytes()

        declaration = home / relative
        for index, blank in enumerate((" ", "\t\r\n", "\u00a0\u2003")):
            declaration.write_bytes(encode({**approved, "id": blank}))
            diagnostic = f"DOMAIN id {blank!r} must be nonblank"
            with self.subTest(blank=blank, caller="init"):
                parent = f"denied-{index}"
                before = self.snapshot(run)
                denied = self.init(replay, "--domain", blank, state=f"{parent}/state.json", exit_code=None)
                self.assertFalse((run / parent).exists(), f"exit {denied.returncode}: {denied.stdout or denied.stderr}")
                self.assertEqual(self.snapshot(run), before)
                self.assertEqual(denied.returncode, 2, denied.stderr or denied.stdout)
                self.assertEqual(denied.stdout, "")
                self.assertIn(f"state error: {str(declaration)!r}: {diagnostic}", denied.stderr)
            for domain, expected in ((blank, "--domain is blank"), ("fixture", diagnostic)):
                with self.subTest(blank=blank, caller="assessment", domain=domain):
                    before = self.snapshot(run)
                    denied = self.assess(replay, domain, query="fixture compass", force=True, exit_code=2)
                    self.assertEqual(denied.stdout, "")
                    self.assertIn(expected, denied.stderr)
                    if domain == "fixture":
                        self.assertIn("cannot resolve assessment domain 'fixture'", denied.stderr)
                        self.assertIn(str(declaration), denied.stderr)
                    self.assertEqual((run / "assessment.json").read_bytes(), receipt)
                    self.assertEqual(self.snapshot(run), before)

        self.init(replay, "--profile", "procedural-generic", state="generic.json", generator="tripo")
        generic = json.loads((run / "generic.json").read_bytes())
        self.assertEqual((generic["profile"], generic["currentStep"]), ("generic", "image-analysis"))
        self.assertFalse({"review-domain", "generate"} & {row["id"] for row in generic["checklist"]})
        self.assess(replay, output="generic-assessment.json")
        bundled = self.assessment_bundle(replay, "generic-assessment.json")
        self.assertEqual((bundled["collection"], bundled["matches"][0]["record_id"]), ("core_3d", AXIAL))

        declaration.write_bytes(encode(approved))
        self.init(replay, "--domain", "fixture", state="restored.json")
        restored = json.loads((run / "restored.json").read_bytes())
        self.assertEqual((restored["profile"], restored["checklist"]), (baseline["profile"], baseline["checklist"]))
        self.assess(replay, "fixture", query="fixture compass", force=True)
        repaired = self.assessment_bundle(replay)
        self.assertEqual((repaired["collection"], repaired["index"]["fingerprint"], repaired["matches"]),
                         (first["collection"], first["index"]["fingerprint"], first["matches"]))

    def test_a_domain_cannot_claim_a_core_profile_id(self):
        replay = self.replay("reserved profile ids", encode({"plugins": [{"id": "pointer"}]}), {
            "plugins/pointer/domain.json": encode({"id": "pointer", "setupAnchorBefore": "image-analysis",
                                                   "setupSteps": [["pointer-review", "Read the pointer guide"]]}),
        })
        run, _, home = replay
        declaration = home / "plugins" / "pointer" / "domain.json"
        approved = json.loads(declaration.read_bytes())
        started = self.init(replay, "--profile", "procedural-pointer", state="pointer-state.json")
        self.assertIn("pointer-review", started.stdout)
        self.assertEqual(json.loads((run / "pointer-state.json").read_bytes())["profile"], "pointer")
        for reserved in ("textured", "generic", "procedural-textured", "procedural-generic"):
            declaration.write_bytes(encode({**approved, "id": reserved}))
            selections = [
                ("--profile", "generic", "generic"),
                ("--profile", "procedural-generic", "generic"),
                ("--profile", "textured", "textured"),
                ("--profile", "procedural-textured", None),
                ("--domain", reserved, "generic" if reserved == "generic" else None),
            ]
            for selector, value, expected in selections:
                with self.subTest(id=reserved, selector=selector, value=value):
                    state = Path(f"{reserved}-{selector[2:]}-{value}") / "state.json"
                    before = self.snapshot(run)
                    proc = self.init(replay, selector, value, state=str(state), exit_code=None)
                    path = run / state
                    created = json.loads(path.read_bytes()) if path.is_file() else None
                    if expected is None:
                        saved = None if created is None else (
                            created["profile"], "generate" in {row["id"] for row in created["checklist"]}
                        )
                        self.assertIsNone(saved, f"unexpected (stored profile, generate row): {saved}")
                        self.assertEqual(self.snapshot(run), before)
                        self.assertEqual(proc.returncode, 2, proc.stderr or proc.stdout)
                        if selector == "--profile":
                            self.assertEqual(proc.stdout, "")
                            self.assertIn("invalid choice: 'procedural-textured'", proc.stderr)
                        else:
                            self.assertIn("state error:", proc.stderr)
                            self.assertIn(str(declaration), proc.stderr)
                            self.assertIn(repr(reserved), proc.stderr)
                            self.assertIn("reserved", proc.stderr)
                    else:
                        self.assertEqual(proc.returncode, 0, proc.stderr)
                        self.assertIsNotNone(created)
                        self.assertEqual(created["profile"], expected)
                        rows = {row["id"] for row in created["checklist"]}
                        self.assertNotIn("pointer-review", rows)
                        self.assertEqual("generate" in rows, expected == "textured")
                        if selector == "--profile":
                            self.cli(replay, "forge/next.py", "--state", str(state))
        declaration.write_bytes(encode(approved))
        restored = self.init(replay, "--profile", "procedural-pointer", state="restored.json")
        self.assertIn("pointer-review", restored.stdout)

    def test_installed_alias_collision_refuses_selected_domain_until_restored(self):
        declaration = {"id": "motion-study", "setupAnchorBefore": "image-analysis",
                       "setupSteps": [["motion-review", "Read the motion guide"]]}
        registry = {"plugins": [{"id": "motion"}, {"id": "claim"}]}
        replay = self.replay("ambiguous domain alias", encode(registry), {
            "plugins/motion/domain.json": encode(declaration),
            "plugins/claim/domain.json": encode({"id": "procedural-motion-study"}),
        })
        run, _, home = replay
        claim = home / "plugins" / "claim" / "domain.json"
        before = self.snapshot(run)
        for selector in ("--domain", "--profile"):
            with self.subTest(selector=selector):
                state = f"ambiguous-{selector[2:]}/state.json"
                denied = self.init(replay, selector, "procedural-motion-study", state=state, exit_code=None)
                self.assertFalse((run / state).parent.exists(), denied.stdout)
                self.assertEqual(self.snapshot(run), before)
                self.assertEqual(denied.returncode, 2, denied.stderr)
                if selector == "--domain":
                    self.assertIn("state error:", denied.stderr)
                    self.assertIn(str(claim), denied.stderr)
                    self.assertIn("'procedural-motion-study'", denied.stderr)
                else:
                    self.assertIn("invalid choice: 'procedural-motion-study'", denied.stderr)

        self.init(replay, "--profile", "procedural-generic", state="generic.json")
        generic = json.loads((run / "generic.json").read_bytes())
        self.assertEqual(generic["profile"], "generic")
        self.assertFalse({"generate", "motion-review"} & {row["id"] for row in generic["checklist"]})

        claim.unlink()
        for selector, value in (("--domain", "motion-study"), ("--profile", "procedural-motion-study")):
            with self.subTest(restored=selector):
                state = f"restored-{selector[2:]}.json"
                self.init(replay, selector, value, state=state)
                restored = json.loads((run / state).read_bytes())
                self.assertEqual(restored["profile"], "motion-study")
                self.assertEqual(restored["currentStep"], "motion-review")
                self.assertNotIn("generate", {row["id"] for row in restored["checklist"]})

    def test_generic_and_explicit_collection_remain_independent_of_unresolvable_domain(self):
        replay = self.replay("damaged registry controls", b"[]")
        for label, domain, collection in (
            ("absent", None, None),
            ("generic", "generic", None),
            ("explicit", "fixture", "core_3d"),
        ):
            with self.subTest(selection=label):
                self.assess(replay, domain, collection=collection, output=f"{label}.json")
                bundle = self.assessment_bundle(replay, f"{label}.json")
                self.assertEqual(bundle["collection"], "core_3d")
                self.assertEqual(bundle["matches"][0]["record_id"], AXIAL)
        denied = self.assess(replay, "fixture", collection="missing-fixture", output="invalid.json", exit_code=2)
        self.assertIn("local spec search failed", denied.stderr)
        self.assertIn("plugins.json", denied.stderr)
        self.assertFalse((replay[0] / "invalid.json").exists())

    def test_explicit_blank_selectors_never_fall_back_to_the_default(self):
        select = new_pre_spec_assessment.select_spec_collection
        with mock.patch.dict(os.environ, {"IMG2_HOME": str(self.root / "absent home")}):
            self.assertEqual(select(None), "core_3d")
            self.assertEqual(select(None, "generic"), "core_3d")
            for domain in ("", " \t", "generic", "missing"):
                with self.subTest(collection="core_3d", domain=domain):
                    self.assertEqual(select("core_3d", domain), "core_3d")
            for collection, domain, selector in (
                (None, "", "--domain"), (None, " \t", "--domain"), ("", None, "--collection"),
                ("", "generic", "--collection"), (" ", "generic", "--collection"), ("", "", "--collection"),
                ("\n", "missing", "--collection"),
            ):
                with self.subTest(collection=collection, domain=domain):
                    with self.assertRaises(ValueError) as caught:
                        select(collection, domain)
                    self.assertIn(f"{selector} is blank", str(caught.exception))

    def test_blank_assessment_selectors_refuse_without_writes(self):
        replay = self.replay("blank selectors", encode(PLUGIN), FIXTURE_PLUGIN_FILES)
        run = replay[0]
        self.assess(replay)
        prior = (run / "assessment.json").read_bytes()
        for label, domain, collection, selector in (
            ("blank domain", "", None, "--domain"),
            ("whitespace domain", " \t", None, "--domain"),
            ("blank collection", None, "", "--collection"),
            ("blank collection with generic", "generic", "", "--collection"),
            ("whitespace collection with generic", "generic", "  ", "--collection"),
            ("blank collection with plugin", "fixture", "", "--collection"),
            ("blank collection and domain", "", "", "--collection"),
        ):
            with self.subTest(selection=label):
                diagnoses = []
                for output, force in (("new/assessment.json", False), ("assessment.json", True)):
                    before = self.snapshot(run)
                    denied = self.assess(replay, domain, collection=collection, output=output, force=force,
                                         exit_code=2)
                    self.assertEqual(denied.stdout, "")
                    self.assertIn(f"{selector} is blank", denied.stderr)
                    self.assertNotIn("local spec search failed", denied.stderr)
                    self.assertEqual(self.snapshot(run), before)
                    diagnoses.append(denied.stderr)
                self.assertEqual(diagnoses[0], diagnoses[1])
                self.assertFalse((run / "new").exists())
                self.assertEqual((run / "assessment.json").read_bytes(), prior)
        for label, domain, collection, query in (
            ("blank domain", "", "fixture", "fixture compass"),
            ("whitespace domain", " ", "core_3d", QUERY),
        ):
            with self.subTest(override=label):
                self.assess(replay, domain, collection=collection, query=query, output=f"{label}.json")
                self.assertEqual(self.assessment_bundle(replay, f"{label}.json")["collection"], collection)
        padded = self.assess(replay, "generic", collection=" core_3d", output="padded.json", exit_code=2)
        self.assertIn("unknown spec-search collection:  core_3d", padded.stderr)
        self.assertFalse((run / "padded.json").exists())

    def test_resolved_domains_without_a_collection_use_bundled_evidence(self):
        replay = self.replay("valid domains without collections", encode(PLUGIN), {
            "plugins/fixture/domain.json": encode({"id": "fixture"}),
        })
        for domain in ("fixture", "character"):
            with self.subTest(domain=domain):
                self.init(replay, "--profile", f"procedural-{domain}", state=f"{domain}-state.json")
                self.assess(replay, domain, output=f"{domain}.json")
                bundle = self.assessment_bundle(replay, f"{domain}.json")
                self.assertEqual(bundle["collection"], "core_3d")
                self.assertEqual(bundle["matches"][0]["record_id"], AXIAL)

    def test_unavailable_plugin_collection_and_invalid_domain_keep_typed_denials(self):
        replay = self.replay("missing collection", encode(PLUGIN), {
            "plugins/fixture/domain.json": encode({"id": "fixture", "specCollection": "missing-fixture"}),
        })
        self.init(replay, "--profile", "procedural-fixture")
        denied = self.search(replay, collection="missing-fixture", exit_code=2)
        self.assertEqual(denied["error"]["code"], "unknown_collection")
        self.assertIsNone(denied["index"])
        for collection in (None, "missing-fixture"):
            with self.subTest(collection=collection):
                assessment = self.assess(replay, "fixture", collection=collection, exit_code=2)
                self.assertIn("unknown spec-search collection: missing-fixture", assessment.stderr)
                self.assertFalse((replay[0] / "assessment.json").exists())
        broken = self.replay("invalid domain", encode(PLUGIN), {"plugins/fixture/domain.json": b"[]"})
        self.assertIn("domain.json", self.init(broken, "--domain", "fixture", exit_code=2).stderr)
        self.assertFalse((broken[0] / "state.json").exists())

    def test_combined_loader_retains_collision_checks_and_explicit_profile(self):
        replay = self.replay("colliding plugin", encode(PLUGIN), {
            "plugins/fixture/spec_search_profile.json": encode({"collections": {"core_3d": PLUGIN_COLLECTION}}),
        })
        override = replay[1] / PROFILES
        profiles = self.profiles
        profiles["collections"]["core_3d"]["cache"] = ".cache/explicit.json"
        override.write_bytes(encode(profiles))
        with mock.patch.dict(os.environ, {"IMG2_HOME": str(replay[2])}):
            with self.assertRaisesRegex(spec_search.ProfileValidationError, "already defined"):
                spec_search.load_profiles(override)
            self.assertEqual(spec_search.load_profile("core_3d", override)["cache"], ".cache/explicit.json")

    def test_two_installed_plugins_cannot_claim_one_collection(self):
        profile = encode({"collections": {"fixture": PLUGIN_COLLECTION}})
        replay = self.replay("duplicate plugin collection", encode({"plugins": [{"id": "fixture"}, {"id": "other"}]}), {
            "plugins/fixture/spec_search_profile.json": profile,
            "plugins/other/spec_search_profile.json": profile,
        })
        denied = self.search(replay, collection="fixture", exit_code=3)
        self.assertEqual(denied["error"]["code"], "profile_failure")
        self.assertIn("collection 'fixture' is already defined", denied["error"]["message"])

    def test_selected_plugin_cannot_escape_its_content_root(self):
        replay = self.replay("invalid plugin source path", encode(PLUGIN), {
            "plugins/fixture/spec_search_profile.json": encode({"collections": {
                "fixture": {**PLUGIN_COLLECTION, "source_roots": ["../outside"]},
            }}),
        })
        result = self.search(replay, collection="fixture", exit_code=3)
        self.assertEqual(result["error"]["code"], "source_failure")
        self.assertIn("stay within its content root", result["error"]["message"])

    def test_damaged_bundled_corpus_is_a_real_failure(self):
        replay = self.replay("missing bundled record")
        record = self.profiles["collections"]["core_3d"]["distilled_records"][-1]
        (replay[1] / record).unlink()
        self.assertEqual(self.search(replay, exit_code=3)["error"]["code"], "source_failure")
        self.assertIn("local spec search failed", self.assess(replay, exit_code=2).stderr)
        self.assertFalse((replay[0] / "assessment.json").exists())
