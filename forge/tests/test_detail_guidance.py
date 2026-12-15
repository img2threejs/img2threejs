#!/usr/bin/env python3
"""Guard discovery and copyability of the procedural detail authoring guidance."""

from __future__ import annotations

import ast
import json
import math
import os
import re
import shlex
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "forge" / "stage2_spec"))
sys.path.insert(0, str(ROOT / "scripts" / "ci"))
from detail_shapes import radial_grip, shoulder_plate, stepped_sleeve  # noqa: E402
from mdcommon import visible_text  # noqa: E402

SKILL = ROOT / "SKILL.md"
BUILD = ROOT / "grimoire" / "build"
GUIDE = BUILD / "detail_construction.md"
PATTERNS = BUILD / "geometry_patterns.md"
STUDIES = BUILD / "studies" / "README.md"
SOFT_FORMS = BUILD / "implicit_sdf_modeling.md"
PYTHON_FENCE = re.compile(r"^```python\n(.*?)^```$", re.MULTILINE | re.DOTALL)
SH_FENCE = re.compile(r"^```sh\n(.*?)^```$", re.MULTILINE | re.DOTALL)
CONSTRUCTORS = ("stepped_sleeve", "shoulder_plate", "radial_grip")


def start_section() -> str:
    """The README's `Try it with one photo` section as a reader sees it (no fenced, commented or inline-code text).

    It must be the first visible H2, ahead of `What it does`.
    """
    text = visible_text((ROOT / "README.md").read_text(encoding="utf-8"))
    headings = re.findall(r"^## (.+)$", text, re.MULTILINE)
    if headings[:2] != ["Try it with one photo", "What it does"]:
        raise AssertionError(f"README must open with the Try it section, then What it does; found {headings[:2]}")
    return re.search(r"^## Try it with one photo\n(.*?)(?=^## )", text, re.MULTILINE | re.DOTALL)[1]


