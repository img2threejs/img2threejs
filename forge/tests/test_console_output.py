"""Scripts print on any console (#107, #139).

A Windows pipe is cp1252 by default. PYTHONIOENCODING gives the same streams on every system.
"""

from __future__ import annotations

import ast
import os
import re
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

FORGE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(FORGE / "_shared"), str(FORGE / "stage4_review")]

import console  # noqa: E402
from make_comparison_sheet import write_png_rgb  # noqa: E402


def run(*arguments: object, encoding: str = "cp1252") -> subprocess.CompletedProcess:
    environment = {**os.environ, "PYTHONIOENCODING": encoding, "PYTHONDONTWRITEBYTECODE": "1"}
    return subprocess.run([sys.executable, *map(str, arguments)], capture_output=True, stdin=subprocess.DEVNULL,
                          env=environment, check=False)


def sources() -> dict[Path, str]:
    return {path: path.read_text(encoding="utf-8") for folder in ("forge", "scripts")
            for path in sorted((FORGE.parent / folder).rglob("*.py")) if "tests" not in path.parts}


class ConsoleOutput(unittest.TestCase):
    def test_every_script_that_prints_sends_utf8(self) -> None:
        """A script added later needs the call too: what it prints may hold a name or a path of the user."""
        for path, text in sources().items():
            main = re.search(r"^if __name__ ?== ?['\"]__main__['\"]:(.*\n.*)", text, re.M)
            if main and "print(" in text and (FORGE in path.parents or path.name == "capture_threejs_playwright.py"):
                self.assertIn("use_utf8_output()", main[1], path)

    def test_no_text_file_is_read_or_written_in_the_encoding_of_the_console(self) -> None:
        for path, text in sources().items():
            for node in ast.walk(ast.parse(text)):
                if isinstance(node, ast.Call) and getattr(node.func, "attr", "") in ("read_text", "write_text"):
                    named = any(keyword.arg == "encoding" for keyword in node.keywords)
                    self.assertTrue(named or len(node.args) > (node.func.attr == "write_text"), f"{path}:{node.lineno}")

    def test_every_script_can_print_its_help_on_any_pipe(self) -> None:
        scripts = [path for path in sorted(FORGE.rglob("*.py")) if "tests" not in path.parts
                   and '__name__ == "__main__"' in (text := path.read_text(encoding="utf-8")) and "ArgumentParser(" in text]
        self.assertGreater(len(scripts), 40)
        with ThreadPoolExecutor(4) as pool:
            results = list(pool.map(lambda path: run(path, "--help", encoding="ascii"), scripts))
        for path, result in zip(scripts, results):
            self.assertNotIn(b"UnicodeEncodeError", result.stderr, path.relative_to(FORGE))

    def test_the_pipeline_runs_in_a_folder_and_with_a_name_that_are_not_latin(self) -> None:
        """A Windows user name such as Nguyễn is in every path the scripts print."""
        with tempfile.TemporaryDirectory(prefix="Nguyễn 花瓶 ") as folder:
            image, spec, factory = (Path(folder, name) for name in ("ảnh.png", "đặc tả.json", "mô hình.ts"))
            write_png_rgb(image, 64, 64, [(200, 200, 200)] * 64 * 64)
            for arguments in (
                ("stage1_intake/probe_image.py", image),
                ("stage1_intake/build_detail_inventory.py", image, "--out", Path(folder, "chi tiết.json")),
                ("stage2_spec/new_pre_spec_assessment.py", "Bình hoa 花瓶", "--image", image, "--out", Path(folder, "đánh giá.json")),
                ("stage2_spec/new_sculpt_spec.py", "Bình hoa 花瓶", "--image", image, "--out", spec),
                ("stage2_spec/validate_sculpt_spec.py", spec, "--json"),
                ("stage3_build/generate_threejs_factory.py", spec, "--out", factory, "--allow-nonstrict"),
                ("stage3_build/orchestrate_passes.py", "status", spec),
                ("next.py", spec, "--state", Path(folder, "state.json")),
                ("stage4_review/append_review.py", spec, "--pass-id", "blockout", "--score", "0.9", "--decision", "continue"),
                ("stage4_review/make_comparison_sheet.py", "--reference", image, "--render", image, "--out", Path(folder, "so sánh.png")),
            ):
                with self.subTest(arguments[0]):
                    result = run(FORGE / arguments[0], *arguments[1:])
                    self.assertNotIn(b"UnicodeEncodeError", result.stderr)
                    self.assertNotIn(b"can't encode", result.stderr)
                    (result.stdout + result.stderr).decode("utf-8")
            self.assertTrue(spec.is_file() and factory.is_file())

    @unittest.skipIf(os.name == "nt", "an argument there is always valid text")
    def test_an_argument_that_is_not_text_does_not_end_the_run(self) -> None:
        for extra in ([], ["--json"]):
            environment = {**os.environ, "LC_ALL": "C", "PYTHONUTF8": "0", "PYTHONCOERCECLOCALE": "0"}
            result = subprocess.run([sys.executable, FORGE / "stage1_intake/search_specs.py", b"roughness \xff", *extra],
                                    capture_output=True, env=environment, check=False)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(b"\\udcff", result.stdout)

    def test_streams_that_cannot_change_are_left_alone(self) -> None:
        class Closed:
            def reconfigure(self, **_: object) -> None:
                raise ValueError("I/O operation on closed file")

        before = sys.stdout, sys.stderr
        try:
            for stream in (None, object(), Closed()):
                sys.stdout = sys.stderr = stream
                console.use_utf8_output()
        finally:
            sys.stdout, sys.stderr = before


if __name__ == "__main__":
    unittest.main()
