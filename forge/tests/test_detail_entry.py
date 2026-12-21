#!/usr/bin/env python3
"""The first read and the one-photo start must teach the procedural path the scripts really take."""

from __future__ import annotations

import importlib.util
import json
import os
import re
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "ci"))
from mdcommon import visible_text  # noqa: E402

SKILL = ROOT / "SKILL.md"
README = ROOT / "README.md"
INSTALL = ROOT / "docs" / "INSTALL.md"
GUIDE = ROOT / "grimoire" / "build" / "detail_construction.md"
START_HEADING = "Try it with one photo"
START_ANCHOR = "#try-it-with-one-photo"
MANUAL_HEADING = "Run the first steps yourself"  # the README keeps the prompt, the install guide keeps these steps
MARKDOWN_LINK = re.compile(r"\[[^\]\n]+\]\(([^\s)]+)\)")
SH_FENCE = re.compile(r"^```sh\n(.*?)^```$", re.MULTILINE | re.DOTALL)
# A command fence, or a command line inside any fence. The README holds prompts, never commands.
COMMAND_FENCE = re.compile(r"^```(?:sh|bash|shell|zsh|console|python3?|py)\b|^(?:python3|npx) ", re.MULTILINE)
# Only these shapes may be executed from the documentation. A new shape fails the test first.
ALLOWED_COMMANDS = (
    r'ls "\$SKILL/forge/state\.py" "\$REFERENCE_IMAGE"',
    r'mkdir "\$RUN_DIR"',
    r'cd "\$RUN_DIR"',
    r'python3 -B "\$SKILL/forge/preflight\.py"',
    r'python3 -B "\$SKILL/forge/state\.py" init --state \.img2threejs/state\.json --reference "\$REFERENCE_IMAGE"'
    r' --profile procedural-generic --spec object-sculpt-spec\.json',
    r'python3 -B "\$SKILL/forge/next\.py" --state \.img2threejs/state\.json',
)


def prose(text: str) -> str:
    return " ".join(text.split())


def skill_words() -> int:
    """Count SKILL.md exactly as the CI budget script does."""
    spec = importlib.util.spec_from_file_location("skill_budget", ROOT / "scripts" / "ci" / "skill_budget.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.word_count(str(SKILL))


def opening_links(text: str) -> list[str]:
    """Link targets a reader sees before the badge row; a commented or code-quoted link is not one."""
    return MARKDOWN_LINK.findall(prose(visible_text(text.split("[![License", 1)[0])))


def readme_section(heading: str) -> str:
    text = README.read_text(encoding="utf-8")
    match = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", text, re.MULTILINE | re.DOTALL)
    return match[1] if match else ""


def manual_section() -> str:
    """The first steps a reader can take without an agent: a `###` part of the install guide."""
    text = INSTALL.read_text(encoding="utf-8")
    match = re.search(rf"^### {re.escape(MANUAL_HEADING)}\n(.*?)(?=^#{{1,6}} |\Z)", text, re.MULTILINE | re.DOTALL)
    return match[1] if match else ""


def tiny_png(path: Path) -> Path:
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))

    pixels = (b"\x00" + bytes((200, 30, 30)) * 8) * 8
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 8, 8, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(pixels)) + chunk(b"IEND", b""))
    return path


