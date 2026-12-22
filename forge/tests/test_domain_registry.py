"""The domain registry is the seam that lets the base pipeline stop naming domains.

These are the refusal cases. The happy paths are covered by test_workflow_state.py's checklist
assertions, which already pin the 21 / 23 / 25 step counts per profile.
"""

from __future__ import annotations

import contextlib
import errno
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path
from unittest import mock

if __package__:
    from .test_procedural_knowledge import write_png
else:
    from test_procedural_knowledge import write_png

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "_shared"))

import domains  # noqa: E402
from domains import DomainRegistryError, domain_profile, registered_domains  # noqa: E402
from workflow_state import WorkflowStateError, new_state  # noqa: E402

if not __package__:
    sys.path.insert(0, str(ROOT.parent))
from forge._shared import domains as package_domains  # noqa: E402


class Registry(unittest.TestCase):
    def setUp(self) -> None:
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        environment = mock.patch.dict(os.environ, IMG2_HOME=home.name)
        environment.start()
        self.addCleanup(environment.stop)

    def test_the_base_pipeline_names_no_domain(self) -> None:
        # The whole point of the change: grep the base state machine for domain names.
        for name in ("workflow_state.py", "state.py"):
            path = ROOT / "_shared" / name if name == "workflow_state.py" else ROOT / name
            body = path.read_text().lower()
            for domain in ("cs2", "character"):
                self.assertNotIn(domain, body, f"{name} still names the {domain!r} domain")

    def test_generic_resolves_to_no_domain(self) -> None:
        self.assertIsNone(domain_profile("generic"))

    def test_both_registry_sources_register_hermetically(self) -> None:
        # A seam with one consumer is a rename, so both sources are exercised: the in-repo module,
        # and an installed plugin's domain.json. Neither half may depend on what this machine
        # happens to have under ~/.img2 -- the old form of this test asserted the INSTALLED cs2
        # plugin and was green or red depending on the machine, which is what turned CI red.
        with self._temp_img2_home({}):
            self.assertEqual(sorted(registered_domains()), ["character"])
        with self._temp_img2_home({"fixture-plugin": {"id": "fixture-dom"}}):
            self.assertEqual(sorted(registered_domains()), ["character", "fixture-dom"])

    def test_an_unregistered_profile_fails_loud_and_names_what_is_available(self) -> None:
        with self.assertRaises(DomainRegistryError) as ctx:
            domain_profile("valorant")
        message = str(ctx.exception)
        self.assertIn("valorant", message)
        self.assertIn("no installed provider", message)
        self.assertIn("generic", message)

    def test_new_state_refuses_an_unregistered_profile_rather_than_downgrading(self) -> None:
        with self.assertRaises(WorkflowStateError) as ctx:
            new_state("ref.png", profile="valorant")
        self.assertIn("valorant", str(ctx.exception))

    def test_an_unknown_anchor_is_refused_not_appended(self) -> None:
        # Appending at the end would place a domain's setup step after the steps that consume it.
        with self.assertRaises(WorkflowStateError) as ctx:
            self._with_temp_domain(
                "anchortest",
                'DOMAIN = {"id": "anchortest", "setupSteps": (("x", "y"),), "setupAnchorBefore": "no-such-step"}',
                lambda: new_state("ref.png", profile="anchortest"),
            )
        self.assertIn("no-such-step", str(ctx.exception))

    def test_an_unknown_key_is_refused_not_ignored(self) -> None:
        with self.assertRaises(DomainRegistryError) as ctx:
            self._with_temp_domain(
                "keytest",
                'DOMAIN = {"id": "keytest", "setupStpes": ()}',
                registered_domains,
            )
        self.assertIn("setupStpes", str(ctx.exception))

    def test_steps_without_an_anchor_are_refused(self) -> None:
        with self.assertRaises(DomainRegistryError) as ctx:
            self._with_temp_domain(
                "anchorless",
                'DOMAIN = {"id": "anchorless", "passSteps": (("a", "b"),)}',
                registered_domains,
            )
        self.assertIn("passAnchorBefore", str(ctx.exception))

    def test_two_providers_claiming_one_id_is_ambiguous(self) -> None:
        # Collides with the in-repo `character` module rather than an installed plugin, so the
        # refusal is provable on a machine with nothing installed. IMG2_HOME is pinned empty for
        # the same reason: a real installation must not be able to add a second collision path.
        with self._temp_img2_home({}):
            with self.assertRaises(DomainRegistryError) as ctx:
                self._with_temp_domain(
                    "dupe",
                    'DOMAIN = {"id": "character"}',
                    registered_domains,
                )
        self.assertIn("declared twice", str(ctx.exception))

    def test_temp_domain_never_writes_to_the_package(self) -> None:
        original_root = domains._PACKAGE_DIR
        original_open = Path.open
        contents = b"# preexisting module\nDOMAIN = {'id': 'sentinel'}\n"
        for body in ('DOMAIN = {"id": "colltest"}', 'DOMAIN = {"id": "colltest", "specCollection": []}'):
            with self.subTest(body=body), self._temp_img2_home({}) as home:
                package = (home / "fake-package").resolve()
                package.mkdir()
                shutil.copyfile(original_root / "character.py", package / "character.py")
                sentinel = package / "zz_colltest.py"
                sentinel.write_bytes(contents)
                writes = []

                def watched_open(path, mode="r", *args, **kwargs):
                    if any(flag in mode for flag in "wax+"):
                        if path.is_relative_to(original_root):
                            self.fail(f"temporary domain wrote inside the installed package: {path}")
                        if path.is_relative_to(package):
                            writes.append(path)
                    return original_open(path, mode, *args, **kwargs)

                with mock.patch.object(domains, "__file__", str(package / "__init__.py")), \
                        mock.patch.object(domains, "_PACKAGE_DIR", package), \
                        mock.patch.object(Path, "open", watched_open):
                    if "specCollection" in body:
                        with self.assertRaisesRegex(DomainRegistryError, "specCollection"):
                            self._with_temp_domain("colltest", body, registered_domains)
                    else:
                        found = self._with_temp_domain("colltest", body, registered_domains)
                        self.assertEqual(sorted(found), ["character", "colltest"])
                self.assertEqual(sentinel.read_bytes() if sentinel.is_file() else None, contents)
                self.assertEqual(writes, [])

    def test_a_broken_registry_degrades_the_state_cli_instead_of_killing_it(self) -> None:
        """extract-animated-character D8: state.py builds its --profile choices from
        registered_domains() at argparse-construction time, which every subcommand runs. A registry
        collision (a plugin claiming an in-repo id) must degrade init's choices to generic-only,
        not take `status`/`mark` down for every profile on the machine -- the same hazard shape
        targets.py:14-19 documents avoiding."""
        import subprocess
        import sys as _sys
        with self._temp_img2_home({"dupe": {"id": "character"}}):
            env = dict(os.environ)
            proc = subprocess.run(
                [_sys.executable, str(ROOT.parent / "forge" / "state.py"), "init", "--help"],
                capture_output=True, text=True, env=env, cwd=ROOT.parent,
            )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        # Intentional change (textured default): the degraded choice set is the base profiles
        # generic, textured and the explicit procedural-generic, not generic alone.
        self.assertIn("--profile {generic,textured,procedural-generic}", proc.stdout)
        self.assertNotIn("declared twice", proc.stderr)

    @contextlib.contextmanager
    def _temp_img2_home(self, plugins: dict[str, dict]):
        """A disposable $IMG2_HOME holding exactly `plugins` ({registry_id: domain_entry})."""
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            rows = []
            for registry_id, domain_entry in plugins.items():
                rows.append({"id": registry_id})
                plugin_dir = home / "plugins" / registry_id
                plugin_dir.mkdir(parents=True)
                (plugin_dir / "domain.json").write_text(json.dumps(domain_entry), encoding="utf-8")
            (home / "plugins.json").write_text(
                json.dumps({"version": 1, "plugins": rows}), encoding="utf-8"
            )
            prior = os.environ.get("IMG2_HOME")
            os.environ["IMG2_HOME"] = str(home)
            try:
                yield home
            finally:
                if prior is None:
                    os.environ.pop("IMG2_HOME", None)
                else:
                    os.environ["IMG2_HOME"] = prior

    @staticmethod
    def _with_temp_domain(stem: str, body: str, action):
        """Run the in-repo loader against a disposable module directory."""
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp)
            shutil.copyfile(domains._PACKAGE_DIR / "character.py", package / "character.py")
            (package / f"zz_{stem}.py").write_text(textwrap.dedent(body) + "\n", encoding="utf-8")
            with mock.patch.object(domains, "_PACKAGE_DIR", package):
                return action()


