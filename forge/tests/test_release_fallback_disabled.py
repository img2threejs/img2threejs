"""Executable outage fallback cannot receive an image, environment or process."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import Mock, patch

import test_route_fallback as legacy
from decision_control import DecisionError
import test_host_model_routing as host


class ReleaseFallbackDisabledTests(unittest.TestCase):
    def setUp(self):
        self.fixture = legacy.FallbackControllerTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.path, self.sha = self.fixture.program()
        self.workspace = self.fixture.workspace
        self.root = self.fixture.root
        self.marker = self.root / "process-started"
        self.env = {"HOME": str(self.root), "IMG2_HOME": str(self.root / "img2"), "PATH": str(self.root),
                    "TMPDIR": str(self.root), "IMG2_FALLBACK_TEST_MARKER": "inert-env-canary"}

    def invoke(self, script, args, *, data=None, env=None):
        return subprocess.run([sys.executable, "-I", "-B", str(legacy.FORGE / script), *args],
                              cwd=self.workspace, env=self.env if env is None else env,
                              text=True, capture_output=True, input=data, timeout=10)

    def test_cli_refuses_fallback_before_reading_inputs(self):
        base = ["--workspace", str(self.workspace), "--run-id", "run-1"]
        policy = ["--policy-module", str(self.root / "missing-policy.py"), "--policy-sha256", "a" * 64]
        pins = ["--harness-root", str(self.root), "--harness-sha", "b" * 40,
                "--harness-executable", str(self.root / "missing.mjs"), "--harness-sha256", "c" * 64]
        cases = (("route.py", ["--decider", "jev", "--image", "missing.png", "--objects", "missing.json"]),
                 ("decision.py", ["strategy-spec", "--child-state", "missing.json", "--request", "missing.json", *policy, *pins]),
                 ("terminal.py", ["consult", "--object-id", "object-1", "--decision-ref", "missing.json", *policy, *pins]),
                 ("compose.py", ["consult-placement", "--request", "missing.json", *pins]))
        for script, argv in cases:
            for flags in (["--fallback-command", str(self.path)], ["--fallback-sha256", self.sha],
                          ["--fallback-command", str(self.path), "--fallback-sha256", self.sha]):
                with self.subTest(script=script, flags=flags):
                    result = self.invoke(script, [*argv, *base, *flags])
                    self.assertEqual((result.returncode, result.stderr), (3, ""), result)
                    value = json.loads(result.stdout)
                    self.assertEqual(value["reasonCode"], "fallback-disabled", value)
                    self.assertIn("image disclosure", value["message"])
        self.assertEqual(self.fixture.invocations(), [])
        self.assertEqual(list(self.root.glob("img2-fallback-*")), [])

    def test_fallback_refusal_precedes_routing_only_completion(self):
        result = self.invoke("route.py", ["--workspace", str(self.workspace), "--run-id", "run-1",
                                          "--complete-child", "missing", "--fallback-command", str(self.path)])
        self.assertEqual((result.returncode, result.stderr), (3, ""), result)
        value = json.loads(result.stdout)
        self.assertEqual(value["reasonCode"], "fallback-disabled", value)
        self.assertFalse(value["executionAuthorized"])
        self.assertEqual(self.fixture.invocations(), [])

    def test_shared_dispatch_refuses_before_consent_transport_and_scratch(self):
        context = self.fixture.context()
        controller = self.fixture.controller
        before = controller.journal_path.read_bytes()
        # Opaque callables can execute programs too. Test without relying on the adapter's own guard.
        fallback = Mock(side_effect=lambda _: subprocess.run([str(self.path)], input="{}", text=True,
                                                              env=self.env, capture_output=True))
        consent = Mock(side_effect=self.fixture.consent)
        provider = self.fixture.jev
        for status in ("not-installed", "capability-unavailable", "present"):
            availability = Mock(return_value={"status": status})
            with self.subTest(status=status), self.assertRaisesRegex(DecisionError, "fallback-disabled"):
                controller.consult(context, provider=provider, fallback=fallback, consent=consent,
                                   availability=availability)
            availability.assert_not_called()
        consent.assert_not_called()
        provider.assert_not_called()
        fallback.assert_not_called()
        self.assertEqual(controller.journal_path.read_bytes(), before)
        self.assertEqual(self.fixture.invocations(), [])

    def test_standalone_omp_adapter_cannot_start_even_a_version_probe(self):
        binary = self.root / "omp-fixture"
        binary.write_text(f"#!{sys.executable}\nfrom pathlib import Path\nimport os\n"
                          f"Path({str(self.marker)!r}).write_text(os.getenv('IMG2_FALLBACK_TEST_MARKER', 'absent'))\n"
                          "print('omp/0.0.0')\n")
        binary.chmod(0o700)
        env = dict(self.env, IMG2_FALLBACK_OMP=str(binary), IMG2_FALLBACK_MODEL="fixture/model")
        context = self.fixture.controller._context(self.fixture.context())
        result = self.invoke("omp_model_fallback.py", [], data=json.dumps(context), env=env)
        self.assertEqual(result.returncode, 3, result)
        self.assertIn("fallback-disabled", result.stderr)
        self.assertFalse(self.marker.exists())
        self.assertEqual(list(self.root.glob("img2-omp-*")), [])

    def test_primary_host_route_does_not_require_fallback_or_jev(self):
        with patch("socket.create_connection", side_effect=AssertionError("no transport")):
            with host.tempfile.TemporaryDirectory() as root:
                code, output = host.CliSandbox(root).drive(host.FORGE.parent, 0)
        self.assertEqual((code, output["status"]), (0, "decided"), output)
        self.assertEqual(output["decisionMode"], "host-model")
        self.assertEqual(self.fixture.invocations(), [])
