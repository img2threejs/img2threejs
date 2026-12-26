"""Exercise the editable radio's actual Python-to-ES-module descriptor."""

from __future__ import annotations

import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

if __package__:
    from .showcase_test_support import showcase_root
else:
    from showcase_test_support import showcase_root


ROOT = Path(__file__).resolve().parents[2]
STUDY = ROOT / "grimoire/build/studies/radio_parts.py"

# Count triangle pairs where an edge of one passes through the other's open
# interior; touching seats and shared edges are not crossings.
PROBE = r"""
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { Box3, Matrix4, Ray, Vector3 } from 'three';

const noop = () => {};
const context = new Proxy({
  measureText: () => ({ width: 1 }),
  createImageData: (w, h) => ({ data: new Uint8ClampedArray(w * h * 4) }),
}, { get: (target, key) => target[key] ?? noop });
globalThis.document = { createElement: () => ({ getContext: () => context }) };
const { createRadioModel } = await import('./radio.mjs');

function triangles(mesh) {
  const p = mesh.geometry.getAttribute('position'), index = mesh.geometry.index?.array, out = [];
  const matrix = new Matrix4();
  for (let k = 0; k < (mesh.isInstancedMesh ? mesh.count : 1); k++) {
    if (mesh.isInstancedMesh) {
      mesh.getMatrixAt(k, matrix);
      matrix.premultiply(mesh.matrixWorld);
    } else matrix.copy(mesh.matrixWorld);
    for (let i = 0; i < (index ? index.length : p.count); i += 3) {
      const t = [0, 1, 2].map(j => new Vector3().fromBufferAttribute(p, index ? index[i + j] : i + j).applyMatrix4(matrix));
      t.box = new Box3().setFromPoints(t);
      out.push(t);
    }
  }
  return out;
}

const eps = 2e-6, ray = new Ray(), hit = new Vector3(), dir = new Vector3(), off = new Vector3();
function pierces(a, b) {
  for (let i = 0; i < 3; i++) {
    const length = dir.subVectors(a[(i + 1) % 3], a[i]).length();
    if (length < eps || !ray.set(a[i], dir.normalize()).intersectTriangle(...b, false, hit)) continue;
    const s = hit.distanceTo(a[i]);
    if (s > eps && s < length - eps && b.every((c, j) => {
      dir.subVectors(b[(j + 1) % 3], c).normalize();
      off.subVectors(hit, c);
      return off.addScaledVector(dir, -off.dot(dir)).length() >= eps;
    })) return true;
  }
  return false;
}

function crossings(layer, part) {
  const cells = new Map(), bound = new Box3();
  const span = (box, visit) => {
    for (let x = Math.floor(box.min.x); x <= Math.floor(box.max.x); x++)
      for (let y = Math.floor(box.min.y); y <= Math.floor(box.max.y); y++) visit(x * 4096 + y);
  };
  part.forEach((t, k) => {
    bound.union(t.box);
    span(t.box, cell => (cells.get(cell) ?? cells.set(cell, []).get(cell)).push(k));
  });
  let count = 0;
  for (const t of layer) {
    if (!t.box.intersectsBox(bound)) continue;
    const seen = new Set();
    span(t.box, cell => {
      for (const k of cells.get(cell) ?? []) {
        if (seen.has(k)) continue;
        seen.add(k);
        const u = part[k];
        if (u.box.intersectsBox(t.box) && (pierces(t, u) || pierces(u, t))) count++;
      }
    });
  }
  return count;
}

const root = createRadioModel();
root.updateMatrixWorld(true);
const sheet = root.getObjectByName('Champagne sheet with round through-bores');

test('the seated trim leaves every aperture in the sheet', () => {
  assert.equal(sheet.userData.apertures, 2268);
});

test('no dial or tuner part passes through the grille sheet or woven backing', () => {
  const trim = [];
  for (const name of ['Recessed analog dial', 'Concentric tuning assembly'])
    root.getObjectByName(name).traverse(item => { if (item.isMesh) trim.push(item); });
  const found = {};
  for (const layer of [sheet, root.getObjectByName('Recessed dark woven backing')]) {
    const own = triangles(layer);
    for (const part of trim) {
      const count = crossings(own, triangles(part));
      if (count) found[`${layer.name} x ${part.name}`] = count;
    }
  }
  assert.deepEqual(found, {});
});
"""


def generate(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-B", str(STUDY), *args], text=True, capture_output=True,
        env={**os.environ, "PYTHONPATH": str(ROOT / "forge/stage2_spec")},
        timeout=10, check=False,
    )


