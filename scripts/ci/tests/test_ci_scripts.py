import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import md_links  # noqa: E402
import md_tables  # noqa: E402
import mdcommon  # noqa: E402
import plugin_table  # noqa: E402
import pr_scope  # noqa: E402
import showcase_table  # noqa: E402
import skill_budget  # noqa: E402

GOOD = "| a | b |\n|---|:-:|\n| 1 | 2 |\n"


class TableTests(unittest.TestCase):
    def test_good_table(self):
        self.assertEqual(md_tables.check_text(GOOD), [])

    def test_double_pipe_row(self):
        self.assertTrue(md_tables.check_text("| a | b |\n|---|---|\n|| 1 | 2 |\n"))

    def test_column_mismatch(self):
        self.assertTrue(md_tables.check_text("| a | b | c |\n|---|---|\n| 1 | 2 | 3 |\n"))

    def test_empty_delimiter_cell(self):
        self.assertTrue(md_tables.check_text("| a | b |\n|---| |\n| 1 | 2 |\n"))

    def test_fenced_ignored(self):
        self.assertEqual(md_tables.check_text("```\n|| x\n```\n"), [])


class LinkTests(unittest.TestCase):
    def setUp(self):
        md_links._anchor_cache.clear()
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)

    def write(self, name, text):
        p = os.path.join(self.d.name, name)
        open(p, "w").write(text)
        return p

    def test_slug(self):
        self.assertEqual(md_links.slugify("Hello, World! `x` (v2)"), "hello-world-x-v2")

    def test_ok_and_duplicate_heading(self):
        p = self.write("a.md", "# A\n## Same\n## Same\n[x](#a) [y](#same-1) [z](b.md)\n")
        self.write("b.md", "x")
        self.assertEqual(md_links.check_text(open(p).read(), p), [])

    def test_broken(self):
        p = self.write("a.md", "# A\n[x](#nope) [y](missing.md) [z](https://e.com/x) `[c](zzz.md)`\n")
        self.assertEqual(len(md_links.check_text(open(p).read(), p)), 2)

    def test_cross_file_anchor(self):
        self.write("b.md", "# Bee\n")
        p = self.write("a.md", "[ok](b.md#bee) [bad](b.md#ant)\n")
        self.assertEqual(len(md_links.check_text(open(p).read(), p)), 1)


class BudgetTests(unittest.TestCase):
    def test_over_and_under(self):
        with tempfile.TemporaryDirectory() as d:
            cwd = os.getcwd()
            os.chdir(d)
            try:
                open("S.md", "w").write("one two three")
                cfg = os.path.join(d, "c.json")
                json.dump({"file": "S.md", "max_words": 3}, open(cfg, "w"))
                self.assertEqual(skill_budget.check(cfg), [])
                json.dump({"file": "S.md", "max_words": 2}, open(cfg, "w"))
                self.assertEqual(len(skill_budget.check(cfg)), 1)
            finally:
                os.chdir(cwd)


class ScopeTests(unittest.TestCase):
    def test_type(self):
        self.assertEqual(pr_scope.commit_type("docs(readme): x"), "docs")
        self.assertEqual(pr_scope.commit_type("feat!: x"), "feat")
        self.assertIsNone(pr_scope.commit_type("Update stuff"))

    def test_docs_pr_with_code_fails(self):
        self.assertTrue(pr_scope.scope_problems("docs: add sponsor", ["README.md", "forge/x.py"]))

    def test_docs_pr_clean(self):
        self.assertEqual(pr_scope.scope_problems("docs(x): y", ["README.md", "docs/a/b.md", "assets/i.png"]), [])

    def test_non_docs_title_unrestricted(self):
        self.assertEqual(pr_scope.scope_problems("feat: y", ["forge/x.py"]), [])

    def test_stacked_overlap(self):
        r = pr_scope.stacked_overlap(["a", "b"], [{"number": 5, "commits": ["b", "z"]}, {"number": 6, "commits": ["q"]}])
        self.assertEqual(r, {5: ["b"]})


