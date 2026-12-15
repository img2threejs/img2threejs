"""Protect the permission condition on the standalone observation itself."""
import re
import unittest
from pathlib import Path

SKILL_MD = Path(__file__).resolve().parents[2] / "SKILL.md"


class ObservePermission(unittest.TestCase):
    def test_step_one_requires_permission_before_init(self):
        text = SKILL_MD.read_text(encoding="utf-8")
        text = re.sub(r"(?s)<!--.*?-->", "", text)
        heading = re.search(r"(?m)^ {0,3}##[ \t]+Single-image procedural entry[ \t]*$", text)
        self.assertIsNotNone(heading, "missing standalone single-image entry in SKILL.md")
        entry = re.split(r"(?m)^ {0,3}#{1,2}[ \t]+", text[heading.end():], maxsplit=1)[0]
        init = re.search(r"""\bforge/state\.py[\"'`]?[ \t]+init\b""", entry)
        self.assertIsNotNone(init, "missing standalone state initialization")
        before_init = re.sub(r"(?ms)^ {0,3}(`{3,}|~{3,})[^\n]*\n.*?(?:^ {0,3}\1[ \t]*$|\Z)",
                             "", entry[:init.start()])

        # Select the first numbered item, not the first occurrence of the observation prose.
        step = re.search(r"(?m)^ {0,3}([0-9]+)[.)][ \t]+", before_init)
        self.assertIsNotNone(step, "missing numbered observation before initialization")
        self.assertEqual(step[1], "1", "the first numbered instruction must be step 1")
        paragraph = re.split(r"(?m)^[ \t]*$|^ {0,3}(?:[0-9]+[.)]|[-+*])[ \t]+",
                             before_init[step.end():], maxsplit=1)[0]
        # Ignore inline Markdown and wrapping; permission must modify Observe, not another sentence.
        prose = re.sub(r"\[([^\]]+)\]\(\s*[^\s()]+\s*\)", r"\1", paragraph)
        prose = " ".join(prose.translate(str.maketrans("", "", "*_`")).split())
        self.assertRegex(prose, r"(?i)^Observe only the original with permission(?:[.!](?:\s|$)|$)",
                         "step 1 must say to observe only the original with permission")