def inside_clockwise(loop: list[list[float]], x: float, y: float) -> bool:
    return all((bx - ax) * (y - ay) < (by - ay) * (x - ax)
               for (ax, ay), (bx, by) in zip(loop, loop[1:] + loop[:1]))


class RadioDetailTest(unittest.TestCase):
    def read_parts(self, *args: str) -> tuple[str, dict]:
        result = generate(*args)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.startswith("export default {"))
        self.assertTrue(result.stdout.endswith("};\n"))
        return result.stdout, json.loads(result.stdout.removeprefix("export default ")[:-2])

    def test_deterministic_module_and_isolated_flute_edit(self) -> None:
        default, rest = self.read_parts()
        self.assertEqual(default, self.read_parts("--flutes", "40")[0])
        for count in (20, 56):
            with self.subTest(count=count):
                _, edited = self.read_parts("--flutes", str(count))
                flutes = edited["tuner"].pop("flutes")
                self.assertEqual(flutes["count"], count)
                self.assertEqual({**flutes, "count": 40}, rest["tuner"]["flutes"])
                self.assertEqual({**edited, "tuner": {**edited["tuner"], "flutes": rest["tuner"]["flutes"]}}, rest)
                radial, axial, width = flutes["instanceScale"]
                pitch = flutes["placement"]["radius"] / 2
                self.assertGreater(math.tau * (pitch - radial / 2) / count - width, 0.5)
                self.assertGreater(axial, 1)
                self.assertEqual(flutes["placement"]["startAngleDeg"], 90)

    def test_invalid_edits_emit_no_module(self) -> None:
        for value in ("19", "57", "20.5", "NaN", "inf", "-inf", "1e999"):
            with self.subTest(value=value):
                result = generate(f"--flutes={value}")
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertEqual(result.stdout, "")
                self.assertIn("--flutes", result.stderr)

    def test_cabinet_returns_extend_beyond_the_registered_face(self) -> None:
        _, parts = self.read_parts()
        cabinet, grille = parts["cabinet"], parts["grille"]
        datum = parts["scaleReference"]["units"]
        self.assertEqual(datum, 140)
        shell = cabinet["shell"]
        returns = cabinet["returns"]
        left, right = returns["lateral"]
        self.assertGreater(left, right)
        self.assertGreater(right, 1)
        self.assertGreater(shell["depth"] + returns["aft"], 40)
        self.assertGreater(returns["crown"], 0.25)
        self.assertLess(returns["crown"], 1)
        shell_bottom = min(y for _, y in shell["points"])
        grille_bottom = min(y for _, y in grille["edge"]["points"])
        self.assertGreater(grille_bottom - shell_bottom, 4)
        self.assertEqual(grille["faceZ"], 19.4)

    def test_perforated_field_fits_frame_with_real_bore_and_backing_depth(self) -> None:
        _, parts = self.read_parts()
        grille = parts["grille"]
        columns, rows = grille["counts"]
        px, py = grille["pitch"]
        self.assertEqual((columns, rows), (64, 43))
        for x in (-columns * px / 2, columns * px / 2):
            for y in (grille["bottom"], grille["bottom"] + rows * py):
                self.assertTrue(inside_clockwise(grille["edge"]["points"], x, y))
        mouth, throat = grille["boreRadii"]
        self.assertGreater(mouth, throat)
        self.assertGreater(throat, 0.25)
        self.assertLess(2 * mouth, min(px, py))
        depth = grille["edge"]["depth"]
        bevel = grille["punchBevel"]
        self.assertGreater(depth - bevel, 0.22)
        self.assertGreater(bevel, 0.08)
        # Inscribed radii of the actual 12-sided punch, not its ideal circles.
        # At the bevel, throat and exit the projected intervals must overlap:
        # only their intersection can see through to the separate backing.
        mouth, throat = (r * math.cos(math.pi / 12) for r in (mouth, throat))
        for x, y in ((-52, 29), (53, -36)):
            with self.subTest(position=(x, y)):
                slope = math.hypot(x + 90.869, y - 233.438) / (303.538 - grille["faceZ"])
                limits = [(-mouth, mouth), (slope * bevel - throat, slope * bevel + throat),
                          (slope * depth - throat, slope * depth + throat)]
                self.assertGreater(min(b for _, b in limits) - max(a for a, _ in limits), 0.49)
        back = grille["faceZ"] - depth
        self.assertGreater(back - grille["backingZ"], 0.8)
        self.assertGreater(parts["cabinet"]["backDoor"]["depth"], 0.5)
        vents = parts["cabinet"]["vents"]
        centers = [tuple(sum(p[k] for p in hole) / len(hole) for k in (0, 1)) for hole in vents["holes"]]
        self.assertEqual(len(centers), 10)
        self.assertTrue(all(inside_clockwise(vents["points"], x, y) for x, y in centers))
        self.assertTrue(all(abs(x) > 20 and y > 7 for x, y in centers))

    def test_dial_stack_and_collar_leave_clearances_at_any_tuner_angle(self) -> None:
        _, parts = self.read_parts()
        dial, tuner = parts["dial"], parts["tuner"]
        self.assertGreater(dial["glassZ"] - dial["printZ"], 0.75)
        for x, y in dial["opening"]["points"]:
            self.assertTrue(inside_clockwise(dial["bezel"]["points"], x, y))
        points = tuner["collar"]["points"]
        self.assertEqual(points[0], points[-1])
        radii, stations = zip(*points)
        stem_radii, stem_stations = zip(*tuner["stem"]["points"])
        self.assertGreater(min(radii) - max(stem_radii), 0.25)
        self.assertGreater(min(stem_radii) - tuner["axleRadius"], 0.12)
        self.assertLess(tuner["turnZ"] + min(stem_stations), tuner["collarZ"] + max(stations))
        self.assertGreater(tuner["turnZ"] - (tuner["collarZ"] + max(stations)), 0.12)
        dial_bottom = dial["center"][1] + min(y for _, y in dial["bezel"]["points"])
        self.assertGreater(dial_bottom - (tuner["center"][1] + max(radii)), 0.35)
        self.assertGreater(max(radii) - tuner["openingRadius"], 1.5)
        self.assertGreater(tuner["travel"][1] - tuner["travel"][0], 95)

    def test_tuner_center_is_crowned_inside_its_recessed_roll(self) -> None:
        _, parts = self.read_parts()
        tuner = parts["tuner"]
        face_roll = tuner["faceRoll"]
        for outer, inner in zip(face_roll, face_roll[1:]):
            self.assertGreater(outer[0], inner[0])
        recesses = [depth for _, depth in face_roll]
        self.assertLess(face_roll[-1][0], 2.5)
        self.assertGreater(recesses[-1], 0.35)
        self.assertGreater(max(recesses) - recesses[-1], 0.25)
        self.assertLess(max(recesses), tuner["crownDepth"] / 4)

    def test_collar_seats_on_the_face_over_a_covered_cutaway(self) -> None:
        _, parts = self.read_parts()
        grille, tuner = parts["grille"], parts["tuner"]
        face, back = grille["faceZ"], grille["faceZ"] - grille["edge"]["depth"]
        cutaway = tuner["cutawayRadius"]
        section = tuner["collar"]["points"]
        # Any collar wall within the sheet's thickness is the pilot, clear of the cut.
        for (ra, ya), (rb, yb) in zip(section, section[1:]):
            za, zb = sorted(tuner["collarZ"] + y for y in (ya, yb))
            if za < face and zb > back:
                self.assertLess(max(ra, rb), cutaway - 0.1)
        # A stepped tile edge touching the cutaway circle stays under the flange.
        flange = max(r for r, y in section if tuner["collarZ"] + y == face)
        self.assertGreater(flange - (cutaway + math.hypot(*grille["pitch"])), 0.25)
        self.assertGreater(tuner["openingRadius"], cutaway)
        self.assertGreater(grille["axleOpening"] - tuner["axleRadius"], 0.12)

    def test_trim_does_not_pierce_the_grille_on_real_three(self) -> None:
        modules = showcase_root() / "node_modules"
        self.assertTrue((modules / "three/package.json").is_file(), f"Three.js missing in {modules}")
        for count in ("40", "28"):
            with self.subTest(flutes=count), tempfile.TemporaryDirectory(prefix="img2threejs-radio-") as tmp:
                work = Path(tmp)
                (work / "node_modules").symlink_to(modules, target_is_directory=True)
                for name in ("radio.mjs", "geometry.mjs"):
                    shutil.copyfile(STUDY.parent / name, work / name)
                (work / "radio-parts.mjs").write_text(self.read_parts("--flutes", count)[0], encoding="utf-8")
                (work / "probe.mjs").write_text(PROBE, encoding="utf-8")
                result = subprocess.run(["node", "--test", "probe.mjs"], cwd=work,
                                        capture_output=True, text=True, timeout=60)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