class UntrustedSources(unittest.TestCase):
    """plugins.json and each plugin's domain.json are external input. Every malformed, undecodable or
    unreadable form is a DomainRegistryError naming the file -- never a raw exception, which state.py
    cannot degrade around, and never an extra profile choice."""

    VALID = {"plugins": [{"id": "fixture"}]}

    @contextlib.contextmanager
    def home(self, registry, declarations=None):
        """A disposable $IMG2_HOME; bytes are written verbatim, None leaves the file absent."""
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp) / "img2 home"
            home.mkdir()
            if registry is not None:
                (home / "plugins.json").write_bytes(as_bytes(registry))
            for plugin_id, body in (declarations or {}).items():
                (home / "plugins" / plugin_id).mkdir(parents=True)
                if body is not None:
                    (home / "plugins" / plugin_id / "domain.json").write_bytes(as_bytes(body))
            with mock.patch.dict(os.environ, {"IMG2_HOME": str(home)}):
                yield home

    def refusal(self, action) -> str:
        try:
            action()
        except DomainRegistryError as exc:
            return str(exc)
        except Exception as exc:  # noqa: BLE001 -- the defect under test is anything else escaping
            self.fail(f"untyped {type(exc).__name__} escaped: {exc}")
        self.fail("malformed or unreadable input was accepted")

    def test_valid_sources_keep_their_contract(self) -> None:
        for registry in (None, {"version": 1}, {"plugins": None}, {"plugins": []}):
            with self.subTest(registry=registry), self.home(registry):
                self.assertEqual(sorted(registered_domains()), ["character"])
        with self.subTest("capability-only plugin"), self.home(self.VALID, {"fixture": None}):
            self.assertEqual(sorted(registered_domains()), ["character"])
        declaration = {"id": "fixture-dom", "setupSteps": [["fx", "run {plugin_dir}/x"]], "setupAnchorBefore": "a"}
        with self.subTest("supported entry"), self.home(self.VALID, {"fixture": declaration}) as home:
            self.assertEqual(domain_profile("fixture-dom")["setupSteps"],
                             (("fx", f"run {home / 'plugins' / 'fixture'}/x"),))
            message = self.refusal(lambda: domain_profile("cs2"))
            self.assertIn("no installed provider serves profile 'cs2'", message)
            self.assertIsNone(domain_profile("generic"))

    def test_malformed_registry_is_typed_and_supplies_no_choice(self) -> None:
        good = {"id": "fixture"}
        cases = [b"[]", b'"plugins"', b"1", b"null", b"true", json.dumps([good]).encode(),
                 {"plugins": 1}, {"plugins": "fixture"}, {"plugins": ""}, {"plugins": good},
                 {"plugins": [good, 1]}, {"plugins": [good, "fixture"]}, {"plugins": [good, ["fixture"]]},
                 {"plugins": [good, None]}, {"plugins": [good, {}]}, {"plugins": [good, {"id": ""}]},
                 {"plugins": [good, {"id": 5}]}, {"plugins": [good, {"id": True}]},
                 {"plugins": [good, {"id": ["fixture"]}]}, {"plugins": [good, {"id": {"fixture": 1}}]},
                 b"\xff\xfe{}", b"{", b"[" * 100_000, b"1" * 5_000]
        for registry in cases:
            with self.subTest(registry=repr(registry)[:60]), self.home(registry, {"fixture": good}):
                self.assertIn("plugins.json", self.refusal(registered_domains))
                self.refusal(lambda: domain_profile("fixture"))
                self.assertIsNone(domain_profile("generic"))
        # A NUL byte cannot reach the filesystem check; the refusal names that path with the byte escaped.
        with self.home({"plugins": [good, {"id": "fix\u0000ture"}]}, {"fixture": good}):
            message = self.refusal(registered_domains)
            self.assertIn("fix\\x00ture", message)
            self.assertNotIn("\0", message)
            self.refusal(lambda: domain_profile("fixture"))

    def test_malformed_declaration_is_typed_before_key_access_and_names_its_plugin(self) -> None:
        steps = {"id": "fixture", "setupAnchorBefore": "a", "passAnchorBefore": "a"}
        cases = [b"[]", b'"setupSteps"', b"5", b"null", b"\xff", b"{", b"[" * 100_000,
                 {}, {"id": 5}, {"id": ["fixture"]}, {"id": {"fixture": 1}},
                 {**steps, "setupSteps": None}, {**steps, "setupSteps": "ab"}, {**steps, "setupSteps": ["ab"]},
                 {**steps, "passSteps": {"ab": "cd"}}, {**steps, "passSteps": [["a", 5]]},
                 {**steps, "rigSteps": [[1, "cmd"]]}, {**steps, "rigSteps": [["a", "b", "c"]]}]
        where = os.path.join("plugins", "fixture", "domain.json")
        for declaration in cases:
            with self.subTest(declaration=repr(declaration)[:60]), self.home(self.VALID, {"fixture": declaration}):
                self.assertIn(where, self.refusal(registered_domains))
                self.refusal(lambda: domain_profile("fixture"))

    def test_a_declared_spec_collection_must_be_a_usable_name(self) -> None:
        # Present but unusable is refused, never read as "no collection" -- which would quietly
        # assess the selected domain against the generic corpus.
        unusable = [[], {}, None, False, 0, "", ["fixture"], {"fixture": 1}, True, 1, 2.5, " ", " \t",
                    "\n", "\r\n", "\x00", "fix\x00ture"]
        where = os.path.join("plugins", "fixture", "domain.json")
        for value in unusable:
            declaration = {"id": "fixture", "specCollection": value}
            with self.subTest(collection=repr(value)), self.home(self.VALID, {"fixture": declaration}):
                message = self.refusal(registered_domains)
                self.assertIn(where, message)
                self.assertIn("specCollection", message)
                self.assertNotIn("\0", message)
                self.assertIn("specCollection", self.refusal(lambda: domain_profile("fixture")))
                self.assertIsNone(domain_profile("generic"))
        with self.subTest(source="in-repo module"), self.home(None):
            message = self.refusal(lambda: Registry._with_temp_domain(
                "colltest", 'DOMAIN = {"id": "colltest", "specCollection": []}', registered_domains))
            self.assertIn("zz_colltest.py", message)
            self.assertIn("specCollection", message)
        # Absent stays valid (the bundled corpus is chosen later), and a usable name is kept verbatim.
        for declaration, expected in (({"id": "fixture"}, None), ({"id": "fixture", "specCollection": "fixture"},
                                      "fixture"), ({"id": "fixture", "specCollection": " fix ture "}, " fix ture ")):
            with self.subTest(declaration=declaration), self.home(self.VALID, {"fixture": declaration}):
                self.assertEqual(domain_profile("fixture").get("specCollection"), expected)

    def test_blank_domain_declarations_are_refused_by_both_loaders(self) -> None:
        where = os.path.join("plugins", "fixture", "domain.json")
        for registry in (domains, package_domains):
            for blank in (" ", "\t\r\n", "\u00a0\u2003"):
                entry = {"id": blank, "specCollection": "fixture"}
                with self.subTest(loader=registry.__name__, source="plugin", id=blank), \
                        self.home(self.VALID, {"fixture": entry}):
                    with self.assertRaises(registry.DomainRegistryError) as ctx:
                        registry.registered_domains()
                    self.assertIn(where, str(ctx.exception))
                    self.assertIn(f"DOMAIN id {blank!r} must be nonblank", str(ctx.exception))
                    self.assertIsNone(registry.domain_profile("generic"))
                with self.subTest(loader=registry.__name__, source="module", id=blank), \
                        self.home(None) as home, mock.patch.object(registry, "_PACKAGE_DIR", home):
                    (home / "zz_blank.py").write_text(f"DOMAIN = {entry!r}\n", encoding="utf-8")
                    with self.assertRaises(registry.DomainRegistryError) as ctx:
                        registry.registered_domains()
                    self.assertIn("zz_blank.py", str(ctx.exception))
                    self.assertIn(f"DOMAIN id {blank!r} must be nonblank", str(ctx.exception))

    def test_core_profile_ids_are_reserved_for_the_core(self) -> None:
        from textured_profile import BASE_PROFILES

        self.assertEqual(set(BASE_PROFILES), {"generic", "textured"})
        where = os.path.join("plugins", "fixture", "domain.json")
        for registry in (domains, package_domains):
            for reserved in ("generic", "textured", "procedural-generic", "procedural-textured"):
                with self.subTest(mode=registry.__name__, source="declaration", id=reserved), \
                        self.home(self.VALID, {"fixture": {"id": reserved}}):
                    with self.assertRaises(registry.DomainRegistryError) as ctx:
                        registry.registered_domains()
                    message = str(ctx.exception)
                    self.assertIn(where, message)
                    self.assertIn(repr(reserved), message)
                    self.assertIn("reserved", message)
                    self.assertIsNone(registry.domain_profile("generic"))
                with self.subTest(mode=registry.__name__, source="in-repo module", id=reserved), \
                        self.home(None) as home, mock.patch.object(registry, "_PACKAGE_DIR", home):
                    (home / "zz_reserved.py").write_text(f'DOMAIN = {{"id": {reserved!r}}}', encoding="utf-8")
                    with self.assertRaises(registry.DomainRegistryError) as ctx:
                        registry.registered_domains()
                    self.assertIn("zz_reserved.py", str(ctx.exception))
                    self.assertIn(repr(reserved), str(ctx.exception))
            # Do not strip recursively or forbid a harmless procedural prefix.
            for allowed in ("pointer", "Textured", "textured-pointer", "generic2", " fixture ",
                            "procedural-lone", "procedural-procedural-textured"):
                with self.subTest(mode=registry.__name__, allowed=allowed), \
                        self.home(self.VALID, {"fixture": {"id": allowed}}):
                    self.assertEqual(sorted(registry.registered_domains()), sorted(["character", allowed]))
                    self.assertEqual(registry.domain_profile(allowed)["id"], allowed)

    def test_registered_procedural_aliases_cannot_be_claimed(self) -> None:
        cases = [
            ("procedural-character",),
            ("glide", "procedural-glide"),
            ("procedural-glide", "glide"),
            ("procedural-lone", "procedural-procedural-lone"),
            ("procedural-procedural-lone", "procedural-lone"),
        ]
        for registry in (domains, package_domains):
            for ids in cases:
                plugins = {f"fixture-{i}": {"id": name} for i, name in enumerate(ids)}
                inventory = {"plugins": [{"id": name} for name in plugins]}
                with self.subTest(mode=registry.__name__, ids=ids), self.home(inventory, plugins) as home:
                    with self.assertRaises(registry.DomainRegistryError) as ctx:
                        registry.registered_domains()
                    message = str(ctx.exception)
                    for name in ids:
                        self.assertIn(repr(name), message)
                    self.assertIn(str(home / "plugins" / f"fixture-{len(ids) - 1}" / "domain.json"), message)
                    self.assertIsNone(registry.domain_profile("generic"))

    def _init(self, home: Path, *selection: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-B", str(ROOT / "state.py"), "init", "--state", "state.json", "--reference",
             "synthetic.png", *selection],
            cwd=home.parent, env=dict(os.environ, HOME=str(home.parent), IMG2_HOME=str(home),
                                      IMG2_TEXTURED_GENERATOR="off"),
            capture_output=True, text=True, timeout=15, check=False,
        )

    def test_blank_step_fields_are_denied_before_selected_state_creation(self) -> None:
        declaration = {"id": "fixture", "setupAnchorBefore": "image-analysis", "passAnchorBefore": "render-capture"}
        for key in ("setupSteps", "passSteps", "rigSteps"):
            for blank in ("", " \t\n"):
                for column, row in (("id", [blank, "Do this"]), ("command", ["review-domain", blank])):
                    rows = [["valid-row", "First action"], row]
                    with self.subTest(key=key, blank=blank, column=column), \
                            self.home(self.VALID, {"fixture": {**declaration, key: rows}}) as home:
                        write_png(home.parent / "synthetic.png", 32, 24, lambda x, y: (x * 7, y * 9, 96))
                        broken = home / "plugins" / "fixture" / "domain.json"
                        before = ((home / "plugins.json").read_bytes(), broken.read_bytes())
                        selected = self._init(home, "--domain", "fixture")
                        self.assertEqual(selected.returncode, 2, selected.stdout or selected.stderr)
                        self.assertFalse((home.parent / "state.json").exists())
                        self.assertIn("state error:", selected.stderr)
                        self.assertIn(str(broken), selected.stderr)
                        self.assertIn(f"{key}[1]", selected.stderr)
                        self.assertIn(column, selected.stderr)
                        self.assertNotIn("Traceback", selected.stderr)
                        message = self.refusal(lambda: domain_profile("fixture"))
                        self.assertIn(f"{key}[1]", message)
                        generic = self._init(home, "--profile", "procedural-generic")
                        self.assertEqual(generic.returncode, 0, generic.stderr)
                        state = json.loads((home.parent / "state.json").read_bytes())
                        self.assertEqual((state["profile"], state["currentStep"]), ("generic", "image-analysis"))
                        self.assertEqual(((home / "plugins.json").read_bytes(), broken.read_bytes()), before)

    def test_nonblank_step_fields_keep_spacing_and_empty_lists_contribute_nothing(self) -> None:
        rows = {
            "setupSteps": ["review  domain", "  Read the local  review contract  "],
            "passSteps": ["review  pass", "  Check the local  pass evidence  "],
            "rigSteps": ["review  rig", "  Check the local  rig evidence  "],
        }
        for contribute, expected in ((True, 27), (False, 23)):
            declaration = {"id": "fixture", "setupAnchorBefore": "image-analysis", "passAnchorBefore": "render-capture",
                           **{key: [row] if contribute else [] for key, row in rows.items()}}
            with self.subTest(contribute=contribute), self.home(self.VALID, {"fixture": declaration}) as home:
                write_png(home.parent / "synthetic.png", 32, 24, lambda x, y: (x * 7, y * 9, 96))
                selected = self._init(home, "--profile", "procedural-fixture")
                self.assertEqual(selected.returncode, 0, selected.stderr)
                state = json.loads((home.parent / "state.json").read_bytes())
                self.assertEqual((state["profile"], len(state["checklist"])), ("fixture", expected))
                if contribute:
                    commands = {entry["id"]: entry["command"] for entry in state["checklist"]}
                    for step_id, command in rows.values():
                        self.assertEqual(commands[step_id], command)
                    step_id, command = rows["setupSteps"]
                    self.assertEqual(state["currentStep"], step_id)
                    self.assertIn(f"next command: {command}\n", selected.stdout)

    def test_filesystem_errors_are_typed_even_where_permissions_do_not_bind(self) -> None:
        """EACCES is simulated so the check holds as root; the CLI test also locks a real directory."""
        real_stat, real_read = os.stat, Path.read_text

        def denied(target):
            return OSError(errno.EACCES, os.strerror(errno.EACCES), str(target))

        for name, target in (("registry", "plugins.json"), ("declaration", "domain.json")):
            with self.home(self.VALID, {"fixture": {"id": "fixture"}}) as home:
                path = home / target if name == "registry" else home / "plugins" / "fixture" / target

                def stat(candidate, *args, **kwargs):
                    if os.fspath(candidate) == str(path):
                        raise denied(path)
                    return real_stat(candidate, *args, **kwargs)

                def read_text(self_, *args, **kwargs):
                    if str(self_) == str(path):
                        raise denied(path)
                    return real_read(self_, *args, **kwargs)

                with self.subTest(check=name), mock.patch("os.stat", stat):
                    self.assertIn(target, self.refusal(registered_domains))
                with self.subTest(read=name), mock.patch.object(Path, "read_text", read_text):
                    self.assertIn(target, self.refusal(registered_domains))

    def test_the_source_is_named_without_raw_control_characters(self) -> None:
        plugin_id = "fix\x1b[31mture\nx"
        registry = {"plugins": [{"id": plugin_id}]}
        with self.home(registry, {plugin_id: b"[]"}):
            message = self.refusal(registered_domains)
        # Names the plugin's file, with the id's control characters escaped rather than emitted.
        self.assertIn(repr(os.path.join(plugin_id, "domain.json"))[1:-1], message)
        self.assertNotIn("\x1b", message)
        self.assertNotIn("\n", message)


