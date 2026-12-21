"""Strict CLI blockout and separate low-level Three.js emitter geometry probes."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from math import pi
from pathlib import Path
from typing import Any

from forge.stage2_spec.detail_shapes import radial_grip, shoulder_plate, stepped_sleeve

if __package__:
    from .showcase_test_support import showcase_root
    from .test_detail_methods import section_witness
else:
    from showcase_test_support import showcase_root
    from test_detail_methods import section_witness

FORGE = Path(__file__).resolve().parents[1]
EMITTER = FORGE / "stage3_build" / "generate_threejs_factory.py"


def grip(parent: str) -> dict[str, Any]:
    # The fixture's 6000-triangle target selects the factory's one-segment box tier.
    return radial_grip(
        id="grip", parent=parent, material="rubber", level="micro", count=9,
        pitch_radius=2.3, radial_depth=0.4, axial_length=0.57, tangential_width=0.63,
        phase_deg=23, box_segments=1, max_triangles=108,
    )


def fixture_spec(bore: float) -> dict[str, Any]:
    """Original stepped gauge with an offset mounting cheek. No completed reviews."""
    passes = ["blockout", "structural-pass", "form-refinement", "material-pass"]
    features = [
        ("stepped-tube", "Stepped sleeve", "sleeve", "blockout", "See both annular lips and through the bore."),
        ("offset-opening", "Offset opening", "plate", "blockout", "Keep the oval open through the cheek."),
        ("finger-grip", "Finger grip", "sleeve", "form-refinement", "Keep open valleys between rubber teeth."),
    ]
    recipe = {
        "dominantAlbedo": "rgba(130, 123, 104, 1)", "secondaryAlbedo": "rgba(158, 150, 130, 1)",
        "materialClass": "metal", "materialClassConfidence": 1,
    }
    return {
        "schemaVersion": "2.1", "targetName": "Stepped Gauge", "suitability": "pass",
        "coordinateFrame": {"up": "+Y", "front": "+Z", "scaleReference": "3-unit axial sleeve length"},
        "silhouette": {"boundingShape": "Two annular diameters beside a rounded asymmetric cheek"},
        "proceduralStrategy": ["Turn the sleeve section about +Y; extrude the cheek along +Z."],
        "preSpecAssessment": {
            "objectClass": {"primaryType": "mechanical gauge", "formLanguage": ["turned and machined"],
                            "structureKind": ["stepped sleeve and side plate"], "motionPotential": ["fixed fixture"],
                            "materialFamilies": ["metal", "rubber"]},
            "complexity": {"tier": "simple", "scores": {"form": 1},
                           "estimatedCounts": {"macroComponents": 2, "repetitionSystems": 1},
                           "reasoning": ["Two machined solids and one radial repeat."]},
            "specDepthDecision": {"requiredDepth": "simple", "minimumComponentLevels": ["macro", "micro"],
                                  "needsRepetitionSystems": True},
            "unknownsToResolveBeforeImplementation": [],
        },
        "qualityContract": {
            "qualityBar": "machined form", "definitionOfDone": [row[4] for row in features],
            "minimumSpecDepth": {"macroComponents": 2, "repetitionSystems": 1, "materialLayers": 2},
            "featureGroups": [
                {"id": key, "name": name, "required": True, "qualityCriteria": [criterion]}
                for key, name, _, _, criterion in features
            ],
            "visualDeltaChecks": ["Inspect both lips and cheek reveals from opposite sides."],
            "antiShallowSpecRules": ["Model the recess walls and cutouts, not a dark decal."],
            "mustNotDo": ["Cap the bore or oval with a solid face."],
        },
        "selfCorrectLoop": {"enabled": True, "visualAcceptance": {
            "threshold": 0.7, "featureReviewPolicy": {"enabled": True, "criticalDefaultThreshold": 0.8},
        }},
        "featureReviewTargets": [
            {"id": key, "name": name, "tier": "critical", "passIds": [stage], "componentRefs": [part]}
            for key, name, part, stage, _ in features
        ],
        "buildPasses": [{"id": stage} for stage in passes],
        "sculptPipeline": {"passOrder": passes, "passGateMode": "locked-sequential",
                           "currentPass": "blockout", "completedPasses": []},
        "reviewHistory": [],
        "lookDevTargets": {"materialPass": {"goal": "Distinguish satin metal from dry rubber"}},
        "lightingFromPhoto": ["Broad grazing key", "Neutral soft fill and ACES exposure", "Low contact shadow"],
        "materials": [
            {"id": "metal", "baseColor": "#827b68", "roughness": 0.43, "metalness": 1,
             "albedo": {"secondary": ["#9e9682"]}, "localOverrides": ["Brighter turned rim"]},
            {"id": "rubber", "baseColor": "#386a73", "roughness": 0.78},
        ],
        "componentTree": [
            {"id": "sleeve", "name": "sleeve", "primitive": "lathe", "level": "macro", "material": "metal",
             "topologyClass": "continuous-sculpt", "topologyRationale": "One turned wall with two chamfered rims.",
             "colorMaterialRecipe": recipe, "transform": {"scale": [1, 1, 1]},
             "geometryDescriptor": {"latheProfile": stepped_sleeve(
                 y0=-1.4, bands=[(1.3, 3), (1.7, 3.8)], bore=bore, chamfer=0.2, segments=64,
             )}},
            {"id": "plate", "name": "plate", "primitive": "extrude", "level": "macro", "material": "metal",
             "topologyClass": "assembled-solid", "topologyRationale": "A separate constant-thickness cut plate.",
             "colorMaterialRecipe": recipe, "transform": {"position": [7, 0.31, -0.42], "scale": [1, 1, 1]},
             "geometryDescriptor": {"profile2D": shoulder_plate(
                 corners=[(-2, -1.5), (1.8, -1.5), (2.3, -0.3), (0.9, 1.6), (-1.7, 1.25)],
                 radii=[0.18, 0.25, 0.2, 0.3, 0.16], depth=0.65, holes=[(0.55, 0.25, 0.5, 0.3)],
                 hole_steps=16,
             )}},
        ],
        "repetitionSystems": [grip("sleeve")], "performanceBudget": {"targetTriangles": 6000},
    }


_PROBE_COMMON = """
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import * as THREE from 'three';