class EntryLeadTest(unittest.TestCase):
    def entry(self) -> str:
        return SKILL.read_text(encoding="utf-8").split("\n## When To Use\n", 1)[0]

    def lead_paragraph(self) -> str:
        after_title = re.split(r"^# .*$", self.entry(), maxsplit=1, flags=re.MULTILINE)[1]
        return after_title.strip().split("\n\n", 1)[0]

    def construction_paragraph(self) -> str:
        found = [p for p in self.entry().split("\n\n")
                 if str(GUIDE.relative_to(ROOT)) in MARKDOWN_LINK.findall(p)]
        self.assertEqual(len(found), 1, "Link the one construction guide once, before setup")
        return prose(found[0])

    def test_first_read_offers_the_procedural_path_before_any_generator_requirement(self) -> None:
        lead = prose(self.lead_paragraph())
        for term in ("authorized image", "procedural-generic"):
            with self.subTest(term=term):
                self.assertIn(term, lead)
        self.assertTrue("forge/next.py" in lead or "](#" in lead, "Give the reader a next action")
        self.assertNotIn("Tripo", lead)
        self.assertNotIn("not code-built", prose(self.entry()))
        frontmatter = SKILL.read_text(encoding="utf-8").split("---", 2)[1]
        description = re.search(r"^description: (.+)$", frontmatter, re.MULTILINE)[1]
        self.assertLess(description.index("procedural"), description.index("textured"))
        title = re.search(r"^# .+$", self.entry(), re.MULTILINE)[0]
        self.assertIn("procedural", title.lower())

    def test_first_paragraph_is_safe_when_read_alone(self) -> None:
        lead = prose(self.lead_paragraph()).lower()
        for term in ("resume", "existing", "new standalone", "authorized image"):
            with self.subTest(term=term):
                self.assertIn(term, lead)
        before_init, init, _ = lead.partition("state.py init")
        if init:  # a lead that runs setup itself must rule out a restart and look first
            for term in ("resume", "look at the image"):
                with self.subTest(before_init=term):
                    self.assertIn(term, before_init)

    def test_router_stays_within_the_pre_entry_word_budget(self) -> None:
        # 4,445 words was the router's size before this entry work; the CI ceiling is looser.
        self.assertLessEqual(skill_words(), 4445)

    def test_construction_is_chosen_per_part_without_waiting_for_jargon(self) -> None:
        paragraph = self.construction_paragraph()
        for term in ("each part", "from the image", "before authoring", "need not", "locked view",
                     "editable", "unknowns", "Blender", "never"):
            with self.subTest(term=term):
                self.assertIn(term, paragraph)

    def test_inventory_cues_cover_changing_sections_and_joined_hard_and_soft_forms(self) -> None:
        inventory = SKILL.read_text(encoding="utf-8").split("2b. **Detail inventory**", 1)[1]
        cues = prose(inventory.partition("Each detail MUST map")[0])
        for cue in ("cross-section", "hard and soft"):
            with self.subTest(cue=cue):
                self.assertIn(cue, cues)

    def test_readme_opens_with_the_procedural_choice_and_keeps_its_limits_honest(self) -> None:
        text = README.read_text(encoding="utf-8")
        opening = prose(text.split("[![License", 1)[0])
        self.assertLess(opening.index("procedural"), opening.index("generator"))
        self.assertIn(START_ANCHOR, opening_links(text))
        limits = prose(readme_section("Honesty about limits"))
        self.assertNotIn("by mirroring visible ones", limits)
        for term in ("symmetr", "inferred"):
            with self.subTest(term=term):
                self.assertIn(term, limits)

    def test_a_hidden_opening_start_link_does_not_count(self) -> None:
        text = README.read_text(encoding="utf-8")
        link = f"[{START_HEADING}]({START_ANCHOR})"
        self.assertIn(link, text.split("[![License", 1)[0], "The opening keeps its visible start link")
        for name, hidden in (("comment", f"<!-- {link} -->"), ("inline code", f"`{link}`")):
            with self.subTest(hidden=name):
                self.assertNotIn(START_ANCHOR, opening_links(text.replace(link, hidden, 1)))

    def test_start_is_reachable_early_from_both_entries(self) -> None:
        self.assertIn(f"README.md{START_ANCHOR}", MARKDOWN_LINK.findall(self.entry()))
        headings = re.findall(r"^## (.+)$", visible_text(README.read_text(encoding="utf-8")), re.MULTILINE)
        self.assertEqual(headings[:2], [START_HEADING, "What it does"])
        self.assertTrue(readme_section(START_HEADING).strip())


class AgentFirstDocsTest(unittest.TestCase):
    """The README gives the agent one short prompt and links the manual, which lives in the install guide."""

    def test_the_start_is_one_quoted_prompt_and_links_the_manual_and_the_pinned_install(self) -> None:
        section = readme_section(START_HEADING)
        self.assertEqual(len(re.findall(r"(?:^>.*\n?)+", section, re.MULTILINE)), 1, "Give the agent one prompt")
        self.assertIn("SKILL.md", section)
        guide = INSTALL.read_text(encoding="utf-8")
        self.assertIn("docs/INSTALL.md#run-the-first-steps-yourself", MARKDOWN_LINK.findall(section))
        self.assertIn("docs/INSTALL.md#install-a-pinned-release",
                      MARKDOWN_LINK.findall(README.read_text(encoding="utf-8")))
        for heading in (MANUAL_HEADING, "Install a pinned release"):
            with self.subTest(heading=heading):
                self.assertIn(f"\n### {heading}\n", guide, "The link needs a heading in the install guide")

    def test_the_readme_has_no_scripts_heading_and_no_command_fence(self) -> None:
        text = README.read_text(encoding="utf-8")
        self.assertIsNone(re.search(r"^#{1,6} Scripts?\b", text, re.MULTILINE), "Link the script reference instead")
        self.assertIsNone(COMMAND_FENCE.search(text), "Commands belong in the install guide")

    def test_the_manual_leads_back_to_the_one_prompt_start(self) -> None:
        self.assertIn(f"../README.md{START_ANCHOR}", MARKDOWN_LINK.findall(manual_section()))