def as_bytes(value) -> bytes:
    return value if isinstance(value, bytes) else json.dumps(value).encode("utf-8")

    def test_reserved_base_step_ids_are_rejected_at_load(self) -> None:
        from workflow_state import FINAL_STEPS, PASS_STEPS, POST_RIG_STEPS, SETUP_STEPS
        from textured_profile import DELIVER_STEPS, TEXTURED_STEPS
        from domains import RESERVED_BASE_STEP_IDS

        expected_base = {
            step_id
            for group in (SETUP_STEPS, PASS_STEPS, FINAL_STEPS, POST_RIG_STEPS, TEXTURED_STEPS, DELIVER_STEPS)
            for step_id, _ in group
        }
        self.assertEqual(RESERVED_BASE_STEP_IDS, expected_base)

        for key, extra in (
            ("rigSteps", {}),
            ("setupSteps", {"setupAnchorBefore": "local-spec-search"}),
            ("passSteps", {"passAnchorBefore": "build-current-pass"}),
        ):
            for reserved_id in ("post-rig-plugin-gates", "plugin-gates"):
                declaration = {"id": "fixture", **extra, key: [[reserved_id, "echo hi"]]}
                with self.subTest(key=key, reserved_id=reserved_id), self.home(self.VALID, {"fixture": declaration}):
                    message = self.refusal(registered_domains)
                    self.assertIn(reserved_id, message)
                    self.assertIn("reserved base step id", message)


if __name__ == "__main__":
    unittest.main()