class DetailGuidanceTest(unittest.TestCase):
    def assert_links_to(self, source: Path, text: str, target: Path) -> None:
        links = re.findall(r"\[[^\]\n]+\]\(([^\s)#]+)(?:#[^\s)]+)?\)", text)
        self.assertIn(target, [(source.parent / link).resolve() for link in links])
        self.assertTrue(target.is_file(), f"Missing linked guidance: {target.relative_to(ROOT)}")

    def test_explicit_procedural_prompt_overrides_generator_only_for_new_generic_work(self) -> None:
        entry = SKILL.read_text(encoding="utf-8").split("\n## When To Use\n", 1)[0]
        # A flag in the state command's list of options would not resolve the user's prompt.
        directive = next((p for p in entry.split("\n\n") if "`--profile procedural-generic`" in p), "")
        self.assertTrue(directive, "State the explicit opt-out at the skill entry, before setup")
        for term in ("new", "standalone generic", "procedural", "editable code", "no mesh providers",
                     "configured", "Tripo", "Hyper3D", "Meshy", "cloud", "GLB", "Jev",
                     "explicit profiles", "domains", "pending children", "stops"):
            with self.subTest(term=term):
                self.assertIn(term, " ".join(directive.split()))

    def test_construction_is_discoverable_before_authoring_and_from_the_gallery(self) -> None:
        text = SKILL.read_text(encoding="utf-8")
        inventory = text.split("2b. **Detail inventory**", 1)[1].split("\n2c.", 1)[0]
        self.assert_links_to(SKILL, inventory, GUIDE)
        self.assert_links_to(PATTERNS, PATTERNS.read_text(encoding="utf-8"), GUIDE)
        self.assert_links_to(GUIDE, GUIDE.read_text(encoding="utf-8"), PATTERNS)
        self.assert_links_to(ROOT / "README.md", start_section(), GUIDE)

    def test_copyable_example_uses_all_three_constructors_with_a_repeat_budget(self) -> None:
        self.assertTrue(GUIDE.is_file(), "Supply the copyable authoring example in the detail guide")
        text = GUIDE.read_text(encoding="utf-8")
        self.assertRegex(text, r"PYTHONPATH=[^`\n]*forge/stage2_spec[^`\n]* python3 -B\b")
        block = PYTHON_FENCE.search(text)
        self.assertIsNotNone(block, "Troubleshooting prose is not a copyable Python example")
        tree = ast.parse(block[1])
        imports = {
            name.name for node in tree.body
            if isinstance(node, ast.ImportFrom) and node.module == "detail_shapes" and node.level == 0
            for name in node.names
        }
        for constructor, keywords in {
            "stepped_sleeve": {"y0", "bands", "bore", "chamfer"},
            "shoulder_plate": {"corners", "radii", "depth", "holes"},
            "radial_grip": {"id", "parent", "material", "level", "count", "pitch_radius", "radial_depth",
                            "axial_length", "tangential_width", "phase_deg", "box_segments", "max_triangles"},
        }.items():
            with self.subTest(constructor=constructor):
                self.assertIn(constructor, imports)
                call = next((node for node in ast.walk(tree) if isinstance(node, ast.Call)
                             and isinstance(node.func, ast.Name) and node.func.id == constructor), None)
                self.assertIsNotNone(call, f"Call {constructor} rather than only naming it")
                self.assertLessEqual(keywords, {kw.arg for kw in call.keywords})

    def example_arguments(self) -> dict[str, dict[str, Any]]:
        """Read the fenced example as data: one import, then three literal-keyword helper calls."""
        header, *statements = ast.parse(PYTHON_FENCE.search(GUIDE.read_text(encoding="utf-8"))[1]).body
        self.assertIsInstance(header, ast.ImportFrom)
        self.assertEqual((header.module, header.level), ("detail_shapes", 0))
        arguments: dict[str, dict[str, Any]] = {}
        for statement in statements:
            self.assertIsInstance(statement, ast.Assign)
            call = statement.value
            self.assertIsInstance(call, ast.Call)
            self.assertIsInstance(call.func, ast.Name)
            self.assertIn(call.func.id, CONSTRUCTORS)
            self.assertNotIn(call.func.id, arguments)
            self.assertEqual(call.args, [])
            arguments[call.func.id] = {kw.arg: ast.literal_eval(kw.value) for kw in call.keywords}
        self.assertEqual(set(arguments), set(CONSTRUCTORS))
        return arguments

    def test_copyable_example_builds_a_closed_section_apertures_and_a_budgeted_repeat(self) -> None:
        arguments = self.example_arguments()
        section, faceplate, ring = (arguments[name] for name in CONSTRUCTORS)
        sleeve = stepped_sleeve(**section)
        plate = shoulder_plate(**faceplate)
        grip = radial_grip(**ring)

        radii, heights = zip(*sleeve["points"])
        self.assertEqual(sleeve["points"][0], sleeve["points"][-1], "The lathe section must be closed")
        self.assertEqual(min(radii), section["bore"], "The bore must stay open")
        self.assertEqual(max(radii), max(radius for _, radius in section["bands"]))
        self.assertEqual(min(heights), section["y0"])
        self.assertEqual(max(heights), section["y0"] + sum(length for length, _ in section["bands"]))

        self.assertEqual(len(plate["holes"]), len(faceplate["holes"]))
        self.assertGreater(len(plate["holes"]), 0, "The example must show a real through-cut")
        for loop, (cx, cy, rx, ry) in zip(plate["holes"], faceplate["holes"]):
            xs, ys = zip(*loop)
            for measured, authored in zip((min(xs), max(xs), min(ys), max(ys)),
                                          (cx - rx, cx + rx, cy - ry, cy + ry)):
                self.assertAlmostEqual(measured, authored)

        self.assertEqual(grip["count"], ring["count"])
        depth, _, width = grip["instanceScale"]
        pitch = grip["placement"]["radius"] / 2
        self.assertLess(pitch - depth / 2, max(radii), "Grip boxes must seat into the crown")
        self.assertGreater(pitch + depth / 2, max(radii), "Grip boxes must stand proud of the crown")
        self.assertLess(math.hypot(pitch + depth / 2, width / 2), min(faceplate["holes"][0][2:]),
                        "The dial and its grip must clear the first aperture")
        triangles = ring["count"] * 12 * ring["box_segments"] ** 2
        self.assertLessEqual(triangles, ring["max_triangles"])
        with self.assertRaisesRegex(ValueError, "max_triangles"):
            radial_grip(**{**ring, "max_triangles": triangles - 1})

    def test_close_up_cues_in_the_object_trigger_the_guide_inside_the_inventory_step(self) -> None:
        text = SKILL.read_text(encoding="utf-8")
        inventory = text.split("2b. **Detail inventory**", 1)[1].split("\n2c.", 1)[0]
        before_mapping, mapping, _ = inventory.partition("Each detail MUST map")
        self.assertTrue(mapping, "Keep the existing mapping rule in the inventory step")
        self.assert_links_to(SKILL, before_mapping, GUIDE)
        reminder = " ".join(before_mapping.split())
        for cue in ("turned shoulder", "aperture", "parting gap", "changing bevel", "repeated grip",
                    "close-up", "editable procedural model"):
            with self.subTest(cue=cue):
                self.assertIn(cue, reminder)

    def test_runnable_studies_are_linked_and_name_their_real_controls(self) -> None:
        self.assert_links_to(ROOT / "README.md", start_section(), STUDIES)
        self.assert_links_to(GUIDE, GUIDE.read_text(encoding="utf-8"), STUDIES)
        studies = STUDIES.read_text(encoding="utf-8")
        self.assert_links_to(STUDIES, studies, GUIDE)
        self.assert_links_to(STUDIES, studies, SOFT_FORMS)
        shipped = "".join((STUDIES.parent / name).read_text(encoding="utf-8")
                          for name in ("index.html", "viewer.mjs"))
        for label in ("Move the key light", "Lift the cap", "Turn the tuner"):
            with self.subTest(label=label):
                self.assertIn(label, shipped)
                self.assertIn(label, studies)
        for name in ("--grip-count", "--flutes", "lens.mjs", "radio.mjs", "parallax"):
            with self.subTest(name=name):
                self.assertIn(name, studies)
        generated = {"lens-parts.mjs", "radio-parts.mjs", "lens-parts.next.mjs", "radio-parts.next.mjs"}
        for name in set(re.findall(r"`([A-Za-z][\w.-]*\.(?:mjs|py|html))`", studies)) - generated:
            with self.subTest(source=name):
                self.assertTrue((STUDIES.parent / name).is_file(), f"README names a missing source: {name}")

    def sh_blocks(self, containing: str) -> list[str]:
        found = [block for block in SH_FENCE.findall(STUDIES.read_text(encoding="utf-8")) if containing in block]
        self.assertEqual(len(found), 1, f"Expected exactly one shell block with {containing!r}")
        return found

    def run_sh(self, script: str, cwd: Path, **env: str) -> subprocess.CompletedProcess[str]:
        # A scrubbed environment, so only what the documentation tells the reader to set is available.
        base = {key: os.environ[key] for key in ("PATH", "HOME", "LANG") if key in os.environ}
        return subprocess.run(["sh", "-c", script], cwd=cwd, env={**base, **env}, text=True,
                              capture_output=True, timeout=60, check=False)

    def test_first_run_makes_a_private_copy_and_leaves_the_current_directory_alone(self) -> None:
        setup = self.sh_blocks("mktemp")[0]
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            project, here = root / "project", root / "here"
            three = project / "node_modules" / "three" / "build"
            three.mkdir(parents=True)
            (three / "three.module.js").write_text("export {};\n", encoding="utf-8")
            here.mkdir()
            env = {"IMG2THREEJS_ROOT": str(ROOT)}
            bad = self.run_sh(setup, here, **env, THREE_PROJECT=str(root / "missing"))
            self.assertNotEqual(bad.returncode, 0)
            self.assertEqual((bad.stdout, list(here.iterdir())), ("", []), "A bad path must create nothing")
            good = self.run_sh(setup, here, **env, THREE_PROJECT=str(project))
            self.assertEqual(good.returncode, 0, good.stderr)
            studio = Path(good.stdout.strip().rsplit(" ", 1)[1])
            self.addCleanup(shutil.rmtree, studio, True)
            self.assertEqual(list(here.iterdir()), [], "Nothing may be written where the reader started")
            self.assertNotEqual(studio.resolve(), ROOT)
            for name in ("index.html", "viewer.mjs", "lens-parts.mjs", "radio-parts.mjs"):
                self.assertTrue((studio / name).is_file(), name)
            self.assertEqual((studio / "node_modules" / "three").resolve(), (project / "node_modules" / "three").resolve())
            self.assertFalse(any(studio.glob("**/__pycache__")))

    def test_study_server_binds_loopback_and_serves_only_the_copy(self) -> None:
        command = shlex.split(self.sh_blocks("http.server")[0])
        self.assertEqual(command[command.index("--bind") + 1], "127.0.0.1")
        self.assertIn("studio", command[command.index("--directory") + 1], "Serve the copy, never the working directory")

    def test_documented_edits_regenerate_in_the_copy_and_roll_back_on_invalid_input(self) -> None:
        text = self.sh_blocks("--grip-count")[0]
        self.assertEqual(text, self.sh_blocks("--flutes")[0], "Keep both edits in one block")
        lens, radio = (command.strip() for command in text.split("\n\n"))
        self.assertEqual(re.findall(r"--grip-count (\d+)\b", lens), ["72"])
        self.assertEqual(re.findall(r"--flutes (\d+)\b", radio), ["28"])
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            studio, here = root / "studio", root / "here"
            shutil.copytree(STUDIES.parent, studio)
            here.mkdir()
            earlier = "export default {earlier:true};\n"
            for name in ("lens-parts.mjs", "radio-parts.mjs"):
                (studio / name).write_text(earlier, encoding="utf-8")
            env = {"IMG2THREEJS_ROOT": str(ROOT)}
            for command, name in ((lens, "lens-parts.mjs"), (radio, "radio-parts.mjs")):
                with self.subTest(name=name):
                    invalid = re.sub(r"(--(?:grip-count|flutes)) \d+", r"\1 N", command)
                    self.assertNotEqual(invalid, command)
                    for failing, extra in ((invalid, {"studio": str(studio)}), (command, {})):
                        result = self.run_sh(failing, here, **env, **extra)
                        self.assertNotEqual(result.returncode, 0)
                        self.assertEqual((studio / name).read_text(encoding="utf-8"), earlier,
                                         "A failed run must leave the earlier module intact")
                        self.assertEqual(list(here.iterdir()), [], "A failed run must not write outside the copy")
            result = self.run_sh(text.replace("\n\n", "\n"), here, **env, studio=str(studio))
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(list(here.iterdir()), [])
            def parts(name: str) -> dict[str, Any]:
                return json.loads((studio / name).read_text(encoding="utf-8").removeprefix("export default ")[:-2])
            self.assertEqual(parts("lens-parts.mjs")["repeats"]["zoomRibs"]["count"], 72)
            self.assertEqual(parts("radio-parts.mjs")["tuner"]["flutes"]["count"], 28)

    def test_studies_teach_the_viewer_states_that_exist(self) -> None:
        studies = STUDIES.read_text(encoding="utf-8")
        index = (STUDIES.parent / "index.html").read_text(encoding="utf-8")
        viewer = (STUDIES.parent / "viewer.mjs").read_text(encoding="utf-8")
        for label in ("Optics", "Clay"):
            with self.subTest(label=label):
                self.assertIn(label, index)
                self.assertIn(label, studies)
        self.assertRegex(viewer, r"studies\s*=\s*\{[^;]*radio:[^;]*inspect:\s*\{\s*label:\s*'Grille'")
        self.assertIn("Grille", studies)
        self.assertIn("setClay", re.search(r"__IMG2THREEJS_VIEWER__\s*=\s*\{.*?\};", viewer, re.DOTALL)[0])
        self.assertIn("setClay", studies)
        views = set(re.findall(r"'(\w+)'", re.search(r"isView = name => \[([^\]]*)\]", viewer)[1]))
        views |= set(re.findall(r"(\w+):\s*\d+", re.search(r"orbits = \{([^}]*)\}", viewer)[1]))
        links = re.findall(r"\?((?:model|view|clean)=[\w=&]+)", studies)
        self.assertTrue(links, "Show the query links the viewer accepts")
        for query in links:
            with self.subTest(query=query):
                pairs = dict(pair.split("=") for pair in query.split("&"))
                self.assertLessEqual(set(pairs), {"model", "view", "clean"})
                self.assertIn(pairs.get("model", "lens"), {"lens", "radio"})
                self.assertIn(pairs.get("view", "fixed"), views)
        self.assertIn("model=radio&view=inspect", studies)

    def test_filled_opening_guidance_has_a_checked_worked_example(self) -> None:
        text = GUIDE.read_text(encoding="utf-8")
        section = next((part for part in re.split(r"^## ", text, flags=re.MULTILINE)
                        if part.lower().startswith(("when a real opening", "a real opening"))), "")
        self.assertTrue(section, "Explain how a real opening can look filled, with its own heading")
        for term in ("straight-on", "oblique", "grazing", "backing", "radius", "diameter", "ordered", "ink"):
            with self.subTest(term=term):
                self.assertIn(term, section)
        radius, depth = (float(re.search(rf"\b{name} = ([\d.]+)", section)[1]) for name in ("r", "d"))
        cases = re.findall(r"(\d+)°\s*(?:→|->)\s*([\d.]+)", section)
        self.assertGreaterEqual(len(cases), 2, "List at least two tilt angles with their clear widths")
        for degrees, stated in cases:
            slope = math.tan(math.radians(float(degrees)))
            # Independent of the closed form: slide a ray across the entry face and test both bore ends.
            clear = [x / 1000 for x in range(-4000, 4001)
                     if abs(x / 1000) <= radius and abs(x / 1000 + depth * slope) <= radius]
            measured = (max(clear) - min(clear)) if clear else 0.0
            with self.subTest(degrees=degrees):
                self.assertAlmostEqual(float(stated), measured, delta=0.01)

    def guide_section(self, heading: str) -> str:
        text = GUIDE.read_text(encoding="utf-8")
        section = next((part for part in re.split(r"^## ", text, flags=re.MULTILINE)
                        if part.startswith(heading)), "")
        self.assertTrue(section, f"Keep the guide section {heading!r}")
        return " ".join(section.split())

    def test_setup_stops_are_taught_before_the_first_step(self) -> None:
        intro = " ".join(GUIDE.read_text(encoding="utf-8").split("\n## ", 1)[0].split())
        for term in ("read-only", ".cache/spec-search/", "writable copy", "same commit", "permission",
                     "same reference, project, profile", "never edit the original", "selectors",
                     "admission", "foreground coverage", "original image", "admissible",
                     "manual trace never overrules"):
            with self.subTest(term=term):
                self.assertIn(term, intro)

    def test_timer_dimensions_are_radii_in_declared_units_near_their_pivot(self) -> None:
        step = self.guide_section("Design the sections")
        for term in ("declared spec units", "guessed", "not a measured"):
            with self.subTest(term=term):
                self.assertIn(term, step)
        timer = self.guide_section("Author a kitchen timer")
        stated = re.search(r"inner \*\*radius\*\*[^.]*?diameter of ([\d.]+) gives `bore=([\d.]+)`", timer)
        self.assertIsNotNone(stated, "Say that bore is the inner radius, with a diameter worked through")
        diameter, bore = map(float, stated.groups())
        self.assertEqual(diameter, 2 * bore)
        self.assertEqual(bore, self.example_arguments()["stepped_sleeve"]["bore"])
        for term in ("its own pivot", "placement transform", "emitted"):
            with self.subTest(term=term):
                self.assertIn(term, timer)
        far = re.search(r"at ([\d,]+) units from the origin float32 steps are ([\d.]+)", timer)
        self.assertIsNotNone(far, "Show how coarse float32 is far from the origin")
        offset, step_size = float(far[1].replace(",", "")), float(far[2])
        single = struct.unpack("<I", struct.pack("<f", offset))[0]
        spacing = struct.unpack("<f", struct.pack("<I", single + 1))[0] - struct.unpack("<f", struct.pack("<I", single))[0]
        self.assertAlmostEqual(step_size, spacing, delta=0.00005)
        chamfer = self.example_arguments()["stepped_sleeve"]["chamfer"]
        self.assertGreater(spacing, chamfer / 100, "The example offset must visibly distort the chamfer")

    def test_faceted_bore_clearance_is_checked_against_the_sleeve_ring(self) -> None:
        timer = self.guide_section("Author a kitchen timer")
        self.assertIn("`2*bore*cos(pi/n)`", timer, "State the centered-gauge limit of an n-sided bore")
        for term in ("vertices", "emitted assembly", "seats", "offsets", "motion", "blindly",
                     "physical fit", "float rounding", "not for arbitrary holes, bevels or scale"):
            with self.subTest(term=term):
                self.assertIn(term, timer)
        section = self.example_arguments()["stepped_sleeve"]

        def gauge_diameter(bore: float, segments: int) -> float:
            # Revolve the sleeve's own narrowest points as a lathe does, then take the nearest
            # midpoint of each adjacent vertex pair: the widest centered circle that clears every flat.
            ring = stepped_sleeve(**{**section, "bore": bore, "segments": segments})
            inner = min(radius for radius, _ in ring["points"])
            angles = [2 * math.pi * i / ring["segments"] for i in range(ring["segments"] + 1)]
            vertices = [(inner * math.sin(a), inner * math.cos(a)) for a in angles]
            return 2 * min(math.hypot((ax + bx) / 2, (az + bz) / 2)
                           for (ax, az), (bx, bz) in zip(vertices, vertices[1:]))

        cases = re.findall(r"(\d+) segments (?:→|->) (\d+(?:\.\d+)?)", timer)
        self.assertEqual({int(n) for n, _ in cases}, {12, 64}, "Work 12 versus 64 segments")
        for segments, stated in cases:
            measured = gauge_diameter(section["bore"], int(segments))
            with self.subTest(segments=segments):
                self.assertAlmostEqual(float(stated), measured, delta=0.005)
                self.assertLess(measured, 2 * section["bore"], "Facets clear less than the nominal diameter")
        fix = re.search(r"needs `bore` of about (\d+(?:\.\d+)?) at 64 segments", timer)
        self.assertIsNotNone(fix, "Size the bore for the gauge rather than enlarging it blindly")
        self.assertGreaterEqual(gauge_diameter(float(fix[1]), 64), 2 * section["bore"])
        self.assertLess(float(fix[1]) - section["bore"], 0.02, "Enlarge by the facet loss, not a guess")

    def test_one_view_repairs_use_a_local_section_another_view_a_crop_and_relight(self) -> None:
        sections = self.guide_section("Design the sections")
        volume = sections.split("2. **Build the simplest section", 1)[1].split("3. **Join", 1)[0]
        for term in ("thin panels", "local datum", "section loops", "sag", "fold", "seam", "contact",
                     "not an empty sheet", "flat object", "material response", "repeated ripple"):
            with self.subTest(term=term):
                self.assertIn(term, volume)
        stations = re.search(r"local y = ([\d.]+), ([\d.]+) and ([\d.]+)", volume)
        self.assertIsNotNone(stations, "Give the section loops concrete local coordinates")
        heights = [float(h) for h in stations.groups()]
        self.assertEqual(heights, sorted(set(heights)))
        join = sections.split("3. **Join", 1)[1].split("4. **Finish", 1)[0]
        for term in ("locked view", "second view", "gap", "shell frame", "rear support", "inference"):
            with self.subTest(term=term):
                self.assertIn(term, join)
        finish = self.guide_section("Build the finish")
        for term in ("fine feature", "same display scale", "relief", "reflectance", "stamped",
                     "high contrast", "revert", "locked-view projection", "verified connection"):
            with self.subTest(term=term):
                self.assertIn(term, finish)

    def test_eos_m6_mention_links_optional_pinned_provenance(self) -> None:
        paragraph = next((p for p in GUIDE.read_text(encoding="utf-8").split("\n\n") if "EOS M6" in p), "")
        link = re.search(r"\]\((https://github\.com/img2threejs/img2threejs-showcase/blob/([0-9a-f]+)"
                         r"/src/eos-m6-lens-studio/README\.md)\)", paragraph)
        self.assertIsNotNone(link, "Link the EOS M6 mention to its public source at a fixed commit")
        self.assertEqual(len(link[2]), 40, "Pin the provenance link to a full commit")
        flat = " ".join(paragraph.split())
        for term in ("optional", "never need", "network", "one image alone"):
            with self.subTest(term=term):
                self.assertIn(term, flat)

    def test_comparison_handles_an_unreliable_mask_and_ranks_anchors(self) -> None:
        finish = self.guide_section("Build the finish")
        compare = next((item for item in finish.split(" - ") if item.startswith("Save and reopen")), "")
        self.assertTrue(compare, "Keep the existing comparison step")
        for term in ("whole-frame", "low confidence", "never a pass", "original image", "failed official",
                     "fixed pixel coordinates", "opening or part edge", "before tuning geometry or materials",
                     "diagnosis only", "disproved", "another view"):
            with self.subTest(term=term):
                self.assertIn(term, compare.lower())
        example = re.search(r"x=(\d+)[^.]*?x=(\d+)", compare)
        self.assertIsNotNone(example, "Work one fixed-coordinate example")
        self.assertNotEqual(example[1], example[2])
        revise = " ".join(GUIDE.read_text(encoding="utf-8").split("\n## Native choices", 1)[0]
                          .split("4. **Finish by light", 1)[1].split())
        for term in ("named edge anchors", "worst visible discrepancy", "apertures", "boundaries",
                     "one correction", "same fixed camera"):
            with self.subTest(term=term):
                self.assertIn(term, revise)

    def test_generic_augmentation_workaround_is_exact_and_produces_a_spec(self) -> None:
        section = self.guide_section("If the generic spec-authoring command stops")
        flags = re.search(r"`(--augmentation \S+ --domain generic)`", section)
        self.assertIsNotNone(flags, "Quote the two flags the workaround removes")
        self.assertIn("run the same command without those two flags", section)
        for term in ("exactly that error", "already omits them, run it as printed", "any other domain",
                     "any other failure", "Strict validation still applies"):
            with self.subTest(term=term):
                self.assertIn(term, section)
        with tempfile.TemporaryDirectory() as scratch:
            root = Path(scratch)
            env = {**{key: os.environ[key] for key in ("PATH", "LANG") if key in os.environ}, "HOME": scratch}
            printer = ("import sys; sys.path.insert(0, sys.argv[1]); from workflow_state import new_state; "
                       "print(next(s['command'] for s in new_state('ref.png', profile='procedural-generic')"
                       "['checklist'] if s['id'] == 'spec-authoring'))")
            printed = subprocess.run([sys.executable, "-B", "-c", printer, str(ROOT / "forge" / "_shared")],
                                     cwd=root, env=env, text=True, capture_output=True, timeout=60, check=True)
            command = printed.stdout.strip().replace("<name>", "Timer")
            (root / "assessment.json").write_text(
                json.dumps({"preSpecAssessment": {"objectClass": {"primaryDomain": "object"}}}), encoding="utf-8")

            def run(line: str) -> subprocess.CompletedProcess[str]:
                argv = shlex.split(line)
                self.assertEqual(argv[:2], ["python3", "forge/stage2_spec/new_sculpt_spec.py"])
                return subprocess.run([sys.executable, "-B", str(ROOT / argv[1]), *argv[2:]], cwd=root,
                                      env=env, text=True, capture_output=True, timeout=60, check=False)

            spec = root / "object-sculpt-spec.json"
            if flags[1] in command:
                stopped = run(command)
                self.assertNotEqual(stopped.returncode, 0)
                self.assertIn("does not exist", stopped.stderr)
                self.assertFalse(spec.exists(), "The stop writes no spec")
                command = command.replace(" " + flags[1], "")
            self.assertNotIn("--augmentation", command)
            result = run(command)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIsInstance(json.loads(spec.read_text(encoding="utf-8")), dict)

    def test_optics_row_separates_dragging_from_choosing_a_view(self) -> None:
        studies = STUDIES.read_text(encoding="utf-8")
        row = next((line for line in studies.splitlines() if line.startswith("| Optics")), "")
        for term in ("Drag", "stays lifted", "note", "named view", "returns", "unless you moved it yourself"):
            with self.subTest(term=term):
                self.assertIn(term, row)
        viewer = (STUDIES.parent / "viewer.mjs").read_text(encoding="utf-8")
        drag = re.search(r"controls\.addEventListener\('change', \(\) => \{(.*?)\n\}\);", viewer, re.DOTALL)
        self.assertIsNotNone(drag)
        self.assertNotIn("presetDetail", drag[1], "Dragging must leave the preset's detail in place")
        self.assertIn("presetDetail()", re.search(r"function setView\(name\) \{(.*?)\n\}", viewer, re.DOTALL)[1])


