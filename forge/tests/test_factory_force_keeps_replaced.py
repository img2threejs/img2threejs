#!/usr/bin/env python3
"""`generate_threejs_factory.py --force` must not destroy a factory someone edited by hand (#165)."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

FORGE = Path(__file__).resolve().parents[1]
SPEC = FORGE / "tests" / "fixtures" / "reference_target_conformance_spec.json"
EDIT = "\n// hand-added projection helper\nexport const projectFront = 1;\n"


class FactoryForceKeepsReplacedTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.out = self.dir / "createObjectModel.ts"

    def generate(self, *flags, name=None):
        spec = json.loads(SPEC.read_text())
        if name:
            spec["targetName"] = name
        path = self.dir / "spec.json"
        path.write_text(json.dumps(spec))
        return subprocess.run(
            [sys.executable, str(FORGE / "stage3_build" / "generate_threejs_factory.py"), str(path),
             "--out", str(self.out), "--allow-nonstrict", *flags], capture_output=True, text=True)

    def kept(self):
        return sorted(path.name for path in self.dir.glob("*.bak"))

    def edit(self):
        self.out.write_text(self.out.read_text() + EDIT)
        return self.out.read_bytes()

    def test_hand_edits_survive_repeated_force(self):
        self.assertEqual(self.generate().returncode, 0)
        clean = self.out.read_bytes()
        edited = self.edit()
        result = self.generate("--force")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.out.read_bytes(), clean)
        first = self.dir / "createObjectModel.ts.1.bak"
        self.assertEqual(first.read_bytes(), edited)
        self.assertIn(str(first.resolve()), result.stderr)
        self.assertEqual(result.stdout.strip(), str(self.out.resolve()))
        # A replayed command and a later pass must not push the first copy out.
        self.generate("--force")
        self.generate("--force", name="Other object")
        self.assertEqual(self.kept(), [first.name])
        self.edit()
        self.generate("--force")
        self.assertEqual(self.kept(), [first.name, "createObjectModel.ts.2.bak"])
        self.assertEqual(first.read_bytes(), edited)

    def test_same_edit_is_kept_once(self):
        self.generate()
        for _ in range(2):
            self.edit()
            self.assertIn(".1.bak", self.generate("--force").stderr)
        self.assertEqual(self.kept(), ["createObjectModel.ts.1.bak"])

    def test_an_edit_anywhere_or_a_file_from_an_older_version_is_kept(self):
        self.generate()
        clean = self.out.read_text()
        lines = clean.splitlines(keepends=True)
        for number, existing in enumerate((
            clean.replace("0.", "0.0", 1), "".join(lines[1:]), "".join(lines[:-1]), clean + "\n// end\n",
        ), 1):
            self.out.write_text(existing)
            self.generate("--force")
            self.assertEqual(self.out.read_text(), clean)
            self.assertEqual((self.dir / f"createObjectModel.ts.{number}.bak").read_text(), existing)

    def test_an_unedited_factory_of_another_pass_or_spec_is_not_kept(self):
        self.generate("--pass-id", "blockout")
        self.generate("--force", "--pass-id", "structural-pass", name="Other object")
        self.assertEqual(self.kept(), [])

    def test_nothing_is_kept_when_nothing_is_lost(self):
        self.generate()
        clean = self.out.read_bytes()
        for existing in (clean, clean.replace(b"\n", b"\r\n"), b""):
            self.out.write_bytes(existing)
            result = self.generate("--force")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertNotIn("kept", result.stderr)
            self.assertEqual(self.out.read_bytes(), clean)
        self.assertEqual(self.kept(), [])

    def test_without_force_the_file_is_still_refused_and_untouched(self):
        self.generate()
        edited = self.edit()
        self.assertEqual(self.generate().returncode, 2)
        self.assertEqual(self.out.read_bytes(), edited)
        self.assertEqual(self.kept(), [])


if __name__ == "__main__":
    unittest.main()
