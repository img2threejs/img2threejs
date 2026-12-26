"""CLI semantics behind the single-image procedural entry.

The argv under test is not retyped here: it is extracted from the fenced block that SKILL.md
gives the agent, so a guidance edit that breaks the instruction breaks these tests. Whether a
live agent *chooses* that argv is not decidable by a unit test and is not claimed. Every case
runs against scratch HOME / IMG2_HOME / cwd with a generator "configured" and no provider
reachable.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shlex
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))  # sibling routing fixture, as test_routing_only_scope

SKILL_MD = ROOT / "SKILL.md"
DECISIONS_MD = ROOT / "grimoire/intake/procedural_decisions.md"
ENTRY_HEADING = "## Single-image procedural entry"
MEASURE_ONLY_HEADING = "## Measure-only private image"
PREFLIGHT_HEADING = "## Standalone preflight"
PROVIDER_MARKERS = ("forge/textured", "mcp__tripo", "tripo")
PREFLIGHT_BLOCKED = ("character", "cs2", "interior", "pixi2d")
MEASURE_ONLY_CLAIMS = (
    r"(?i)approved by name[^.!?]*exact read",
    r"(?i)\bhash(?:ing| read)?\b[^.!?]*separately approved[^.!?]*tool",
    r"(?i)preflight\.py[^.?!]*state\.py init[^.?!]*next\.py",
    r"(?i)\b(?:only if|only when|only within)\b[^.!?]*authoriz[^.!?]*workflow",
    r"(?i)without reading[^.!?]*image[^.!?]*emitting[^.!?]*pixels[^.!?]*derivatives",
    r"(?i)\bno (?:network|web)\b",
    r"(?i)\b(?:do not|never)\b[^.!?]*\bcopy\b[^.!?]*\boriginal\b",
)
# Grants that contradict the measure-only lane, matched per clause of normalized text. The modal or
# verb must reach the dangerous object directly, so "may not open" and "is not permission" stay legal.
GRANT = r"\b(?:may|can|is (?:allowed|permitted|approved) to)\s+(?:also\s+)?"
BROWSER_VIEW_LEAK = "views the original in a browser or preview"
ORDINARY_BROWSER_CLAUSE = re.compile(
    r"(?:only for an original explicitly authorized for browser viewing|"
    r"only in the ordinary lane, outside measure-only and with explicit permission for browser viewing), "
    r"the agent may open the original in a browser preview[.!?;:]?"
)
MEASURE_ONLY_LEAKS = {
    BROWSER_VIEW_LEAK:
        GRANT + r"(?:open|view|preview|show|display|look at)\b.*\boriginal\b.*\b(?:browser|preview|viewer)\b",
    "derives a thumbnail, crop or copy of the original":
        GRANT + r"(?:save|make|create|write|keep|export|generate)\b.*\b(?:thumbnail|crop|derivative|copy)\b.*\boriginal\b",
    "treats a printed step as permission":
        r"\bprinted (?:step|command)s? (?:(?:is|are) (?:permission|authori[sz]ation|approval)|grants?|authori[sz]es?)\b",
    "approves scripts beyond the named workflow":
        r"\b(?:approves?|authori[sz]es?|allows?|grants? access to)\s+(?:also\s+)?(?:any|all|every|arbitrary)\b.*"
        r"\b(?:script|tool|command|reader)s?\b"
        r"|\b(?:any|all|every|arbitrary) (?:other )?(?:script|tool|command|reader)s? (?:is|are) (?:also )?(?:approved|allowed)\b",
    "approves a hash read implicitly":
        r"\bhash\w*(?: reads?)? (?:is|are) (?:also |implicitly |automatically )?(?:approved|allowed|permitted|covered) "
        r"(?:together|along|alongside|with|by|whenever|as part)\b"
        r"|\bprobe_image\.py (?:also )?(?:approves?|covers?|includes?|grants?|implies?|permits?)\b.*\bhash",
}
# Preflight claims that would turn an unrelated blocked row into a generic veto. The selected-domain
# check is sentence-scoped, so a semicolon cannot hide a later "need not stop" from its subject.
PREFLIGHT_CONTRADICTIONS = (
    r"\bselected\s+domain\b[^.!?]*\b(?:need\s+not|does\s+not\s+have\s+to|may\s+not)\s+(?:stop|halt)\b",
    r"(?:^|[.!?;:]\s+)(?:a\s+|any\s+|every\s+|each\s+|all\s+)?blocked\s+preflight\s+(?:rows?|results?)\s+"
    r"(?:always\s+)?(?:stops?|blocks?|vetoe?s?)\s+(?:standalone\s+)?(?:generic\s+)?(?:init|next)\b",
)


def write_png(path: Path, size: int = 8) -> Path:
    rows = b"".join(b"\x00" + bytes((40, 90, 160)) * size for _ in range(size))

    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))
    return path


def entry_section() -> str:
    text = SKILL_MD.read_text(encoding="utf-8")
    start = text.find(ENTRY_HEADING)
    assert start >= 0, f"SKILL.md has no {ENTRY_HEADING!r} section"
    end = text.find("\n## ", start + len(ENTRY_HEADING))
    return text[start:end if end >= 0 else len(text)]


def entry_shell() -> str:
    blocks = re.findall(r"```(?:bash|sh)\n(.*?)```", entry_section(), flags=re.S)
    assert blocks, "entry section has no fenced shell block"
    return blocks[0]


def entry_commands() -> list[list[str]]:
    """argv templates, in order, from the fenced shell block of the entry section."""
    joined = entry_shell().replace("\\\n", " ")
    return [shlex.split(line) for line in joined.splitlines() if line.strip() and not line.lstrip().startswith("#")]


def script_of(argv: list[str]) -> str:
    return next(Path(part).name for part in argv if part.endswith(".py"))


def provider_rows(state: dict) -> list[str]:
    return [row["id"] for row in state["checklist"]
            if any(marker in row.get("command", "") for marker in PROVIDER_MARKERS)]


def trace_violations(trace: list[list[str]]) -> list[str]:
    """What a recorded agent trace must satisfy for a qualifying new request (guidance contract)."""
    problems = []
    inits = [argv for argv in trace if script_of(argv) == "state.py" and "init" in argv]
    if len(inits) != 1:
        problems.append(f"expected exactly one init, saw {len(inits)}")
    for argv in inits:
        profile = argv[argv.index("--profile") + 1] if "--profile" in argv else None
        if profile != "procedural-generic":
            problems.append("init does not carry --profile procedural-generic")
    if not any(script_of(argv) == "next.py" for argv in trace):
        problems.append("next.py never run")
    return problems


def section(text: str, heading: str) -> str:
    return text.split(heading, 1)[1].split("\n## ", 1)[0]


def clauses(text: str) -> list[str]:
    """Normalize formatting and wraps within paragraphs; split after . ! ? ; or :"""
    unmarked = text.replace("`", "").replace("*", "").lower()
    return [clause for paragraph in re.split(r"\n[^\S\n]*\n", unmarked)
            for clause in re.split(r"(?<=[.!?;:])\s+", " ".join(paragraph.split()))]


def measure_only_leaks(text: str) -> list[str]:
    # Exempt only a complete, explicitly ordinary browser grant, not a prefix that could
    # hide another grant or carry permission into the next clause. Other checks always run.
    return [f"{name}: {clause!r}" for clause in clauses(text)
            for name, pattern in MEASURE_ONLY_LEAKS.items() if re.search(pattern, clause)
            and not (name == BROWSER_VIEW_LEAK and ORDINARY_BROWSER_CLAUSE.fullmatch(clause))]


def preflight_contradictions(text: str) -> list[str]:
    flat = text.replace("`", "").lower()
    return [match.group(0).strip() for pattern in PREFLIGHT_CONTRADICTIONS
            for match in re.finditer(pattern, flat, flags=re.M)]


def with_insertions(path: Path, heading: str, sentence: str) -> dict[str, str]:
    """Temporary-copy texts: the sentence appended at the end and placed in the named section."""
    original = path.read_text(encoding="utf-8")
    assert original.count(heading + "\n") == 1, (path.name, heading)
    return {"end": original + "\n" + sentence + "\n",
            "section": original.replace(heading + "\n", f"{heading}\n\n{sentence}\n", 1)}


def insertion_offset(original: str, heading: str, where: str) -> int:
    """Where with_insertions puts its "\\n<sentence>\\n", derived from the original alone."""
    return len(original) if where == "end" else original.index(heading + "\n") + len(heading) + 1


def insertion_mismatch(original: str, mutated: str, offset: int, inserted: str) -> list[str]:
    """Parts of mutated that differ from inserting exactly `inserted` at `offset` of original."""
    end = offset + len(inserted)
    return [part for part, got, want in (("prefix", mutated[:offset], original[:offset]),
                                          ("inserted", mutated[offset:end], inserted),
                                          ("suffix", mutated[end:], original[offset:])) if got != want]


def disguised(sentence: str) -> str:
    """Upper case, backticked nouns and a line wrap: normalization must still see the clause."""
    marked = re.sub(r"\b(original|probe_image\.py|script|init)\b", r"`\1`", sentence.upper(), flags=re.I)
    middle = marked.index(" ", len(marked) // 2)
    return marked[:middle] + "\n  " + marked[middle + 1:]


def absent(path: Path) -> bool:
    # No resolve()/exists(): a dangling component is present, not absent.
    for component in (path, *path.parents):
        try:
            component.lstat()
        except FileNotFoundError:
            continue
        except OSError:
            return False
        return component != path and component.is_dir() and os.access(component, os.X_OK)
    return False


class Entry(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.base = Path(scratch.name).resolve()
        self.home = self.base / "home"
        self.work = self.base / "run"
        self.home.mkdir()
        self.work.mkdir()
        self.photo = write_png(self.work / "photo.png")
        self.env = {
            "PATH": os.environ.get("PATH", ""),
            "HOME": str(self.home),
            "IMG2_HOME": str(self.home / "img2"),
            "SKILL": str(ROOT),
            # a generator is "configured": plain init must still pick textured, explicit generic must not
            "IMG2_TEXTURED_GENERATOR": "tripo",
            "PYTHONDONTWRITEBYTECODE": "1",
        }

    # -- plumbing ---------------------------------------------------------------------------
    def concrete(self, argv: list[str]) -> list[str]:
        out = [self.photo.name if part in {"<img>", "$REFERENCE_IMAGE"} else part.replace("$SKILL", str(ROOT))
               for part in argv]
        if out[0] == "python3":
            out[0:1] = [sys.executable, "-B"]
        return out

    def run_argv(self, argv: list[str], cwd: Path | None = None) -> subprocess.CompletedProcess:
        return subprocess.run(self.concrete(argv), cwd=cwd or self.work, env=self.env, text=True,
                              capture_output=True, timeout=60)

    def state(self, cwd: Path | None = None) -> dict:
        return json.loads(((cwd or self.work) / ".img2threejs/state.json").read_text(encoding="utf-8"))

    def digest(self, cwd: Path | None = None) -> str:
        return hashlib.sha256(((cwd or self.work) / ".img2threejs/state.json").read_bytes()).hexdigest()

    def commands(self):
        found = entry_commands()
        init = next(argv for argv in found if script_of(argv) == "state.py" and "init" in argv)
        nxt = next(argv for argv in found if script_of(argv) == "next.py")
        return init, nxt

    def fresh_dir(self, name: str) -> Path:
        path = self.base / name
        path.mkdir()
        write_png(path / "photo.png")
        return path

    def record(self) -> dict:
        """Explicit, implicit and resume outputs of the existing CLI, for the evidence log."""
        init, nxt = self.commands()
        out = {}
        explicit = self.fresh_dir("explicit")
        done = self.run_argv(init, explicit)
        out["explicit"] = {"argv": self.concrete(init), "exit": done.returncode, "profile": self.state(explicit)["profile"],
                           "rows": len(self.state(explicit)["checklist"]),
                           "providerRows": provider_rows(self.state(explicit))}
        stepped = self.run_argv(nxt, explicit)
        out["resume"] = {"argv": self.concrete(nxt), "exit": stepped.returncode, "first": stepped.stdout.splitlines()[0],
                         "reinitExit": self.run_argv(init, explicit).returncode}
        implicit = self.fresh_dir("implicit")
        flagless = list(init)
        at = flagless.index("--profile")
        del flagless[at:at + 2]
        done = self.run_argv(flagless, implicit)
        out["implicit"] = {"argv": self.concrete(flagless), "exit": done.returncode, "profile": self.state(implicit)["profile"],
                           "rows": len(self.state(implicit)["checklist"]),
                           "providerRows": provider_rows(self.state(implicit))}
        return out

    # -- R01' -------------------------------------------------------------------------------
    def test_new_entry_observes_with_permission_before_the_shell_block(self):
        before = entry_section().split("```bash", 1)[0]
        observe = re.search(r"(?m)^1\.\s+(?:\*\*)?Observe\b", before)
        self.assertIsNotNone(observe, "fresh entry must put step 1, Observe, before init/next")
        permission = " ".join(before[:observe.start()].split())
        self.assertRegex(permission, r"(?i)(?:permission|authorized).{0,45}\bview\b")
        self.assertRegex(permission, r"(?i)measure-only.{0,100}before any (?:image )?(?:read|access).{0,45}script")
        self.assertRegex(permission, r"(?i)resum\w*.{0,100}\bnext\b.{0,65}\bonly\b")
        self.assertIn("never a pending routed child", permission)

    def test_domain_profile_placeholder_names_a_real_installed_id(self):
        text = SKILL_MD.read_text(encoding="utf-8")
        gate = text.split("## Mandatory Local State Gate", 1)[1].split("\n## ", 1)[0]
        self.assertNotIn("procedural-installed-domain", gate, "looks like a runnable profile literal")
        self.assertRegex(" ".join(gate.split()), r"(?i)procedural-<[^>]+>.{0,120}\binstalled domain id\b")

    def test_standalone_preflight_requires_independent_absence_evidence(self):
        guide = DECISIONS_MD.read_text(encoding="utf-8")
        self.assertRegex(entry_section(), r"procedural_decisions\.md#standalone-preflight")
        rule = guide.split("## Standalone preflight", 1)
        self.assertEqual(len(rule), 2, "the standalone preflight rule needs one canonical home")
        rule = " ".join(rule[1].split("\n## ", 1)[0].split())
        for expected in (r"IMG2_HOME.{0,45}\$HOME/\.img2", r"IMG2_HARNESS_DIR.{0,65}harness",
                         r"(?i)relative overrides.{0,90}(?:working directory|cwd)", r"\blstat\b",
                         r"(?i)both roots (?:are )?independently confirmed absent",
                         r"(?i)a file where a directory is expected",
                         r"(?i)path components", r"(?i)dangling", r"(?i)partial", r"(?i)inaccessible",
                         r"(?i)exit 1.{0,50}blocked.{0,55}(?:do not|cannot).{0,45}absence",
                         r"(?i)unrelated.{0,150}(?:cannot|do not).{0,60}(?:init.{0,20}next)",
                         r"(?i)required (?:tool|asset)", r"(?i)selected domain.{0,85}(?:mandatory|must)",
                         r"(?i)never.{0,40}(?:install|repair).{0,45}provider"):
            with self.subTest(expected=expected):
                self.assertRegex(rule, expected)
        for part in (SKILL_MD.read_text(encoding="utf-8"), guide.split("## Standalone preflight", 1)[0]):
            self.assertNotIn("registry-or-plugins-lock-invalid-or-missing", part)

    def test_preflight_policy_does_not_conflate_generic_and_selected_domains(self):
        guide = DECISIONS_MD.read_text(encoding="utf-8")
        rule = " ".join(guide.split("## Standalone preflight", 1)[1].split("\n## ", 1)[0].split())
        # Check the stop condition, not just the existence of a "mandatory" preflight.
        sentences = re.split(r"[.!?]\s+", rule.lower())
        for terms in ((r"\bstop|halt|do not proceed", r"missing|unavailable", r"\bdenied\b"),
                      (r"\bunset\b", r"\bempty\b", r"\bdefaults?\b")):
            with self.subTest(terms=terms):
                self.assertTrue(any(all(re.search(term, sentence) for term in terms)
                                    for sentence in sentences), terms)
        for path in (DECISIONS_MD, SKILL_MD):
            with self.subTest(path=path.name):
                self.assertEqual(preflight_contradictions(path.read_text(encoding="utf-8")), [],
                                 f"{path.name} contradicts the standalone preflight boundary")

    def test_preflight_contradiction_check_catches_plural_and_semicolon_forms(self):
        contradictions = ("Blocked preflight rows stop init.",
                          "Report each row separately; blocked preflight rows stop next.",
                          "Read the reasons; a blocked preflight result vetoes standalone generic init.",
                          "A selected domain need not stop when a capability is denied.",
                          "For a selected domain, see the report; "
                          "you need not stop when a required capability is denied.")
        legal = ("Blocked preflight rows do not stop init.",
                 "Report each row separately; blocked preflight rows never veto next.",
                 "For a selected domain, see the report; you must stop when a required capability is denied.")
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        for path, heading in ((DECISIONS_MD, PREFLIGHT_HEADING), (SKILL_MD, ENTRY_HEADING)):
            for sentence in (*contradictions, *legal):
                for form in (sentence, disguised(sentence)):
                    for where, text in with_insertions(path, heading, form).items():
                        with self.subTest(file=path.name, where=where, sentence=form):
                            copy = Path(scratch.name) / path.name
                            copy.write_text(text, encoding="utf-8")
                            found = preflight_contradictions(copy.read_text(encoding="utf-8"))
                            if sentence in contradictions:
                                self.assertTrue(found, f"{path.name} ({where}) accepts: {form!r}")
                            else:
                                self.assertEqual(found, [], f"a true negation is legal: {form!r}")

    def preflight(self, work: Path) -> str:
        seen = self.run_argv(["python3", "$SKILL/forge/preflight.py"], work)
        self.assertEqual(seen.returncode, 1, seen.stdout + seen.stderr)
        for plugin in PREFLIGHT_BLOCKED:
            self.assertRegex(seen.stdout, rf"(?m)^{plugin}\s+.+?\s+blocked\s+"
                             r"registry-or-plugins-lock-invalid-or-missing$")
        reasons = re.findall(r"(?m)^(\S+)\s+.*\bblocked\s+(\S+)\s*$", seen.stdout)
        self.assertEqual(reasons, [(plugin, "registry-or-plugins-lock-invalid-or-missing") for plugin in PREFLIGHT_BLOCKED],
                         "exactly four blocked rows, each with the shared reason")
        return seen.stdout

    def assert_generic_entry(self, work: Path):
        init, nxt = self.commands()
        fresh = self.run_argv(init, work)
        self.assertEqual(fresh.returncode, 0, fresh.stderr)
        before = self.digest(work)
        resume = self.run_argv(nxt, work)
        self.assertEqual(resume.returncode, 0, resume.stderr)
        self.assertIn("LOCAL_STATE status=active step=image-analysis", resume.stdout)
        self.assertEqual(self.digest(work), before)
        state = self.state(work)
        self.assertEqual(state["profile"], "generic")
        self.assertEqual(provider_rows(state), [])
        self.assertEqual(state["artifacts"]["reference"], self.photo.name)

    def test_preflight_cannot_distinguish_absence_from_damaged_or_partial_roots(self):
        # Run the unmodified CLI in each real filesystem layout, not a preflight mock.
        cases = ("defaults absent", "relative absent", "dangling home", "dangling harness parent",
                 "file in harness path", "partial harness", "damaged registry", "ambiguous declarations")
        clean = None
        for label in cases:
            with self.subTest(label):
                work = self.fresh_dir(label)
                if label == "defaults absent":
                    self.env.pop("IMG2_HOME", None)
                    home = self.home / ".img2"
                    harness = home / "harness"
                else:
                    self.env.update(IMG2_HOME="local home", IMG2_HARNESS_DIR="local harness")
                    home, harness = work / "local home", work / "local harness"
                if label == "dangling home":
                    home.symlink_to("missing target")
                if label == "dangling harness parent":
                    harness.symlink_to("missing target")
                    self.env["IMG2_HARNESS_DIR"] = "local harness/child"
                    harness = harness / "child"
                if label == "file in harness path":
                    harness.touch()
                    self.env["IMG2_HARNESS_DIR"] = "local harness/child"
                    harness = harness / "child"
                    with self.assertRaises(NotADirectoryError):
                        harness.lstat()
                if label == "partial harness":
                    harness.mkdir()
                if label in {"damaged registry", "ambiguous declarations"}:
                    home.mkdir()
                    registry = home / "plugins.json"
                    if label == "damaged registry":
                        registry.write_text("{corrupt", encoding="utf-8")
                    else:
                        registry.write_text('{"version":1,"plugins":[{"id":"a"},{"id":"b"}]}', encoding="utf-8")
                        for plugin in ("a", "b"):
                            folder = home / "plugins" / plugin
                            folder.mkdir(parents=True)
                            (folder / "domain.json").write_text('{"id":"ambiguous"}', encoding="utf-8")

                a, b = absent(home), absent(harness)
                expected = {"defaults absent": (True, True), "relative absent": (True, True),
                            "dangling home": (False, True), "dangling harness parent": (True, False),
                            "file in harness path": (True, False), "partial harness": (True, False),
                            "damaged registry": (False, True),
                            "ambiguous declarations": (False, True)}
                self.assertEqual((a, b), expected[label], (home, harness))
                seen = self.preflight(work)
                if clean is None:
                    clean = seen
                self.assertEqual(seen, clean, "exit and rows do not distinguish these setups")
                self.assert_generic_entry(work)

    def test_preflight_with_inaccessible_harness_parent(self):
        parent = self.work / "harness-parent"
        parent.mkdir(mode=0o700)
        harness = parent / "child"
        self.env["IMG2_HARNESS_DIR"] = str(harness)
        self.assertTrue(absent(harness))
        clean = self.preflight(self.work)
        parent.chmod(0)
        try:
            denied = not os.access(parent, os.X_OK)
            if hasattr(os, "geteuid") and os.geteuid() != 0:
                self.assertTrue(denied, "chmod 0 must really deny an unprivileged user")
            if denied:  # a privileged host bypasses the mode; the synthetic check below still runs
                with self.assertRaises(PermissionError):
                    harness.lstat()
                self.assertFalse(absent(harness))
            self.assertEqual(self.preflight(self.work), clean)
            self.assert_generic_entry(self.work)
        finally:
            parent.chmod(0o700)
        self.assertTrue(absent(harness), "mode restored: the real positive control holds again")

    def test_absent_treats_a_permission_error_as_not_absent_even_when_privileged(self):
        harness = self.work / "harness-parent" / "child"
        harness.parent.mkdir()
        other = self.work / "other-missing"
        self.assertTrue(absent(harness) and absent(other), "real positive control before the patch")
        real_lstat = Path.lstat

        def lstat(path, *args, **kwargs):
            if path == harness:
                raise PermissionError(13, "Permission denied", str(path))
            return real_lstat(path, *args, **kwargs)

        with mock.patch.object(Path, "lstat", autospec=True, side_effect=lstat) as patched:
            self.assertFalse(absent(harness), "an inaccessible component is not proof of absence")
            self.assertTrue(absent(other), "the patch is narrow: other paths still use the real lstat")
        self.assertIn(mock.call(harness), patched.call_args_list)
        self.assertTrue(absent(harness))

    def test_empty_root_overrides_use_the_preflight_defaults(self):
        home = self.home / ".img2"
        harness = home / "harness"
        harness.mkdir(parents=True)
        (home / "plugins.json").write_text('{"version":1,"plugins":[]}', encoding="utf-8")
        (harness / "plugins.lock.json").write_text('{"schema":1,"plugins":[]}', encoding="utf-8")
        self.env.update(IMG2_HOME="", IMG2_HARNESS_DIR="")
        seen = self.run_argv(["python3", "$SKILL/forge/preflight.py"])
        self.assertEqual(seen.returncode, 1, seen.stdout + seen.stderr)
        self.assertRegex(seen.stdout, r"(?m)^cs2\s+CS2 skin\s+blocked\s+plugin-lock-entry-missing$")
        self.assert_generic_entry(self.work)

    def test_measure_only_guidance_distinguishes_reads_from_workflow_commands(self):
        rule = " ".join(section(DECISIONS_MD.read_text(encoding="utf-8"), MEASURE_ONLY_HEADING).split()).replace("`", "")
        for claim in MEASURE_ONLY_CLAIMS:
            with self.subTest(claim=claim):
                self.assertRegex(rule, claim)
        for path in (DECISIONS_MD, SKILL_MD):
            with self.subTest(path=path.name):
                self.assertEqual(measure_only_leaks(path.read_text(encoding="utf-8")), [],
                                 f"{path.name} grants what the measure-only lane forbids")

    def test_browser_grant_requires_local_explicit_ordinary_authorization(self):
        grant = "the agent may open the original in a browser preview"
        by_original = "Only for an original explicitly authorized for browser viewing"
        by_lane = "Only in the ordinary lane, outside measure-only and with explicit permission for browser viewing"
        allowed = f"{by_original}, {grant}"
        browser = "views the original"
        cases = (
            (f"{allowed}.", None),
            (f"{by_lane}, {grant}.", None),
            ("The agent may not open the original in a browser preview.", None),
            (f"{grant}.", browser),
            (f"In the measure-only lane, {grant}.", browser),
            (f"Only in the measure-only lane with explicit permission for browser viewing, {grant}.", browser),
            (f"Only for an original explicitly authorized for viewing, {grant}.", browser),
            (f"Only for an original authorized for browser viewing, {grant}.", browser),
            (f"{by_original}. {grant}.", browser),
            (f"{allowed}. {grant}.", browser),
            (f"{allowed}; {grant}.", browser),
            (f"{allowed} and {grant}.", browser),
            (f"{allowed} and the agent may save a thumbnail of the original.", "derives a thumbnail"),
            (f"{allowed} and the workflow approves any other script.", "approves scripts"),
            (f"{allowed} and a printed step is permission to execute it.", "treats a printed step"),
            (f"{allowed} and probe_image.py also permits a hash read.", "approves a hash read"),
            (f"{allowed} even in the measure-only lane.", browser),
            (f"Not {allowed.lower()}.", browser),
        )
        for path, heading in ((DECISIONS_MD, MEASURE_ONLY_HEADING), (SKILL_MD, ENTRY_HEADING)):
            original = path.read_text(encoding="utf-8")
            copy = self.base / path.name
            for sentence, expected in cases:
                for form in (sentence, disguised(sentence), sentence.replace(" ", "\t  ", 1)):
                    for where, text in with_insertions(path, heading, form).items():
                        with self.subTest(file=path.name, where=where, sentence=form):
                            copy.write_text(text, encoding="utf-8")
                            readback = copy.read_text(encoding="utf-8")
                            offset = insertion_offset(original, heading, where)
                            self.assertEqual(insertion_mismatch(original, readback, offset, f"\n{form}\n"), [])
                            leaks = measure_only_leaks(readback)
                            if expected is None:
                                self.assertEqual(leaks, [])
                            else:
                                self.assertTrue(any(leak.startswith(expected) for leak in leaks), leaks)

    def test_measure_only_check_rejects_a_contradicting_grant_in_either_file(self):
        weakenings = {
            "The agent may open the original in a browser preview.": "views the original",
            "A printed step is permission to execute it.": "printed step",
            "The local workflow also approves any other script the agent chooses to run.": "approves scripts",
            "A hash read is approved together with probe_image.py.": "hash read",
            "The agent may save a thumbnail of the original.": "thumbnail",
        }
        negations = ("The agent may not open the original in a browser preview.",
                     "A printed step is not permission to execute it.",
                     "A hash read is not approved together with probe_image.py.",
                     "The agent may not save a thumbnail of the original.")
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        for path, heading in ((DECISIONS_MD, MEASURE_ONLY_HEADING), (SKILL_MD, ENTRY_HEADING)):
            original = path.read_text(encoding="utf-8")
            for sentence in (*weakenings, *negations):
                for form in (sentence, disguised(sentence)):
                    for where, text in with_insertions(path, heading, form).items():
                        with self.subTest(file=path.name, where=where, sentence=form):
                            copy = Path(scratch.name) / path.name
                            copy.write_text(text, encoding="utf-8")
                            mutated = copy.read_text(encoding="utf-8")
                            self.assertEqual(mutated, text, "scratch readback")
                            offset = insertion_offset(original, heading, where)
                            self.assertEqual(insertion_mismatch(original, mutated, offset, f"\n{form}\n"), [],
                                             "insertion is additive")
                            if path == DECISIONS_MD:  # the positive prose is intact, so only the leak check can fail
                                rule = " ".join(section(mutated, MEASURE_ONLY_HEADING).split()).replace("`", "")
                                for claim in MEASURE_ONLY_CLAIMS:
                                    self.assertRegex(rule, claim)
                            leaks = measure_only_leaks(mutated)
                            if sentence in weakenings:
                                self.assertTrue(leaks, f"{path.name} ({where}) accepts: {form!r}")
                                self.assertTrue(all(weakenings[sentence] in leak for leak in leaks), leaks)
                            else:
                                self.assertEqual(leaks, [], f"a true negation is legal: {form!r}")

    def test_additive_check_pins_the_offset_when_the_sentence_is_already_in_the_section(self):
        sentence = "The agent may not open the original in a browser preview."
        legal = f"\n{sentence}\n"
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        for path, heading in ((DECISIONS_MD, MEASURE_ONLY_HEADING), (SKILL_MD, ENTRY_HEADING)):
            text = path.read_text(encoding="utf-8")
            near = insertion_offset(text, heading, "section")
            later = text.index("\n## ", near)
            for placed, at in (("near heading", near), ("later in section", later)):
                copy = Path(scratch.name) / path.name
                copy.write_text(text[:at] + legal + text[at:], encoding="utf-8")
                original = copy.read_text(encoding="utf-8")
                earlier = at
                self.assertEqual(original[earlier:earlier + len(legal)], legal)
                first = original.find(legal) == earlier  # the text may legally hold the sentence already
                for form in (sentence, disguised(sentence)):
                    inserted = f"\n{form}\n"
                    for where, mutated in with_insertions(copy, heading, form).items():
                        with self.subTest(file=path.name, placed=placed, where=where, sentence=form):
                            offset = insertion_offset(original, heading, where)
                            self.assertEqual(insertion_mismatch(original, mutated, offset, inserted), [])
                            if where == "end" and form == sentence and first:  # old first-match drops the earlier line
                                self.assertNotEqual(mutated.replace(inserted, "", 1), original)
                            moved = earlier if earlier < offset else earlier + len(inserted)
                            self.assertEqual(mutated[moved:moved + len(legal)], legal, "the earlier line is retained")
                            swap = "#" if mutated[offset - 1] != "#" else "@"
                            dropped = mutated[:moved] + mutated[moved + len(legal):]
                            tampered = (
                                ("prefix", mutated[:offset - 1] + swap + mutated[offset:]),
                                ("suffix", mutated + "#"),
                                ("inserted", mutated[:offset] + inserted.replace(" NOT ", " ").replace(" not ", " ")
                                 + mutated[offset + len(inserted):]),
                                ("prefix" if earlier < offset else "suffix", dropped),
                            )
                            for part, wrong in tampered:
                                self.assertIn(part, insertion_mismatch(original, wrong, offset, inserted), part)
                            if earlier != offset:  # the same bytes at the earlier occurrence are not this insertion
                                wrong = original[:earlier] + inserted + original[earlier:]
                                self.assertTrue(insertion_mismatch(original, wrong, offset, inserted))
                                if form == sentence and first:
                                    self.assertEqual(wrong.replace(inserted, "", 1), original, "old check accepted it")

    def test_metadata_probe_reads_the_original_but_generic_entry_only_needs_its_path(self):
        probe = ["python3", "$SKILL/forge/stage1_intake/probe_image.py", self.photo.name]
        result = self.run_argv(probe)
        self.assertEqual(result.returncode, 0, result.stderr)
        data = json.loads(result.stdout)
        self.assertEqual((data["type"], data["width"], data["height"]), ("png", 8, 8))
        self.assertTrue(data["warnings"])
        self.assertNotIn("sha256", data)
        self.photo.unlink()
        missing = self.run_argv(probe)
        self.assertEqual(missing.returncode, 2, missing.stdout + missing.stderr)
        self.assertIn("does not exist", missing.stderr)
        self.preflight(self.work)
        self.assert_generic_entry(self.work)
        self.assertEqual(sorted(path.name for path in self.work.iterdir()), [".img2threejs"])
        self.assertEqual(sorted(path.name for path in (self.work / ".img2threejs").iterdir()), ["state.json"])

    def test_detail_inventory_handoff_reaches_the_draft_only_through_assessment(self):
        from forge.tests.test_generic_authoring import GenericAuthoring

        # This caller owns its install and cleanup stack, independent of the suite's fixture.
        class DetailInventoryAuthoring(GenericAuthoring):
            pass

        self.addCleanup(DetailInventoryAuthoring.doClassCleanups)
        DetailInventoryAuthoring.setUpClass()
        fixture = DetailInventoryAuthoring()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        assessment = fixture.prepare_assessment()
        command = fixture.displayed_command()
        fixture.author(command)
        path = "preSpecAssessment"
        draft = fixture.read_json(fixture.spec)
        self.assertEqual(draft[path]["detailInventory"]["details"], [],
                         "a separate di.json is not consumed by spec authoring")

        incoming = fixture.read_json("di.json")["detailInventory"]
        template = incoming["details"][4]
        self.assertNotIn("realization", template)
        filled = [  # realization absent on every row: the current CLI chooses it
            dict(template, id="edge-line", kind="linework", description="Square edge in synthetic crop",
                 scale="micro", affects="geometry", mapsTo={"type": "localFeature", "ref": "edge"}, confidence=0.9),
            dict(template, id="edge-band", kind="stain", description="Darker band along the synthetic edge",
                 scale="micro", affects="material", mapsTo={"type": "localFeature", "ref": "band"}, confidence=0.6),
            {key: value for key, value in dict(  # no evidenceRef: authoring must not invent one
                template, id="print-line", kind="linework", description="Flat printed line, no relief seen",
                scale="micro", affects="material", mapsTo={"type": "map", "ref": "print"}, confidence=0.5).items()
             if key != "evidenceRef"},
        ]
        incoming["details"][4:5] = filled
        self.assertTrue(any(not row["description"] for row in incoming["details"]))
        inventory = assessment[path]["detailInventory"]
        floor = inventory["targetMinDetails"]
        inventory.update(scanMethod=incoming["scanMethod"],
                         details=[row for row in incoming["details"] if row["description"]])
        fixture.write_json("assessment.json", assessment)
        originals = {name: (fixture.work / name).read_bytes() for name in ("assessment.json", "di.json")}
        originals[fixture.reference.name] = fixture.reference.read_bytes()
        fixture.spec.unlink()
        fixture.author(command)
        actual = fixture.read_json(fixture.spec)
        self.assertEqual(actual[path]["detailInventory"]["targetMinDetails"], floor)
        self.assertEqual(actual[path]["detailInventory"]["scanMethod"], incoming["scanMethod"])
        geometry, material, printed = actual[path]["detailInventory"]["details"]
        self.assertEqual(geometry, {**filled[0], "realization": "unreported"})
        self.assertEqual(material, {**filled[1], "realization": "unreported"})
        approximation = "Map-only detail; geometry guidance requires physical relief (source: grimoire/build/geometry_patterns.md)."
        self.assertEqual(printed, {**filled[2], "realization": "map-only", "approximation": approximation})
        self.assertNotIn("evidenceRef", printed)
        self.assertTrue((ROOT / "grimoire/build/geometry_patterns.md").is_file(), "the cited source is public")
        self.assertEqual({name: (fixture.work / name).read_bytes() for name in originals}, originals,
                         "authoring leaves the assessment, di.json and the original untouched")
        self.assertEqual(actual[path]["objectClass"], assessment[path]["objectClass"])
        self.assertEqual(actual["localSpecSearch"], assessment["localSpecSearch"])

        skill = SKILL_MD.read_text(encoding="utf-8")
        relevant = " ".join(skill.split("2b. **Detail inventory**", 1)[1].split("\n2c.", 1)[0].split())
        for rule in (r"(?i)di\.json.{0,60}not.{0,50}(?:read|consumed|imported)",
                     r"(?i)before.{0,60}author.{0,100}assessment\.json",
                     r"preSpecAssessment\.detailInventory",
                     r"(?i)preserve.{0,35}targetMinDetails.{0,55}other (?:fields|assessment)",
                     r"(?i)compare.{0,50}draft",
                     r"(?i)(?:omit|exclude|skip) empty placeholders",
                     r"(?i)\brealization\b[^.]{0,15}\bunset\b[^.]{0,50}\bauthoring\b",
                     r"(?i)\bdraft\b[^.]*\bunreported\b",
                     r"(?i)\blocalFeatures?`? rows gain `?realization: \"unreported\"[^.]*`map` rows `?\"map-only\"",
                     r"(?i)\b(?:not|never)\b[^.]*\b(?:completed|built) geometry\b"):
            with self.subTest(rule=rule):
                self.assertRegex(relevant, rule)
        self.assertNotRegex(relevant, r"(?i)geometry-bound rows gain",
                            "material-bound localFeature rows gain unreported too; map rows gain map-only")

    def test_editable_entry_is_discoverable_before_requirements_and_steps(self):
        summary, router = SKILL_MD.read_text(encoding="utf-8").split("\n---\n", 1)
        first_description = next(line.removeprefix("description: ") for line in summary.splitlines()
                                 if line.startswith("description: "))
        with self.subTest("description gives editable single-image intent priority"):
            self.assertRegex(first_description, r"(?i)^.*editable.*(?:image|photo).*GLBs")
        first_read = router.split("\n## ", 1)[0]
        first_read = re.split(r"(?i)\brequirements\b|mcp__tripo_make", first_read, maxsplit=1)[0]
        with self.subTest("first read links to the concrete entry before prerequisites"):
            self.assertIn("](#single-image-procedural-entry)", first_read)
            self.assertIn("`procedural-generic`", first_read)

    def test_description_does_not_promise_animation_readiness_for_a_generic_draft(self):
        summary = SKILL_MD.read_text(encoding="utf-8").split("\n---\n", 1)[0]
        description = next(line for line in summary.splitlines() if line.startswith("description: "))
        # A one-image generic draft is not rigged or interaction-verified; only the installed
        # animated-character profile's gates can earn that label, and the router says so.
        self.assertNotRegex(description, r"(?i)animation-ready")
        self.assertRegex(description, r"(?i)single-image procedural entry")

    def test_first_read_names_the_entry_it_routes_to(self):
        router = SKILL_MD.read_text(encoding="utf-8").split("\n---\n", 1)[1]
        first_read = re.sub(r"\s+", " ", router.split("\n## ", 1)[0])
        self.assertNotRegex(first_read, r"(?i)the named measured workflow")
        self.assertRegex(first_read, r"(?i)names? (the|this) (single-image procedural )?entry|single-image procedural entry\W* by name")
        self.assertIn("[Single-image procedural entry](#single-image-procedural-entry)", first_read)

    def test_printed_paths_resolve_from_the_pinned_skill_and_artifacts_stay_in_the_run(self):
        text = re.sub(r"\s+", " ", entry_section())
        self.assertRegex(text, r"`forge/\.\.\.` and `grimoire/\.\.\.` paths through `\$SKILL`")
        self.assertRegex(text, r"(?i)artifacts?.{0,120}relative to the run director")
        init, nxt = self.commands()
        self.assertEqual(self.run_argv(init).returncode, 0)
        printed = self.run_argv(nxt)
        self.assertEqual(printed.returncode, 0, printed.stderr)
        rows = " ".join(row.get("command", "") for row in self.state()["checklist"])
        paths = set(re.findall(r"\b(?:forge|grimoire)/[\w./-]+\.(?:py|md|json)\b", printed.stdout + " " + rows))
        self.assertTrue(any(p.startswith("grimoire/") for p in paths) and any(p.startswith("forge/") for p in paths), paths)
        for path in sorted(paths):
            with self.subTest(path):
                self.assertTrue((ROOT / path).exists(), path)
                self.assertFalse((self.work / path).exists(), path)
        artifacts = self.state()["artifacts"]
        self.assertTrue(artifacts and all(not Path(value).is_absolute() for value in artifacts.values()), artifacts)

    def test_entry_names_the_lookup_budget_and_the_run_note(self):
        text = re.sub(r"\s+", " ", entry_section())
        self.assertRegex(text, r"(?i)12 new (queries )?per run")
        self.assertRegex(text, r"(?i)local-spec-search.{0,80}before.{0,40}(pre-spec )?assessment")
        self.assertRegex(text, r"(?i)run note")

    def test_router_stays_within_the_net_neutral_word_budget(self):
        sys.path.insert(0, str(ROOT / "scripts/ci"))
        try:
            import skill_budget
        finally:
            sys.path.pop(0)
        # Same counter as scripts/ci/skill_budget.py; 4,445 is the router size before the entry was added.
        self.assertLessEqual(skill_budget.word_count(str(SKILL_MD)), 4445)

    def test_readme_and_unreleased_changelog_describe_the_entry(self):
        readme = re.sub(r"\s+", " ", (ROOT / "README.md").read_text(encoding="utf-8"))
        self.assertIn("SKILL.md#single-image-procedural-entry", readme)
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        unreleased = changelog.split("## [Unreleased]", 1)[1].split("\n## [", 1)[0]
        self.assertRegex(unreleased, r"(?i)single-image procedural entry")
        self.assertRegex(unreleased, r"(?i)method cards")

    def test_r01_prime_example_runs_in_a_shell_with_a_path_with_spaces(self):
        image = write_png(self.work / "test object photo.png")
        done = subprocess.run(["/bin/sh", "-e", "-c", entry_shell()], cwd=self.work,
                              env={**self.env, "REFERENCE_IMAGE": str(image)}, text=True,
                              capture_output=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        state = self.state()
        self.assertEqual(Path(state["artifacts"]["reference"]), image)
        self.assertEqual(state["profile"], "generic")
        self.assertEqual(provider_rows(state), [])
        self.assertIn("LOCAL_STATE status=active step=image-analysis", done.stdout)

    def test_r01_prime(self):
        init, nxt = self.commands()
        self.assertEqual(init[init.index("--profile") + 1], "procedural-generic")
        self.assertNotIn("--domain", init)

        # Domain readiness on a fresh host is reported separately; it is not a precondition.
        preflight = subprocess.run([sys.executable, "-B", str(ROOT / "forge/preflight.py")], cwd=self.work,
                                   env=self.env, text=True, capture_output=True, timeout=60)
        self.assertEqual(preflight.returncode, 1, preflight.stdout)
        self.assertRegex(preflight.stdout, r"character\s+\S.*blocked")

        recorded = self.record()
        explicit, implicit, resume = recorded["explicit"], recorded["implicit"], recorded["resume"]
        # Instruction copied from the guidance runs as written: generic profile, no provider row.
        self.assertEqual((explicit["exit"], explicit["profile"]), (0, "generic"))
        self.assertEqual(explicit["providerRows"], [])
        self.assertGreater(explicit["rows"], 20)
        self.assertEqual((resume["exit"], resume["reinitExit"]), (0, 2))
        self.assertTrue(resume["first"].startswith("LOCAL_STATE status=active step=image-analysis"), resume)
        # Same host, same environment, flag omitted: the existing default is untouched.
        self.assertEqual((implicit["exit"], implicit["profile"]), (0, "textured"))
        self.assertTrue(implicit["providerRows"], "plain init must keep scheduling the generator rows")
        # Nothing but the state directory and the supplied photo was created: no provider, installer or repair ran.
        self.assertEqual(sorted(p.name for p in (self.base / "explicit").iterdir()), [".img2threejs", "photo.png"])
        self.assertEqual(sorted(p.name for p in self.home.iterdir()), [])

    def test_r01_prime_trace_checker_flags_a_trace_without_the_profile(self):
        init, nxt = self.commands()
        flagless = list(init)
        at = flagless.index("--profile")
        del flagless[at:at + 2]
        self.assertEqual(trace_violations([init, nxt]), [])
        self.assertTrue(trace_violations([flagless, nxt]))
        self.assertTrue(trace_violations([init, nxt, init]))
        # The criterion is the observable one: the flagless trace really lands on textured rows.
        done = self.run_argv(flagless)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.state()["profile"], "textured")
        self.assertTrue(provider_rows(self.state()))

    def test_domain_requests_keep_their_preflight_and_are_not_turned_into_generic(self):
        # A requested domain is still mandatory preflight: on this host it reports blocked.
        preflight = subprocess.run([sys.executable, "-B", str(ROOT / "forge/preflight.py")], cwd=self.work,
                                   env=self.env, text=True, capture_output=True, timeout=60)
        blocked = {line.split()[0] for line in preflight.stdout.splitlines() if re.search(r"\bblocked\b", line)}
        self.assertEqual(preflight.returncode, 1, preflight.stdout + preflight.stderr)
        self.assertTrue({"character", "cs2", "interior", "pixi2d"} <= blocked, preflight.stdout)
        init, _ = self.commands()
        requested = ["procedural-cs2" if part == "procedural-generic" else part for part in init]
        refused = self.run_argv(requested)
        self.assertEqual(refused.returncode, 2, refused.stdout + refused.stderr)
        self.assertIn("invalid choice: 'procedural-cs2'", refused.stderr)
        self.assertFalse((self.work / ".img2threejs").exists())
        # The existing rule against silent substitution is still in the router the agent reads.
        self.assertRegex(re.sub(r"\s+", " ", SKILL_MD.read_text(encoding="utf-8")),
                         r"Never silently substitute generic for a missing domain")
        # A domain profile is its own init, distinct from the generic entry.
        done = self.run_argv(["python3", "$SKILL/forge/state.py", "init", "--state", ".img2threejs/state.json",
                              "--reference", "<img>", "--profile", "procedural-character"])
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(self.state()["profile"], "character")

    # -- R02 --------------------------------------------------------------------------------
    def test_r02(self):
        init, nxt = self.commands()

        # (1) explicit textured stays textured and runs no provider.
        textured = self.fresh_dir("textured")
        done = self.run_argv(["python3", "$SKILL/forge/state.py", "init", "--state", ".img2threejs/state.json",
                              "--reference", "<img>", "--profile", "textured"], textured)
        self.assertEqual(done.returncode, 0, done.stderr)
        state = self.state(textured)
        self.assertEqual(state["profile"], "textured")
        self.assertEqual(state["textured"]["history"], [])
        self.assertEqual(sorted(p.name for p in textured.iterdir()), [".img2threejs", "photo.png"])

        # (2) resume: `next` keeps the step and budget; re-init refuses and does not overwrite.
        resumed = self.fresh_dir("resumed")
        self.assertEqual(self.run_argv(init, resumed).returncode, 0)
        evidence = resumed / "analysis.md"
        evidence.write_text("observed rims", encoding="utf-8")
        marked = self.run_argv(["python3", "$SKILL/forge/state.py", "mark", "image-analysis",
                                "--state", ".img2threejs/state.json", "--evidence", "analysis.md"], resumed)
        self.assertEqual(marked.returncode, 0, marked.stderr)
        before = self.digest(resumed)
        first = self.run_argv(nxt, resumed)
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertIn("step=reference-suitability", first.stdout.splitlines()[0])
        self.assertIn("loop=0/3 total=0/6", first.stdout.splitlines()[0])
        again = self.run_argv(init, resumed)
        self.assertEqual(again.returncode, 2)
        self.assertIn("refusing to overwrite", again.stderr)
        self.assertEqual(self.digest(resumed), before)
        self.assertEqual(self.state(resumed)["currentStep"], "reference-suitability")

        # (3) a real decided C0 parent: marking is routing-only (exit 3); nothing is written; child pending.
        import test_host_model_routing as host
        fixture = host.HostModelRoutingTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        routed, child, _harness = fixture.create_host_child()
        workspace = fixture.workspace
        self.assertEqual(routed["decision"]["phase"], "decided")
        snapshot = {p.relative_to(workspace): p.read_bytes() for p in workspace.rglob("*") if p.is_file()}
        child_state = json.loads((workspace / child["statePath"]).read_text(encoding="utf-8"))
        self.assertTrue(any(row["status"] == "pending" for row in child_state["checklist"]))
        for state_path in (workspace / child["statePath"], workspace / ".img2threejs/state.json"):
            with self.subTest(state=state_path.relative_to(workspace).as_posix()):
                refused = subprocess.run(
                    [sys.executable, "-B", str(ROOT / "forge/state.py"), "mark", "image-analysis",
                     "--state", str(state_path), "--evidence", "note.md"],
                    cwd=workspace, env=self.env, text=True, capture_output=True, timeout=60)
                self.assertEqual(refused.returncode, 3, refused)
                verdict = json.loads(refused.stdout)
                self.assertEqual((verdict["status"], verdict["reasonCode"]), ("unsupported", "routing-only"))
                self.assertFalse(verdict["deliverable"])
        after = {p.relative_to(workspace): p.read_bytes() for p in workspace.rglob("*") if p.is_file()}
        self.assertEqual(after, snapshot)
        self.assertTrue(any(row["status"] == "pending" for row in
                            json.loads((workspace / child["statePath"]).read_text(encoding="utf-8"))["checklist"]))


if __name__ == "__main__":
    unittest.main()