def _plugin(i, access="public"):
    return {"id": i, "description": f"{i} desc", "source": f"org/plugin-{i}", "access": access, "npmCli": None}


class PluginTableTests(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.cat = os.path.join(self.d, "catalog.json")
        self.readme = os.path.join(self.d, "README.md")
        with open(self.readme, "w") as f:
            f.write("intro\n<!-- plugins:start -->\nold\n<!-- plugins:end -->\noutro\n")

    def _cat(self, *plugins):
        with open(self.cat, "w") as f:
            json.dump({"schema": 1, "plugins": list(plugins)}, f)

    def _run(self, *flags):
        return plugin_table.main(["--catalog", self.cat, "--readme", self.readme, *flags])

    def _text(self):
        with open(self.readme) as f:
            return f.read()

    def test_write_then_check_clean(self):
        self._cat(_plugin("b"), _plugin("a", "private"))
        self.assertEqual(self._run("--check"), 1)
        self.assertEqual(self._run("--write"), 0)
        self.assertEqual(self._run("--check"), 0)
        t = self._text()
        self.assertTrue(t.startswith("intro\n") and t.endswith("outro\n"))
        self.assertIn("[a](https://github.com/org/plugin-a)", t)
        self.assertIn("`img2 add b --yes`", t)
        self.assertIn("**Private", t)
        self.assertLess(t.index("[a]"), t.index("[b]"))
        self.assertEqual(md_tables.check_text(t), [])

    def test_add_and_remove_change_table(self):
        self._cat(_plugin("a"))
        self._run("--write")
        self._cat(_plugin("a"), _plugin("c"))
        self.assertEqual(self._run("--check"), 1)
        self._run("--write")
        self.assertIn("img2 add c --yes", self._text())
        self._cat(_plugin("a"))
        self.assertEqual(self._run("--check"), 1)
        self._run("--write")
        self.assertNotIn("img2 add c", self._text())

    def test_missing_markers_and_bad_catalog(self):
        with open(self.readme, "w") as f:
            f.write("no markers\n")
        self._cat(_plugin("a"))
        self.assertEqual(self._run("--check"), 2)
        with open(self.cat, "w") as f:
            f.write("{}")
        self.assertEqual(self._run("--check"), 2)

    def test_pipe_in_description_escaped(self):
        p = _plugin("a")
        p["description"] = "x | y"
        self.assertIn("x \\| y", plugin_table.render([p]))


def _demo(i, date, status="final", version="v1.5.2"):
    return {"id": f"d{i}", "title": f"Demo {i}", "subjectClass": "object", "status": status,
            "updatedAt": date, "version": version, "url": f"https://x/#/demo/d{i}",
            "sourceUrl": f"https://x/src/d{i}.ts"}


class ShowcaseTableTest(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.cat = os.path.join(self.d, "demos.json")
        self.readme = os.path.join(self.d, "README.md")
        with open(self.readme, "w") as f:
            f.write("a\n<!-- showcase:start -->\nold\n<!-- showcase:end -->\nb\n")

    def _cat(self, *demos):
        with open(self.cat, "w") as f:
            json.dump({"schema": 1, "demos": list(demos)}, f)

    def _run(self, *flags):
        return showcase_table.main(["--catalog", self.cat, "--readme", self.readme, *flags])

    def test_newest_final_only_and_limit(self):
        demos = [_demo(i, f"2026-01-{i + 1:02d}") for i in range(14)] + [_demo(99, "2026-12-31", "placeholder")]
        table = showcase_table.render(demos, limit=12)
        self.assertNotIn("Demo 99", table)
        self.assertIn("Demo 13", table)
        self.assertNotIn("Demo 1 |", table)
        self.assertLess(table.index("Demo 13"), table.index("Demo 12"))
        self.assertEqual(len(table.splitlines()), 14)
        self.assertEqual(md_tables.check_text(table + "\n"), [])

    def test_missing_version_and_pipe(self):
        d = _demo(1, "2026-01-01", version=None)
        d["title"] = "Knife | Fade"
        table = showcase_table.render([d])
        self.assertIn("| — |", table)
        self.assertIn("Knife \\| Fade", table)

    def test_write_check_and_new_demo(self):
        self._cat(_demo(1, "2026-01-01"))
        self.assertEqual(self._run("--check"), 1)
        self.assertEqual(self._run("--write"), 0)
        self.assertEqual(self._run("--check"), 0)
        self._cat(_demo(1, "2026-01-01"), _demo(2, "2026-02-01"))
        self.assertEqual(self._run("--check"), 1)

    def test_bad_catalog(self):
        with open(self.cat, "w") as f:
            f.write('{"demos": [{"id": "x"}]}')
        self.assertEqual(self._run("--check"), 2)


LINK = "### [Showcase](https://img2threejs.io/) · [Playground](https://playground.img2threejs.io/)"
MARK = "<!-- showcase:link-only -->"
TABLE = "<!-- showcase:start -->\nold\n<!-- showcase:end -->"


class ShowcaseLinkOnlyTest(unittest.TestCase):
    """A README may opt out of the generated table with one marker below its [Showcase] link."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.readme = os.path.join(tmp.name, "README.md")

    def _run(self, text, *flags):
        data = text if isinstance(text, bytes) else text.encode()
        with open(self.readme, "wb") as f:
            f.write(data)
        err = io.StringIO()
        # The default catalog is a network URL; reaching it would fail the run, so success proves it was not read.
        with mock.patch.object(showcase_table.urllib.request, "urlopen", side_effect=AssertionError("network")), \
                contextlib.redirect_stderr(err):
            code = showcase_table.main(["--readme", self.readme, *flags])
        with open(self.readme, "rb") as f:
            self.assertEqual(f.read(), data, "the README must not change")
        return code, err.getvalue()

    def test_valid_document_passes_check_and_write_without_network_or_changes(self):
        doc = f"intro\n\n{LINK} <sub>(sign-in required)</sub>\n{MARK}\n\n---\n"
        for flag in ("--check", "--write"):
            with self.subTest(flag=flag):
                self.assertEqual(self._run(doc, flag), (0, ""))

    def test_repository_readme_is_in_link_only_mode(self):
        # --write runs on a disposable copy, never on the checkout.
        with open(os.path.join(os.path.dirname(__file__), "..", "..", "..", "README.md"), "rb") as f:
            data = f.read()
        for flag in ("--check", "--write"):
            self.assertEqual(self._run(data, flag), (0, ""))

    def test_invalid_states_fail_closed(self):
        bad = {
            "no link above": f"text\n{MARK}\n",
            "first line": f"{MARK}\n{LINK}\n",
            "blank line between": f"{LINK}\n\n{MARK}\n",
            "wrong host": f"### [Showcase](https://example.com/)\n{MARK}\n",
            "wrong path": f"### [Showcase](https://img2threejs.io/demos.json)\n{MARK}\n",
            "wrong label": f"### [Gallery](https://img2threejs.io/)\n{MARK}\n",
            "image link": f"### ![Showcase](https://img2threejs.io/)\n{MARK}\n",
            "backticked example": f"`### [Showcase](https://img2threejs.io/)`\n{MARK}\n",
            "not a heading": f"see [Showcase](https://img2threejs.io/)\n{MARK}\n",
            "duplicate marker": f"{LINK}\n{MARK}\n{MARK}\n",
            "marker repeated inline": f"{LINK}\n{MARK}\nsee {MARK}\n",
            "not standalone": f"{LINK}\nx {MARK}\n",
            "mixed with table": f"{LINK}\n{MARK}\n{TABLE}\n",
            "not utf-8": b"\xff\xfe" + MARK.encode(),
        }
        for name, doc in bad.items():
            for flag in ("--check", "--write"):
                with self.subTest(case=name, flag=flag):
                    code, err = self._run(doc, flag)
                    self.assertEqual(code, 2)
                    self.assertIn("showcase_table:", err)

    def test_heading_and_marker_hidden_in_a_fence_or_comment_fail_closed(self):
        hidden = {
            "closed backtick fence": f"```\n{LINK}\n{MARK}\n```\n",
            "unclosed backtick fence": f"```\n{LINK}\n{MARK}\n",
            "closed tilde fence": f"~~~\n{LINK}\n{MARK}\n~~~\n",
            "unclosed tilde fence": f"~~~\n{LINK}\n{MARK}\n",
            "multiline comment": f"<!--\n{LINK}\n{MARK}\n",
            "comment opened above a blank line": f"<!-- note\n\n{LINK}\n{MARK}\n",
            "block comment ends a code span opened in prose": (
                f"Literal ` in prose\n<!-- reviewer example with ` punctuation\n{LINK}\n{MARK}"),
            "marker inside a comment opened on the heading line": f"{LINK} <!-- example\n{MARK}\n-->\n",
        }
        for name, doc in hidden.items():
            for flags in (("--check",), ("--write",), ()):
                with self.subTest(case=name, flags=flags):
                    code, err = self._run(doc, *flags)
                    self.assertEqual(code, 2)
                    self.assertIn("showcase_table:", err)
                    self.assertIn("must directly follow", err)
                    self.assertIn("visible heading", err)

    def test_visible_heading_beside_hidden_examples_still_passes(self):
        visible = {
            "closed comment and fences above": f"<!-- note\nmore -->\n```\n{LINK}\n```\n~~~\nx\n~~~\n{LINK}\n{MARK}\n",
            "comment on the heading line": f"{LINK} <!-- sign-in -->\n{MARK}\n",
            "inline code on the heading line": f"{LINK} `(sign-in required)`\n{MARK}\n",
            "inline code holding comment characters": f"see `<!-- x` and `-->`\n\n{LINK} `<!--`\n{MARK}\n",
        }
        for name, doc in visible.items():
            for flag in ("--check", "--write"):
                with self.subTest(case=name, flag=flag):
                    self.assertEqual(self._run(doc, flag), (0, ""))

    def test_plain_output_still_prints_the_table_for_a_link_only_document(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        cat = os.path.join(tmp.name, "demos.json")
        with open(cat, "w") as f:
            json.dump({"schema": 1, "demos": [_demo(1, "2026-01-01")]}, f)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(self._run(f"{LINK}\n{MARK}\n", "--catalog", cat)[0], 0)
        self.assertEqual(out.getvalue().strip(), showcase_table.render([_demo(1, "2026-01-01")]))
        for doc in (f"text\n{MARK}\n", f"{LINK}\n{MARK}\n{TABLE}\n"):  # still fails closed
            self.assertEqual(self._run(doc, "--catalog", cat)[0], 2)

    def test_table_documents_keep_their_behaviour(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        cat = os.path.join(tmp.name, "demos.json")
        with open(cat, "w") as f:
            json.dump({"schema": 1, "demos": [_demo(1, "2026-01-01")]}, f)
        readme = os.path.join(tmp.name, "README.md")
        with open(readme, "w") as f:
            f.write(f"x\n{TABLE}\ny\n")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(showcase_table.main(["--catalog", cat, "--readme", readme]), 0)
        self.assertEqual(out.getvalue().strip(), showcase_table.render([_demo(1, "2026-01-01")]))
        with open(readme, "w") as f:
            f.write("no markers here\n")
        for flag in ("--check", "--write"):
            with contextlib.redirect_stderr(io.StringIO()) as err:
                self.assertEqual(showcase_table.main(["--catalog", cat, "--readme", readme, flag]), 2)
            self.assertIn("markers", err.getvalue())


class VisibleTextTest(unittest.TestCase):
    """mdcommon.visible_text blanks what a reader never sees and leaves every line where it was."""

    def test_blanks_fences_comments_and_inline_code_but_keeps_line_numbers(self):
        cases = {
            "closed fence": ("a\n```\nx <!--\n```\nb\n", ["a", "", "", "", "b"]),
            "unclosed tilde fence": ("a\n~~~\nb\nc", ["a", "", "", ""]),
            "multiline comment": ("a <!-- x\ny --> b\nc", ["a", "b", "c"]),
            "unclosed comment hides the rest": ("a <!-- x\ny\nz", ["a", "", ""]),
            "double backtick span": ("``a`b`` x", ["x"]),
        }
        for name, (text, expected) in cases.items():
            with self.subTest(case=name):
                out = mdcommon.visible_text(text).split("\n")
                self.assertEqual(len(out), len(text.splitlines()))
                self.assertEqual([line.strip() for line in out], expected)

    def test_code_wins_over_a_comment_opener_and_a_lone_backtick_is_text(self):
        self.assertEqual(mdcommon.visible_text("`<!-- no` shown `[l](u)` more\nnext").split(), ["shown", "more", "next"])
        self.assertEqual(mdcommon.visible_text("a ` b\n\nc `").split(), ["a", "`", "b", "c", "`"])

    def test_a_block_comment_at_a_line_start_ends_a_code_span_search(self):
        cases = {
            "line-start comment": ("a ` b\n<!-- c ` d\n## H", ["a ` b", "", ""]),
            "indented line-start comment": ("a ` b\n   <!-- c `\n## H\n-->\n## V", ["a ` b", "", "", "", "## V"]),
            "mid-line comment stays inside the span": ("a `b\nc <!-- d` e\n## H", ["a", "e", "## H"]),
            "four-space indent is no block": ("a `b\n    <!-- c` e\n## H", ["a", "e", "## H"]),
        }
        for name, (text, expected) in cases.items():
            with self.subTest(case=name):
                out = mdcommon.visible_text(text).split("\n")
                self.assertEqual(len(out), len(text.splitlines()))
                self.assertEqual([line.strip() for line in out], expected)

    def test_a_fence_closes_only_on_its_own_character_length_and_bare_delimiter(self):
        cases = {
            "shorter backtick pair in a 4-backtick fence": (
                "a\n````md\n```\n## H\n```\n````\nb", ["a", "", "", "", "", "", "b"]),
            "shorter tilde line in an unclosed 4-tilde fence": ("a\n~~~~\n~~~\n## H", ["a", "", "", ""]),
            "text after a closing delimiter": ("a\n```\n``` x\n## H\n```\nb", ["a", "", "", "", "", "b"]),
            "other character never closes": ("a\n~~~\n```\n## H\n~~~\nb", ["a", "", "", "", "", "b"]),
            "a backtick info string with a backtick is no fence": ("```a`b\n## H", ["```a`b", "## H"]),
            "a tilde info string may hold backticks": ("~~~a`b\n## H\n~~~\nc", ["", "", "", "c"]),
        }
        for name, (text, expected) in cases.items():
            with self.subTest(case=name):
                out = mdcommon.visible_text(text).split("\n")
                self.assertEqual([line.strip() for line in out], expected)
                self.assertEqual([fenced for _, _, fenced in mdcommon.iter_lines(text)],
                                 [not line and bool(raw.strip()) for line, raw in zip(expected, text.split("\n"))])

    def test_a_closed_comment_hides_a_delimiter_and_never_exposes_fenced_lines(self):
        cases = {
            "fence opener inside a closed comment": ("<!--\n```\n-->\n## H", ["", "", "", "## H"]),
            "backticks inside a comment": ("<!-- `` x\n```` -->\n## H\nb", ["", "", "## H", "b"]),
            "comment opener inside a fence": ("```\n<!--\n```\n## H", ["", "", "", "## H"]),
            "code span before a fence": ("`a\n```\n## H\n`\n```\nb", ["`a", "", "", "", "", "b"]),
            "comment then a genuine fence": ("<!-- c -->\n```\n## H <!--\n```\n## V", ["", "", "", "", "## V"]),
        }
        for name, (text, expected) in cases.items():
            with self.subTest(case=name):
                out = mdcommon.visible_text(text).split("\n")
                self.assertEqual(len(out), len(text.splitlines()))
                self.assertEqual([line.strip() for line in out], expected)
        self.assertEqual([f for _, _, f in mdcommon.iter_lines("<!--\n```\n-->\n## H")], [False] * 4)


if __name__ == "__main__":
    unittest.main()