class PreflightDecisionTest(unittest.TestCase):
    """A reader of the preflight section alone must know what its exit 1 means for a generic run."""

    def section(self) -> str:
        text = SKILL.read_text(encoding="utf-8")
        match = re.search(r"^## Profile preflight[^\n]*\n(.*?)(?=^## )", text, re.MULTILINE | re.DOTALL)
        self.assertIsNotNone(match, "SKILL.md needs its Profile preflight section")
        return match[1]

    def decision(self) -> str:
        """The paragraph right after the command: where the reader decides whether to go on."""
        _, command, after = self.section().partition("python3 forge/preflight.py\n```\n")
        self.assertTrue(command, "Keep the preflight command as a block of its own")
        return prose(after.strip().split("\n\n", 1)[0])

    def test_exit_one_for_unrelated_plugins_does_not_stop_an_explicit_generic_run(self) -> None:
        decision = self.decision().lower()
        for term in ("report", "exit 1", "blocked", "unrelated", "new", "explicit", "standalone",
                     "procedural-generic", "without repair"):
            with self.subTest(term=term):
                self.assertIn(term, decision)

    def test_the_exception_stays_narrow(self) -> None:
        decision = self.decision().lower()
        for term in ("requested domain", "any other", "ignore", "never", "substitute", "install",
                     "authorize", "pending"):
            with self.subTest(term=term):
                self.assertIn(term, decision)

    def test_a_missing_requested_domain_is_never_replaced_by_generic(self) -> None:
        self.assertIn("Never silently substitute generic for a missing domain", self.decision())

    def test_preflight_is_never_chained_into_the_start(self) -> None:
        decision = self.decision()
        for term in ("&&", "set -e"):
            with self.subTest(term=term):
                self.assertIn(term, decision)
        for text in (SKILL.read_text(encoding="utf-8"), manual_section()):
            self.assertIsNone(re.search(r"preflight\.py\"?[^\n]*&&", text))


class SpecAuthoringStepTest(unittest.TestCase):
    """The step that hands out the spec-authoring command links its known generic stop right there."""

    NOTE = f"{GUIDE.relative_to(ROOT).as_posix()}#if-the-generic-spec-authoring-command-stops"
    COMMAND = ('`forge/stage2_spec/new_sculpt_spec.py "Name" --image <img> --assessment assessment.json'
               ' --augmentation spec-augmentation.json --domain <profile> --out object-sculpt-spec.json`')

    def step(self) -> str:
        text = SKILL.read_text(encoding="utf-8")
        match = re.search(r"^3\. Author the spec from the assessment:\n(.*?)(?=^4\. )", text, re.MULTILINE | re.DOTALL)
        self.assertIsNotNone(match, "SKILL.md needs its spec-authoring step 3")
        return match[1]

    def test_the_stop_note_is_linked_where_the_command_is_given(self) -> None:
        step = self.step()
        self.assertIn(self.COMMAND, prose(step))
        self.assertIn(self.NOTE, MARKDOWN_LINK.findall(step))
        self.assertIn("\n## If the generic spec-authoring command stops\n", GUIDE.read_text(encoding="utf-8"))

    def test_the_link_applies_only_to_a_generic_missing_augmentation(self) -> None:
        sentence = next((s for s in re.split(r"(?<=[.;])\s+", prose(self.step())) if self.NOTE in s), "")
        self.assertTrue(sentence, "Link the stop note from a sentence of step 3")
        for term in ("only", "generic", "--augmentation", "missing"):
            with self.subTest(term=term):
                self.assertIn(term, sentence)
        for term in ("skip", "bypass", "permission"):
            with self.subTest(absent=term):
                self.assertNotIn(term, sentence.lower())


