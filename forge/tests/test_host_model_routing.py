"""Local host routing with real controller journals; deterministic answers only in tests."""
import copy
from contextlib import redirect_stdout, redirect_stderr
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import Mock, patch

FORGE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FORGE))
sys.path.insert(0, str(FORGE / "_shared"))
sys.path.insert(0, str(Path(__file__).parent))
import test_stage0_route as fixtures
from decision_control import DecisionController, DecisionError, GROUPS, canonical_digest
from host_model_routing import HostModelRouting
import route_no_account
from stage0_route.discovery import Discovery, JEV_EDGE
from stage0_route.images import png
from stage0_route.model_decider import ModelDecider
from stage0_route.route import Router
from route_parent import ParentError
from stage0_route.storage import encode

SPEC = importlib.util.spec_from_file_location("host_model_route_cli", FORGE / "route.py")
cli = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(cli)

# Core head before the S2 disclosure change: its executable source is the frozen-history reader.
FROZEN_CORE_COMMIT = "a720936dbdc158db0ac8f69fa0e721a9ab1c54eb"
UNVERIFIED_ZERO = "unavailable-or-unverified"
REPORTED = "reported-unverified"
USAGE_ROW_KEYS = {"decisionRef", "usageBasis", "usageStatus", "capBasis"}
LABEL_WORDS = ("hostUsage", "usageBasis", "usageStatus", "capBasis", "host-claim-unverified",
               "reported-unverified", "unavailable-or-unverified", "supplied-counters-only")


def usage_row(record_id, status):
    return {"decisionRef": f".img2threejs/decisions/routing/{record_id}.json",
            "usageBasis": "host-claim-unverified", "usageStatus": status,
            "capBasis": "supplied-counters-only"}


class FrozenHistoryError(RuntimeError):
    """The frozen Core export failed for a reason other than a genuinely absent object/repository."""


def clean_git_env():
    """Explicit allow-list: no ambient ``GIT_*`` override (dir, work tree, index, objects, config) can leak in."""
    env = {key: os.environ[key] for key in ("PATH", "HOME", "LANG", "LC_ALL", "SYSTEMROOT") if key in os.environ}
    env.update(LANG="C", LC_ALL="C")
    return env


def _git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, env=clean_git_env())


def export_core(commit, destination, root=None):
    """Read-only export of ``forge`` (without tests) from a Git object.

    Returns None only for the two explicit unavailable conditions: the source is not a Git checkout, or the
    commit object is absent. Any other Git failure raises ``FrozenHistoryError`` with Git's diagnostic.
    """
    root = FORGE.parent if root is None else Path(root)
    probe = _git(root, "rev-parse", "--git-dir")
    if probe.returncode != 0:
        if b"not a git repository" in probe.stderr:
            return None
        raise FrozenHistoryError(f"git rev-parse failed ({probe.returncode}): {probe.stderr.decode(errors='replace')}")
    present = _git(root, "cat-file", "-e", commit + "^{commit}")
    if present.returncode != 0 and (present.returncode == 1 or b"Not a valid object name" in present.stderr):
        return None
    if present.returncode != 0:
        raise FrozenHistoryError(f"git cat-file failed ({present.returncode}): {present.stderr.decode(errors='replace')}")
    done = _git(root, "archive", commit, "forge")
    if done.returncode != 0:
        raise FrozenHistoryError(f"git archive failed ({done.returncode}): {done.stderr.decode(errors='replace')}")
    with tarfile.open(fileobj=io.BytesIO(done.stdout)) as archive:
        for member in archive.getmembers():
            if member.isfile() and not member.name.startswith("forge/tests"):
                target = Path(destination) / member.name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.extractfile(member).read())
                target.chmod(member.mode & 0o755)
    return Path(destination)


def journal_rows(raw):
    """Expected presentation rows, from saved journal receipts only, in creation order."""
    seen = {}
    for entry in map(json.loads, raw.splitlines()):
        record = entry["data"].get("record") if entry["event"] == "decision-recorded" else None
        if record is not None and record.get("usage") is not None:
            total = record["usage"]["input_tokens"] + record["usage"]["output_tokens"]
            seen.setdefault(record["recordId"], total)
    return [usage_row(record_id, REPORTED if total else UNVERIFIED_ZERO) for record_id, total in seen.items()]


class CliSandbox:
    """A real ``forge/route.py`` subprocess with an allow-listed environment and a fixed workspace path."""

    def __init__(self, root):
        self.root = Path(root).resolve()
        self.workspace = self.root / "workspace"
        self.workspace.mkdir()
        self.home = self.root / "img2-home"
        self.home.mkdir()
        self.empty_path = self.root / "empty-path"
        self.empty_path.mkdir()
        (self.workspace / "ref.png").write_bytes(png(16, 16, 3, bytes(range(256)) * 3))
        (self.workspace / "objects.json").write_text(json.dumps(fixtures.Stage0RouteTests.proposals()))
        self.answers = []
        self.value = None

    def invoke(self, core, *, with_answers=False):
        env = {"PATH": str(self.empty_path), "IMG2_HOME": str(self.home), "LANG": "C", "LC_ALL": "C"}
        argv = [str(Path(sys.executable).resolve()), "-I", "-B", str(Path(core) / "forge/route.py"),
                "--workspace", str(self.workspace), "--run-id", "run-1", "--image", "ref.png",
                "--objects", "objects.json"]
        if with_answers:
            argv.extend(["--model-answers", "answers.json"])
        done = subprocess.run(argv, cwd=core, env=env, capture_output=True, text=True, timeout=60)
        assert done.stderr == "", done.stderr
        self.value = json.loads(done.stdout)
        return done.returncode, self.value

    def answer_next(self, usage):
        question = json.loads((self.workspace / self.value["questionsRef"]["path"]).read_text())
        answer = fixtures.Stage0RouteTests.answer(question["state"], model=question["answerFormat"]["model"])
        answer["usage"] = usage
        self.answers.append(answer)
        (self.workspace / "answers.json").write_text(json.dumps({
            "kind": "img2.route-model-answers", "version": 1,
            "authorizationId": question["authorizationId"], "answers": self.answers}))
        return question

    def drive(self, core, amount, *, rounds=4):
        """First answer reports ``amount`` input tokens, later ones 0; stop at a non-pending result."""
        code, value = self.invoke(core)
        assert (code, value["status"]) == (0, "questions-ready"), value
        for _ in range(rounds):
            self.answer_next({"input_tokens": amount if not self.answers else 0, "output_tokens": 0})
            code, value = self.invoke(core, with_answers=True)
            if value["status"] != "questions-ready":
                break
        return code, value

    def journal_bytes(self):
        return (self.workspace / ".img2threejs/route/journal.jsonl").read_bytes()

    def attempts(self, raw=None):
        raw = self.journal_bytes() if raw is None else raw
        return [e for e in map(json.loads, raw.splitlines()) if e["event"].startswith("attempt-")]

    def records(self):
        folder = self.workspace / ".img2threejs/decisions/routing"
        return {path.name: path.read_bytes() for path in folder.glob("*.json")} if folder.exists() else {}


class HostModelRoutingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.workspace = Path(self.tmp.name).resolve()
        (self.workspace / "ref.png").write_bytes(png(16, 16, 3, bytes(range(256)) * 3))
        self.objects = fixtures.Stage0RouteTests.proposals()
        (self.workspace / "objects.json").write_text(json.dumps(self.objects))
        self.request = {"expectedOutput": "3d", "intent": [], "explicitRoute": None}
        self.answers = []
        self.authorization_id = None
        self.candidates = []

    def authority(self, **kwargs):
        return HostModelRouting(self.workspace, "run-1", "ref.png", request=self.request,
                                sources=["objects.json"], **kwargs)

    def journal(self):
        return [json.loads(line) for line in
                (self.workspace / ".img2threejs/route/journal.jsonl").read_text().splitlines()]

    def invoke(self, *extra, envelope=None, omit_objects=False):
        argv = ["--workspace", str(self.workspace), "--run-id", "run-1", "--image", "ref.png"]
        if not omit_objects:
            argv.extend(["--objects", "objects.json"])
        if self.answers or envelope is not None:
            document = envelope if envelope is not None else {
                "kind": "img2.route-model-answers", "version": 1,
                "authorizationId": self.authorization_id, "answers": self.answers}
            (self.workspace / "answers.json").write_text(json.dumps(document))
            argv.extend(["--model-answers", "answers.json"])
        output = io.StringIO()
        discovery = fixtures.FixtureDiscovery(self.workspace, self.candidates)
        with patch.object(cli, "PinnedDiscovery", return_value=discovery), \
                patch.object(cli, "LiveConsent", side_effect=AssertionError("Jev auth")) as auth, \
                patch.object(cli, "JevProviderFactory", side_effect=AssertionError("Jev provider")) as jev, \
                patch.object(cli, "_approved_lock", side_effect=AssertionError("Jev release")) as lock, \
                patch.object(route_no_account, "credential_status", side_effect=AssertionError("credential probe")) as credential, \
                patch("builtins.input", side_effect=AssertionError("TTY prompt")), \
                patch("socket.create_connection", side_effect=AssertionError("network")), \
                redirect_stdout(output):
            code = cli.main([*argv, *extra])
        for callback in (auth, jev, lock, credential, discovery.availability):
            callback.assert_not_called()
        return code, json.loads(output.getvalue())

    def questions(self, *extra, omit_objects=False):
        code, output = self.invoke(*extra, omit_objects=omit_objects)
        self.assertEqual((code, output["status"]), (0, "questions-ready"), output)
        self.pending_output = output
        self.assertNotIn("decider", output)
        self.assertEqual(output["decisionMode"], "host-model-pending")
        ref = output["questionsRef"]
        raw = (self.workspace / ref["path"]).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), ref["sha256"])
        question = json.loads(raw)
        self.assertNotIn("attestationId", question)
        self.assertNotIn("decider", question)
        self.assertFalse(question["presentedAsJev"])
        self.assertEqual(question["contextDigest"], canonical_digest(question["state"]))
        self.authorization_id = question["authorizationId"]
        return question

    def answer(self, question, **kwargs):
        answer = fixtures.Stage0RouteTests.answer(
            question["state"], model=question["answerFormat"]["model"], **kwargs)
        self.answers.append(answer)
        return answer

    def complete(self, *, extra=(), **selection):
        self.answer(self.questions(*extra))
        self.answer(self.questions(*extra), **selection)
        code, output = self.invoke(*extra)
        self.assertEqual((code, output["status"]), (0, "decided"), output)
        return output, json.loads((self.workspace / output["decisionRef"]).read_bytes())

    def router(self, authority=None):
        authority = self.authority() if authority is None else authority
        controller = DecisionController(self.workspace, "run-1", routing_authority=authority)
        return Router(self.workspace, "run-1", controller=controller, consent=authority,
                      requested_model=authority.model_id,
                      discovery=fixtures.FixtureDiscovery(self.workspace, self.candidates))

    def test_default_needs_no_jev_installation_credentials_or_tty(self):
        for key in ("", "test-environment-credential"):
            with self.subTest(credential=bool(key)), \
                    patch.dict(os.environ, {"IMG2_HOME": str(self.workspace / "missing-install"),
                                            "TYPESAFE_API_KEY": key}), \
                    patch.object(sys, "stdin", io.StringIO("")), patch("os.isatty", return_value=False):
                question = self.questions()
                self.assertEqual(question["answerFormat"]["model"], "host-agent")
                self.assertEqual(question["allowedPurposes"], ["routing"])
        events = self.journal()
        self.assertEqual(sum(e["event"] == "host-model-requested" for e in events), 1)
        self.assertFalse(any(e["event"] in {"attempt-pending", "host-model-selected", "no-account-attested"}
                             for e in events))

    def test_accumulated_real_typed_path_records_model_and_verifies(self):
        output, decision = self.complete(extra=("--model-id", "test-provider:test-model"))
        for value in (output, decision):
            self.assertEqual(value["decisionMode"], "host-model")
            self.assertEqual(value["decider"], "model:test-provider:test-model")
            self.assertFalse(value["presentedAsJev"])
            self.assertEqual(value["authorizationId"], self.authorization_id)
            self.assertNotIn("attestationId", value)
        self.assertEqual(decision["objects"][0]["selected"], ["base:generic"])
        self.assertEqual(decision["jevSession"], "not-used:host-model")
        self.assertFalse(decision["executionAuthorized"])
        events = self.journal()
        self.assertEqual(sum(e["event"] == "attempt-pending" for e in events), 2)
        self.assertEqual(sum(e["event"] == "host-model-selected" for e in events), 2)
        self.assertFalse(any(e["event"] == "probe" for e in events))
        router = self.router(self.authority(model_id="test-provider:test-model"))
        self.assertEqual(router.verify_decision(output["decisionRef"]), decision)

    def test_authorization_identity_cannot_be_borrowed(self):
        self.questions()
        envelope = {"kind": "img2.route-model-answers", "version": 1,
                    "authorizationId": "0" * 64, "answers": []}
        code, output = self.invoke(envelope=envelope)
        self.assertEqual((code, output["reasonCode"]), (3, "invalid-model-answers"))
        self.assertFalse(any(e["event"] == "attempt-pending" for e in self.journal()))

    def test_typed_answer_identity_and_schema_cannot_be_forged(self):
        question = self.questions()
        valid = fixtures.Stage0RouteTests.answer(question["state"], model="host-agent")
        for field, value in (("model", "other-model"), ("subject", {}), ("group", "quality-review"),
                             ("answers", {}), ("usage", {"input_tokens": -1, "output_tokens": 0})):
            with self.subTest(field=field):
                self.answers = [dict(valid, **{field: value})]
                code, output = self.invoke()
                self.assertEqual(code, 3, output)
                self.assertNotIn("questionsRef", output)
        self.assertFalse(any(e["event"] == "attempt-pending" for e in self.journal()))

    def test_workspace_run_request_sources_model_and_budget_bind_identity(self):
        original = self.authority().metadata()["authorizationId"]
        variants = [self.authority(model_id="another-model"), self.authority(token_budget=128000),
                    HostModelRouting(self.workspace, "another-run", "ref.png", request=self.request,
                                     sources=["objects.json"]),
                    HostModelRouting(self.workspace, "run-1", "ref.png",
                                     request=dict(self.request, intent=["static"]), sources=["objects.json"])]
        for variant in variants:
            self.assertNotEqual(variant.metadata()["authorizationId"], original)
        with tempfile.TemporaryDirectory() as directory:
            other = Path(directory).resolve()
            for name in ("ref.png", "objects.json"):
                (other / name).write_bytes((self.workspace / name).read_bytes())
            variant = HostModelRouting(other, "run-1", "ref.png", request=self.request, sources=["objects.json"])
            self.assertNotEqual(variant.metadata()["authorizationId"], original)
        for name in ("ref.png", "objects.json"):
            path = self.workspace / name
            raw = path.read_bytes()
            authority = self.authority()
            path.write_bytes(raw + b" ")
            with self.assertRaisesRegex(DecisionError, "host-model-request-changed"):
                authority.metadata()
            path.write_bytes(raw)

    def test_changed_active_request_invalidates_existing_controller_consumption(self):
        _, decision = self.complete()
        router = self.router()
        consultation = decision["objects"][0]["consultations"][-1]
        record = json.loads((self.workspace / consultation["decisionRef"]).read_bytes())
        context = json.loads((self.workspace / consultation["contextRef"]["path"]).read_bytes())
        router.controller.consume(record, context, consent=router.consent)
        DecisionController(self.workspace, "run-1", routing_authority=self.authority(token_budget=128000))
        with self.assertRaisesRegex(DecisionError, "host-model-request-unproven"):
            router.controller.consume(record, context, consent=router.consent)

    def test_no_authority_or_duck_typed_authority_cannot_consume_host_receipt(self):
        _, decision = self.complete()
        consultation = decision["objects"][0]["consultations"][-1]
        record = json.loads((self.workspace / consultation["decisionRef"]).read_bytes())
        context = json.loads((self.workspace / consultation["contextRef"]["path"]).read_bytes())
        controller = DecisionController(self.workspace, "run-1")
        with self.assertRaisesRegex(DecisionError, "host-model-request-unproven"):
            controller.consume(record, context, consent=self.authority())
        forged = Mock(workspace=self.workspace, run_id="run-1")
        with self.assertRaisesRegex(DecisionError, "invalid-attestation"):
            DecisionController(self.workspace, "run-1", routing_authority=forged)

    def test_host_authority_refuses_other_groups_and_reference_contexts(self):
        self.questions()
        router = self.router()
        authority = router.consent
        question = self.questions()
        # Validate full local bindings, not the path-free provider projection.
        context = copy.deepcopy(question["state"])
        context["bindings"] = copy.deepcopy(question["imageBindings"])
        for mutate in (lambda c: c.update(group="quality-review"),
                       lambda c: c["subject"].update(runId="other-run"),
                       lambda c: c.update(bindings=[]),
                       lambda c: c["requirements"]["request"].update(intent=["static"])):
            changed = copy.deepcopy(context)
            mutate(changed)
            with self.assertRaisesRegex(DecisionError, "host-model-binding-mismatch"):
                authority.validate_context(changed)
        context["group"] = "quality-review"
        with self.assertRaisesRegex(DecisionError, "consent-required"):
            ModelDecider(router.controller, authority).provider(context)

    def test_primary_uncertainty_and_dependency_vetoes_are_unchanged(self):
        discovery = fixtures.FixtureDiscovery(self.workspace)
        self.candidates = [discovery.candidate("interior"),
                           discovery.candidate("character", deps={"character-bpy>=4.3": False})]
        output, decision = self.complete(probability=.65, confidence=.9)
        row = decision["objects"][0]
        self.assertEqual(row["status"], "best-of-n")
        self.assertEqual(len(row["selected"]), 2)
        self.assertTrue(any(r["reasonCode"].startswith("dependency-missing:") for r in row["rejected"]))
        result = {"decision": decision, "decisionRef": output["decisionRef"], "sha256": output["sha256"]}
        router, harness = self.router(), Mock()
        parent_path = self.workspace / ".img2threejs/state.json"
        children_path = self.workspace / ".img2threejs/objects"
        self.assertFalse(parent_path.exists())
        self.assertFalse(children_path.exists())
        with patch.object(router, "verification_snapshot") as snapshot:
            with self.assertRaisesRegex(DecisionError, "route-execution-unresolved"):
                cli._create_children(router, result, harness, router.consent)
        snapshot.assert_not_called()
        harness.verify.assert_not_called()
        self.assertFalse(parent_path.exists())
        self.assertFalse(children_path.exists())

    def test_host_budget_cannot_bypass_existing_reservation(self):
        extra = ("--token-budget", "64000")
        self.answer(self.questions(*extra))
        self.answer(self.questions(*extra))
        code, output = self.invoke(*extra)
        self.assertEqual((code, output["reasonCode"]), (3, "budget-exhausted"))

    def test_explicit_jev_retains_release_guard_and_conflicts_are_parser_errors(self):
        argv = ["--workspace", str(self.workspace), "--run-id", "run-1", "--image", "ref.png",
                "--objects", "objects.json", "--decider", "jev"]
        output = io.StringIO()
        with patch.object(cli, "_approved_lock", side_effect=DecisionError("provider-unpinned")) as lock, \
                patch.object(cli, "HostModelRouting") as host, redirect_stdout(output):
            code = cli.main(argv)
        self.assertEqual((code, json.loads(output.getvalue())["reasonCode"]), (3, "provider-unpinned"))
        lock.assert_called_once()
        host.assert_not_called()
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            cli.main([*argv, "--no-jev-account"])
        self.assertEqual(caught.exception.code, 2)

    def test_discovery_never_queries_jev_for_host_routing(self):
        authority = self.authority()
        controller = DecisionController(self.workspace, "run-1", routing_authority=authority)
        discovery = Discovery(controller)
        with patch.object(discovery, "run", return_value=(0, json.dumps({
                "harness": "fixture", "commands": ["capabilities"]}).encode())), \
                patch.object(discovery, "query", return_value={"status": "answered", "providers": []}) as query, \
                patch("stage0_route.discovery.read_selectors", return_value=None):
            discovery.enumerate()
        self.assertNotIn(JEV_EDGE, [call.args[0] for call in query.call_args_list])
        self.assertEqual(discovery.jev_status, "not-used:host-model")


    def test_crop_choice_is_incremental_and_uses_accumulated_answers(self):
        self.answer(self.questions(), bounds=[.7, .1, .95, .9])
        question = self.questions()
        self.assertEqual(question["state"]["subject"]["passId"], "crop-choice")
        self.answer(question, choice="model-crop")
        question = self.questions()
        self.assertEqual(question["state"]["subject"]["passId"], "routing")
        self.answer(question)
        code, output = self.invoke()
        self.assertEqual((code, output["status"]), (0, "decided"), output)
        self.assertEqual(self.router().verify_decision(output["decisionRef"])["phase"], "decided")

    def test_generic_host_route_creates_only_pending_children_with_real_authority(self):
        output, decision = self.complete()
        router = self.router()
        result = {"decision": decision, "decisionRef": output["decisionRef"], "sha256": output["sha256"]}
        harness = Mock()
        harness.argv = ("fixture-img2",)
        harness.runtime_provider = None
        harness.authority_runner = Mock(side_effect=AssertionError("generic route needs no external program"))
        with patch.object(cli, "registered_domains", return_value={}), \
                patch("domains.registered_domains", return_value={}):
            parent = cli._create_children(router, result, harness, router.consent)
            self.assertNotEqual(parent["status"], "complete")
            self.assertFalse(parent["routeDecision"]["executionAuthorized"])
            child_row = parent["objects"][0]
            child = json.loads((self.workspace / child_row["statePath"]).read_bytes())
            self.assertTrue(any(step["status"] == "pending" for step in child["checklist"]))
            with self.assertRaisesRegex(Exception, "child-terminal-gates-incomplete"):
                cli._complete_child(router, result, harness, router.consent, child_row["objectId"])
        harness.authority_runner.assert_not_called()


    def separate_lifecycle_router(self, consent=None):
        if consent is None:
            consent = Mock(return_value={"granted": True, "purposes": list(GROUPS),
                                         "sha256": "f" * 64, "tokenBudget": 2_000_000})
        authority = consent if type(consent) is route_no_account.RoutingNoAccount else None
        controller = DecisionController(self.workspace, "run-1", routing_authority=authority)
        return Router(self.workspace, "run-1", controller=controller, consent=consent,
                      discovery=fixtures.FixtureDiscovery(self.workspace, self.candidates))

    def host_record(self, decision):
        consultation = decision["objects"][0]["consultations"][-1]
        record = json.loads((self.workspace / consultation["decisionRef"]).read_bytes())
        context = json.loads((self.workspace / consultation["contextRef"]["path"]).read_bytes())
        return record, context

    def create_host_child(self):
        output, decision = self.complete()
        router = self.router()
        result = {"decision": decision, "decisionRef": output["decisionRef"], "sha256": output["sha256"]}
        harness = Mock()
        harness.argv = ("fixture-img2",)
        harness.runtime_provider = None
        harness.authority_runner = Mock(side_effect=AssertionError("generic route needs no external program"))
        with patch.object(cli, "registered_domains", return_value={}), \
                patch("domains.registered_domains", return_value={}):
            parent = cli._create_children(router, result, harness, router.consent)
        return result, parent["objects"][0], harness

    def test_separate_lifecycle_controller_has_only_transaction_scoped_host_proof(self):
        output, decision = self.complete()
        record, context = self.host_record(decision)
        router = self.separate_lifecycle_router()
        journal = router.controller.journal_path.read_bytes()
        with self.assertRaisesRegex(DecisionError, "host-model-request-unproven"):
            router.controller.consume(record, context, consent=router.consent)
        with router.controller.workspace_transaction(consent=router.consent) as verify:
            with self.assertRaisesRegex(DecisionError, "host-model-request-unproven"):
                verify(record, context)
            with self.assertRaisesRegex(DecisionError, "host-model-request-unproven"):
                verify.recorded(record, context)
            proof, metadata = verify.host_routing, verify.host_routing_metadata
            self.assertEqual(proof(record, context), record)
            self.assertEqual(metadata()["authorizationId"], output["authorizationId"])
            changed = copy.deepcopy(context)
            changed["requirements"]["request"]["intent"] = ["static"]
            with self.assertRaisesRegex(DecisionError, "context-digest-mismatch"):
                proof(record, changed)
            forged = dict(record, authorizationId="0" * 64)
            with self.assertRaisesRegex(DecisionError, "record-mismatch"):
                proof(forged, context)
        for callback, args in ((proof, (record, context)), (metadata, ())):
            with self.assertRaisesRegex(DecisionError, "transaction-closed"):
                callback(*args)
        self.assertIsNone(router.controller.routing_authority)
        self.assertEqual(router.controller.journal_path.read_bytes(), journal)
        self.assertEqual(router.verify_decision(output["decisionRef"]), decision)

    def test_separate_proof_rejects_changed_sources_and_replaced_active_request(self):
        _, decision = self.complete()
        record, context = self.host_record(decision)
        router = self.separate_lifecycle_router()
        for name in ("ref.png", "objects.json"):
            path = self.workspace / name
            raw = path.read_bytes()
            path.write_bytes(raw + b" ")
            with router.controller.workspace_transaction(consent=router.consent) as verify:
                with self.assertRaises(DecisionError):
                    verify.host_routing(record, context)
                with self.assertRaises(DecisionError):
                    verify.host_routing_metadata()
            path.write_bytes(raw)
        DecisionController(self.workspace, "run-1", routing_authority=self.authority(token_budget=128000))
        journal = router.controller.journal_path.read_bytes()
        with router.controller.workspace_transaction(consent=router.consent) as verify:
            with self.assertRaisesRegex(DecisionError, "host-model-request-unproven"):
                verify.host_routing(record, context)
        self.assertEqual(router.controller.journal_path.read_bytes(), journal)

    def test_host_created_child_completion_uses_separate_jev_consent_and_keeps_pending_gate(self):
        result, descriptor, harness = self.create_host_child()
        router = self.separate_lifecycle_router()
        parent_path = self.workspace / ".img2threejs/state.json"
        child_path = self.workspace / descriptor["statePath"]
        before = (parent_path.read_bytes(), child_path.read_bytes())
        with patch.object(cli, "registered_domains", return_value={}), \
                patch("domains.registered_domains", return_value={}):
            with self.assertRaisesRegex(ParentError, "child-terminal-gates-incomplete"):
                cli._complete_child(router, result, harness, router.consent, descriptor["objectId"])
        self.assertEqual((parent_path.read_bytes(), child_path.read_bytes()), before)
        router.consent.assert_called()
        harness.authority_runner.assert_not_called()

    def test_host_created_child_accepts_separate_live_no_account_grant_not_host_lifecycle_authority(self):
        import test_route_no_account as no_account_fixtures
        result, descriptor, harness = self.create_host_child()
        case = no_account_fixtures.NoAccountRoutingTests()
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.workspace = self.workspace
        case.image = self.workspace / "ref.png"
        case.mint(purposes=list(GROUPS))
        grant = case.grant()
        router = self.separate_lifecycle_router(grant)
        self.assertNotEqual(grant.model_id, result["decision"]["modelId"])
        self.assertEqual(router.verify_decision(result["decisionRef"]), result["decision"])
        parent_path = self.workspace / ".img2threejs/state.json"
        before = parent_path.read_bytes()
        with patch.object(cli, "registered_domains", return_value={}), \
                patch("domains.registered_domains", return_value={}):
            with self.assertRaisesRegex(ParentError, "child-terminal-gates-incomplete"):
                cli._complete_child(router, result, harness, grant, descriptor["objectId"])
        self.assertEqual(parent_path.read_bytes(), before)
        case.mint(revoke=True)
        with patch.object(cli, "registered_domains", return_value={}), \
                patch("domains.registered_domains", return_value={}):
            with self.assertRaisesRegex(DecisionError, "attestation-revoked"):
                cli._complete_child(router, result, harness, grant, descriptor["objectId"])
        self.assertEqual(parent_path.read_bytes(), before)

    def test_separate_lifecycle_receipts_still_require_real_native_terminal_authority(self):
        from route_artifact import validate_artifact
        from test_route_authority import RouteAuthorityTests
        result, descriptor, harness = self.create_host_child()
        router = self.separate_lifecycle_router()
        fixture = RouteAuthorityTests()
        self.addCleanup(fixture.doCleanups)
        fixture.router = router
        state = fixture.journal_lifecycle(router.controller, descriptor, consent=router.consent)
        child = (self.workspace / descriptor["statePath"]).parent
        source = b"export function build() { return null; } // test data, not native acceptance"
        (child / "scene.ts").write_bytes(source)
        artifact = validate_artifact(child, {
            "objectId": descriptor["objectId"], "outputKind": "3d-object",
            "files": [{"path": "scene.ts", "sha256": hashlib.sha256(source).hexdigest()}],
            "frame": {"units": "m", "up": "+Y", "forward": "+Z"},
            "pivot": "bottom-centre", "scaleEstimate": 1.0, "rig": None})
        (child / "artifact.json").write_bytes(encode(artifact))
        parent_path = self.workspace / ".img2threejs/state.json"
        before = (parent_path.read_bytes(), (child / "state.json").read_bytes())
        with patch.object(cli, "registered_domains", return_value={}), \
                patch("domains.registered_domains", return_value={}):
            parent = cli._route_parent(router, result, harness, router.consent)
            with router.controller.workspace_transaction(consent=router.consent) as verify:
                quality = state["decisionRefs"][-1]
                quality_context, quality_record = quality["context"], quality["record"]
                with self.assertRaisesRegex(DecisionError, "host-model-routing-proof-required"):
                    verify.host_routing(quality_record, quality_context)
                with self.assertRaisesRegex(ParentError, "native-policy-unavailable"):
                    parent.verify_aggregate.verify_terminal(
                        verify, object_id=descriptor["objectId"], child_workspace=child,
                        state=state, artifact=artifact)
        self.assertEqual((parent_path.read_bytes(), (child / "state.json").read_bytes()), before)
        harness.authority_runner.assert_not_called()

    def test_separate_proof_verifies_host_round_triggers_and_links(self):
        additions = fixtures.Stage0RouteTests.proposals(2)
        additions["objects"] = additions["objects"][1:]
        raw = json.dumps({"kind": "img2.recorded-second-proposals", "version": 1,
            "imageSha256": hashlib.sha256((self.workspace / "ref.png").read_bytes()).hexdigest(),
            "firstRoundProposalSha256": canonical_digest(self.objects),
            "objects": additions["objects"]}).encode()
        (self.workspace / "second.json").write_bytes(raw)
        extra = ("--second-objects", "second.json", "--second-objects-sha256",
                 hashlib.sha256(raw).hexdigest())
        self.answer(self.questions(*extra), missing=1)
        for _ in range(6):
            code, output = self.invoke(*extra)
            if output["status"] == "decided":
                break
            self.assertEqual((code, output["status"]), (0, "questions-ready"), output)
            question = json.loads((self.workspace / output["questionsRef"]["path"]).read_bytes())
            self.answer(question)
        self.assertEqual(output["status"], "decided", output)
        decision = self.separate_lifecycle_router().verify_decision(output["decisionRef"])
        self.assertEqual(len(decision["proposalRounds"]), 2)
        self.assertEqual(len(decision["proposalRounds"][1]["triggerDecisionIds"]), 1)


    def test_cli_completed_host_route_preserves_routing_model_separate_from_lifecycle_model(self):
        import test_route_no_account as no_account_fixtures
        result, descriptor, harness = self.create_host_child()
        case = no_account_fixtures.NoAccountRoutingTests()
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.workspace, case.image = self.workspace, self.workspace / "ref.png"
        case.mint(purposes=list(GROUPS))
        grant = case.grant()
        decision = result["decision"]
        self.assertNotEqual(decision["modelId"], grant.model_id)
        jev_consent = Mock(return_value={"granted": True, "purposes": list(GROUPS),
                                        "sha256": "e" * 64, "tokenBudget": 2_000_000})
        jev_consent.executable, jev_consent.last_failure = Path(sys.executable), None
        argv = ["--workspace", str(self.workspace), "--run-id", "run-1",
                "--complete-child", descriptor["objectId"], "--decision-ref", result["decisionRef"],
                "--harness-root", str(self.workspace / "harness"), "--harness-sha", "a" * 40,
                "--harness-executable", str(self.workspace / "harness/bin/img2.mjs"),
                "--harness-sha256", "b" * 64]

        def completed(router, loaded, pinned_harness, consent, object_id, *, policies=None):
            self.assertEqual(router.verify_decision(loaded["decisionRef"]), decision)
            consent()
            # Test-owned success boundary only; no native runtime/terminal acceptance claim.
            return {"status": "in-progress"}

        for mode, flags in (("jev", ["--decider", "jev"]),
                            ("no-account", ["--no-jev-account", "--image", "ref.png"])):
            with self.subTest(lifecycle=mode):
                output = io.StringIO()
                with patch.object(cli, "PinnedDiscovery", side_effect=lambda controller:
                        fixtures.FixtureDiscovery(self.workspace)), \
                        patch.object(cli, "HarnessPin", return_value=harness), \
                        patch.object(cli, "LiveConsent", return_value=jev_consent), \
                        patch.object(cli, "_approved_lock", return_value={}), \
                        patch.object(cli, "_complete_child", side_effect=completed), redirect_stdout(output):
                    code = cli.main([*argv, *flags])
                value = json.loads(output.getvalue())
                self.assertEqual((code, value["status"]), (0, "child-completed"), value)
                for key in ("decisionMode", "authorizationId", "presentedAsJev", "modelId",
                            "routingPolicyVersion", "allowedPurposes"):
                    self.assertEqual(value[key], decision[key])
                self.assertEqual(value["decisionRef"], result["decisionRef"])
                self.assertEqual(value["decider"], "model:" + decision["modelId"])
                self.assertNotIn("attestationId", value)
                self.assertFalse(value["terminalAcceptance"])
                self.assertFalse(value["deliverable"])
                if mode == "no-account":
                    self.assertEqual(value["lifecycleAuthority"], grant.metadata())
                    self.assertEqual(value["lifecycleAuthority"]["decider"], "model:" + grant.model_id)
                else:
                    self.assertNotIn("lifecycleAuthority", value)

        def revoked_after_completion(*args, **kwargs):
            completed(*args, **kwargs)
            case.mint(revoke=True)
            return {"status": "in-progress"}

        output = io.StringIO()
        with patch.object(cli, "PinnedDiscovery", side_effect=lambda controller:
                fixtures.FixtureDiscovery(self.workspace)), \
                patch.object(cli, "HarnessPin", return_value=harness), \
                patch.object(cli, "_complete_child", side_effect=revoked_after_completion), \
                redirect_stdout(output):
            code = cli.main([*argv, "--no-jev-account", "--image", "ref.png"])
        value = json.loads(output.getvalue())
        self.assertEqual((code, value["reasonCode"]), (3, "attestation-revoked"))
        self.assertEqual(value["decisionMode"], "no-jev-account-pending")
        self.assertFalse({"decider", "authorizationId", "lifecycleAuthority"} & value.keys())


    def test_answer_envelope_refuses_malformed_shapes_before_any_debit(self):
        self.questions()
        valid = {"kind": "img2.route-model-answers", "version": 1,
                 "authorizationId": self.authorization_id, "answers": []}
        variants = [
            None, [], dict(valid, kind="other"), dict(valid, version=True),
            dict(valid, version=1.0), dict(valid, authorizationId=None),
            dict(valid, attestationId=self.authorization_id),
            {key: value for key, value in valid.items() if key != "authorizationId"},
            dict(valid, answers={}), dict(valid, answers=[None]),
            dict(valid, answers=[{"contextDigest": 1}]),
            dict(valid, answers=[{"contextDigest": "0" * 64}] * 257),
        ]
        for envelope in variants:
            with self.subTest(envelope=envelope):
                # None is the invoke helper's sentinel; write that case as raw JSON.
                if envelope is None:
                    (self.workspace / "raw.json").write_text("null")
                    code, output = self.invoke("--model-answers", "raw.json")
                else:
                    code, output = self.invoke(envelope=envelope)
                self.assertEqual((code, output["reasonCode"]), (3, "invalid-model-answers"))
                self.assertNotIn("decider", output)
        self.assertFalse(any(e["event"] == "attempt-pending" for e in self.journal()))
        self.assertFalse((self.workspace / ".img2threejs/state.json").exists())

    def test_duplicate_answer_context_cannot_override_an_earlier_answer(self):
        question = self.questions()
        answer = fixtures.Stage0RouteTests.answer(question["state"], model="host-agent")
        conflicting = copy.deepcopy(answer)
        conflicting["answers"]["missingObjects"]["noul"] = 1
        code, output = self.invoke(envelope={
            "kind": "img2.route-model-answers", "version": 1,
            "authorizationId": self.authorization_id, "answers": [answer, conflicting]})
        self.assertEqual((code, output["reasonCode"]), (3, "invalid-model-answers"))
        self.assertFalse(any(e["event"] == "attempt-pending" for e in self.journal()))

    def test_answer_json_refuses_duplicate_keys_nonfinite_and_invalid_encoding(self):
        self.questions()
        for raw in (b'{"kind":"first","kind":"second"}', b'{"value":NaN}',
                    b'{"value":Infinity}', b'\xff', b'{"answers":'):
            with self.subTest(raw=raw):
                (self.workspace / "raw.json").write_bytes(raw)
                code, output = self.invoke("--model-answers", "raw.json")
                self.assertEqual(code, 3, output)
                self.assertNotIn("questionsRef", output)
                self.assertNotIn("decider", output)
        self.assertFalse(any(e["event"] == "attempt-pending" for e in self.journal()))

    def test_oversized_answers_are_refused_without_consuming_a_request(self):
        self.questions()
        (self.workspace / "large.json").write_bytes(b" " * (2 * 1024 * 1024 + 1))
        code, output = self.invoke("--model-answers", "large.json")
        self.assertEqual(code, 3, output)
        self.assertNotIn("questionsRef", output)
        self.assertNotIn("decider", output)
        self.assertFalse(any(e["event"] == "attempt-pending" for e in self.journal()))

    def test_answer_paths_cannot_escape_or_follow_symlink_files_or_directories(self):
        self.questions()
        document = {"kind": "img2.route-model-answers", "version": 1,
                    "authorizationId": self.authorization_id, "answers": []}
        target = self.workspace / "good.json"
        target.write_text(json.dumps(document))
        (self.workspace / "link.json").symlink_to(target)
        (self.workspace / "linked-directory").symlink_to(self.workspace, target_is_directory=True)
        for path in ("../good.json", str(target), "link.json", "linked-directory/good.json"):
            with self.subTest(path=path):
                code, output = self.invoke("--model-answers", path)
                self.assertEqual((code, output["reasonCode"]), (3, "unsafe-path"))
                self.assertNotIn("decider", output)
        self.assertFalse(any(e["event"] == "attempt-pending" for e in self.journal()))

    def test_old_envelope_cannot_resume_changed_image_proposals_request_model_or_budget(self):
        question = self.questions()
        answer = fixtures.Stage0RouteTests.answer(question["state"], model="host-agent")
        envelope = {"kind": "img2.route-model-answers", "version": 1,
                    "authorizationId": self.authorization_id, "answers": [answer]}
        for name in ("ref.png", "objects.json"):
            with self.subTest(source=name):
                path = self.workspace / name
                original = path.read_bytes()
                try:
                    path.write_bytes(original + b" ")
                    code, output = self.invoke(envelope=envelope)
                    self.assertEqual((code, output["reasonCode"]), (3, "invalid-model-answers"))
                finally:
                    path.write_bytes(original)
        for flags in (("--intent", "static"), ("--explicit-route", "base:generic"),
                      ("--expected-output", "2d"), ("--model-id", "another-model"),
                      ("--token-budget", "128000")):
            with self.subTest(flags=flags):
                code, output = self.invoke(*flags, envelope=envelope)
                self.assertEqual((code, output["reasonCode"]), (3, "invalid-model-answers"))
                self.assertNotIn("decider", output)
        self.assertFalse(any(e["event"] == "attempt-pending" for e in self.journal()))

    def test_identical_files_in_another_workspace_cannot_borrow_answer_authorization(self):
        question = self.questions()
        envelope = {"kind": "img2.route-model-answers", "version": 1,
                    "authorizationId": self.authorization_id,
                    "answers": [fixtures.Stage0RouteTests.answer(question["state"], model="host-agent")]}
        original = self.workspace
        other = original / "other-workspace"
        other.mkdir()
        for name in ("ref.png", "objects.json"):
            (other / name).write_bytes((original / name).read_bytes())
        self.workspace = other
        code, output = self.invoke(envelope=envelope)
        self.assertEqual((code, output["reasonCode"]), (3, "invalid-model-answers"))
        self.assertFalse(any(e["event"] == "attempt-pending" for e in self.journal()))

    def test_another_run_cannot_steal_the_workspace_lease_or_change_its_journal(self):
        self.questions()
        journal_path = self.workspace / ".img2threejs/route/journal.jsonl"
        before = journal_path.read_bytes()
        code, output = self.invoke("--run-id", "another-run")
        self.assertEqual((code, output["reasonCode"]), (3, "workspace-busy"))
        self.assertEqual(journal_path.read_bytes(), before)
        self.assertNotIn("decider", output)

    def test_repeated_partial_answers_wait_without_redebiting_the_completed_pass(self):
        self.answer(self.questions())
        next_question = self.questions()
        for _ in range(3):
            question = self.questions()
            self.assertEqual(question["contextDigest"], next_question["contextDigest"])
        events = self.journal()
        self.assertEqual(sum(e["event"] == "attempt-pending" for e in events), 1)
        self.assertEqual(sum(e["data"]["tokens"] for e in events if e["event"] == "attempt-result"), 30)
        self.assertFalse((self.workspace / ".img2threejs/state.json").exists())
        self.answer(next_question)
        code, output = self.invoke()
        self.assertEqual((code, output["status"]), (0, "decided"), output)

    def test_exact_reservation_and_confidence_boundaries_allow_idempotent_completed_replay(self):
        # Fixture localization debits 30; the next reservation is exactly 64,000.
        flags = ("--token-budget", "64030")
        output, decision = self.complete(extra=flags, confidence=.5, fits=.5)
        for _ in range(3):
            code, replay = self.invoke(*flags)
            self.assertEqual((code, replay["status"]), (0, "decided"), replay)
            current = json.loads((self.workspace / replay["decisionRef"]).read_bytes())
            self.assertEqual(current["objects"][0]["selected"], decision["objects"][0]["selected"])
            self.assertEqual(replay["authorizationId"], output["authorizationId"])
        events = self.journal()
        self.assertEqual(sum(e["event"] == "attempt-pending" for e in events), 2)
        self.assertEqual(sum(e["data"]["tokens"] for e in events if e["event"] == "attempt-result"), 60)

    def test_default_host_completion_cannot_implicitly_escalate_to_lifecycle_authority(self):
        output, _ = self.complete()
        journal_path = self.workspace / ".img2threejs/route/journal.jsonl"
        before = journal_path.read_bytes()
        argv = ["--workspace", str(self.workspace), "--run-id", "run-1",
                "--complete-child", "object-0", "--decision-ref", output["decisionRef"]]
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as caught:
            cli.main(argv)
        self.assertEqual(caught.exception.code, 2)
        self.assertEqual(journal_path.read_bytes(), before)
        self.assertFalse((self.workspace / ".img2threejs/state.json").exists())

    def test_no_fit_cannot_authorize_the_only_available_route(self):
        self.answer(self.questions())
        self.answer(self.questions(), fits=.49)
        code, output = self.invoke()
        self.assertEqual((code, output["status"]), (3, "request-input"))
        self.assertNotIn("decider", output)
        decision = json.loads((self.workspace / output["decisionRef"]).read_bytes())
        self.assertEqual(decision["phase"], "suspended")
        self.assertEqual(decision["suspendedAt"]["reasonCode"], "none-fits")
        self.assertFalse(decision["executionAuthorized"])
        self.assertEqual(decision["objects"][0]["status"], "request-input")
        self.assertFalse((self.workspace / ".img2threejs/state.json").exists())

    def test_low_confidence_cannot_authorize_the_only_available_route(self):
        self.answer(self.questions())
        self.answer(self.questions(), confidence=.499999)
        code, output = self.invoke()
        self.assertEqual((code, output["status"]), (3, "request-input"))
        self.assertNotIn("decider", output)
        decision = json.loads((self.workspace / output["decisionRef"]).read_bytes())
        self.assertEqual(decision["phase"], "suspended")
        self.assertEqual(decision["suspendedAt"]["reasonCode"], "choice-uncertain")
        self.assertFalse(decision["executionAuthorized"])
        self.assertEqual(decision["objects"][0]["status"], "request-input")
        self.assertFalse((self.workspace / ".img2threejs/state.json").exists())

    def test_model_selection_does_not_supply_paid_route_action_consent(self):
        self.candidates = [fixtures.FixtureDiscovery(self.workspace).candidate("interior", cost="paid")]
        self.answer(self.questions())
        self.answer(self.questions())
        code, output = self.invoke()
        self.assertEqual((code, output["status"]), (3, "request-input"))
        self.assertNotIn("decider", output)
        decision = json.loads((self.workspace / output["decisionRef"]).read_bytes())
        self.assertEqual(decision["suspendedAt"]["reasonCode"], "route-action-consent-required")
        self.assertEqual(decision["objects"][0]["status"], "request-input")
        self.assertFalse(decision["executionAuthorized"])
        self.assertFalse((self.workspace / ".img2threejs/state.json").exists())

    def test_explicit_2d_without_objects_still_requires_a_real_typed_route_answer(self):
        self.candidates = [fixtures.FixtureDiscovery(self.workspace).candidate("pixi2d", output="2d-scene")]
        flags = ("--expected-output", "2d")
        question = self.questions(*flags, omit_objects=True)
        self.assertEqual(question["state"]["subject"]["passId"], "routing")
        self.answer(question)
        code, output = self.invoke(*flags, omit_objects=True)
        self.assertEqual((code, output["status"]), (0, "decided"), output)
        self.assertEqual(output["decider"], "model:host-agent")
        decision = json.loads((self.workspace / output["decisionRef"]).read_bytes())
        self.assertTrue(decision["skipComposition"])
        self.assertEqual(decision["objects"][0]["selected"], [self.candidates[0]["id"]])
        self.assertFalse(decision["executionAuthorized"])

    def test_missing_explicit_2d_provider_cannot_silently_become_3d(self):
        code, output = self.invoke("--expected-output", "2d", omit_objects=True)
        self.assertEqual((code, output["status"]), (3, "request-input"))
        self.assertNotIn("questionsRef", output)
        self.assertNotIn("decider", output)
        decision = json.loads((self.workspace / output["decisionRef"]).read_bytes())
        self.assertEqual(decision["phase"], "suspended")
        self.assertEqual(decision["suspendedAt"]["reasonCode"], "explicit-2d-unavailable")
        self.assertEqual(decision["objects"][0]["selected"], [])

    def test_unicode_and_quoted_workspace_and_image_paths_can_complete_normally(self):
        original = self.workspace
        self.workspace = original / "không gian ' có dấu"
        self.workspace.mkdir()
        for name in ("ref.png", "objects.json"):
            (self.workspace / name).write_bytes((original / name).read_bytes())
        (self.workspace / "ảnh gốc.png").write_bytes((original / "ref.png").read_bytes())
        output, decision = self.complete(extra=("--image", "ảnh gốc.png"))
        self.assertEqual(output["decisionMode"], "host-model")
        self.assertEqual(decision["objects"][0]["selected"], ["base:generic"])

    def test_corrupted_journal_cannot_be_discarded_to_return_cached_success(self):
        self.complete()
        journal_path = self.workspace / ".img2threejs/route/journal.jsonl"
        corrupt = journal_path.read_bytes() + b'{"event":'
        journal_path.write_bytes(corrupt)
        code, output = self.invoke()
        self.assertEqual(code, 3, output)
        self.assertNotIn("decider", output)
        self.assertNotIn("questionsRef", output)
        self.assertEqual(journal_path.read_bytes(), corrupt)
        self.assertFalse((self.workspace / ".img2threejs/state.json").exists())


    # --- Host usage disclosure (Core #195 B3 interim, S2): presentation only, never persisted -------------

    @staticmethod
    def tokens(input_tokens, output_tokens=0):
        return {"input_tokens": input_tokens, "output_tokens": output_tokens}

    def run_usage(self, usages, *, extra=(), selections=None):
        """Answer each pending question with the given usage; return the final decided output."""
        for index, usage in enumerate(usages):
            kwargs = selections[index] if selections else {}
            self.answer(self.questions(*extra), **kwargs)["usage"] = usage
        code, output = self.invoke(*extra)
        self.assertEqual((code, output["status"]), (0, "decided"), output)
        return output

    def saved_rows(self):
        return journal_rows((self.workspace / ".img2threejs/route/journal.jsonl").read_bytes())

    def persisted_bytes(self):
        return {str(path): path.read_bytes() for path in sorted((self.workspace / ".img2threejs").rglob("*"))
                if path.is_file()}

    def library_router(self, answers="answers.json"):
        authority = self.authority()
        controller = DecisionController(self.workspace, "run-1", routing_authority=authority)
        factory = ModelDecider(controller, authority, answers)
        router = Router(self.workspace, "run-1", controller=controller, consent=authority,
                        requested_model=authority.model_id, provider_factory=factory,
                        discovery=fixtures.FixtureDiscovery(self.workspace, self.candidates))
        return router, authority, controller

    def frozen_core(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        core = export_core(FROZEN_CORE_COMMIT, directory.name)
        if core is None:
            self.skipTest(f"frozen Core {FROZEN_CORE_COMMIT} is not reachable in this Git checkout")
        return core

    def test_host_usage_template_note_preserves_v1(self):
        question = self.questions()
        note = question["usageNote"]
        self.assertIs(type(note), str)
        for phrase in ("v1 compatibility fields", "retain 0/0", "unavailable or unverified",
                       "not measured zero", "host-reported and unverified", "supplied counters",
                       "not verified runtime or billable usage", "Do not replace known counts with zero"):
            self.assertIn(phrase, note)
        # The note sits outside the digested state and the answer template.
        self.assertNotIn("usageNote", question["state"])
        self.assertNotIn("usageNote", question["answerFormat"])
        self.assertEqual(question["contextDigest"], canonical_digest(question["state"]))
        self.assertEqual((question["kind"], question["version"]), ("img2.route-model-questions", 1))
        template = question["answerFormat"]
        self.assertEqual(set(template), {"kind", "version", "group", "subject", "contextDigest",
                                         "model", "answers", "usage"})
        self.assertEqual((template["kind"], template["version"]), ("img2.decision-advisory", 1))
        self.assertEqual(template["usage"], {"input_tokens": 0, "output_tokens": 0})
        self.assertNotIn("hostUsage", self.pending_output)
        # A template zero is still accepted: unavailable telemetry must not block the flow.
        filled = self.answer(question)
        filled["usage"] = dict(template["usage"])
        self.questions()
        self.assertEqual([row["usageStatus"] for row in self.pending_output["hostUsage"]], [UNVERIFIED_ZERO])

    def test_host_usage_old_note_free_artifact_remains_usable(self):
        frozen = self.frozen_core()
        with tempfile.TemporaryDirectory() as directory:
            box = CliSandbox(directory)
            code, old_value = box.invoke(frozen)
            self.assertEqual((code, old_value["status"]), (0, "questions-ready"))
            old_ref = old_value["questionsRef"]
            old = json.loads((box.workspace / old_ref["path"]).read_text())
            self.assertNotIn("usageNote", old)
            box.answer_next({"input_tokens": 0, "output_tokens": 0})
            code, new_value = box.invoke(FORGE.parent)
            self.assertEqual((code, new_value["status"]), (0, "questions-ready"), new_value)
            new_ref = new_value["questionsRef"]
            new = json.loads((box.workspace / new_ref["path"]).read_text())
            self.assertIn("usageNote", new)
            self.assertEqual({k: v for k, v in new.items() if k != "usageNote"}, old)
            self.assertNotEqual(new_ref, old_ref)
            self.assertEqual((new["state"], new["contextDigest"], new["authorizationId"], new["answerFormat"]),
                             (old["state"], old["contextDigest"], old["authorizationId"], old["answerFormat"]))
            # The envelope was built from the old artifact and answers its own context under the new reader.
            code, value = box.invoke(FORGE.parent, with_answers=True)
            self.assertEqual((code, value["status"]), (0, "questions-ready"), value)
            question = json.loads((box.workspace / value["questionsRef"]["path"]).read_text())
            self.assertNotEqual(question["contextDigest"], old["contextDigest"])
            self.assertEqual([r["usageStatus"] for r in value["hostUsage"]], [UNVERIFIED_ZERO])

    def test_host_usage_zero_and_positive_record_projection(self):
        for label, usages, expected in (
                ("zero", [self.tokens(0), self.tokens(0)], [UNVERIFIED_ZERO, UNVERIFIED_ZERO]),
                ("positive", [self.tokens(20, 10), self.tokens(0, 7)], [REPORTED, REPORTED])):
            with self.subTest(label):
                self.setUp()
                output = self.run_usage(usages)
                rows = output["hostUsage"]
                self.assertEqual([row["usageStatus"] for row in rows], expected)
                self.assertEqual(rows, self.saved_rows())
                decision = json.loads((self.workspace / output["decisionRef"]).read_bytes())
                refs = [c["decisionRef"] for o in decision["objects"] for c in o["consultations"]]
                self.assertEqual([row["decisionRef"] for row in rows], refs)
                for row in rows:
                    self.assertEqual(set(row), USAGE_ROW_KEYS)
                    self.assertEqual((row["usageBasis"], row["capBasis"]),
                                     ("host-claim-unverified", "supplied-counters-only"))
                    stored = json.loads((self.workspace / row["decisionRef"]).read_bytes())
                    self.assertEqual(stored["decisionMode"], "host-model")
                text = json.dumps(rows).lower()
                for claim in ("measured", "billed", "usageknown", "verified runtime", "free"):
                    self.assertNotIn(claim, text.replace("unverified", "").replace("unavailable-or-", ""))
                self.assertNotIn("input_tokens", text)
                self.assertNotIn("hostUsage", json.dumps(decision))

    def test_host_usage_mixed_and_partial_rounds(self):
        # No answers yet: no consumed receipt, so no field.
        question = self.questions()
        self.assertNotIn("hostUsage", self.pending_output)
        # First answer reports usage; the second context is still pending (valid receipt, pending next).
        self.answer(question, bounds=[.7, .1, .95, .9])["usage"] = self.tokens(30)
        crop = self.questions()
        self.assertEqual(crop["state"]["subject"]["passId"], "crop-choice")
        first = self.pending_output["hostUsage"]
        self.assertEqual(first, self.saved_rows())
        self.assertEqual([r["usageStatus"] for r in first], [REPORTED])
        self.answer(crop, choice="model-crop")["usage"] = self.tokens(0)
        route = self.questions()
        self.assertEqual(route["state"]["subject"]["passId"], "routing")
        second = self.pending_output["hostUsage"]
        self.assertEqual([r["usageStatus"] for r in second], [REPORTED, UNVERIFIED_ZERO])
        self.assertEqual(second[0], first[0])
        self.answer(route)["usage"] = self.tokens(0, 5)
        code, output = self.invoke()
        self.assertEqual((code, output["status"]), (0, "decided"), output)
        rows = output["hostUsage"]
        self.assertEqual([r["usageStatus"] for r in rows], [REPORTED, UNVERIFIED_ZERO, REPORTED])
        self.assertEqual(rows, self.saved_rows())
        self.assertEqual(len({r["decisionRef"] for r in rows}), 3)
        # Replay is deterministic: same rows, same order, deduplicated by record id.
        code, replay = self.invoke()
        self.assertEqual((code, replay["hostUsage"]), (0, rows))

    def test_host_usage_projection_never_persists(self):
        output = self.run_usage([self.tokens(30), self.tokens(0)])
        rows = output["hostUsage"]
        before = self.persisted_bytes()
        for path, raw in before.items():
            for word in LABEL_WORDS:
                self.assertNotIn(word.encode(), raw, f"{word} leaked into {path}")
        router, authority, controller = self.library_router()
        result = router.route(image="ref.png", objects=self.objects)
        self.assertEqual(router.host_usage, rows)
        self.assertNotIn("hostUsage", json.dumps(result))
        self.assertEqual(router.verify_decision(result["decisionRef"]), result["decision"])
        # Presentation is a detached copy: mutating it cannot reach router state or stored bytes.
        copied = router.host_usage
        copied[0]["usageStatus"] = "forged"
        copied.append({"forged": True})
        self.assertEqual(router.host_usage, rows)
        after = self.persisted_bytes()
        for path, raw in before.items():
            if path.endswith("journal.jsonl"):
                self.assertTrue(after[path].startswith(raw))
            elif "latest-" not in path:
                self.assertEqual(after[path], raw, path)
        for path, raw in after.items():
            for word in LABEL_WORDS:
                self.assertNotIn(word.encode(), raw, f"{word} leaked into {path}")
        # Collection is invocation-scoped: a later failing route() cannot display stale rows.
        router.provider_factory = ModelDecider(controller, authority)
        with self.assertRaisesRegex(DecisionError, "model-answers-required"):
            router.route(image="ref.png", objects=self.objects)
        self.assertEqual(router.host_usage, [])

    def test_host_usage_replay_uses_frozen_record(self):
        frozen = self.frozen_core()
        new = FORGE.parent
        scenarios = (("completed-zero", 0, False), ("completed-positive", 30, False),
                     ("overrun", 227239, False), ("partial", 30, True))
        for name, amount, partial in scenarios:
            with self.subTest(name), tempfile.TemporaryDirectory() as directory:
                box = CliSandbox(directory)
                if partial:
                    code, value = box.invoke(frozen)
                    box.answer_next(self.tokens(amount))
                    code, value = box.invoke(frozen, with_answers=True)
                    self.assertEqual((code, value["status"], value.get("reasonCode")),
                                     (0, "questions-ready", "model-answers-required"), value)
                else:
                    code, value = box.drive(frozen, amount)
                self.assertNotIn("hostUsage", value)
                frozen_code, frozen_replay = box.invoke(frozen, with_answers=True)
                self.assertNotIn("hostUsage", frozen_replay)
                journal = box.journal_bytes()
                records, attempts = box.records(), box.attempts()
                new_code, current = box.invoke(new, with_answers=True)
                self.assertEqual(new_code, frozen_code)
                rows = current["hostUsage"]
                # The aggregate decision carries timestamps, so its ref differs per invocation (as before).
                volatile = {"hostUsage", "decisionRef", "sha256", "questionsRef"}
                self.assertEqual({k: v for k, v in current.items() if k not in volatile},
                                 {k: v for k, v in frozen_replay.items() if k not in volatile})
                if partial:
                    # Only the content-addressed artifact moves (new note); its bound state does not.
                    old_q = json.loads((box.workspace / frozen_replay["questionsRef"]["path"]).read_text())
                    new_q = json.loads((box.workspace / current["questionsRef"]["path"]).read_text())
                    self.assertNotEqual(current["questionsRef"], frozen_replay["questionsRef"])
                    self.assertEqual({k: v for k, v in new_q.items() if k != "usageNote"}, old_q)
                self.assertEqual(rows, journal_rows(journal))
                self.assertEqual(rows[0]["usageStatus"], REPORTED if amount else UNVERIFIED_ZERO)
                self.assertEqual(box.records(), records)
                self.assertTrue(box.journal_bytes().startswith(journal))
                self.assertEqual(box.attempts(), attempts)
                if partial:
                    box.answer_next(self.tokens(0))
                    code, value = box.invoke(new, with_answers=True)
                    self.assertEqual((code, value["status"]), (0, "decided"), value)
                    self.assertEqual([r["usageStatus"] for r in value["hostUsage"]], [REPORTED, UNVERIFIED_ZERO])
                    self.assertEqual(value["hostUsage"][0], rows[0])
                    for filename, raw in records.items():
                        self.assertEqual(box.records()[filename], raw)
                    self.assertEqual(box.attempts()[:len(attempts)], attempts)

    def test_host_usage_edited_answers_keep_replay_behavior(self):
        self.run_usage([self.tokens(0), self.tokens(0)])
        original = copy.deepcopy(self.answers)
        records = {p: p.read_bytes() for p in (self.workspace / ".img2threejs/decisions/routing").glob("*.json")}
        attempts = [e for e in self.journal() if e["event"].startswith("attempt-")]
        expected = self.saved_rows()
        # A valid edit to a huge count is ignored by the cached completed result: stored zeros stay.
        self.answers[0]["usage"] = self.tokens(227239)
        code, output = self.invoke()
        self.assertEqual((code, output["status"]), (0, "decided"), output)
        self.assertEqual(output["hostUsage"], expected)
        self.assertEqual([r["usageStatus"] for r in output["hostUsage"]], [UNVERIFIED_ZERO] * 2)
        self.assertEqual({p: p.read_bytes() for p in records}, records)
        self.assertEqual([e for e in self.journal() if e["event"].startswith("attempt-")], attempts)
        # Malformed edits refuse before the cache exactly as before and show no label.
        for label, edit in (
                ("missing", lambda a: a.pop("usage")),
                ("extra", lambda a: a["usage"].update(usageBasis="measured")),
                ("top-level-extra", lambda a: a.update(usageStatus="measured")),
                ("negative", lambda a: a.update(usage=self.tokens(-1))),
                ("bool", lambda a: a.update(usage=self.tokens(True))),
                ("float", lambda a: a.update(usage=self.tokens(1.5))),
                ("nonfinite", lambda a: a.update(usage=self.tokens(float("inf"))))):
            with self.subTest(label):
                self.answers = copy.deepcopy(original)
                edit(self.answers[0])
                if label == "nonfinite":
                    document = {"kind": "img2.route-model-answers", "version": 1,
                                "authorizationId": self.authorization_id, "answers": self.answers}
                    (self.workspace / "answers.json").write_text(json.dumps(document))
                    code, output = self.invoke("--model-answers", "answers.json")
                else:
                    code, output = self.invoke()
                self.assertEqual(code, 3, output)
                self.assertIn(output["reasonCode"], {"malformed", "invalid-routing-input", "invalid-model-answers"})
                self.assertNotIn("hostUsage", output)
        # Partly answered: labels follow the consumed first receipt, never the edited replacement.
        with tempfile.TemporaryDirectory() as directory:
            box = CliSandbox(directory)
            code, value = box.invoke(FORGE.parent)
            box.answer_next(self.tokens(0))
            code, value = box.invoke(FORGE.parent, with_answers=True)
            before = value["hostUsage"]
            box.answers[0]["usage"] = self.tokens(227239)
            question = json.loads((box.workspace / value["questionsRef"]["path"]).read_text())
            (box.workspace / "answers.json").write_text(json.dumps({
                "kind": "img2.route-model-answers", "version": 1,
                "authorizationId": question["authorizationId"], "answers": box.answers}))
            code, value = box.invoke(FORGE.parent, with_answers=True)
            self.assertEqual((code, value["status"]), (0, "questions-ready"))
            self.assertEqual(value["hostUsage"], before)
            self.assertEqual([r["usageStatus"] for r in before], [UNVERIFIED_ZERO])

    def test_host_usage_limits_remain_counter_based(self):
        for amount, ok in ((64000, True), (64001, False), (227239, False)):
            with self.subTest(amount=amount), tempfile.TemporaryDirectory() as directory:
                box = CliSandbox(directory)
                code, value = box.drive(FORGE.parent, amount)
                results = [e["data"] for e in box.attempts() if e["event"] == "attempt-result"]
                if ok:
                    self.assertEqual((code, value["status"]), (0, "decided"))
                    self.assertEqual([(r["tokens"], r["overrun"]) for r in results], [(amount, False), (0, False)])
                    self.assertEqual([r["usageStatus"] for r in value["hostUsage"]], [REPORTED, UNVERIFIED_ZERO])
                else:
                    self.assertEqual((code, value["status"], value["reasonCode"]),
                                     (3, "request-input", "routing-suspended"))
                    self.assertEqual([(r["tokens"], r["overrun"]) for r in results], [(amount, True)])
                    self.assertEqual([r["usageStatus"] for r in value["hostUsage"]], [REPORTED])
                    stored = json.loads((box.workspace / value["hostUsage"][0]["decisionRef"]).read_bytes())
                    self.assertEqual((stored["reasonCode"], stored["usage"]), ("budget-overrun", self.tokens(amount)))
        # Exact run reservation: 30 used + 64000 reserved fits 64030; 64000 total does not.
        output = self.run_usage([self.tokens(30), self.tokens(0)], extra=("--token-budget", "64030"))
        self.assertEqual([r["usageStatus"] for r in output["hostUsage"]], [REPORTED, UNVERIFIED_ZERO])
        self.setUp()
        extra = ("--token-budget", "64000")
        self.answer(self.questions(*extra))["usage"] = self.tokens(30)
        self.answer(self.questions(*extra))
        code, output = self.invoke(*extra)
        self.assertEqual((code, output["reasonCode"]), (3, "budget-exhausted"))
        self.assertEqual([r["usageStatus"] for r in output["hostUsage"]], [REPORTED])

    def test_host_usage_absent_from_other_modes(self):
        import test_route_no_account as no_account_fixtures
        # Explicit no-account routing: no note, no field, even though its records carry usage.
        case = no_account_fixtures.NoAccountRoutingTests()
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.mint()
        request = case.question()
        self.assertNotIn("usageNote", request)
        case.answer(request)
        case.answer(case.question())
        code, output = case.invoke()
        self.assertEqual((code, output["status"]), (0, "decided"), output)
        self.assertNotIn("hostUsage", output)
        # Library paths without exact host authority (Jev-shaped provider; outage fallback).
        case = fixtures.Stage0RouteTests()
        case.setUp()
        self.addCleanup(case.doCleanups)
        for label, status in (("paid-provider", "present"), ("outage-fallback", "capability-unavailable")):
            with self.subTest(label):
                case.discovery.availability.return_value = {"status": status}
                router = case.router()
                result = router.route(image="reference.png", objects=case.proposals())
                self.assertEqual(result["decision"]["phase"], "decided")
                self.assertEqual(router.host_usage, [])
        # Historical host route completed under separate lifecycle authority: never labelled as host advice.
        result, descriptor, harness = self.create_host_child()
        decision = result["decision"]
        case = no_account_fixtures.NoAccountRoutingTests()
        case.setUp()
        self.addCleanup(case.doCleanups)
        case.workspace, case.image = self.workspace, self.workspace / "ref.png"
        case.mint(purposes=list(GROUPS))
        jev_consent = Mock(return_value={"granted": True, "purposes": list(GROUPS),
                                        "sha256": "e" * 64, "tokenBudget": 2_000_000})
        jev_consent.executable, jev_consent.last_failure = Path(sys.executable), None
        argv = ["--workspace", str(self.workspace), "--run-id", "run-1",
                "--complete-child", descriptor["objectId"], "--decision-ref", result["decisionRef"],
                "--harness-root", str(self.workspace / "harness"), "--harness-sha", "a" * 40,
                "--harness-executable", str(self.workspace / "harness/bin/img2.mjs"),
                "--harness-sha256", "b" * 64]
        for mode, flags in (("jev", ["--decider", "jev"]), ("no-account", ["--no-jev-account", "--image", "ref.png"])):
            with self.subTest(lifecycle=mode):
                output = io.StringIO()
                with patch.object(cli, "PinnedDiscovery", side_effect=lambda controller:
                        fixtures.FixtureDiscovery(self.workspace)), \
                        patch.object(cli, "HarnessPin", return_value=harness), \
                        patch.object(cli, "LiveConsent", return_value=jev_consent), \
                        patch.object(cli, "_approved_lock", return_value={}), \
                        patch.object(cli, "_complete_child", return_value={"status": "in-progress"}), \
                        redirect_stdout(output):
                    code = cli.main([*argv, *flags])
                value = json.loads(output.getvalue())
                self.assertEqual((code, value["status"]), (0, "child-completed"), value)
                self.assertEqual(value["decisionMode"], decision["decisionMode"])
                self.assertNotIn("hostUsage", value)

    def test_host_usage_forgery_and_invalid_inputs(self):
        # Matrix of presence: only normal host results carry the field.
        question = self.questions()
        self.assertNotIn("hostUsage", self.pending_output)
        self.answer(question)["usage"] = self.tokens(30)
        self.questions()
        self.assertEqual([r["usageStatus"] for r in self.pending_output["hostUsage"]], [REPORTED])
        # Valid first receipt followed by a malformed/forged later context: discard every row.
        later = self.questions()
        valid = fixtures.Stage0RouteTests.answer(later["state"], model="host-agent")
        variants = {
            "missing-usage": lambda a: a.pop("usage"),
            "extra-usage-field": lambda a: a["usage"].update(usageBasis="measured"),
            "forged-top-level": lambda a: a.update(usageStatus="measured"),
            "negative": lambda a: a.update(usage=self.tokens(-1)),
            "bool": lambda a: a.update(usage=self.tokens(True)),
            "float": lambda a: a.update(usage=self.tokens(1.5)),
            "wrong-model": lambda a: a.update(model="other-model"),
        }
        first = copy.deepcopy(self.answers)
        for label, edit in variants.items():
            with self.subTest(label):
                forged = copy.deepcopy(valid)
                edit(forged)
                self.answers = first + [forged]
                code, output = self.invoke()
                self.assertEqual(code, 3, output)
                self.assertNotIn("hostUsage", output)
                self.assertNotIn("questionsRef", output)
        # Malformed first context: nothing consumed.
        self.answers = [dict(first[0], usage=self.tokens(-1))]
        code, output = self.invoke()
        self.assertEqual(code, 3, output)
        self.assertNotIn("hostUsage", output)
        # Changed source after a valid first receipt: refused, no rows.
        self.answers = first
        raw = (self.workspace / "objects.json").read_bytes()
        (self.workspace / "objects.json").write_bytes(raw + b" ")
        code, output = self.invoke()
        self.assertEqual((code, output["reasonCode"]), (3, "invalid-model-answers"))
        self.assertNotIn("hostUsage", output)
        (self.workspace / "objects.json").write_bytes(raw)
        # Authority replaced during final revalidation of a completed result: no rows.
        self.answers = []
        self.setUp()
        self.complete()
        raw = (self.workspace / "objects.json").read_bytes()
        real = cli._model_decided

        def decided_then_changed(result):
            (self.workspace / "objects.json").write_bytes(raw + b" ")
            return real(result)

        with patch.object(cli, "_model_decided", side_effect=decided_then_changed):
            code, output = self.invoke()
        self.assertEqual((code, output["reasonCode"]), (3, "host-model-request-changed"))
        self.assertNotIn("hostUsage", output)
        (self.workspace / "objects.json").write_bytes(raw)
        # Corrupted journal and oversized answers refuse as before.
        journal_path = self.workspace / ".img2threejs/route/journal.jsonl"
        journal_path.write_bytes(journal_path.read_bytes() + b'{"event":')
        code, output = self.invoke()
        self.assertEqual(code, 3, output)
        self.assertNotIn("hostUsage", output)
        (self.workspace / "large.json").write_bytes(b" " * (2 * 1024 * 1024 + 1))
        code, output = self.invoke("--model-answers", "large.json")
        self.assertEqual(code, 3, output)
        self.assertNotIn("hostUsage", output)

    def test_host_usage_subprocess_cli(self):
        core = FORGE.parent
        baseline = {  # exit, status, reason, tokens, overrun, replay exit/status, per-row labels
            0: (0, "decided", None, [0, 0], [False, False], 0, "decided", [UNVERIFIED_ZERO] * 2),
            30: (0, "decided", None, [30, 0], [False, False], 0, "decided", [REPORTED, UNVERIFIED_ZERO]),
            64000: (0, "decided", None, [64000, 0], [False, False], 0, "decided", [REPORTED, UNVERIFIED_ZERO]),
            64001: (3, "request-input", "routing-suspended", [64001], [True], 3, "request-input", [REPORTED]),
            227239: (3, "request-input", "routing-suspended", [227239], [True], 3, "request-input", [REPORTED]),
        }
        for amount, expected in baseline.items():
            with self.subTest(input=amount), tempfile.TemporaryDirectory(prefix="host-usage-cli-") as directory:
                box = CliSandbox(directory)
                code, value = box.drive(core, amount)
                journal = box.journal_bytes()
                records = box.records()
                results = [e["data"] for e in box.attempts(journal) if e["event"] == "attempt-result"]
                replay_code, replay = box.invoke(core, with_answers=True)
                self.assertEqual(
                    (code, value["status"], value.get("reasonCode"), [r["tokens"] for r in results],
                     [r["overrun"] for r in results], replay_code, replay["status"]), expected[:7])
                self.assertEqual([r["usageStatus"] for r in value["hostUsage"]], expected[7])
                self.assertEqual(value["hostUsage"], journal_rows(journal))
                self.assertEqual(replay["hostUsage"], value["hostUsage"])
                for row in value["hostUsage"]:
                    self.assertEqual(set(row), USAGE_ROW_KEYS)
                    self.assertTrue((box.workspace / row["decisionRef"]).is_file())
                self.assertEqual(box.attempts(journal), box.attempts())
                self.assertTrue(box.journal_bytes().startswith(journal))
                self.assertEqual(box.records(), records)


    def test_host_usage_caught_error_after_routing_shows_no_rows(self):
        self.complete()
        self.assertTrue(self.saved_rows())
        harness = Mock()
        harness.argv = ("fixture-img2",)
        harness.runtime_provider = None
        pins = ["--harness-root", str(self.workspace / "harness"), "--harness-sha", "a" * 40,
                "--harness-executable", str(self.workspace / "harness/bin/img2.mjs"),
                "--harness-sha256", "b" * 64]
        parent = self.workspace / ".img2threejs/state.json"
        original = cli.Router.route

        def route_then_parent_appears(router, **kwargs):
            result = original(router, **kwargs)
            # A parent created after the CLI preflight but before child creation: the real guard must refuse it.
            parent.write_bytes(b'{"preserved": true}')
            return result

        with patch.object(cli, "HarnessPin", return_value=harness), \
                patch.object(cli.Router, "route", route_then_parent_appears):
            code, output = self.invoke("--create-children", *pins)
        self.assertEqual((code, output["status"], output["reasonCode"]),
                         (3, "request-input", "existing-parent-preserved"), output)
        self.assertNotIn("hostUsage", output)
        self.assertEqual(parent.read_bytes(), b'{"preserved": true}')
        self.assertFalse((self.workspace / ".img2threejs/objects").exists())

    def test_frozen_history_export_scrubs_git_overrides_and_fails_loudly(self):
        """Self-contained: a scratch repo supplies the Git object, so this runs on a depth-1 checkout too."""
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch).resolve()
            source, sentinel, plain = root / "source", root / "sentinel", root / "not-a-checkout"
            for path in (source, sentinel, plain):
                path.mkdir()
            for path in (source, sentinel):
                self.assertEqual(_git(path, "init", "-q").returncode, 0)
                for args in (("config", "user.email", "scratch@example.invalid"), ("config", "user.name", "scratch")):
                    self.assertEqual(_git(path, *args).returncode, 0)
            (source / "forge/tests").mkdir(parents=True)
            (source / "forge/route.py").write_bytes(b"print('frozen')\n")
            (source / "forge/tests/test_skipped.py").write_bytes(b"excluded\n")
            (sentinel / "decoy.txt").write_bytes(b"decoy\n")
            for path in (source, sentinel):
                self.assertEqual(_git(path, "add", "-A").returncode, 0)
                self.assertEqual(_git(path, "commit", "-q", "-m", "scratch").returncode, 0)
            commit = _git(source, "rev-parse", "HEAD").stdout.decode().strip()
            # The decoy repository does not contain the scratch commit, so a leaked GIT_DIR cannot find it.
            self.assertNotEqual(_git(sentinel, "cat-file", "-e", commit + "^{commit}").returncode, 0)

            def tree():
                return {str(p.relative_to(sentinel)): p.read_bytes() for p in sorted(sentinel.rglob("*"))
                        if p.is_file()}

            before = tree()
            # The complete snapshot includes reflogs; prove the fixture really has one so it cannot go unnoticed.
            self.assertIn(".git/logs/HEAD", before)
            overrides = {"GIT_DIR": str(sentinel / ".git"), "GIT_WORK_TREE": str(sentinel),
                         "GIT_COMMON_DIR": str(sentinel / ".git"), "GIT_INDEX_FILE": str(sentinel / ".git/index"),
                         "GIT_OBJECT_DIRECTORY": str(sentinel / ".git/objects"),
                         "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.bare", "GIT_CONFIG_VALUE_0": "true"}
            with patch.dict(os.environ, overrides), tempfile.TemporaryDirectory() as destination:
                # The scrubbed child environment carries none of the ambient overrides.
                self.assertFalse(set(overrides) & set(clean_git_env()))
                # Positive: the real exporter returns the scratch commit's content despite hostile overrides.
                core = export_core(commit, destination, root=source)
                self.assertEqual(core, Path(destination))
                self.assertEqual((Path(destination) / "forge/route.py").read_bytes(), b"print('frozen')\n")
                self.assertFalse((Path(destination) / "forge/tests").exists())
                # Genuinely unavailable history: an absent object, or a directory that is not a checkout.
                self.assertIsNone(export_core("0" * 40, destination, root=source))
                self.assertIsNone(export_core(commit, destination, root=plain))
                # Operational failure is loud: this commit exists but has no path to archive.
                (source / "other.txt").write_bytes(b"x")
                self.assertEqual(_git(source, "add", "other.txt").returncode, 0)
                self.assertEqual(_git(source, "rm", "-rq", "forge").returncode, 0)
                self.assertEqual(_git(source, "commit", "-q", "-m", "no forge").returncode, 0)
                empty = _git(source, "rev-parse", "HEAD").stdout.decode().strip()
                with self.assertRaisesRegex(FrozenHistoryError, "git archive failed"):
                    export_core(empty, destination, root=source)
            self.assertEqual(tree(), before)

    def test_host_usage_frozen_history_tests_run_under_ambient_git_overrides(self):
        """History-available control: both legacy-reader tests must execute (0 skipped) under hostile overrides.

        On a shallow/depth-1 checkout the immutable a720936 object is genuinely absent; that is reported as an
        explicit skip and is never counted as tested acceptance of the frozen-history replay.
        """
        with tempfile.TemporaryDirectory() as scratch:
            if export_core(FROZEN_CORE_COMMIT, scratch) is None:
                self.skipTest(f"frozen Core {FROZEN_CORE_COMMIT} is absent from this (shallow?) checkout")
            sentinel = Path(scratch).resolve() / "sentinel"
            sentinel.mkdir()
            self.assertEqual(_git(sentinel, "init", "-q").returncode, 0)
            before = {str(p): p.read_bytes() for p in sorted(sentinel.rglob("*")) if p.is_file()}
            overrides = {"GIT_DIR": str(sentinel / ".git"), "GIT_WORK_TREE": str(sentinel),
                         "GIT_COMMON_DIR": str(sentinel / ".git"), "GIT_INDEX_FILE": str(sentinel / ".git/index"),
                         "GIT_OBJECT_DIRECTORY": str(sentinel / ".git/objects"),
                         "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.bare", "GIT_CONFIG_VALUE_0": "true"}
            stream = io.StringIO()
            with patch.dict(os.environ, overrides):
                result = unittest.TextTestRunner(stream=stream).run(unittest.TestSuite(
                    type(self)(name) for name in ("test_host_usage_old_note_free_artifact_remains_usable",
                                                  "test_host_usage_replay_uses_frozen_record")))
            self.assertEqual((result.testsRun, len(result.skipped), len(result.failures), len(result.errors)),
                             (2, 0, 0, 0), stream.getvalue())
            self.assertEqual({str(p): p.read_bytes() for p in sorted(sentinel.rglob("*")) if p.is_file()}, before)


if __name__ == "__main__":
    unittest.main()
