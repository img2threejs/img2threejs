"""Run the guide's connected-wall recipe against real local Three.js."""

from __future__ import annotations

import os
import re
import subprocess
import unittest
from itertools import takewhile
from pathlib import Path

if __package__:
    from .showcase_test_support import showcase_root
else:
    from showcase_test_support import showcase_root

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "grimoire" / "build"
HEADING = "### Continuous relief on a turned wall\n"


def wall_recipe() -> str:
    with (BUILD / "geometry_patterns.md").open(encoding="utf-8") as guide:
        opening = "".join(takewhile(lambda line: line != "## Material Recipes\n", guide))
    method = opening.partition("## Pick the construction by the cue\n")[2].partition(HEADING)[2]
    blocks = re.findall(r"^```js\n(.*?)^```$", method, flags=re.MULTILINE | re.DOTALL)
    if len(blocks) != 1:
        raise AssertionError("The early turned-wall method must supply one copyable JS block")
    return blocks[0]


_PROBE = """
const nominal = { radius: 2, height: 5, count: 5, depth: 0.35, phaseDeg: 0,
  band: { start: 0.6, end: 4, fade: 0.5 }, maxTriangles: 1000 };
const { radius, height, count, depth, band } = nominal;
const { start, end, fade } = band;
const sectors = count * 8;
const stride = sectors + 1;
const near = (actual, expected, label) =>
  assert.ok(Math.abs(actual - expected) < 2e-5, `${label}: ${actual} != ${expected}`);
const vector = (attr, i) => new THREE.Vector3().fromBufferAttribute(attr, i);
const uvAt = (attr, i) => new THREE.Vector2().fromBufferAttribute(attr, i).toArray();

// Independently sample the intended surface to get tangent directions for normals.
function surface(y, theta, phase, cut) {
  const t = Math.max(0, Math.min(1, (y - start) / fade, (end - y) / fade));
  const r = radius - cut * t * t * (3 - 2 * t) * Math.cos(count * (theta - phase) / 2) ** 2;
  return new THREE.Vector3(r * Math.cos(theta), y, -r * Math.sin(theta));
}

function inspect(phaseDeg, cut) {
  const mesh = flutedWall({ ...nominal, phaseDeg, depth: cut });
  assert.ok(mesh instanceof THREE.BufferGeometry);
  const p = mesh.getAttribute('position');
  const n = mesh.getAttribute('normal');
  const uv = mesh.getAttribute('uv');
  const indices = mesh.getIndex().array;
  assert.equal(p.count % stride, 0);
  const rows = p.count / stride;
  const triangles = 2 * sectors * (rows - 1);
  assert.equal(indices.length, 3 * triangles);
  assert.ok(triangles <= nominal.maxTriangles);
  assert.equal(n.count, p.count);
  assert.equal(uv.count, p.count);
  for (const attr of [p, n, uv]) assert.ok(attr.array.every(Number.isFinite));
  assert.ok(indices.every(i => Number.isInteger(i) && i >= 0 && i < p.count));

  const ys = Array.from({ length: rows }, (_, row) => p.getY(row * stride));
  near(ys[0], 0, 'bottom seat');
  near(ys.at(-1), height, 'top seat');
  assert.equal(uv.getY(0), 0);
  assert.equal(uv.getY((rows - 1) * stride), 1);
  for (const y of [start, start + fade / 2, start + fade, end - fade, end - fade / 2, end]) {
    assert.ok(ys.some(actual => Math.abs(actual - y) < 2e-5), `missing band station y=${y}`);
  }
  const center = ys.findIndex(y => y >= start + fade - 2e-5);
  const rAt = i => Math.hypot(p.getX(center * stride + i), p.getZ(center * stride + i));
  const phaseStep = phaseDeg / 360 * sectors;
  for (let i = 0; i < count; i++) {
    near(rAt(i * 8 + phaseStep), radius - cut, 'groove floor phase/frequency');
    near(rAt(i * 8 + phaseStep + 4), radius, 'crest phase/frequency');
  }
  const phase = phaseDeg * Math.PI / 180;
  const h = 1e-6; // At a smoothstep join, the finite-difference error is first order.
  for (let row = 0; row < rows; row++) {
    const base = row * stride;
    const y = ys[row];
    if (row) assert.ok(y > ys[row - 1], 'collapsed or reversed ring interval');
    assert.deepEqual(vector(p, base + sectors).toArray(), vector(p, base).toArray(), 'wrap positions');
    assert.deepEqual(vector(n, base + sectors).toArray(), vector(n, base).toArray(), 'wrap normals');
    assert.equal(uv.getX(base), 0);
    assert.deepEqual(uvAt(uv, base + sectors), [1, uv.getY(base)]);
    for (let i = 0; i <= sectors; i++) {
      const k = base + i;
      const theta = 2 * Math.PI * i / sectors;
      const s = surface(y, theta, phase, cut);
      near(vector(p, k).distanceTo(s), 0, 'surface at angular and axial station');
      near(uv.getX(k), i / sectors, 'angular U');
      near(uv.getY(k), y / height, 'axial V');
      const tTheta = surface(y, theta + h, phase, cut).sub(surface(y, theta - h, phase, cut));
      const tY = surface(y + h, theta, phase, cut).sub(surface(y - h, theta, phase, cut));
      const normal = vector(n, k);
      near(normal.length(), 1, 'unit normal');
      near(normal.distanceTo(tTheta.cross(tY).normalize()), 0, 'surface normal direction');
    }
  }
  for (let i = 0; i < indices.length; i += 3) {
    const a = vector(p, indices[i]);
    const b = vector(p, indices[i + 1]);
    const c = vector(p, indices[i + 2]);
    const radial = a.clone().add(b).add(c).setY(0);
    assert.ok(b.sub(a).cross(c.sub(a)).dot(radial) > 0, `outward triangle ${i / 3}`);
  }
  return triangles;
}

const triangles = inspect(0, depth);
inspect(18, depth); // Groove floor shifts two samples toward -Z, not +Z.
inspect(0, 0);     // Same wall and seats, no groove or axial normal tilt.
assert.equal(flutedWall({ ...nominal, maxTriangles: triangles }).getIndex().count, 3 * triangles);
for (const changes of [
  { radius: 0 }, { radius: Infinity }, { height: -1 }, { height: 1e-300 },
  { depth: -0.1 }, { depth: radius }, { depth: NaN }, { phaseDeg: Infinity },
  { count: 0 }, { count: 2.5 }, { count: Number.MAX_SAFE_INTEGER },
  { segmentsPerFlute: 6 }, { segmentsPerFlute: 9 }, { segmentsPerFlute: NaN },
  { maxTriangles: 0 }, { maxTriangles: Infinity }, { maxTriangles: triangles - 1 },
  { band: null }, { band: { ...band, start: 0 } }, { band: { ...band, end: height } },
  { band: { ...band, end: start } }, { band: { ...band, fade: 0 } },
  { band: { ...band, fade: (end - start) / 2 } }, { band: { ...band, fade: 1e-30 } },
  { band: { ...band, start: NaN } },
]) {
  assert.throws(() => flutedWall({ ...nominal, ...changes }), RangeError, JSON.stringify(changes));
}
"""


class DetailWallTest(unittest.TestCase):
    def test_native_choices_links_to_early_wall_method(self) -> None:
        guide = (BUILD / "detail_construction.md").read_text(encoding="utf-8")
        self.assertRegex(guide, r"\| Repeated details \|[^\n]*\n\| [^\n]+\]\(geometry_patterns\.md"
                                r"#continuous-relief-on-a-turned-wall\)")
        self.assertIn("function flutedWall(", wall_recipe())

    def test_literal_wall_is_indexed_with_inward_relief_and_outward_faces(self) -> None:
        recipe = wall_recipe()
        local_three = ROOT / "node_modules" / "three" / "package.json"
        root = (ROOT if not os.environ.get("IMG2THREEJS_SHOWCASE_ROOT") and local_three.is_file()
                else showcase_root())
        result = subprocess.run(
            ["node", "--input-type=module", "-"], cwd=root, text=True, capture_output=True, timeout=15,
            input="import assert from 'node:assert/strict';\nimport * as THREE from 'three';\n"
            + recipe + "\n" + _PROBE,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