class OnePhotoStartTest(unittest.TestCase):
    """Run the documented blocks with a configured but inert generator and an isolated home."""

    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.checkout = self.root / "pinned checkout"
        for part in ("forge", "grimoire"):
            shutil.copytree(ROOT / part, self.checkout / part,
                            ignore=shutil.ignore_patterns("__pycache__", "tests"))
        self.home = self.root / "home"
        (self.home / ".omp" / "agent").mkdir(parents=True)
        self.config = self.home / ".omp" / "agent" / "mcp.json"
        self.config.write_text(json.dumps({"mcpServers": {"tripo": {"command": "false"}}}), encoding="utf-8")
        (self.root / "my photos").mkdir()
        self.image = tiny_png(self.root / "my photos" / "red block.png")
        self.run_dir = self.root / "red block run"
        self.elsewhere = self.root / "elsewhere"
        self.elsewhere.mkdir()
        shim = self.root / "bin"
        shim.mkdir()
        (shim / "python3").symlink_to(sys.executable)
        self.env = {"PATH": f"{shim}{os.pathsep}{os.environ['PATH']}", "HOME": str(self.home),
                    "IMG2_HOME": str(self.home / "img2"), "SKILL": str(self.checkout),
                    "REFERENCE_IMAGE": str(self.image), "RUN_DIR": str(self.run_dir)}

    def block(self, containing: str) -> list[str]:
        """One documented shell block, joined into commands and checked against the allowed shapes."""
        section = manual_section()
        self.assertTrue(section, f"docs/INSTALL.md needs a '{MANUAL_HEADING}' section")
        found = [body for body in SH_FENCE.findall(section) if containing in body]
        self.assertEqual(len(found), 1, f"Expected exactly one shell block with {containing!r}")
        joined = re.sub(r"\\\n\s*", " ", found[0])
        commands = [prose(part) for line in joined.splitlines() for part in line.split("&&") if part.strip()]
        for command in commands:
            with self.subTest(command=command):
                self.assertTrue(any(re.fullmatch(shape, command) for shape in ALLOWED_COMMANDS),
                                f"Unreviewed command shape: {command}")
        return commands

    def run_block(self, containing: str) -> subprocess.CompletedProcess[str]:
        script = " &&\n".join(self.block(containing))
        return subprocess.run(["sh", "-c", script], cwd=self.elsewhere, env=self.env, text=True,
                              capture_output=True, timeout=120, check=False)

    def state(self) -> dict:
        return json.loads((self.run_dir / ".img2threejs" / "state.json").read_text(encoding="utf-8"))

    def checkout_files(self) -> set[str]:
        return {str(path.relative_to(self.checkout)) for path in self.checkout.rglob("*")}

    def test_the_settings_block_only_names_the_three_paths(self) -> None:
        blocks = [body for body in SH_FENCE.findall(manual_section()) if "export " in body]
        self.assertEqual(len(blocks), 1, "Name the three paths in one block of their own")
        names = []
        for line in blocks[0].splitlines():
            words = shlex.split(line, comments=True)
            if words:
                self.assertEqual(words[0], "export", line)
                names += [word.split("=", 1)[0] for word in words[1:]]
        self.assertEqual(names, ["SKILL", "REFERENCE_IMAGE", "RUN_DIR"])

    def test_documented_start_picks_the_procedural_profile_and_stops_to_look_at_the_photo(self) -> None:
        # Control: without the explicit profile this same home would start the textured path.
        control = subprocess.run(
            [sys.executable, "-B", str(self.checkout / "forge" / "state.py"), "init", "--state", "control.json",
             "--reference", str(self.image)],
            cwd=self.elsewhere, env=self.env, text=True, capture_output=True, timeout=120, check=False)
        self.assertEqual(control.returncode, 0, control.stderr)
        self.assertEqual(json.loads((self.elsewhere / "control.json").read_text())["profile"], "textured")
        (self.elsewhere / "control.json").unlink()
        before = self.checkout_files()

        result = self.run_block("mkdir")

        self.assertEqual(result.returncode, 0, result.stderr)
        state = self.state()
        self.assertEqual((state["profile"], state["currentStep"]), ("generic", "image-analysis"))
        self.assertEqual(state["artifacts"],
                         {"reference": str(self.image), "spec": "object-sculpt-spec.json"})
        self.assertEqual({row["status"] for row in state["checklist"]}, {"pending"}, "Nothing is marked for you")
        self.assertIn("LOCAL_STATE status=active step=image-analysis", result.stdout)
        claimed = re.findall(r"\bstep=([a-z-]+)", manual_section())
        self.assertEqual(claimed, ["image-analysis"], "The documented first stop must be the real one")
        self.assertEqual(self.checkout_files(), before, "Nothing may be written into the checkout")
        self.assertEqual(list(self.elsewhere.iterdir()), [], "Nothing may be written where the reader started")
        self.assertEqual([path.name for path in self.run_dir.iterdir()], [".img2threejs"])

    def test_documented_start_leaves_an_existing_run_folder_alone(self) -> None:
        self.run_dir.mkdir()
        (self.run_dir / "notes.txt").write_text("mine\n", encoding="utf-8")
        refused = self.run_block("mkdir")
        self.assertNotEqual(refused.returncode, 0)
        self.assertEqual([path.name for path in self.run_dir.iterdir()], ["notes.txt"])
        self.assertEqual((self.run_dir / "notes.txt").read_text(encoding="utf-8"), "mine\n")

    def test_documented_resume_reads_the_same_state_and_a_second_start_is_refused(self) -> None:
        self.assertEqual(self.run_block("mkdir").returncode, 0)
        recorded = (self.run_dir / ".img2threejs" / "state.json").read_bytes()
        self.assertNotEqual(self.run_block("mkdir").returncode, 0)
        resume = self.run_block('cd "$RUN_DIR" &&\npython3 -B "$SKILL/forge/next.py"')
        self.assertEqual(resume.returncode, 0, resume.stderr)
        self.assertIn("step=image-analysis", resume.stdout)
        self.assertEqual((self.run_dir / ".img2threejs" / "state.json").read_bytes(), recorded)

    def test_missing_optional_plugins_do_not_block_generic_but_a_requested_domain_is_refused(self) -> None:
        preflight = self.run_block("preflight.py")
        self.assertEqual(preflight.returncode, 1, preflight.stdout + preflight.stderr)
        self.assertIn("blocked", preflight.stdout)
        self.assertEqual(self.run_block("mkdir").returncode, 0)
        requested = subprocess.run(
            [sys.executable, "-B", str(self.checkout / "forge" / "state.py"), "init", "--state", "cs2.json",
             "--reference", str(self.image), "--profile", "procedural-cs2"],
            cwd=self.elsewhere, env=self.env, text=True, capture_output=True, timeout=120, check=False)
        self.assertNotEqual(requested.returncode, 0)
        self.assertEqual(list(self.elsewhere.iterdir()), [])
        section = prose(manual_section())
        for term in ("exit", "blocked", "does not stop", "procedural-cs2", "refused"):
            with self.subTest(term=term):
                self.assertIn(term, section)

    def test_the_start_says_what_to_do_when_the_run_is_stuck(self) -> None:
        section = manual_section()
        links = MARKDOWN_LINK.findall(section)
        # Written relative to docs/INSTALL.md, so each one must also point at a real file.
        for target in ("#6-when-something-is-off",
                       "../grimoire/build/detail_construction.md#if-the-generic-spec-authoring-command-stops"):
            with self.subTest(target=target):
                self.assertIn(target, links)
                self.assertTrue((INSTALL.parent / target.partition("#")[0]).exists(), f"No file for {target}")
        self.assertNotIn("state.py\" mark", section)
        self.assertNotIn("state.py mark", section)


