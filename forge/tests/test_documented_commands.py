"""SKILL.md and the checklist must name every flag their scripts require (issue 33).

`blockout` could not be credited by following SKILL.md: `--map-stripped-render` was required by two
scripts and named nowhere. The first class reads each documented command and compares it with the
script's own argument parser; the second runs the `blockout` commands that `next.py` prints.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

FORGE = Path(__file__).resolve().parents[1]
ROOT = FORGE.parent
sys.path[:0] = [str(FORGE / "tests"), str(FORGE / "_shared"), str(ROOT)]

from test_detail_construction_runtime import fixture_spec  # noqa: E402
from test_pipeline import write_png  # noqa: E402
from workflow_state import PASS_STEPS  # noqa: E402

COMMAND = re.compile(r'^(?:python3 )?"?(?:\$SKILL/)?((?:forge/|stage\d)[\w/]+\.py)"?((?: \S+)+)$')


class _Parser(Exception):
    pass


def script_path(name: str) -> Path:
    return ROOT / name if name.startswith("forge/") else FORGE / name


def parser_of(path: Path) -> argparse.ArgumentParser:
    """The parser a script builds inside main(), captured at the moment it would parse."""
    def capture(self, *args, **kwargs):
        raise _Parser(self)

    saved_path = list(sys.path)
    sys.path.insert(0, str(path.parent))  # as when the script is run
    with mock.patch.object(argparse.ArgumentParser, "parse_args", capture):
        try:
            spec = importlib.util.spec_from_file_location(f"documented_{path.stem}", path)
            module = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = module  # dataclasses look their module up here
            spec.loader.exec_module(module)
            module.main(*([[]] if module.main.__code__.co_argcount else []))
        except _Parser as found:
            return found.args[0]
        finally:
            sys.path[:] = saved_path
    raise AssertionError(f"{path} parsed no arguments")


def undocumented(command: str) -> list[str]:
    """What is wrong with one documented command: required flags it omits, flags the script lacks."""
    name, rest = COMMAND.match(command).groups()
    words = rest.split()
    named = {word.split("=")[0] for word in words if word.startswith("--")}
    problems, known, parsers = [], set(), [parser_of(script_path(name))]
    while parsers:
        parser = parsers.pop()
        for action in parser._actions:
            known |= set(action.option_strings)
            if isinstance(action, argparse._SubParsersAction):
                chosen = [word for word in words if word in action.choices]
                parsers += [action.choices[chosen[0]]] if chosen else []
                problems += [] if chosen else ["no subcommand"]
            elif action.required and action.option_strings and not named & set(action.option_strings):
                problems.append(f"omits required {action.option_strings[0]}")
    return problems + [f"names unknown {flag}" for flag in sorted(named - known)]


def documented_commands() -> list[str]:
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    fenced = re.findall(r"```bash\n(.*?)```", text, re.S)
    spans = re.findall(r"`([^`]+)`", re.sub(r"```.*?```", "", text, flags=re.S))
    lines = [line for block in fenced for line in block.replace("\\\n", " ").splitlines()]
    found = (" ".join(span.split()) for span in spans + lines)
    return [command for command in found if COMMAND.match(command) and " --" in command and " --help" not in command]


class DocumentedFlagsTest(unittest.TestCase):
    def test_skill_commands_name_every_required_flag(self) -> None:
        commands = documented_commands()
        scripts = {Path(COMMAND.match(command)[1]).name for command in commands}
        self.assertLessEqual({"state.py", "next.py", "diagnose_render.py", "append_review.py",
                              "make_comparison_sheet.py", "orchestrate_passes.py"}, scripts)
        for command in commands:
            with self.subTest(command=command):
                self.assertEqual(undocumented(command), [])

    def test_checklist_commands_name_every_required_flag(self) -> None:
        for step, command in PASS_STEPS:
            if COMMAND.match(command):
                with self.subTest(step=step):
                    self.assertEqual(undocumented(command), [])

    def test_a_missing_or_unknown_flag_is_reported(self) -> None:
        self.assertEqual(undocumented("forge/stage4_review/diagnose_render.py --reference a --bogus"),
                         ["omits required --render", "names unknown --bogus"])

    def test_the_reference_page_lists_every_review_flag(self) -> None:
        page = (ROOT / "grimoire/scripts.md").read_text(encoding="utf-8")
        for name in ("append_review.py", "diagnose_render.py"):
            section = page.split(f"## stage4_review/{name}\n", 1)[-1].split("\n## ", 1)[0]
            flags = {flag for action in parser_of(FORGE / "stage4_review" / name)._actions
                     for flag in action.option_strings if flag.startswith("--")}
            missing = {flag for flag in flags - {"--help", "--cs2-review-json"} if flag not in section}
            self.assertEqual(missing, set(), name)

    def test_the_conditional_blockout_flag_is_named_for_both_scripts(self) -> None:
        loop = (ROOT / "SKILL.md").read_text(encoding="utf-8").split("## The Loop", 1)[1]
        tier1 = loop.split("\n8. ", 1)[1].split("\n9. ", 1)[0]
        review = loop.split("\n10. ", 1)[1].split("\n11. ", 1)[0]
        self.assertIn("--map-stripped-render", tier1)
        self.assertIn("--map-stripped-render", review)
        self.assertIn("--force-out-of-order", review)


class BlockoutWalkTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.dir = Path(temporary.name)
        self.write_spec(fixture_spec(1.2))
        for name in ("ref.png", "shot.png", "stripped.png"):
            write_png(self.dir / name)
        (self.dir / "features.json").write_text(json.dumps(
            [{"id": key, "score": 0.9} for key in ("stepped-tube", "offset-opening")]))
        self.ok("stage4_review/make_comparison_sheet.py", "--reference", "ref.png", "--render", "shot.png",
                "--out", "cmp.png")

    def write_spec(self, spec: dict) -> None:
        (self.dir / "spec.json").write_text(json.dumps(spec))

    def spec(self) -> dict:
        return json.loads((self.dir / "spec.json").read_text())

    def run_script(self, script: str, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(FORGE / script), *args], cwd=self.dir, text=True,
                              capture_output=True)

    def ok(self, script: str, *args: str) -> str:
        done = self.run_script(script, *args)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return done.stdout

    def next_command(self) -> str:
        return re.search(r"^next command: (.+)$", self.ok("next.py", "--state", "state.json"), re.M)[1]

    def mark(self, *steps: str) -> None:
        self.ok("state.py", "mark", *steps, "--state", "state.json", "--evidence", "shot.png")

    def review(self, pass_id: str, *extra: str) -> subprocess.CompletedProcess:
        return self.run_script(
            "stage4_review/append_review.py", "spec.json", "--pass-id", pass_id, "--fidelity", "0.9", "--action",
            "continue", "--summary", "ok", "--render-screenshot", "shot.png", "--comparison-image", "cmp.png",
            "--ai-vision-score", "0.9", "--feature-reviews-json", "features.json", "--in-place", *extra)

    def current(self) -> str:
        return json.loads(self.ok("stage3_build/orchestrate_passes.py", "status", "spec.json", "--json"))["currentPass"]

    def check(self, pass_id: str) -> subprocess.CompletedProcess:
        return self.run_script("stage3_build/orchestrate_passes.py", "check", "spec.json", "--pass-id", pass_id)

    def old_blockout(self) -> None:
        """A `blockout` credited before the flag existed: complete, but with no mapStrippedRender."""
        self.assertEqual(self.review("blockout", "--map-stripped-render", "stripped.png").returncode, 0)
        spec = self.spec()
        del spec["reviewHistory"][0]["mapStrippedRender"]
        self.write_spec(spec)

    def test_the_printed_blockout_commands_unlock_the_pass(self) -> None:
        self.ok("state.py", "init", "--state", "state.json", "--reference", "ref.png", "--profile",
                "procedural-generic", "--spec", "spec.json")
        state = json.loads((self.dir / "state.json").read_text())
        self.mark(*[row["id"] for row in state["checklist"] if row["scope"] == "setup"])
        self.next_command()  # the first call records blockout as the current pass
        self.mark("build-current-pass")
        self.assertIn("map-stripped", self.next_command())
        self.mark("render-capture", "review-contract-read")
        printed = self.next_command().replace("<shot>", "shot.png").replace("<stripped-shot>", "stripped.png")
        self.assertNotIn("<", printed)
        self.ok(printed.split()[1].removeprefix("forge/"), *printed.split()[2:])
        self.assertEqual(self.check("blockout").returncode, 0)
        self.mark("tier1-diagnostics", "multi-angle-review", "pass-gate-check")
        self.assertIn("--map-stripped-render", self.next_command())
        self.assertEqual(self.review("blockout", "--map-stripped-render", "stripped.png").returncode, 0)
        # The next pass must not ask for it.
        self.ok("next.py", "--state", "state.json", "spec.json")
        self.mark("build-current-pass", "render-capture", "review-contract-read")
        self.assertIn("--pass-id structural-pass", self.next_command())
        self.assertNotIn("map-stripped", self.next_command())

    def test_refusals_say_how_to_get_past_them(self) -> None:
        tier1 = ("stage4_review/diagnose_render.py", "--reference", "ref.png", "--render", "shot.png", "--spec",
                 "spec.json", "--pass-id", "blockout", "--in-place")
        for refused in (self.run_script(*tier1), self.review("blockout")):
            self.assertEqual(refused.returncode, 1)
            self.assertIn("--map-stripped-render <stripped-shot>", refused.stdout + refused.stderr)
            self.assertIn("grimoire/feedback/render_capture.md", refused.stdout + refused.stderr)
        self.assertEqual(self.spec()["reviewHistory"], [])
        self.assertIn("--map-stripped-render <stripped-shot>", self.check("blockout").stdout)
        status = self.ok("stage3_build/orchestrate_passes.py", "status", "spec.json")
        self.assertIn("--map-stripped-render", status)

    def test_an_old_blockout_credit_gives_one_current_pass(self) -> None:
        self.old_blockout()
        self.assertEqual(self.current(), "structural-pass")
        reviewed = self.review("structural-pass")
        self.assertEqual(reviewed.returncode, 0, reviewed.stderr)
        self.assertEqual(self.spec()["sculptPipeline"]["completedPasses"], ["blockout", "structural-pass"])
        self.assertNotIn("map-stripped", self.check("form-refinement").stdout)

    def test_a_later_pass_is_still_refused_until_its_turn(self) -> None:
        refused = self.review("structural-pass")
        self.assertEqual(refused.returncode, 1)
        self.assertIn("current unlocked pass is 'blockout'", refused.stderr)
        forced = self.review("structural-pass", "--force-out-of-order")
        self.assertEqual(forced.returncode, 0, forced.stderr)
        self.assertEqual(self.current(), "blockout")

    def test_required_files_include_the_stripped_render(self) -> None:
        refused = self.review("blockout", "--map-stripped-render", "absent.png", "--require-screenshot-files")
        self.assertIn("--map-stripped-render does not exist", refused.stderr)


if __name__ == "__main__":
    unittest.main()