const v = (x, y, z) => new THREE.Vector3(x, y, z);
const near = (actual, expected, label, tolerance = 2e-5) =>
  assert.ok(Math.abs(actual - expected) < tolerance, `${label}: ${actual} != ${expected}`);
const vectorNear = (actual, expected, label) => near(actual.distanceTo(expected), 0, label);
const ray = (object, origin, direction, far = Infinity) =>
  new THREE.Raycaster(origin, direction, 0, far).intersectObject(object, false);
const material = (mesh) => {
  assert.ok(mesh.material instanceof THREE.MeshPhysicalMaterial, `${mesh.name}: assigned physical material`);
  return [mesh.material.color.getHexString(), mesh.material.roughness, mesh.material.metalness];
};
function fingerprint(mesh) {
  const hash = createHash('sha256');
  for (const attr of [mesh.geometry.attributes.position, mesh.geometry.index, mesh.instanceMatrix]) {
    if (attr) hash.update(new Uint8Array(attr.array.buffer, attr.array.byteOffset, attr.array.byteLength));
  }
  return hash.digest('hex');
}
"""

_BLOCKOUT_PROBE = """
import { createSteppedGaugeModel } from './model.js';

const model = createSteppedGaugeModel();
model.updateMatrixWorld(true);
const { meshes } = model.userData.sculptRuntime;
const { sleeve, plate } = meshes;
assert.deepEqual(model.getObjectsByProperty('isMesh', true).map((mesh) => mesh.name).sort(),
                 ['plate', 'sleeve'], 'blockout renders only the two macro meshes');
assert.deepEqual(material(sleeve), ['827b68', 0.43, 1]);
assert.deepEqual(material(plate), ['827b68', 0.43, 1]);

