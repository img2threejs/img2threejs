#!/usr/bin/env python3
"""First use, end to end: empty setup, the preflight decision, the sleeve bore input, a measured part."""

from __future__ import annotations

import ast
import hashlib
import json
import math
import os
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from forge.stage2_spec.detail_shapes import stepped_sleeve  # noqa: E402

if __package__:
    from . import test_detail_construction_runtime as runtime
    from . import test_detail_search as search_tests
    from .showcase_test_support import showcase_root
    from .test_detail_entry import manual_section, tiny_png
else:
    import test_detail_construction_runtime as runtime
    import test_detail_search as search_tests
    from showcase_test_support import showcase_root
    from test_detail_entry import manual_section, tiny_png

FENCE = re.compile(r"^```(?:sh|bash)\n(.*?)^```$", re.MULTILINE | re.DOTALL)
PREFLIGHT = "python3 forge/preflight.py\n```\n"
CONVERSION = re.compile(r"(\d+(?:\.\d+)?) *(?:→|->) *(\d+(?:\.\d+)?)")
QUERIES = (
    "shouldered ferrule bore measured inner diameter of 4.5 with a step",
    "Đường kính trong của bạc đỡ có bậc đo được 4.5, vậy tôi nhập bán kính lỗ bao nhiêu?",
    "ống lót có bậc, đường kính trong đo được 4.5, nhập bore bao nhiêu?",
)
# Refusal by permissions needs POSIX modes and a user they bind; elsewhere only those cases skip.
CAN_LOCK = hasattr(os, "geteuid") and os.geteuid() != 0
LOCK_REASON = "needs POSIX permissions enforced on a non-root user"
SEGMENTS = 64
BANDS = ((1.3, 6.0), (1.7, 7.5))  # outer radii stay above both bore inputs below
# An instruction to wait for, or first prove, a clean absence: the manual gate, never the agent's.
ABSENCE_GATE = re.compile(
    r"\b(?:only (?:continue |proceed )?(?:if|once|when|after)|"
    r"(?:first |must |require )+(?:prove|confirm|check|verify))\b"
    r"[^.!?]*(?:\b(?:clean )?absence\b|\b(?:both|neither)\b[^.!?]*"
    r"(?:roots?|img2_home)[^.!?]*(?:absent|missing|exists?))")
# The agent's decision, worded per document (INSTALL, then SKILL); each wording is one whole clause.
UNRELATED_ROWS = r"report unrelated `?blocked`? (?:plugin )?rows"
INSTALL_ROWS = (rf"{UNRELATED_ROWS}, including damage or ambiguity, "
                r"without blocking `init` or `next` or proving absence")
AGENT_DECISIONS = {
    "unrelated blocked rows do not veto init or next": (INSTALL_ROWS, r"they do not veto `init` or `next`"),
    "they need no proof of absence": (
        INSTALL_ROWS, r"continue without repair or proof of absence(?: under \[standalone preflight\]\([^()\s]+\))?"),
}
STOP_SUBJECTS = r"(?:a blocked requested domain or any other error|any other error or a blocked requested domain)"


def prose(text: str) -> str:
    return " ".join(text.split())


def full_sentences(text: str) -> list[str]:
    """Sentences ended by a full stop, so a clause after a semicolon keeps its subject."""
    return re.split(r"(?<=[.!?])\s+", prose(text))


def clauses(text: str) -> list[str]:
    """Lowercased clauses ended by . ; : ! or ?, wherever the source wraps them."""
    return [c for c in re.split(r"[.;:!?](?:\s+|$)", prose(text).lower()) if c]


def one_sentence(case: unittest.TestCase, text: str, pattern: str) -> str:
    """The single sentence of a passage that matches pattern, wherever the source wraps it."""
    found = [s for s in full_sentences(text) if re.search(pattern, s)]
    case.assertEqual(len(found), 1, f"one sentence should say {pattern!r}: {found}")
    return found[0]


def staged_search(case: unittest.TestCase) -> search_tests.DetailSearchTest:
    """The real lookup CLI in an isolated copy with an empty IMG2_HOME, staged as test_detail_search does."""
    staged = search_tests.DetailSearchTest("test_construction_symptoms_surface_reviewed_local_methods")
    staged.setUp()
    case.addCleanup(staged.doCleanups)
    return staged


def skill_section(skill: str, heading: str) -> str:
    match = re.search(rf"^## {re.escape(heading)}[^\n]*\n(.*?)(?=^## |\Z)", skill, re.MULTILINE | re.DOTALL)
    return match[1] if match else ""


def manual_preflight_decision() -> str:
    """The manual decision from the preflight command down to the next action."""
    return manual_section().partition("forge/preflight.py\"\n```\n")[2]


def exit_zero_branch(text: str) -> str:
    """What one decision says for exit 0: from its own sentence to the sentence that opens exit 1."""
    branch = re.search(r"(?:^|(?<=[.:] ))Exit 0\b(.*?)(?=(?<=[.:] )Exit 1\b)", prose(text))
    return branch[0] if branch else ""


def sentences(text: str) -> list[str]:
    """The prose sentences of a passage, without its code blocks."""
    return re.split(r"(?<=[.;])\s+", prose(re.sub(r"^```.*?^```$", "", text, flags=re.MULTILINE | re.DOTALL)))


def slug(heading: str) -> str:
    """GitHub's anchor for a Markdown heading."""
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


def absence_check(text: str) -> str:
    """The one documented command that reads IMG2_HOME and IMG2_HARNESS_DIR, before the next action."""
    blocks = [body for body in FENCE.findall(text.split("python3 -B \"$SKILL/forge/state.py\"")[0])
              if "IMG2_HARNESS_DIR" in body]
    return blocks[0] if len(blocks) == 1 else ""


