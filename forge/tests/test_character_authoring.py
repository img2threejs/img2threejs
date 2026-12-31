"""The built-in character path: the command the checklist prints works, and a pose means what the contract says."""

from __future__ import annotations

import json
import re
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
for _path in ("forge/_shared", "forge/stage2_spec", "forge/stage3_build"):
    sys.path.insert(0, str(ROOT / _path))

import workflow_state  # noqa: E402
from generate_threejs_factory import generate  # noqa: E402
from new_sculpt_spec import make_pre_spec_assessment  # noqa: E402

STOCK_ROW = (
    'python3 forge/stage2_spec/new_sculpt_spec.py "<name>" --image {reference} --assessment assessment.json'
    " --augmentation spec-augmentation.json --domain character --out object-sculpt-spec.json"
)
CONTRACT = ROOT / "grimoire/character/reconstruction.md"


def state_at_authoring(profile: str = "character") -> dict:
    state = workflow_state.new_state("person.png", profile=profile)
    setup = [row["id"] for row in state["checklist"] if row["scope"] == "setup"]
    workflow_state.mark_steps(state, setup[:setup.index("spec-authoring")], status="done", evidence=["setup.json"])
    return state


def authoring_row(state: dict) -> dict:
    return next(row for row in state["checklist"] if row["id"] == "spec-authoring")


class Authoring(unittest.TestCase):
    def setUp(self) -> None:
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.work = Path(scratch.name)
        self.anatomy: dict = {}

    def author(self, command: str) -> subprocess.CompletedProcess:
        assessment = make_pre_spec_assessment("Person")
        assessment["anatomy"].update(self.anatomy)
        (self.work / "assessment.json").write_text(json.dumps({"preSpecAssessment": assessment}), encoding="utf-8")
        argv = shlex.split(command.replace("<name>", "Person"))
        self.assertEqual(argv[0], "python3")
        return subprocess.run([sys.executable, "-B", str(ROOT / argv[1]), *argv[2:]], cwd=self.work,
                              text=True, capture_output=True, timeout=60)

    def author_character(self) -> tuple[dict, str]:
        result = self.author('python3 forge/stage2_spec/new_sculpt_spec.py "<name>" --assessment assessment.json'
                             " --character --out spec.json --force")
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads((self.work / "spec.json").read_text(encoding="utf-8")), result.stderr


class PrintedCommand(Authoring):
    def test_the_command_printed_for_a_character_builds_the_whole_figure(self) -> None:
        command = workflow_state.status_payload(state_at_authoring())["nextCommand"]
        result = self.author(command)
        self.assertEqual(result.returncode, 0, f"{command}\n{result.stderr}")
        spec = json.loads((self.work / "object-sculpt-spec.json").read_text(encoding="utf-8"))
        ids = {component["id"] for component in spec["componentTree"]}
        self.assertLessEqual({"head", "chest", "pelvis", "hand-l", "hand-r", "foot-l", "foot-r"}, ids)
        self.assertEqual(spec["pipelineRouting"]["track"], "character-v1.5")
        self.assertEqual(len(spec["rig"]["bones"]), 49)

    def test_a_run_saved_at_authoring_gets_the_working_command_without_a_write(self) -> None:
        state = state_at_authoring()
        authoring_row(state)["command"] = STOCK_ROW
        saved = json.dumps(state)
        self.assertIn(" --character ", workflow_state.status_payload(state)["nextCommand"])
        self.assertEqual(json.dumps(state), saved)

    def test_a_new_character_state_keeps_its_stock_row(self) -> None:
        """Negative control: state files are unchanged until the run reaches authoring."""
        self.assertEqual(authoring_row(workflow_state.new_state("person.png", profile="character"))["command"],
                         STOCK_ROW)

    def test_a_custom_row_and_a_routed_child_keep_their_command(self) -> None:
        custom = STOCK_ROW.replace("spec-augmentation.json", "mine.json")
        for label, command, fields in (("custom", custom, {}), ("routed", STOCK_ROW, {"routeDecision": {}})):
            with self.subTest(label=label):
                state = state_at_authoring()
                authoring_row(state)["command"] = command
                state.update(fields)
                self.assertEqual(workflow_state._format_command(state, authoring_row(state)),
                                 command.format(reference="person.png"))

    def test_a_plugin_that_takes_over_character_still_supplies_its_augmentation(self) -> None:
        with mock.patch.object(workflow_state, "base_template_flag", return_value=None, create=True):
            command = workflow_state.status_payload(state_at_authoring())["nextCommand"]
        self.assertEqual(command, STOCK_ROW.format(reference="person.png"))


