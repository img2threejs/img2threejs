from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "forge"))
sys.path.insert(0, str(ROOT / "forge" / "stage3_build"))
sys.path.insert(0, str(ROOT / "forge" / "_shared"))

import emit_target  # noqa: E402
import run_gates  # noqa: E402
from workflow_state import (  # noqa: E402
    WorkflowStateError, load_verified_state, new_state, recompute, save_state,
)

STATE_CLI = ROOT / "forge" / "state.py"
NEXT_CLI = ROOT / "forge" / "next.py"


def run(*args: object) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True)


class StateIntegrityTest(unittest.TestCase):
    """Issue #175: a state.json edit made outside the state tools must be detected."""

    def setUp(self):
        self._directory = tempfile.TemporaryDirectory()
        self.addCleanup(self._directory.cleanup)
        self.state_path = Path(self._directory.name) / "state.json"

    def init_state(self) -> None:
        result = run(STATE_CLI, "init", "--state", self.state_path, "--reference", "reference.png",
                     "--profile", "generic")
        self.assertEqual(result.returncode, 0, result.stderr)

    def edit_state_directly(self, **fields) -> None:
        state = json.loads(self.state_path.read_text(encoding="utf-8"))
        state["checklist"][0]["status"] = "done"
        state["checklist"][0]["evidence"] = ["analysis.md"]
        state.update(fields)
        self.state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")

    def assert_tampered(self, *args: object) -> None:
        result = run(*args)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("tampered", result.stderr)

    def test_state_driven_only_through_state_py_verifies_cleanly(self):
        self.init_state()
        marked = run(STATE_CLI, "mark", "image-analysis", "--state", self.state_path,
                     "--evidence", "analysis.md")
        self.assertEqual(marked.returncode, 0, marked.stderr)

        verified = run(STATE_CLI, "verify", "--state", self.state_path)
        self.assertEqual(verified.returncode, 0, verified.stderr)
        self.assertIn("verified", verified.stdout)
        resumed = run(NEXT_CLI, "--state", self.state_path)
        self.assertEqual(resumed.returncode, 0, resumed.stderr)
        self.assertIn("step=reference-suitability", resumed.stdout)

    def test_direct_state_edit_is_reported_as_tampering_and_blocks_progress(self):
        self.init_state()
        self.edit_state_directly()

        self.assert_tampered(STATE_CLI, "verify", "--state", self.state_path)
        self.assert_tampered(NEXT_CLI, "--state", self.state_path)
        self.assert_tampered(STATE_CLI, "mark", "reference-suitability", "--state", self.state_path,
                             "--evidence", "verdict.md")

    def test_directly_written_completion_is_reported_as_tampering(self):
        self.init_state()
        self.edit_state_directly(currentPass="complete", currentStep="complete", status="complete")

        self.assert_tampered(STATE_CLI, "status", "--state", self.state_path)

    def test_edited_sequence_number_is_reported_as_tampering(self):
        self.init_state()
        state = json.loads(self.state_path.read_text(encoding="utf-8"))
        state["integrity"]["seq"] += 1
        self.state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")

        self.assert_tampered(STATE_CLI, "verify", "--state", self.state_path)

    def test_edited_text_with_a_lone_surrogate_is_reported_not_crashed(self):
        self.init_state()
        text = self.state_path.read_text(encoding="utf-8").replace(
            '"reference": "reference.png"', '"reference": "\\ud800.png"', 1)
        self.assertIn("ud800", text)
        self.state_path.write_text(text, encoding="utf-8")

        self.assert_tampered(STATE_CLI, "verify", "--state", self.state_path)

    def test_completion_written_after_deleting_the_record_is_still_refused(self):
        self.init_state()
        self.edit_state_directly(currentStep="complete", status="complete")
        state = json.loads(self.state_path.read_text(encoding="utf-8"))
        del state["integrity"]
        self.state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")

        self.assert_tampered(NEXT_CLI, "--state", self.state_path)

    def test_history_keeps_the_order_of_transitions(self):
        self.init_state()
        for step, evidence in (("image-analysis", "analysis.md"), ("reference-suitability", "verdict.md")):
            marked = run(STATE_CLI, "mark", step, "--state", self.state_path, "--evidence", evidence)
            self.assertEqual(marked.returncode, 0, marked.stderr)

        history = json.loads(self.state_path.read_text(encoding="utf-8"))["integrity"]["history"]
        self.assertEqual([(row["seq"], row["currentStep"], row["done"]) for row in history], [
            (0, "image-analysis", 0),
            (1, "reference-suitability", 1),
            (2, "reference-admission", 2),
        ])

    def test_saving_the_same_state_twice_chains_both_writes(self):
        state = new_state("reference.png")
        save_state(self.state_path, state)
        save_state(self.state_path, state)

        record = load_verified_state(self.state_path)["integrity"]
        self.assertEqual([row["seq"] for row in record["history"]], [0, 1])

    def test_tamper_report_names_the_reseal_command(self):
        """The tamper message must name the supported way out, not leave a dead end (#175, point 1)."""
        self.init_state()
        self.edit_state_directly()

        result = run(STATE_CLI, "status", "--state", self.state_path)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("verify --reseal", result.stderr)

    def test_verify_reseal_recovers_a_hand_edited_state(self):
        """`verify --reseal` re-derives status/currentStep, records the reseal in history, and
        writes a fresh record so the tools accept the file again (#175, point 1)."""
        self.init_state()
        # A hand edit to a reason breaks the digest without changing the checklist order.
        state = json.loads(self.state_path.read_text(encoding="utf-8"))
        state["checklist"][0]["reason"] = "edited by hand"
        self.state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
        self.assert_tampered(STATE_CLI, "status", "--state", self.state_path)

        resealed = run(STATE_CLI, "verify", "--reseal", "--state", self.state_path)
        self.assertEqual(resealed.returncode, 0, resealed.stderr)
        self.assertIn("resealed", resealed.stdout)

        record = json.loads(self.state_path.read_text(encoding="utf-8"))["integrity"]
        self.assertEqual(record["seq"], 0)
        self.assertTrue(record["history"][0].get("reseal"))

        verified = run(STATE_CLI, "verify", "--state", self.state_path)
        self.assertEqual(verified.returncode, 0, verified.stderr)
        self.assertIn("verified", verified.stdout)
        # The run continues normally after recovery, chaining from the reseal.
        marked = run(STATE_CLI, "mark", "image-analysis", "--state", self.state_path,
                     "--evidence", "analysis.md")
        self.assertEqual(marked.returncode, 0, marked.stderr)
        self.assertEqual(
            json.loads(self.state_path.read_text(encoding="utf-8"))["integrity"]["seq"], 1)

    def test_write_by_an_older_core_reads_as_tampered_and_reseal_recovers_it(self):
        """A core too old to maintain the record leaves the stale field in place when it writes, so
        this branch reads the file as tampered. Mixing versions on one workspace is recovered with
        the same reseal as a hand edit (#175, point 2)."""
        self.init_state()
        # Simulate the old writer: advance the checklist and derived fields, keep the stale record.
        state = json.loads(self.state_path.read_text(encoding="utf-8"))
        state["checklist"][0]["status"] = "done"
        state["checklist"][0]["evidence"] = ["analysis.md"]
        state["currentStep"] = state["checklist"][1]["id"]
        self.state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")
        self.assert_tampered(STATE_CLI, "status", "--state", self.state_path)

        resealed = run(STATE_CLI, "verify", "--reseal", "--state", self.state_path)
        self.assertEqual(resealed.returncode, 0, resealed.stderr)
        verified = run(STATE_CLI, "verify", "--state", self.state_path)
        self.assertEqual(verified.returncode, 0, verified.stderr)
        self.assertIn("verified", verified.stdout)

    def test_unencodable_text_is_refused_on_save_not_reported_as_tampering(self):
        state = new_state("\ud800.png")

        with self.assertRaisesRegex(WorkflowStateError, "refusing to save"):
            save_state(self.state_path, state)
        self.assertFalse(self.state_path.exists())

    def test_state_without_an_integrity_record_gets_a_migration_message_not_a_crash(self):
        self.state_path.write_text(json.dumps(new_state("reference.png")), encoding="utf-8")

        verified = run(STATE_CLI, "verify", "--state", self.state_path)
        self.assertEqual(verified.returncode, 0, verified.stderr)
        self.assertIn("predates integrity records", verified.stdout)
        marked = run(STATE_CLI, "mark", "image-analysis", "--state", self.state_path,
                     "--evidence", "analysis.md")
        self.assertEqual(marked.returncode, 0, marked.stderr)
        verified = run(STATE_CLI, "verify", "--state", self.state_path)
        self.assertEqual(verified.returncode, 0, verified.stderr)
        self.assertIn("verified", verified.stdout)

    def test_in_progress_state_from_before_the_record_migrates_without_a_false_tamper(self):
        """A run already in progress under a pre-#175 writer has no integrity record. Reloading it
        on this branch must accept and migrate it, not refuse a legitimate write as tampered."""
        state = new_state("reference.png")
        # An older writer leaves the run mid-checklist with derived fields it computed itself.
        state["checklist"][0]["status"] = "done"
        state["checklist"][0]["evidence"] = ["analysis.md"]
        recompute(state)
        self.assertNotIn("integrity", state)
        self.state_path.write_text(json.dumps(state, indent=2), encoding="utf-8")

        migrated = load_verified_state(self.state_path)
        self.assertNotIn("integrity", migrated)
        # The next write through the state tools seals it, after which edits are detectable.
        save_state(self.state_path, migrated)
        self.assertEqual(load_verified_state(self.state_path)["integrity"]["seq"], 0)

    def test_emit_target_precondition_refuses_a_tampered_state(self):
        """A stage tool that reads state to act on it must reject a hand-edited file, not just
        forge/state.py and forge/next.py (#175, reviewer: other state readers)."""
        workspace = Path(self._directory.name)
        state = new_state("ref.png", spec=str(workspace / "spec.json"))
        for entry in state["checklist"]:
            entry["status"] = "done"
            entry["evidence"] = ["fixture"]
        recompute(state)
        state_path = workspace / ".img2threejs" / "state.json"
        save_state(state_path, state)
        # The sealed state passes the precondition before any edit.
        emit_target.assert_action_ready(workspace)

        tampered = json.loads(state_path.read_text(encoding="utf-8"))
        tampered["checklist"][0]["evidence"] = ["forged"]
        state_path.write_text(json.dumps(tampered, indent=2), encoding="utf-8")
        with self.assertRaises(emit_target.EmitTargetError) as caught:
            emit_target.assert_action_ready(workspace)
        self.assertIn("tampered", str(caught.exception))

    def test_run_gates_reads_workspace_state_through_the_integrity_check(self):
        """run_gates_for_workspace loads the workspace state through load_verified_state (#175), so
        a gate sweep cannot be driven off a hand-edited state. A sealed state with no installed
        plugins loads cleanly and the sweep finds nothing to run; no harness or node is needed."""
        workspace = Path(self._directory.name)
        home = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, home)
        state = new_state("ref.png", spec=str(workspace / "spec.json"))
        for entry in state["checklist"]:
            entry["status"] = "done"
            entry["evidence"] = ["fixture"]
        recompute(state)
        save_state(workspace / ".img2threejs" / "state.json", state)

        self.assertEqual(run_gates.run_gates_for_workspace(workspace, home=home), {})


if __name__ == "__main__":
    unittest.main()