class StartSectionTest(unittest.TestCase):
    """The start section is what a reader sees: fenced examples, comments and inline code do not count."""

    LINKS = "[guide](grimoire/build/detail_construction.md) [studies](grimoire/build/studies/README.md)"

    def section(self, readme: str) -> str:
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "README.md").write_text(readme, encoding="utf-8")
            with mock.patch.object(sys.modules[__name__], "ROOT", Path(tmp)):
                return start_section()

    def test_headings_only_in_fenced_examples_or_comments_are_rejected(self) -> None:
        headings = "## Try it with one photo\n\n## What it does\n"
        for name, readme in {
            "closed backtick fence": f"```md\n{headings}```\n",
            "unclosed backtick fence": f"```md\n{headings}",
            "closed tilde fence": f"~~~md\n{headings}~~~\n",
            "unclosed tilde fence": f"~~~md\n{headings}",
            "comment": f"<!--\n{headings}-->\n",
            "unclosed comment": f"<!--\n{headings}",
        }.items():
            with self.subTest(case=name), self.assertRaises(AssertionError):
                self.section(readme)

    def test_links_only_in_fences_comments_or_inline_code_do_not_count(self) -> None:
        hidden = f"```md\n{self.LINKS}\n```\n<!-- {self.LINKS}\n-->\n`{self.LINKS}`\n"
        section = self.section(f"## Try it with one photo\n{hidden}\n## What it does\n")
        self.assertNotIn("](", section)

    def test_visible_headings_and_links_still_count(self) -> None:
        readme = (f"<!-- ## Try it with one photo -->\n```md\n## What it does\n```\n"
                  f"## Try it with one photo\n\nTwo `code` spans: {self.LINKS}\n\n## What it does\n\ntext\n")
        self.assertEqual(re.findall(r"\]\(([^)]+)\)", self.section(readme)),
                         ["grimoire/build/detail_construction.md", "grimoire/build/studies/README.md"])


if __name__ == "__main__":
    unittest.main()