// Sample halfway between revolution vertices, not on a seam. The geometric section there
// scales radii by the apothem factor. Raycasting opposite FrontSide faces keeps winding visible.
const angle = Math.PI / 64;
const apothem = Math.cos(angle);
const radial = v(Math.sin(angle), 0, apothem);
function alongSleeve(radius) {
  return [-1, 1].map((side) => {
    const origin = radial.clone().multiplyScalar(radius).setY(5 * side);
    return ray(sleeve, origin, v(0, -side, 0));
  });
}
function checkFaces(pair, axis, stations, signs, label) {
  return pair.map((hits, i) => {
    assert.equal(hits.length, 1, `${label} side ${i}: one entry surface`);
    near(hits[0].point[axis], stations[i], `${label} side ${i}: entry station`);
    near(hits[0].face.normal[axis], signs[i], `${label} side ${i}: directed face`);
    return hits[0].point[axis];
  });
}
const bore = Number(process.argv[2]);
for (const hits of alongSleeve(0.47)) assert.equal(hits.length, 0, 'through bore is clear');
const sleeveEnds = checkFaces(alongSleeve(2.31), 'y', [-1.4, 1.6], [-1, 1], 'annular ends');
const shoulder = checkFaces(alongSleeve(3.43), 'y', [-0.1, 1.6], [-1, 1], 'step shoulder');
const editSample = alongSleeve(1.55);
if (bore === 1.2) checkFaces(editSample, 'y', [-1.4, 1.6], [-1, 1], 'before bore edit');
else for (const hits of editSample) assert.equal(hits.length, 0, 'edited bore opens a previously solid ray');

function section(y, inner, outer, endSign = 0) {
  const radii = [inner, outer];
  return [1, -1].map((direction, i) => {
    const origin = i === 0 ? v(0, y, 0) : radial.clone().multiplyScalar(5).setY(y);
    const hits = ray(sleeve, origin, radial.clone().multiplyScalar(direction), i === 0 ? 4 : 5);
    const label = `${i === 0 ? 'inner' : 'outer'} wall at y=${y}`;
    assert.equal(hits.length, 1, label);
    const { point, face } = hits[0];
    const radius = point.dot(radial) / apothem;
    near(radius, radii[i], label);
    const radialNormal = face.normal.dot(radial) * -direction;
    assert.ok(radialNormal > 0, `${label}: triangle must face the air`);
    near(face.normal.y / radialNormal, endSign * apothem, `${label}: directed bevel slope`);
    return radius;
  });
}
const sections = [
  section(-0.87, bore, 3), section(0.63, bore, 3.8),
  section(-1.34, bore + 0.14, 2.86, -1), section(1.54, bore + 0.14, 3.66, 1),
];
near(sections[0][1] - sections[0][0], 3 - bore, 'wall thickness after bore edit');

function throughPlate(x, y) {
  return [-1, 1].map((side) => ray(plate, v(7 + x, 0.31 + y, 3 * side), v(0, 0, -side)));
}
for (const hits of throughPlate(0.68, 0.33)) assert.equal(hits.length, 0, 'offset oval is open');
const plateEnds = checkFaces(throughPlate(0.07, -0.42), 'z', [-0.42, 0.23], [-1, 1], 'cheek faces');
near(plateEnds[1] - plateEnds[0], 0.65, 'cheek thickness');
for (const hits of throughPlate(-1.99, -1.49)) assert.equal(hits.length, 0, 'fillet removes sharp corner');
checkFaces(throughPlate(-1.75, -1.26), 'z', [-0.42, 0.23], [-1, 1], 'solid beside fillet');
// Midpoint of a sampled ellipse chord, away from vertices and the extruded face diagonal.
const step = Math.PI / 8;
const cut = ray(plate, v(7.55, 0.56 + 0.15 * Math.sin(step), -0.19), v(1, 0, 0));
assert.equal(cut.length, 1, 'oval reveal faces into the cutout');
near(cut[0].point.x, 7.55 + 0.25 * (1 + Math.cos(step)), 'oval reveal position');
assert.ok(cut[0].face.normal.x < -0.9, 'directed oval reveal');
console.log(JSON.stringify({
  sleeveEnds, shoulder, sections, plateEnds, ovalWallX: cut[0].point.x,
  boreEditHits: editSample.map((hits) => hits.length), sleeve: fingerprint(sleeve), plate: fingerprint(plate),
}));
"""

_REPEAT_PROBE = """
import { createRepeatFixtureModel } from './model.js';