class Home:
    """A disposable HOME with IMG2_HOME / IMG2_HARNESS_DIR set, left to their defaults or pointed elsewhere."""

    def __init__(self, root: Path, *, home_env: bool, harness_env: bool) -> None:
        self.root = root
        self.user = root / "user"
        self.user.mkdir()
        shim = root / "bin"
        shim.mkdir()
        (shim / "python3").symlink_to(sys.executable)
        self.home = root / "img2" if home_env else self.user / ".img2"
        self.harness = root / "harness" if harness_env else self.home / "harness"
        self.env = {"PATH": f"{shim}{os.pathsep}{os.environ['PATH']}", "HOME": str(self.user)}
        if home_env:
            self.env["IMG2_HOME"] = str(self.home)
        if harness_env:
            self.env["IMG2_HARNESS_DIR"] = str(self.harness)

    def write(self, path: Path, text: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def run(self, *command: str | Path, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(command, cwd=cwd or self.root, env=self.env, capture_output=True, text=True,
                              timeout=60, check=False)

    def preflight(self, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
        return self.run(sys.executable, "-B", ROOT / "forge" / "preflight.py", cwd=cwd)

    def decide(self, block: str, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
        return self.run("sh", "-c", block, cwd=cwd)


# What a user may really have under the optional setup, each as a change to an empty home.
SETUPS: dict[str, Callable[[Home], None]] = {
    "empty": lambda h: None,
    "invalid selectors": lambda h: h.write(h.home / "runtime" / "selectors.json", "{not json"),
    "damaged registry and lock": lambda h: (h.write(h.home / "plugins.json", "["),
                                             h.write(h.harness / "plugins.lock.json", "[")),
    "harness only": lambda h: h.harness.mkdir(parents=True),
    "home only": lambda h: h.home.mkdir(parents=True),
    "dangling home link": lambda h: (h.home.parent.mkdir(parents=True, exist_ok=True),
                                      h.home.symlink_to(h.root / "gone")),
    "dangling harness link": lambda h: (h.harness.parent.mkdir(parents=True, exist_ok=True),
                                         h.harness.symlink_to(h.root / "gone")),
}
MODES = {"both overridden": (True, True), "defaults": (False, False),
         "home overridden": (True, False), "harness overridden": (False, True)}


def pinned_empty_selection(home: Home, selected: list[str]) -> None:
    """A valid owner-only selection pinned to valid harness locks, over a valid empty registry."""
    locks = {"dependencies.lock.json": "{}\n", "plugins.lock.json": '{"schema":1,"plugins":[]}\n'}
    for name, text in locks.items():
        home.write(home.harness / name, text)
    digest = {name: hashlib.sha256((home.harness / name).read_bytes()).hexdigest() for name in locks}
    home.write(home.home / "plugins.json", '{"version":1,"plugins":[]}\n')
    selectors = home.home / "runtime" / "selectors.json"
    home.write(selectors, json.dumps({
        "schema": 1, "lockDigest": digest["dependencies.lock.json"],
        "pluginsLockDigest": digest["plugins.lock.json"], "selectedPlugins": selected, "env": {},
        "createdAt": "2026-01-01T00:00:00Z"}))
    selectors.chmod(0o600)


def snapshot(home: Home) -> dict[str, tuple[int, bytes | None]]:
    """Every path's mode and, for files, its bytes: what a read-only check must leave alone."""
    return {str(path.relative_to(home.root)): (path.lstat().st_mode,
                                               path.read_bytes() if path.is_file() and not path.is_symlink() else None)
            for path in home.root.rglob("*")}


class PreflightDecisionTest(unittest.TestCase):
    """Exercise the manual refusal and the agent's independent generic path."""

    def home(self, mode: str, setup: str) -> Home:
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        home_env, harness_env = MODES[mode]
        home = Home(Path(scratch.name).resolve(), home_env=home_env, harness_env=harness_env)
        SETUPS[setup](home)
        return home

    def manual_check(self) -> str:
        block = absence_check(manual_preflight_decision())
        self.assertTrue(block, "The manual walkthrough needs one check of both locations before init")
        return block

    def test_the_manual_puts_its_absence_check_before_starting_the_run(self) -> None:
        text = manual_preflight_decision()
        block = self.manual_check()
        before, after = map(prose, text.split(block, 1))
        self.assertLess(text.index(block), text.index("mkdir"))
        self.assertRegex(before, r"Exit 1.*manual clean-setup example: continue without repair only if "
                                 r".*unrelated plugins.*read-only check exits 0")
        self.assertRegex(after, r"Anything else stops this manual example until you report it")
        for refusal in ("invalid selectors", "damaged", "partial", "ambiguous", "unreadable",
                        "dangling link", "relative path", "any other error"):
            with self.subTest(refusal=refusal):
                self.assertIn(refusal, after.split("Start the run:", 1)[0])
        self.assertIn("Do not repair, install or authorize", after)
        self.assertRegex(prose(manual_section()), r"stop conditions are for the manual clean-setup example only")
        self.assertIn("../SKILL.md#profile-preflight-once-per-run-before-forgenextpy", manual_section())

    def test_the_agent_preflight_reports_unrelated_blocks_without_an_absence_gate(self) -> None:
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        section = skill_section(skill, "Profile preflight")
        decision = prose(section.partition(PREFLIGHT)[2].strip().split("\n\n", 1)[0])
        self.assertRegex(decision, r"Exit 0 covers only selected domains.*empty selection can hide a corrupt "
                                   r"unused registry.*does not certify a healthy install or clear an unselected domain")
        self.assertRegex(decision, r"new, explicit standalone `procedural-generic` run, report unrelated `blocked` "
                                   r"rows separately, even on exit 1.*damage or ambiguity\. "
                                   r"They do not veto `init` or `next`")
        self.assertRegex(decision, r"Continue without repair or proof of absence")
        self.assertRegex(decision, r"Stop on any other error or a blocked requested domain")
        self.assertIn("Never silently substitute generic for a missing domain", decision)
        self.assertIn("Do not install, authorize, call providers on this lane", decision)
        self.assertNotIn("only a plugin missing upstream", skill)
        self.assert_agent_rule(decision)
        for passage in (skill.split("\n## ", 1)[0], section, skill_section(skill, "Single-image procedural entry")):
            # Forbid moving either the old shell gate or a prose-only equivalent into another entry step.
            self.assertFalse(any("IMG2_HARNESS_DIR" in block or "lstat" in block for block in FENCE.findall(passage)))
            self.assertNotRegex(prose(passage).lower(), ABSENCE_GATE)

    def assert_agent_rule(self, text: str) -> None:
        """What either document tells an agent starting standalone `procedural-generic`, in its own words."""
        lower = prose(text).lower()
        self.assertNotRegex(lower, ABSENCE_GATE, "the agent never waits for, or proves, absence")
        with self.subTest(agent_rule="unrelated blocked rows are reported"):
            self.assertRegex(lower, rf"\b{UNRELATED_ROWS}\b")
        # Each decision must be a whole clause, so a stray token or a neighbouring clause cannot supply it.
        parts = clauses(text)
        for intent, wordings in AGENT_DECISIONS.items():
            with self.subTest(agent_rule=intent):
                self.assertTrue(any(re.fullmatch(w, c) for w in wordings for c in parts),
                                f"no clause says it as one of {wordings}: {parts}")
        with self.subTest(agent_rule="a blocked requested domain and any other error must both stop"):
            stops = [c for c in parts if re.search(r"\bblocked requested domain\b", c)]
            self.assertEqual(len(stops), 1, f"one clause decides a blocked requested domain: {stops}")
            self.assertRegex(stops[0], rf"^(?:stop on {STOP_SUBJECTS}|{STOP_SUBJECTS} must (?:still )?stop)$")
        with self.subTest(agent_rule="generic never stands in for a requested domain"):
            self.assertRegex(lower, r"\bnever (?:silently )?substitute generic for a (?:missing|requested) domain\b")

    def test_the_install_guide_gives_the_agent_the_skill_rule_not_the_manual_gate(self) -> None:
        paragraphs = [p for p in manual_section().split("\n\n") if "agent-driven" in p]
        self.assertEqual(len(paragraphs), 1, "one paragraph tells the agent path from the manual example")
        agent = paragraphs[0]
        self.assertIn("../SKILL.md#profile-preflight-once-per-run-before-forgenextpy", agent)
        self.assertNotIn("```", agent)
        self.assert_agent_rule(agent.partition("agent-driven")[2])
        # The manual example keeps its own gate, after the agent paragraph and untouched by its rule.
        self.assertLess(manual_section().index(agent), manual_section().index(self.manual_check()))

    def test_exit_zero_with_nothing_selected_prints_the_same_over_a_corrupt_unused_registry(self) -> None:
        for mode in MODES:
            with self.subTest(mode=mode):
                home = self.home(mode, "empty")
                pinned_empty_selection(home, [])
                pins = {name: hashlib.sha256((home.harness / name).read_bytes()).hexdigest()
                        for name in ("dependencies.lock.json", "plugins.lock.json")}

                def checked() -> subprocess.CompletedProcess[str]:
                    before = snapshot(home)
                    result = home.preflight()
                    self.assertEqual(snapshot(home), before, "The preflight is read-only")
                    self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                    return result

                healthy = checked()
                self.assertEqual(healthy.stdout.count("not installed by choice"), 5, healthy.stdout)
                home.write(home.home / "plugins.json", "{not json")  # the only change
                corrupt = checked()
                self.assertEqual(corrupt.stdout, healthy.stdout, "Exit 0 cannot tell these apart")
                self.assertEqual(json.loads((home.home / "runtime" / "selectors.json").read_bytes())["pluginsLockDigest"],
                                 pins["plugins.lock.json"])
                self.assertEqual({name: hashlib.sha256((home.harness / name).read_bytes()).hexdigest()
                                  for name in pins}, pins, "Still the pinned locks")
                self.assertNotEqual(home.decide(self.manual_check()).returncode, 0,
                                    "the manual clean-absence check does not pass an existing home")
                self.assert_agent_starts_generic(home)
                # Control: the same corruption under a selected domain is reported, so only selection hid it.
                control = self.home(mode, "empty")
                pinned_empty_selection(control, ["cs2"])
                control.write(control.home / "plugins.json", "{not json")
                shown = control.preflight()
                self.assertEqual(shown.returncode, 1, shown.stdout + shown.stderr)
                self.assertIn("registry-or-plugins-lock-invalid-or-missing", shown.stdout)
                self.assert_requested_domain_refuses(control)

    def test_the_manual_exit_zero_branch_says_what_it_does_not_prove(self) -> None:
        before = manual_preflight_decision().split(self.manual_check(), 1)[0]
        branch = exit_zero_branch(before).lower()
        self.assertTrue(branch, "Keep an exit 0 branch of its own before the exit 1 branch")
        self.assertRegex(branch, r"\bonly\b[^.]*\bselected\b", "exit 0 covers selected domains only")
        self.assertRegex(branch, r"none (is |are )?selected[^.]*same[^.]*corrupt[^.]*unused registry")
        self.assertRegex(branch, r"never\b[^.]*healthy[^.]*unselected domain[^.]*error")
        self.assertRegex(branch, r"even on (exit )?0[^.]*stop and report[^.]*damage[^.]*partial[^.]*"
                                 r"ambiguous[^.]*other error")
        stop = branch.index("stop and report")
        go_on = re.search(r"\botherwise\b[^.]*new, explicit standalone `procedural-generic` request", branch)
        self.assertTrue(go_on and go_on.start() > stop, "go on after applying the stop rule, for a new explicit run")
        self.assertNotRegex(branch, r"\b(detects?|catch(es)?|finds?|reports?) (every|all|any)\b")
        for name in ("SKILL.md", "README.md", "docs/INSTALL.md"):
            with self.subTest(unconditional=name):
                self.assertNotRegex(prose((ROOT / name).read_text(encoding="utf-8")),
                                    r"(?i)exit(s)? 0[:,]? *(then )?(continue|carry on|go on)\b")

    def test_exit_one_prints_the_same_for_empty_and_damaged_setup_so_the_check_must_decide(self) -> None:
        for mode in MODES:
            with self.subTest(mode=mode):
                shown = {setup: self.home(mode, setup).preflight() for setup in ("empty", "damaged registry and lock",
                                                                                   "invalid selectors")}
                for setup, result in shown.items():
                    self.assertEqual(result.returncode, 1, (setup, result.stdout, result.stderr))
                self.assertEqual(shown["empty"].stdout, shown["damaged registry and lock"].stdout)
                self.assertNotEqual(shown["empty"].stdout, shown["invalid selectors"].stdout)

    def assert_agent_starts_generic(self, home: Home) -> None:
        work = home.root / "new project"
        work.mkdir()
        image = tiny_png(work / "red block.png")
        state = work / ".img2threejs" / "state.json"
        before = snapshot(home)
        result = home.run(sys.executable, "-B", ROOT / "forge/state.py", "init", "--reference", image.name,
                          "--profile", "procedural-generic", "--spec", "object-sculpt-spec.json", cwd=work)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        created = snapshot(home)
        self.assertEqual(created.keys() - before.keys(), {"new project/.img2threejs",
                                                          "new project/.img2threejs/state.json"})
        self.assertEqual({key: created[key] for key in before}, before, "init did not repair the plugin setup")
        stored = json.loads(state.read_bytes())
        self.assertEqual((stored["profile"], stored["artifacts"]["reference"]), ("generic", image.name))
        next_step = home.run(sys.executable, "-B", ROOT / "forge/next.py", "--state", state, cwd=work)
        self.assertEqual(next_step.returncode, 0, next_step.stdout + next_step.stderr)
        self.assertIn("LOCAL_STATE status=active step=image-analysis", next_step.stdout)
        self.assertEqual(snapshot(home), created, "next is a read-only handoff")

    def assert_requested_domain_refuses(self, home: Home) -> None:
        before = snapshot(home)
        state = home.root / "selected" / "state.json"
        result = home.run(sys.executable, "-B", ROOT / "forge/state.py", "init", "--reference", "photo.png",
                          "--profile", "procedural-cs2", "--state", state)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("invalid choice: 'procedural-cs2'", result.stderr)
        self.assertEqual(snapshot(home), before, "refused domain wrote no state")

    def test_manual_refuses_nonempty_setups_while_agent_generic_can_start(self) -> None:
        block = self.manual_check()
        for mode in MODES:
            for setup in SETUPS:
                with self.subTest(mode=mode, setup=setup):
                    home = self.home(mode, setup)
                    before = snapshot(home)
                    preflight = home.preflight()
                    self.assertEqual(preflight.returncode, 1, preflight.stdout + preflight.stderr)
                    self.assertRegex(preflight.stdout, r"(?m)^cs2\s+.*\bblocked\b")
                    result = home.decide(block)
                    self.assertEqual(result.returncode == 0, setup == "empty", (result.stdout, result.stderr))
                    self.assertEqual(snapshot(home), before, "The preflight and absence check are read-only")
                    self.assert_agent_starts_generic(home)
                    self.assert_requested_domain_refuses(home)

    def claimed(self, plugins: str) -> Home:
        """A selected cs2 claimed by each named plugin, none of them in the pinned plugin lock."""
        home = self.home("both overridden", "empty")
        pinned_empty_selection(home, ["cs2"])
        home.write(home.home / "plugins.json",
                   json.dumps({"version": 1, "plugins": [{"id": plugin} for plugin in plugins]}))
        for plugin in plugins:
            home.write(home.home / "plugins" / plugin / "domain.json", '{"id":"cs2"}')
        return home

    def profiles(self, home: Home) -> set[str]:
        """The `--profile` choices `state.py init` offers under this setup; asking writes nothing."""
        before = snapshot(home)
        shown = home.run(sys.executable, "-B", ROOT / "forge/state.py", "init", "--help")
        self.assertEqual(shown.returncode, 0, shown.stdout + shown.stderr)
        self.assertEqual(snapshot(home), before)
        return set(re.search(r"--profile \{([^}]*)\}", shown.stdout)[1].split(","))

    def test_ambiguous_domain_claims_do_not_veto_generic_or_admit_the_requested_domain(self) -> None:
        single, home = self.claimed("a"), self.claimed("ab")
        # The missing lock entry blocks cs2 either way: the preflight rows cannot show the second claim.
        shown = [setup.preflight() for setup in (single, home)]
        for preflight in shown:
            self.assertEqual(preflight.returncode, 1, preflight.stdout + preflight.stderr)
            self.assertRegex(preflight.stdout, r"(?m)^cs2\s+.*\bblocked\b")
        self.assertEqual(shown[0].stdout, shown[1].stdout, "the preflight does not diagnose the duplicate")
        # The registry does. Control: one claim registers the profile. Whether init should then admit
        # it despite the missing lock entry is not this test's question, so that init is not run.
        self.assertIn("procedural-cs2", self.profiles(single))
        self.assertNotIn("procedural-cs2", self.profiles(home))
        before = snapshot(home)
        refused = home.run(sys.executable, "-B", ROOT / "forge/state.py", "init", "--reference", "photo.png",
                           "--domain", "cs2", "--state", home.root / "selected" / "state.json")
        self.assertEqual(refused.returncode, 2, refused.stdout + refused.stderr)
        self.assertIn("domain id 'cs2' is declared twice", refused.stderr)
        self.assertEqual(snapshot(home), before, "the ambiguous domain wrote no state")
        self.assertNotEqual(home.decide(self.manual_check()).returncode, 0)
        self.assert_agent_starts_generic(home)
        self.assert_requested_domain_refuses(home)

    @unittest.skipUnless(CAN_LOCK, LOCK_REASON)
    def test_documented_check_stops_when_the_location_cannot_be_read(self) -> None:
        home = self.home("defaults", "empty")
        home.user.chmod(0)
        self.addCleanup(home.user.chmod, 0o700)
        self.assertNotEqual(home.decide(self.manual_check()).returncode, 0)

    def test_documented_check_stops_for_every_spelling_of_a_dangling_link(self) -> None:
        block = self.manual_check()
        for variable in ("IMG2_HOME", "IMG2_HARNESS_DIR"):
            for spelling in ("link", "link/", "link/.", "./link"):
                with self.subTest(variable=variable, spelling=spelling):
                    home = self.home("both overridden", "empty")
                    (home.root / "link").symlink_to(home.root / "gone")
                    home.env[variable] = f"{home.root}/{spelling}"
                    self.assertEqual(home.preflight().returncode, 1)
                    self.assertNotEqual(home.decide(block).returncode, 0)

    def test_documented_check_stops_for_a_relative_path_that_depends_on_the_working_directory(self) -> None:
        block = self.manual_check()
        for variable in ("IMG2_HOME", "IMG2_HARNESS_DIR"):
            with self.subTest(variable=variable):
                home = self.home("both overridden", "empty")
                home.env[variable] = "relative"
                # The same environment means different things from a clean and from a damaged directory.
                damaged = home.root / "elsewhere"
                home.write(damaged / "relative" / "runtime" / "selectors.json", "{not json")
                for cwd in (home.root, damaged):
                    self.assertEqual(home.preflight(cwd).returncode, 1)
                    self.assertNotEqual(home.decide(block, cwd).returncode, 0, cwd)

    def test_documented_check_stops_under_a_dangling_link(self) -> None:
        home = self.home("both overridden", "empty")
        (home.root / "mount").symlink_to(home.root / "gone")
        home.env["IMG2_HOME"] = str(home.root / "mount" / "img2")
        self.assertEqual(home.preflight().returncode, 1, "the preflight sees an empty home")
        self.assertNotEqual(home.decide(self.manual_check()).returncode, 0)


class EntryGuidanceTest(unittest.TestCase):
    """The first lines, the plugin note, the README handoff and the changelog say what really happens."""

    SKILL = (ROOT / "SKILL.md").read_text(encoding="utf-8")

    def test_the_lead_runs_the_preflight_before_initial_setup(self) -> None:
        lead = self.SKILL.split("\n# ", 1)[1].split("\n\n", 2)[1]
        text = prose(lead)
        for term in ("authorized image", "Resume existing state", "never a new `init`", "no mesh provider or installer",
                     "procedural-generic", "keep the recorded permission lane"):
            with self.subTest(term=term):
                self.assertIn(term, text)
        steps = ("measure-only", "Look at the image first", "preflight", "`forge/state.py init` once")
        for term in steps:
            self.assertIn(term, text)
        order = [text.index(term) for term in steps]
        self.assertEqual(order, sorted(order), "image, then preflight, then the one init")
        heading = re.search(r"^## (Profile preflight[^\n]*)$", self.SKILL, re.MULTILINE)[1]
        self.assertIn(f"#{slug(heading)}", re.findall(r"\]\(([^)\s]+)\)", lead))

    def test_unserved_objects_take_the_generic_path_without_an_augmentation_or_a_stop(self) -> None:
        section = skill_section(self.SKILL, "Domain plugins").split("\n### The img2 harness\n", 1)[0]
        self.assertRegex(prose(section), r"no plugin serves[^.]*no domain was requested[^.]*generic path"
                                         r"[^.]*no augmentation[^.]*not an error or a blocked run")
        self.assertIn("A blocked requested domain is not a generic run.", section)
        self.assertFalse([s for s in sentences(section) if "generic" in s and "command" in s],
                         "Only spec authoring should prescribe a command or version-specific workaround")
        for recipe in ("new_sculpt_spec", "--domain", "--augmentation", "```"):
            with self.subTest(no_new_recipe=recipe):
                self.assertNotIn(recipe, section)
        authoring = skill_section(self.SKILL, "The Loop").split("3. Author the spec from the assessment:", 1)[1]
        stock, _, domain = prose(authoring.split("\n4. ", 1)[0]).partition("Installed domains only")
        self.assertIn("follow the printed command without domain flags", stock)
        commands = re.findall(r"`([^`\n]*new_sculpt_spec\.py[^`\n]*)`", stock)
        self.assertEqual(len(commands), 1, stock)
        self.assertFalse(set(shlex.split(commands[0])) & {"--augmentation", "--domain"})
        self.assertRegex(domain, r"For release 2\.0\.1 only, if the generic command errors on a missing `--augmentation`")

    def test_the_lead_looks_at_the_image_only_with_permission(self) -> None:
        lead = self.SKILL.split("\n# ", 1)[1].split("\n\n", 2)[1]
        first = one_sentence(self, lead, r"(?i)\bimage first\b")
        self.assertRegex(first, r"\bimage first,? (?:only )?(?:if|when|once) (?:permitted|authorized|allowed)\b")
        self.assertNotRegex(first, r"\b(?:even|regardless|whether or not)\b")

    def test_passes_are_built_in_the_pipeline_order(self) -> None:
        source = (ROOT / "forge/stage3_build/orchestrate_passes.py").read_text(encoding="utf-8")
        order = next(ast.literal_eval(node.value) for node in ast.parse(source).body if isinstance(node, ast.Assign)
                     and any(getattr(target, "id", "") == "DEFAULT_PASS_ORDER" for target in node.targets))
        build = one_sentence(self, skill_section(self.SKILL, "Core Promise"), r"\*\*Build\*\*")
        named = re.split(r"\s*(?:→|->)\s*", build.partition(":")[2].strip().rstrip("."))
        self.assertGreater(len(named), 1, f"name the passes in order: {build}")
        # Each name is the start of a pass id; the prose may leave a pass out but never reorders one.
        at = [next((i for i, pass_id in enumerate(order) if pass_id.startswith(name.lower()[:4])), -1)
              for name in named]
        self.assertNotIn(-1, at, (named, order))
        self.assertEqual(at, sorted(set(at)), f"passes out of pipeline order: {named} vs {order}")
        self.assertEqual((at[0], at[-1]), (0, len(order) - 1), "from blockout through optimization")

    def test_the_state_gate_keeps_the_rig_order_and_does_not_count_state_as_evidence(self) -> None:
        gate = skill_section(self.SKILL, "Mandatory Local State Gate")
        with self.subTest(safeguard="mandatory rig order"):
            rig = one_sentence(self, gate, r"\bbind additively\b")
            self.assertRegex(rig, r"(?i)\b(?:order is mandatory|mandatory order|must)\b")
            self.assertNotRegex(rig, r"(?i)\b(?:not mandatory|optional|any order)\b")
            steps = [rig.find(step) for step in ("repair the mesh", "freeze", "bind additively", "verify parity")]
            self.assertNotIn(-1, steps, rig)
            self.assertEqual(steps, sorted(steps), f"repair, freeze, bind, then verify parity: {rig}")
        with self.subTest(safeguard="state is not visual evidence"):
            state = one_sentence(self, gate, r"(?i)\bstate indexes progress\b")
            self.assertRegex(state, r"(?i)\bnot (?:\w+ )?visual evidence\b")
            self.assertRegex(state, r"\brenders\b")

    def test_spec_authoring_keeps_projection_precise_terms_and_organic_forms(self) -> None:
        loop = skill_section(self.SKILL, "The Loop")
        with self.subTest(safeguard="project a patterned finish, do not invent a material"):
            finish = one_sentence(self, loop, r"(?i)patterned[^.]*step 2c")
            self.assertRegex(finish, r"\bproject\w*\b[^.]*patterned finish")
            self.assertRegex(finish, r"\b(?:rather than|instead of|not|never)\b[^.]*\binvent")
            gate = one_sentence(self, skill_section(self.SKILL, "Gates"), r"(?i)\bpatterned finish\b")
            self.assertRegex(gate, r"\bprojection\b", "the geometry gate defers patterned finishes to projection")
        with self.subTest(safeguard="precise 3D/PBR terms, not nice/smooth/shiny"):
            terms = one_sentence(self, loop, r"3d_vocabulary\.md")
            self.assertRegex(terms, r"\bPBR\b")
            self.assertRegex(terms, r"\b(?:not|never|instead of|rather than|over)\b\W*nice/smooth/shiny")
        with self.subTest(safeguard="continuous organic forms are not boxes"):
            organic = one_sentence(self, loop, r"(?i)continuous organic")
            self.assertRegex(organic, r"(?i)\b(?:don['’]t|do not|never) replace continuous organic forms?\b[^.;]*\bbox|"
                                      r"continuous organic forms?[^.;]*\b(?:rather than|instead of|not)\b[^.;]*\bbox")

    def test_readme_tells_the_image_analysis_handoff_from_a_real_stop(self) -> None:
        start = manual_section()
        said = sentences(start)
        handoff = [s for s in said if "step=image-analysis" in s]
        self.assertEqual(len(handoff), 1)
        self.assertIn("exits 0", handoff[0])
        self.assertNotRegex(handoff[0], r"\bstops at\b")
        self.assertIn("not a stop", handoff[0])
        stop = [s for s in said if "`STOP:`" in s]
        self.assertEqual(len(stop), 1)
        for term in ("exit 3", "real stop", "report"):
            with self.subTest(term=term):
                self.assertIn(term, stop[0])

    def test_readme_names_the_built_in_character_apart_from_plugin_domains_the_cli_refuses(self) -> None:
        start = manual_section()

        def named(word: str) -> set[str]:
            return {name for s in sentences(start) if word in s
                    for name in re.findall(r"`(?:--profile )?(procedural-[\w-]+)`", s)}

        built_in, refused = named("built-in"), named("refused")
        self.assertIn("procedural-character", built_in)
        self.assertLessEqual({"procedural-animated-character", "procedural-cs2"}, refused)
        self.assertFalse(built_in & refused, "one profile cannot be both")
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        home = Home(Path(scratch.name).resolve(), home_env=True, harness_env=True)
        pinned_empty_selection(home, [])  # no plugin installed or selected
        self.assertEqual(home.preflight().returncode, 0)
        image = tiny_png(home.root / "photo.png")
        for profile in sorted(built_in | refused):
            with self.subTest(profile=profile):
                state = home.root / profile / "state.json"
                result = home.run(sys.executable, "-B", ROOT / "forge" / "state.py", "init", "--reference", image,
                                  "--profile", profile, "--state", state)
                if profile in refused:
                    self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                    self.assertFalse(state.parent.exists(), "a refused profile writes no state")
                    continue
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                stored = json.loads(state.read_text(encoding="utf-8"))
                self.assertEqual(stored["profile"], profile.removeprefix("procedural-"))
                self.assertLessEqual({"character-contract-read", "character-landmarks"},
                                     {row["id"] for row in stored["checklist"]})

    def test_the_one_photo_changelog_entry_tells_new_scripts_from_unchanged_ones(self) -> None:
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        match = re.search(r"^- Lead `SKILL\.md` and the README with the one-image procedural path.*?(?=^- |^## )",
                          changelog, re.MULTILINE | re.DOTALL)
        self.assertIsNotNone(match, "Keep the scoped one-photo changelog entry")
        entry = prose(match[0])
        self.assertNotIn("gate or script changed", entry)
        self.assertIn("absence check", entry)
        self.assertIn("existing workflow script", entry)
        self.assertIn("(exit 0, not a stop)", entry)
        self.assertRegex(entry, r"#209 added.*`forge/stage2_spec/detail_shapes\.py`.*study modules")
        self.assertRegex(entry, r"no-augmentation generic authoring behavior above is from #210")
        manual = one_sentence(self, entry, r"\babsence check\b")
        self.assertRegex(manual, r"\bnot (?:a |an )?(?:\w+ )?prerequisite\b", "the manual check does not gate the agent")
        self.assertRegex(manual, r"\bagent\b[^.;]*#210|#210[^.;]*\bagent\b")
        named = re.findall(r"`([\w./-]+\.(?:py|mjs))`", entry)
        self.assertLessEqual({"forge/stage2_spec/detail_shapes.py", "forge/preflight.py", "forge/state.py",
                              "forge/next.py"}, set(named))
        for path in named:
            with self.subTest(path=path):
                self.assertTrue((ROOT / path).is_file(), path)


class GuideStopTest(unittest.TestCase):
    """The two onboarding clarifications in the construction guide, against the real tools."""

    GUIDE = (ROOT / "grimoire" / "build" / "detail_construction.md").read_text(encoding="utf-8")

    def setUp(self) -> None:
        self.search_tests = staged_search(self)

    def lock(self, writable: bool) -> None:
        for directory, _, _ in os.walk(self.search_tests.project):
            os.chmod(directory, 0o755 if writable else 0o555)

    def search(self) -> subprocess.CompletedProcess[str]:
        project = self.search_tests.project
        return subprocess.run(
            [sys.executable, "-B", str(project / search_tests.CLI), "--json", "hollow spacer shoulder"],
            cwd=project, env={**os.environ, "IMG2_HOME": str(project / ".img2-empty")},
            capture_output=True, text=True, timeout=60, check=False)

    @unittest.skipUnless(CAN_LOCK, LOCK_REASON)
    def test_read_only_search_fails_when_cold_or_stale_but_serves_a_current_cache(self) -> None:
        self.addCleanup(self.lock, True)
        self.lock(False)
        cold = self.search()
        self.assertNotEqual(cold.returncode, 0, cold.stdout)
        self.assertIn(".cache/spec-search/", cold.stderr)
        self.lock(True)
        self.assertEqual(self.search().returncode, 0)
        self.lock(False)
        current = self.search()
        self.assertEqual((current.returncode, json.loads(current.stdout)["index"]["status"]), (0, "hit"))
        self.lock(True)
        vocabulary = self.search_tests.project / "docs" / "specs" / "vocabulary" / "core_3d.jsonl"
        vocabulary.write_text(vocabulary.read_text(encoding="utf-8") + "\n", encoding="utf-8")
        self.lock(False)
        self.assertNotEqual(self.search().returncode, 0, "a changed source makes the cache stale")
        intro = prose(self.GUIDE.split("\n## ", 1)[0])
        self.assertRegex(intro, r"read-only and the search cache is cold or stale.*current cached hit still works")

    def test_the_generic_retry_never_overrides_a_stopped_state(self) -> None:
        sys.path.insert(0, str(ROOT / "forge" / "_shared"))
        try:
            import workflow_state
        finally:
            sys.path.pop(0)
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        state_file = Path(scratch.name) / "state.json"
        reference = "intake ref.png"
        prefix = ["python3", "forge/stage2_spec/new_sculpt_spec.py", "<name>",
                  "--image", "{reference}", "--assessment", "assessment.json"]
        output = ["--out", "object-sculpt-spec.json"]
        legacy = [*prefix, "--augmentation", "spec-augmentation.json", "--domain", "generic", *output]
        corrected = [*prefix, *output]

        def tokens(command: str) -> list[str]:
            lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
            lexer.whitespace_split = True
            lexer.commenters = ""
            return list(lexer)

        def spec_commands(state: dict[str, Any]) -> list[list[str]]:
            return [tokens(row["command"]) for row in state["checklist"] if row["id"] == "spec-authoring"]

        state = workflow_state.new_state(reference, profile="procedural-generic")
        self.assertEqual(spec_commands(state), [legacy])
        before = [row["id"] for row in state["checklist"]]
        workflow_state.mark_steps(state, before[:before.index("spec-authoring")], status="done", evidence=["seen"])
        workflow_state.save_state(state_file, state)
        saved = json.loads(state_file.read_bytes())
        # Only reaching authoring can replace the stock legacy template with the corrected one.
        stored = spec_commands(saved)
        self.assertIn(stored, ([legacy], [corrected]))
        pending = [f"- {row['id']}" for row in saved["checklist"] if row["status"] == "pending"]
        pending_report = ["pending mandatory steps:", *pending]
        counters = r" pass=none loop=\d+/\d+ total=\d+/\d+$"

        def state_snapshot() -> tuple[bytes, int, int, int]:
            info = state_file.stat()
            return state_file.read_bytes(), info.st_ino, info.st_mtime_ns, info.st_ctime_ns

        def next_step() -> subprocess.CompletedProcess[str]:
            snapshot = state_snapshot()
            result = subprocess.run([sys.executable, "-B", str(ROOT / "forge" / "next.py"), "--state", str(state_file)],
                                    cwd=state_file.parent, capture_output=True, text=True, timeout=60, check=False)
            self.assertEqual(state_snapshot(), snapshot, "next.py must not write the state")
            self.assertEqual(result.stderr, "")
            return result

        active = next_step()
        self.assertEqual(active.returncode, 0, active.stderr)
        active_header, _, active_report = active.stdout.partition("\n")
        self.assertRegex(active_header, r"^LOCAL_STATE status=active step=spec-authoring" + counters)
        command_line, _, active_pending = active_report.partition("\n")
        self.assertTrue(command_line.startswith("next command: "), active.stdout)
        command = tokens(command_line.removeprefix("next command: "))
        self.assertEqual(command, [reference if token == "{reference}" else token for token in corrected])
        self.assertEqual(active_pending.splitlines(), pending_report)

        # The active command must author a spec without a plugin artifact.
        run = state_file.parent / "authoring"
        run.mkdir()
        tiny_png(run / reference)
        (run / "assessment.json").write_text(
            '{"preSpecAssessment":{"objectClass":{"primaryDomain":"object","primaryType":"block"}}}',
            encoding="utf-8",
        )
        authored = subprocess.run(
            [sys.executable, "-B", ROOT / command[1], "Red block", *command[3:]],
            cwd=run, env={"HOME": str(run), "PATH": os.environ["PATH"]},
            capture_output=True, text=True, timeout=60, check=False,
        )
        self.assertEqual(authored.returncode, 0, authored.stdout + authored.stderr)
        spec = json.loads((run / "object-sculpt-spec.json").read_bytes())
        self.assertEqual(spec["sourceImage"], reference)
        self.assertEqual(spec["preSpecAssessment"]["objectClass"]["primaryType"], "block")
        self.assertNotIn("specAugmentation", spec)
        self.assertFalse((run / "spec-augmentation.json").exists())

        state.update(status="stopped", stopReason="correction limit")
        workflow_state.recompute(state)
        workflow_state.save_state(state_file, state)
        stopped = next_step()
        self.assertEqual(stopped.returncode, 3, stopped.stdout)
        stopped_header, _, stopped_report = stopped.stdout.partition("\n")
        self.assertRegex(stopped_header, r"^LOCAL_STATE status=stopped step=stopped" + counters)
        stopped_lines = stopped_report.splitlines()
        self.assertEqual(stopped_lines, ["STOP: correction limit", *pending_report])
        self.assertIn("- spec-authoring", stopped_lines, "the stop still lists the step as pending")
        section = prose(self.GUIDE.split("\n## If the generic spec-authoring command stops\n", 1)[1])
        for sentence in ("`status=active step=spec-authoring`", "exit 3 or `status=stopped` is a real stop"):
            self.assertIn(sentence, section)


def measurement_probe() -> str:
    return runtime._PROBE_COMMON + """
import { createSteppedGaugeModel } from './model.js';

const model = createSteppedGaugeModel();
model.updateMatrixWorld(true);
const { sleeve } = model.userData.sculptRuntime.meshes;
const positions = sleeve.geometry.getAttribute('position');
let innermost = Infinity;
for (let i = 0; i < positions.count; i++) {
  innermost = Math.min(innermost, Math.hypot(positions.getX(i), positions.getZ(i)));
}
// Cast outward from the axis, level with the middle of the first band, all around the bore.
let nearest = Infinity;
let farthest = 0;
for (let k = 0; k < 360; k++) {
  const angle = (k + 0.5) * Math.PI / 180;
  const hits = ray(sleeve, v(0, -0.75, 0), v(Math.sin(angle), 0, Math.cos(angle)), 20);
  assert.ok(hits.length > 0, `ray ${k} reaches the bore wall`);
  nearest = Math.min(nearest, hits[0].distance);
  farthest = Math.max(farthest, hits[0].distance);
}
console.log(JSON.stringify({ vertexDiameter: 2 * innermost, flatDiameter: 2 * nearest, cornerDiameter: 2 * farthest }));
"""


class SleeveInputTest(unittest.TestCase):
    def setUp(self) -> None:
        self.search_tests = staged_search(self)

    def top_snippet(self, query: str) -> str:
        top = self.search_tests.search(query)[0]
        self.assertEqual(top["record_id"], "core.construction.sleeve", query)
        return top["snippets"][0]

    def conversion(self, query: str) -> list[tuple[float, float]]:
        """Every 'measured diameter -> bore input' pair the first result shows, in both languages."""
        return [(float(diameter), float(bore)) for diameter, bore in CONVERSION.findall(self.top_snippet(query))]

    def test_first_result_shows_the_halving_in_english_and_vietnamese(self) -> None:
        for query in QUERIES:
            with self.subTest(query=query):
                snippet = self.top_snippet(query)
                self.assertLessEqual(len(snippet), 250, "Ordinary snippet length")
                for term in ("radius", "halve", "bán kính", "nửa"):
                    self.assertIn(term, snippet)
                pairs = self.conversion(query)
                self.assertEqual(len(pairs), 2, snippet)
                for diameter, bore in pairs:
                    self.assertEqual(bore, diameter / 2)

    def test_the_shown_example_measures_as_the_requested_diameter_in_real_three(self) -> None:
        diameter, bore = self.conversion(QUERIES[0])[0]
        showcase = showcase_root()
        temp = tempfile.TemporaryDirectory(prefix="detail-units-")
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        (root / "node_modules").symlink_to(showcase / "node_modules", target_is_directory=True)
        (root / "package.json").write_text('{"type": "module"}\n', encoding="utf-8")

        def sh(cwd: Path, *command: str | Path) -> str:
            done = subprocess.run(command, cwd=cwd, capture_output=True, text=True, timeout=60)
            self.assertEqual(done.returncode, 0, f"{command}:\n{done.stdout}{done.stderr}")
            return done.stdout

        def emitted(name: str, bore_input: float) -> Path:
            work = root / name
            work.mkdir()
            spec = runtime.fixture_spec(1.2)  # a valid starting sleeve; its profile is replaced below
            spec["componentTree"][0]["geometryDescriptor"]["latheProfile"] = stepped_sleeve(
                y0=-1.4, bands=BANDS, bore=bore_input, chamfer=0.2, segments=SEGMENTS)
            (work / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
            sh(work, sys.executable, "-B", runtime.EMITTER, "spec.json", "--out", "model.ts", "--pass-id", "blockout")
            return work

        halved, undivided = emitted("halved", bore), emitted("undivided", diameter)
        sh(root, root / "node_modules" / ".bin" / "tsc", "--strict", "--skipLibCheck", "--target", "ES2022",
           "--module", "NodeNext", "--moduleResolution", "NodeNext", "--rootDir", ".", "--outDir", "build",
           *(work.name + "/model.ts" for work in (halved, undivided)))

        def measure(work: Path) -> dict[str, float]:
            (root / "build" / work.name / "probe.mjs").write_text(measurement_probe(), encoding="utf-8")
            return json.loads(sh(root / "build" / work.name, "node", "probe.mjs"))

        shown, doubled = measure(halved), measure(undivided)
        flat = diameter * math.cos(math.pi / SEGMENTS)
        # Corners of the bore sit at the requested size; the flats between them are a little closer in.
        self.assertAlmostEqual(shown["vertexDiameter"], diameter, delta=1e-4)
        self.assertAlmostEqual(shown["cornerDiameter"], diameter, delta=2e-3)
        self.assertAlmostEqual(shown["flatDiameter"], flat, delta=2e-3)
        self.assertLess(diameter - shown["flatDiameter"], 0.01 * diameter, "faceting costs well under 1%")
        self.assertGreater(diameter - shown["flatDiameter"], 0, "so a gauge of exactly the diameter does not pass")
        # The negative control: entering the diameter as the bore doubles the hole.
        self.assertAlmostEqual(doubled["vertexDiameter"], 2 * diameter, delta=1e-4)
        self.assertGreater(doubled["flatDiameter"], 1.9 * diameter)


if __name__ == "__main__":
    unittest.main()