class StartHeadingVisibilityTest(unittest.TestCase):
    """The early-start check reads the headings a reader sees, not examples fenced or commented out."""

    def check(self, readme: str) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp, "README.md")
            path.write_text(readme, encoding="utf-8")
            with mock.patch.object(sys.modules[__name__], "README", path):
                EntryLeadTest("test_start_is_reachable_early_from_both_entries").test_start_is_reachable_early_from_both_entries()

    def test_headings_only_in_fenced_examples_or_comments_are_rejected(self) -> None:
        headings = f"## {START_HEADING}\ntext\n\n## What it does\n"
        for name, readme in {
            "closed backtick fence": f"```md\n{headings}```\n",
            "unclosed backtick fence": f"```md\n{headings}",
            "closed tilde fence": f"~~~md\n{headings}~~~\n",
            "unclosed tilde fence": f"~~~md\n{headings}",
            "comment": f"<!--\n{headings}-->\n",
            "unclosed comment": f"<!--\n{headings}",
        }.items():
            with self.subTest(case=name), self.assertRaises(AssertionError):
                self.check(readme)

    def test_visible_headings_still_pass_beside_hidden_examples(self) -> None:
        self.check(f"<!--\n## Other\n-->\n```md\n## Other\n```\n## {START_HEADING}\ntext\n\n## What it does\n")


if __name__ == "__main__":
    unittest.main()