const model = createRepeatFixtureModel();
model.updateMatrixWorld(true);
const { nodes, meshes } = model.userData.sculptRuntime;
// All-realized membership describes already built meshes; it is not a second array of parts.
for (const id of ['pad-a', 'pad-b', 'pad-c']) {
  assert.deepEqual(model.getObjectsByProperty('name', id), [meshes[id]], `${id} is built once`);
}
assert.equal(model.getObjectByName('linked-pads'), undefined, 'linked members are not instanced');
const instances = model.getObjectsByProperty('isInstancedMesh', true);
assert.equal(instances.length, 1, 'one draw cluster, not an expanded list of part nodes');
const [cluster] = instances;
assert.ok(cluster instanceof THREE.InstancedMesh && cluster.geometry instanceof THREE.BoxGeometry);
assert.equal(cluster.name, 'grip');
assert.equal(cluster.parent, nodes.carrier);
assert.equal(cluster.count, 9);
assert.equal(cluster.geometry.index.count * cluster.count / 3, 108);
assert.deepEqual(material(cluster), ['386a73', 0.78, 0]);

// A quarter turn about Z takes the local +Y axis to world -X. Derive the expected
// centers and edge vectors in world space, without consulting the runtime's parent pose.
const center = v(2.2, -1.5, 0.7);
const phase = 23 * Math.PI / 180;
const pitch = 2 * Math.PI / 9;
const worldRadial = (a) => v(0, Math.cos(a), -Math.sin(a));
const matrix = new THREE.Matrix4();
const worlds = Array.from({ length: cluster.count }, (_, i) => {
  cluster.getMatrixAt(i, matrix);
  return new THREE.Matrix4().multiplyMatrices(cluster.matrixWorld, matrix);
});
const centers = [];
const valleyGaps = [];
for (const [i, world] of worlds.entries()) {
  const a = phase + i * pitch;
  const p = v(0, 0, 0).applyMatrix4(world);
  vectorNear(p, center.clone().addScaledVector(worldRadial(a), 2.3), `phase and radius of tooth ${i}`);
  for (const [unitAxis, extent] of [
    [v(1, 0, 0), worldRadial(a).multiplyScalar(0.4)], [v(0, 1, 0), v(-0.57, 0, 0)],
    [v(0, 0, 1), v(0, Math.sin(a), Math.cos(a)).multiplyScalar(0.63)],
  ]) vectorNear(unitAxis.applyMatrix4(world).sub(p), extent, `oriented extent of tooth ${i}`);
  const ahead = v(-0.5, 0, -0.5).applyMatrix4(world);
  const behind = v(-0.5, 0, 0.5).applyMatrix4(worlds[(i + 1) % worlds.length]);
  const gap = ahead.distanceTo(behind);
  near(gap, 4.2 * Math.sin(pitch / 2) - 0.63 * Math.cos(pitch / 2), `clearance after tooth ${i}`);
  assert.equal(ray(cluster, center, worldRadial(a + pitch / 2), 3).length, 0, `open valley ${i}`);
  // A slightly off-center ray still enters the tooth, not a triangle edge.
  const tooth = ray(cluster, center.clone().add(v(0.11, 0, 0)), worldRadial(a + 0.025), 3);
  assert.equal(tooth[0]?.instanceId, i, `ray strikes actual tooth ${i}`);
  centers.push(p.toArray());
  valleyGaps.push(gap);
}
console.log(JSON.stringify({ centers, valleyGaps, instances: fingerprint(cluster) }));
"""


_SECTION_PROBE = """
import { createSteppedGaugeModel } from './model.js';