class Pose(Authoring):
    def test_a_pose_in_the_documented_degrees_reaches_the_factory_as_that_angle(self) -> None:
        self.assertIn("(degrees, relative to rest pose)", CONTRACT.read_text(encoding="utf-8"))
        self.anatomy = {"pose": {"type": "casual", "jointAngles": {
            "leftShoulder": [0, 0, 15], "rightElbow": [-30, 0, 0], "neck": [0, 0, 0]}}}
        spec, _ = self.author_character()
        source = generate(spec, "blockout")
        for bone, angle in (("upper_arm_l", (0.0, 0.0, 0.261799)), ("forearm_r", (-0.523599, 0.0, 0.0))):
            with self.subTest(bone=bone):
                match = re.search(rf"bone_{bone}\.rotation\.set\(([^)]*)\)", source)
                self.assertIsNotNone(match)
                self.assertEqual(tuple(float(v) for v in match[1].split(",")), angle)
        self.assertNotIn("bone_neck.rotation.set(", source)

    def test_angles_that_look_like_radians_are_reported(self) -> None:
        self.anatomy = {"pose": {"jointAngles": {"leftShoulder": [0.05, 0, -0.2]}}}
        self.assertIn("jointAngles are degrees and the largest is 0.2", self.author_character()[1])
        self.anatomy = {"pose": {"jointAngles": {"leftShoulder": [0, 0, -12]}}}
        self.assertNotIn("jointAngles", self.author_character()[1])


class Template(Authoring):
    def test_torso_is_the_trunk_alone_in_the_contract_and_in_the_figure(self) -> None:
        text = CONTRACT.read_text(encoding="utf-8")
        self.assertIn("`torso`: shoulder line to hip line in HU, without the head and neck", text)
        self.anatomy = {"proportions": {"torso": 2.6, "legs": 3.6}}
        spec, _ = self.author_character()
        height = {component["id"]: component["dimensions"]["height"] for component in spec["componentTree"]}
        head_unit = height["head"] / 1.12
        self.assertAlmostEqual((height["abdomen"] + height["chest"]) / head_unit, 2.6, places=6)

    def test_starting_from_the_template_says_it_is_not_the_image(self) -> None:
        _, notes = self.author_character()
        self.assertIn("not a reading of the image: default proportions", notes)
        self.assertIn("animal or mascot", notes)
        self.anatomy = {"proportions": {"torso": 2.6, "legs": 3.6}}
        self.assertIn("not a reading of the image: sized by torso, legs.", self.author_character()[1])

    def test_an_object_gets_no_character_note(self) -> None:
        result = self.author('python3 forge/stage2_spec/new_sculpt_spec.py "<name>" --assessment assessment.json'
                             " --out object.json")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("note:", result.stderr)


class ViewerGuidance(unittest.TestCase):
    def test_the_capture_rules_give_the_user_back_a_page_that_turns(self) -> None:
        text = (ROOT / "grimoire/feedback/render_capture.md").read_text(encoding="utf-8")
        rules = text.split("viewer must be deterministic:", 1)[1].split("**Implementation pattern:**", 1)[0]
        self.assertIn("controls.enabled = false", rules)
        self.assertIn("controls.enabled = true", rules)
        self.assertIn("file://", rules)


if __name__ == "__main__":
    unittest.main()
