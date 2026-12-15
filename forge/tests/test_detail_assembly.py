"""Raycast the assembled construction studies, not just their descriptors."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

if __package__:
    from .showcase_test_support import showcase_root
else:
    from showcase_test_support import showcase_root

ROOT = Path(__file__).resolve().parents[2]
STUDIES = ROOT / "grimoire/build/studies"

_COMMON = """
import assert from 'node:assert/strict';
import { Matrix3, Raycaster, Vector3 } from 'three';

// Allow texture initialization in Node; no raster output is used by the probes.
const noop = () => {};
const context = {
  arc: noop, beginPath: noop, closePath: noop, fill: noop, fillRect: noop, fillText: noop,
  lineTo: noop, moveTo: noop, putImageData: noop, quadraticCurveTo: noop, restore: noop,
  rotate: noop, save: noop, scale: noop, stroke: noop, translate: noop,
  measureText: () => ({ width: 1 }),
  createImageData: (w, h) => ({ data: new Uint8ClampedArray(w * h * 4) }),
};
globalThis.document = { createElement: () => ({ getContext: () => context }) };

const material = ({ object, face }) => Array.isArray(object.material)
  ? object.material[face.materialIndex] : object.material;
const passesLight = m => m.transmission > 0 || (m.transparent && m.opacity < 1);
function cast(root, x, y, z, direction) {
  const meshes = [];
  root.traverseVisible(object => { if (object.isMesh) meshes.push(object); });
  return new Raycaster(new Vector3(x, y, z), new Vector3(0, 0, direction))
    .intersectObjects(meshes, false).filter(hit => material(hit).visible);
}
const names = hits => hits.map(hit => hit.object.name);
"""

_LENS = """
import { createLensModel } from './lens.mjs';

const lens = createLensModel();
// Off-axis so neither ray hits a lathe pole or a radial tessellation seam.
const axial = side => cast(lens, 0.17, -0.23, 60 * side, -side);
lens.userData.setDetail(0);
lens.updateMatrixWorld(true);
let blocker = axial(1).find(hit => !passesLight(material(hit)))?.object;
while (blocker && blocker.name !== 'Removable-front-cap') blocker = blocker.parent;
assert.ok(blocker, 'closed cap must obstruct the front optical axis');

lens.userData.setDetail(1);
lens.updateMatrixWorld(true);
const elements = ['Convex-front-element', 'Inner-optical-element', 'Recessed-rear-element'];
const front = axial(1), rear = axial(-1);
for (const [side, hits, expected] of [['front', front, elements], ['rear', rear, [...elements].reverse()]]) {
  const opaque = hits.filter(hit => !passesLight(material(hit)));
  assert.deepEqual(names(opaque), [], `open ${side} optical path must have no opaque surface`);
  assert.deepEqual(names(hits), expected, `open ${side} ray must meet the three elements in order`);
}
for (const [i, hit] of front.entries()) {
  assert.ok(hit.point.z - rear[rear.length - 1 - i].point.z > 0.5,
    `${hit.object.name}: opposed rays must hit distinct entry surfaces, not a flat disk`);
}

for (let sample = 0; sample < 8; sample++) {
  // Rotate the sample pattern off the axes and the radial tessellation seams.
  const angle = 0.17 + sample * Math.PI / 4;
  const dx = Math.cos(angle), dy = Math.sin(angle);
  for (const [side, sign] of [['front', 1], ['rear', -1]]) {
    const ray = radius => cast(lens, radius * dx, radius * dy, 60 * sign, -sign);
    // Stop short of the iris edge: test the clear area, not the exact leaf outline.
    for (const radius of [1.5, 3.5, 5]) {
      const opaque = ray(radius).filter(hit => !passesLight(material(hit)));
      assert.deepEqual(names(opaque), [], `${side} clear pupil at radius ${radius}, sector ${sample}`);
    }
    assert.ok(ray(10).some(hit => hit.object.name.startsWith('Iris-leaf-') && !passesLight(material(hit))),
      `${side} ray outside the pupil in sector ${sample} must hit an opaque iris leaf`);
  }
}
"""

_RADIO = """
import { createRadioModel } from './radio.mjs';
import parts from './radio-parts.mjs';