const model = createSteppedGaugeModel();
model.updateMatrixWorld(true);
const { meshes, nodes } = model.userData.sculptRuntime;
const loft = meshes['section-loft'];
assert.equal(nodes['section-loft'].parent, nodes.sleeve);
const positions = loft.geometry.getAttribute('position');
// Expected half-width and half-depth come from the independent Blender-space witness,
// not the spec radii. The parent's baked vertex scale must not multiply either.
for (const [y, halfX, halfZ] of [[1, 4, 3], [2.5, 3.325, 2.25], [5, 2.2, 1]]) {
  const local = [];
  for (let i = 0; i < positions.count; i++) {
    if (Math.abs(positions.getY(i) - y) < 1e-6)
      local.push(v(positions.getX(i), positions.getY(i), positions.getZ(i)));
  }
  assert.ok(local.length > 4, `section y=${y} has a ring, not just a cap or tip`);
  const bounds = new THREE.Box3().setFromPoints(local);
  vectorNear(bounds.min, v(1 - halfX, y, 2 - halfZ), `local section ${y} min`);
  vectorNear(bounds.max, v(1 + halfX, y, 2 + halfZ), `local section ${y} max`);
  // +pi/2 about Z takes sweep +Y to world -X, local +X to world +Y; apply both offsets.
  const world = new THREE.Box3().setFromPoints(local.map(p => p.applyMatrix4(loft.matrixWorld)));
  vectorNear(world.min, v(2.45 - y, 0.4 - halfX, 3.45 - halfZ), `world section ${y} min`);
  vectorNear(world.max, v(2.45 - y, 0.4 + halfX, 3.45 + halfZ), `world section ${y} max`);
}
console.log('{}');
"""


class DetailConstructionRuntimeTest(unittest.TestCase):
    def setUp(self) -> None:
        showcase = showcase_root()
        temp = tempfile.TemporaryDirectory(prefix="detail-construction-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "node_modules").symlink_to(showcase / "node_modules", target_is_directory=True)
        (self.root / "package.json").write_text('{"type": "module"}\n', encoding="utf-8")

    def run_command(self, cwd: Path, *command: str | Path, exit_code: int = 0) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(command, cwd=cwd, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, exit_code, f"{command}:\n{result.stdout}{result.stderr}")
        return result

    def workspace(self, name: str, spec: dict[str, Any]) -> Path:
        work = self.root / name
        work.mkdir()
        (work / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
        return work

    def compile_factories(self, *workspaces: Path) -> None:
        self.run_command(
            self.root, self.root / "node_modules" / ".bin" / "tsc", "--strict", "--noUnusedLocals",
            "--noUnusedParameters", "--skipLibCheck", "--target", "ES2022", "--module", "NodeNext",
            "--moduleResolution", "NodeNext", "--rootDir", ".", "--outDir", "build",
            *(work.relative_to(self.root) / "model.ts" for work in workspaces),
        )

    def run_probe(self, work: Path, probe: str, *args: str) -> dict[str, Any]:
        build = self.root / "build" / work.name
        (build / "probe.mjs").write_text(_PROBE_COMMON + probe, encoding="utf-8")
        return json.loads(self.run_command(build, "node", "probe.mjs", *args).stdout)

    def test_strict_blockout_openings_and_sections_survive_emission_and_bore_edit(self) -> None:
        def blockout(name: str, bore: float) -> Path:
            work = self.workspace(name, fixture_spec(bore))
            self.run_command(work, sys.executable, "-B", EMITTER, "spec.json", "--out", "model.ts",
                             "--pass-id", "blockout")
            return work

        base = blockout("baseline", 1.2)
        locked = self.run_command(base, sys.executable, "-B", EMITTER, "spec.json", "--out", "locked.ts",
                                  "--pass-id", "form-refinement", exit_code=2)
        self.assertIn("build pass 'form-refinement' is locked", locked.stderr)
        self.assertFalse((base / "locked.ts").exists())
        rebuilt = blockout("independent", 1.2)
        revision = blockout("edited", 1.7)
        self.assertEqual((base / "model.ts").read_bytes(), (rebuilt / "model.ts").read_bytes())
        self.compile_factories(base, rebuilt, revision)
        observed = self.run_probe(base, _BLOCKOUT_PROBE, "1.2")
        self.assertEqual(observed, self.run_probe(rebuilt, _BLOCKOUT_PROBE, "1.2"))
        edited = self.run_probe(revision, _BLOCKOUT_PROBE, "1.7")
        self.assertNotEqual(observed["sleeve"], edited["sleeve"])
        self.assertEqual(observed["plate"], edited["plate"])

    def test_bench_stations_keep_axes_and_taper_in_the_strict_factory(self) -> None:
        spec = fixture_spec(1.2)
        sleeve = spec["componentTree"][0]
        sleeve["transform"] = {"position": [2.2, -1.1, 0.7], "rotation": [0, 0, pi / 2],
                               "scale": [1.1, 0.8, 0.9]}
        stations = section_witness()
        spec["componentTree"].append({
            "id": "section-loft", "name": "section-loft", "primitive": "tapered-sweep",
            "parent": "sleeve", "level": "macro", "material": "rubber",
            "topologyClass": "continuous-sculpt",
            "topologyRationale": "The outer surface narrows continuously in two axes.",
            "colorMaterialRecipe": sleeve["colorMaterialRecipe"],
            "transform": {"position": [0.5, -0.25, 0.75], "scale": [1, 1, 1]},
            "geometryDescriptor": {"taperedSweep": {"stations": stations, "radialSegments": 16}},
        })
        work = self.workspace("section-bench", spec)
        self.run_command(work, sys.executable, "-B", EMITTER, "spec.json", "--out", "model.ts",
                         "--pass-id", "blockout")
        self.compile_factories(work)
        self.run_probe(work, _SECTION_PROBE)

        # The witness is exactly on the allowed taper boundary (2.2 / 4).
        # A wider end must stop strict emission, not silently swap to a tube.
        stations[-1]["rz"] = 2.21
        wider = self.workspace("section-too-wide", spec)
        blocked = self.run_command(wider, sys.executable, "-B", EMITTER, "spec.json", "--out", "model.ts",
                                   "--pass-id", "blockout", "--blocked-report", "blocked.json", exit_code=2)
        self.assertIn("stations barely taper", blocked.stderr)
        self.assertEqual(json.loads((wider / "blocked.json").read_text())["status"], "BLOCKED")
        self.assertFalse((wider / "model.ts").exists())

    def test_low_level_form_refinement_grip_uses_world_pose_and_not_linked_metadata(self) -> None:
        def emit(name: str) -> Path:
            spec = {
                "targetName": "Repeat Fixture", "suitability": "pass",
                "coordinateFrame": {"up": "+Y", "scaleReference": "4.6-unit grip pitch diameter"},
                "silhouette": {"boundingShape": "Radial box teeth on a rectangular carrier"},
                "proceduralStrategy": ["Place tooth instances around the carrier's +Y datum."],
                "materials": [
                    {"id": "metal", "baseColor": "#827b68"},
                    {"id": "rubber", "baseColor": "#386a73", "roughness": 0.78},
                ],
                "componentTree": [
                    {"id": "carrier", "name": "carrier", "primitive": "box", "material": "metal",
                     "level": "macro", "transform": {"position": [2.2, -1.5, 0.7],
                                                     "rotation": [0, 0, pi / 2], "scale": [3, 0.65, 0.21]}},
                    *({"id": key, "name": key, "primitive": "box", "material": "rubber", "level": "meso",
                       "parent": "carrier", "transform": {"position": [offset, 0.4, 0], "scale": [0.2, 0.2, 0.2]}}
                      for key, offset in [("pad-a", -1), ("pad-b", 0), ("pad-c", 1)]),
                ],
                "repetitionSystems": [grip("carrier"), {
                    "id": "linked-pads", "parent": "carrier", "level": "meso", "count": 3,
                    "elementComponentIds": ["pad-a", "pad-b", "pad-c"],
                }],
                "performanceBudget": {"targetTriangles": 6000},
            }
            work = self.workspace(name, spec)
            # Emitter unit test only: this does not grant or claim a later workflow pass.
            self.run_command(work, sys.executable, "-B", "-c", "\n".join([
                "import json, sys", "from pathlib import Path", "sys.path.insert(0, sys.argv[1])",
                "from generate_threejs_factory import generate",
                "spec = json.loads(Path('spec.json').read_text(encoding='utf-8'))",
                "Path('model.ts').write_text(generate(spec, 'form-refinement'), encoding='utf-8')",
            ]), EMITTER.parent)
            return work

        base, rebuilt = emit("repeat"), emit("repeat-independent")
        self.assertEqual((base / "model.ts").read_bytes(), (rebuilt / "model.ts").read_bytes())
        self.compile_factories(base, rebuilt)
        self.assertEqual(self.run_probe(base, _REPEAT_PROBE), self.run_probe(rebuilt, _REPEAT_PROBE))
