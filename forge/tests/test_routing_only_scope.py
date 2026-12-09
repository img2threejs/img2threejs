"""The integrated release stops at a decided route and a real pending child."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import test_host_model_routing as host


class RoutingOnlyScopeTests(unittest.TestCase):
    def setUp(self):
        self.fixture = host.HostModelRoutingTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.routed, self.child, self.harness = self.fixture.create_host_child()
        self.workspace = self.fixture.workspace
        self.base = ["--workspace", str(self.workspace), "--run-id", "run-1"]
        outside = tempfile.TemporaryDirectory()
        self.addCleanup(outside.cleanup)
        root = Path(outside.name).resolve()
        self.marker = root / "policy-loaded"
        policy = root / "policy.py"
        policy.write_text(f"from pathlib import Path\nPath({str(self.marker)!r}).touch()\n")
        self.pins = ["--policy-module", str(policy), "--policy-sha256", hashlib.sha256(policy.read_bytes()).hexdigest(),
                     "--harness-root", str(root), "--harness-sha", "a" * 40,
                     "--harness-executable", str(root / "img2.mjs"), "--harness-sha256", "b" * 64]
        (self.workspace / "request.json").write_text("{}")
        self.env = {"HOME": str(root), "IMG2_HOME": str(root / "img2"), "PATH": str(root)}
        self.before = self.snapshot()

    def snapshot(self):
        return {p.relative_to(self.workspace): p.read_bytes() for p in self.workspace.rglob("*") if p.is_file()}

    def refuse(self, script, *args):
        # Direct core entrypoint: the harness's core-run merely launches this script.
        run = subprocess.run([sys.executable, "-I", "-B", str(host.FORGE / script), *args],
                             cwd=self.workspace, env=self.env, text=True, capture_output=True, timeout=10)
        self.assertEqual((run.returncode, run.stderr), (3, ""), run)
        value = json.loads(run.stdout)
        self.assertEqual((value["status"], value["reasonCode"]), ("unsupported", "routing-only"), value)
        self.assertIn("unsupported in this release (routing only)", value["message"])
        self.assertFalse(value["terminalAcceptance"])
        self.assertFalse(value["deliverable"])
        self.assertNotIn("requestedCommand", value)
        self.assertFalse(self.marker.exists())
        self.assertEqual(self.snapshot(), self.before)

    def test_decided_route_leaves_child_pending_and_refuses_all_completion_deciders(self):
        self.assertEqual(self.routed["decision"]["phase"], "decided")
        state = json.loads((self.workspace / self.child["statePath"]).read_bytes())
        self.assertTrue(any(row["status"] == "pending" for row in state["checklist"]))
        argv = [*self.base, "--complete-child", self.child["objectId"], "--decision-ref", self.routed["decisionRef"]]
        for mode in ([], ["--decider", "jev"], ["--no-jev-account", "--image", "ref.png"]):
            for pins in ([], self.pins):
                with self.subTest(mode=mode, policy=bool(pins)):
                    self.refuse("route.py", *argv, *mode, *pins)

    def test_workflow_commands_are_refused_even_with_policy(self):
        for command in ("strategy-spec", "strategy-build", "quality", "repair"):
            for mode in ([], ["--no-jev-account", "--image", "ref.png"]):
                with self.subTest(command=command, mode=mode):
                    self.refuse("decision.py", command, *self.base, "--child-state", self.child["statePath"],
                                "--request", "request.json", *mode, *self.pins)

    def test_terminal_preparation_and_consult_are_refused_even_with_policy(self):
        for command in ("prepare", "consult"):
            for mode in ([], ["--no-jev-account", "--image", "ref.png"]):
                with self.subTest(command=command, mode=mode):
                    self.refuse("terminal.py", command, *self.base, "--object-id", self.child["objectId"],
                                "--decision-ref", self.routed["decisionRef"], *mode, *self.pins)

    def test_native_next_and_placement_cannot_start_integrated_work(self):
        self.refuse("next.py", "--state", self.child["statePath"], *self.pins[:4])
        self.refuse("state.py", "mark", "strategy-spec", "--state", self.child["statePath"],
                    "--status", "done", "--evidence", "unapproved")
        self.refuse("compose.py", "prepare-placement")
        self.refuse("compose.py", "consult-placement", *self.base, "--request", "request.json", *self.pins[4:])
        self.refuse("compose.py", "place", *self.base, "--request", "request.json", *self.pins[4:])