const radio = createRadioModel();
radio.updateMatrixWorld(true);
const { counts: [columns, rows], pitch: [px, py], bottom, faceZ, edge, backingZ } = parts.grille;
const sheet = 'Champagne sheet with round through-bores';
const backing = 'Recessed dark woven backing';
const depthNear = (hit, z, label) =>
  assert.ok(Math.abs(hit.point.z - z) < 1e-4, `${label}: hit at z=${hit.point.z}, expected ${z}`);
const facingZ = hit => hit.face.normal.clone()
  .applyNormalMatrix(new Matrix3().getNormalMatrix(hit.object.matrixWorld)).z;
// Start the rear ray behind the cloth but ahead of the cabinet.
const front = (x, y) => cast(radio, x, y, faceZ + 10, -1);
const rear = (x, y) => cast(radio, x, y, backingZ - 0.1, 1);

// Keep the original spot checks first. Walk across the field every two rows
// to sample the width in both stagger phases without raycasting every tile.
const sites = [[8, 5], [12, 24], [29, 37]];
const across = [4, 42, 16, 61, 29];
for (let row = 0; row < rows; row++) {
  const column = across[Math.floor(row / 2) % across.length];
  const y = bottom + (row + 0.5) * py;
  // Use the far-right lane past the tuner only below the dial.
  sites.push([column === 61 && y >= 0 ? 42 : column, row]);
}
for (const [column, row] of sites) {
  const x = (column + 0.5 + (row % 2) / 2 - columns / 2) * px;
  const y = bottom + (row + 0.5) * py;
  const label = `speaker bore at column ${column}, row ${row}`;
  const [cloth] = front(x, y);
  assert.equal(cloth?.object.name, backing, `${label}: front ray must reach the woven backing first`);
  depthNear(cloth, backingZ, `${label}: separate backing plane`);
  assert.ok(facingZ(cloth) > 0.99 && !passesLight(material(cloth)), `${label}: opaque backing faces out`);
  assert.deepEqual(names(rear(x, y)), [], `${label}: no rear-facing surface caps the bore`);

  // Nearby stock must still have two faces: a missing sheet isn't a through-bore.
  const [land] = front(x + 0.38 * px, y + 0.09 * py);
  const [returnFace] = rear(x + 0.38 * px, y + 0.09 * py);
  assert.equal(land?.object.name, sheet, `${label}: adjacent front stock`);
  assert.equal(returnFace?.object.name, sheet, `${label}: adjacent rear stock`);
  depthNear(land, faceZ, `${label}: sheet entry`);
  depthNear(returnFace, faceZ - edge.depth, `${label}: sheet exit`);
  assert.ok(facingZ(land) > 0.99 && facingZ(returnFace) < -0.99, `${label}: stock faces oppose`);
  assert.ok(returnFace.point.z - cloth.point.z > 0.8, `${label}: cloth is recessed, not a sticker`);
}
"""


class DetailAssemblyTest(unittest.TestCase):
    def probe(self, study: str, script: str) -> None:
        showcase = showcase_root()
        with tempfile.TemporaryDirectory(prefix="detail-assembly-") as tmp:
            work = Path(tmp)
            (work / "node_modules").symlink_to(showcase / "node_modules", target_is_directory=True)
            for source in ("geometry.mjs", f"{study}.mjs"):
                shutil.copyfile(STUDIES / source, work / source)
            with (work / f"{study}-parts.mjs").open("w", encoding="utf-8") as descriptor:
                subprocess.run(
                    [sys.executable, "-B", str(STUDIES / f"{study}_parts.py")], cwd=work,
                    env={**os.environ, "PYTHONPATH": str(ROOT / "forge/stage2_spec")},
                    stdout=descriptor, check=True, timeout=10,
                )
            (work / "probe.mjs").write_text(_COMMON + script, encoding="utf-8")
            result = subprocess.run(["node", "probe.mjs"], cwd=work, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_lens_cap_and_opposed_optical_paths(self) -> None:
        self.probe("lens", _LENS)

    def test_radio_through_bores_and_recessed_backing(self) -> None:
        self.probe("radio", _RADIO)


if __name__ == "__main__":
    unittest.main()
