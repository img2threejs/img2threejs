"""Run the guide's connected-wall recipe against real local Three.js."""

from __future__ import annotations

import ast
import json
import math
import os
import re
import struct
import subprocess
import sys
import unittest
from itertools import takewhile
from pathlib import Path
from typing import Any

if __package__:
    from .showcase_test_support import showcase_root
else:
    from showcase_test_support import showcase_root

ROOT = Path(__file__).resolve().parents[2]
BUILD = ROOT / "grimoire" / "build"
HEADING = "### Continuous relief on a turned wall\n"
TIMER = "## Author a kitchen timer in local units\n"
sys.path.insert(0, str(ROOT / "forge" / "stage2_spec"))
from detail_shapes import radial_grip, stepped_sleeve  # noqa: E402


def wall_recipe() -> str:
    with (BUILD / "geometry_patterns.md").open(encoding="utf-8") as guide:
        opening = "".join(takewhile(lambda line: line != "## Material Recipes\n", guide))
    method = opening.partition("## Pick the construction by the cue\n")[2].partition(HEADING)[2]
    blocks = re.findall(r"^```js\n(.*?)^```$", method, flags=re.MULTILINE | re.DOTALL)
    if len(blocks) != 1:
        raise AssertionError("The early turned-wall method must supply one copyable JS block")
    return blocks[0]


def wall_prose() -> str:
    """The turned-wall section's explanatory text, without its code fence."""
    text = (BUILD / "geometry_patterns.md").read_text(encoding="utf-8")
    section = text.partition(HEADING)[2].partition("\n## ")[0]
    return re.sub(r"^```js\n.*?^```$", "", section, flags=re.MULTILINE | re.DOTALL)


def timer_example() -> tuple[str, dict[str, Any], dict[str, dict[str, Any]]]:
    """Return the timer prose before its fence, the parts it builds and each call's literal keywords."""
    section = (BUILD / "detail_construction.md").read_text(encoding="utf-8").partition(TIMER)[2]
    prose, _, rest = section.partition("```python\n")
    code = rest.partition("```")[0]
    namespace: dict[str, Any] = {}
    exec(code, namespace)  # The guide's own copyable example.
    calls = {node.func.id: {kw.arg: ast.literal_eval(kw.value) for kw in node.keywords}
             for node in ast.walk(ast.parse(code))
             if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)}
    return prose, namespace, calls


def run_with_three(probe: str) -> subprocess.CompletedProcess[str]:
    local_three = ROOT / "node_modules" / "three" / "package.json"
    root = (ROOT if not os.environ.get("IMG2THREEJS_SHOWCASE_ROOT") and local_three.is_file()
            else showcase_root())
    return subprocess.run(
        ["node", "--input-type=module", "-"], cwd=root, text=True, capture_output=True, timeout=15,
        input="import assert from 'node:assert/strict';\nimport * as THREE from 'three';\n"
        + wall_recipe() + "\n" + probe,
    )


def circular_gap(a: float, b: float, period: float) -> float:
    gap = (a - b) % period
    return min(gap, period - gap)


def clear_radius(loop: list[tuple[float, float]], center: tuple[float, float]) -> float:
    """Distance from the center to the nearest edge of a closed polygon."""
    def to_segment(a: tuple[float, float], b: tuple[float, float]) -> float:
        dx, dy = b[0] - a[0], b[1] - a[1]
        t = max(0.0, min(1.0, ((center[0] - a[0]) * dx + (center[1] - a[1]) * dy) / (dx * dx + dy * dy)))
        return math.hypot(a[0] + t * dx - center[0], a[1] + t * dy - center[1])
    return min(to_segment(a, b) for a, b in zip(loop, loop[1:] + loop[:1]))


def float32(loop: list[list[float]]) -> list[tuple[float, float]]:
    return [struct.unpack("<2f", struct.pack("<2f", x, y)) for x, y in loop]


_SAMPLING_PROBE = """
const SLEEVE = SLEEVE_POINTS;
const band = { start: 0.6, end: 4, fade: 0.5 };
const FULL = 3; // Ring at start + fade: the first full-depth ring.
const ring = (mesh, sectors, row) => Array.from({ length: sectors }, (_, i) =>
  new THREE.Vector3().fromBufferAttribute(mesh.getAttribute('position'), row * (sectors + 1) + i));
const radial = v => Math.hypot(v.x, v.z);
const out = {};

// A front +Z orthographic view of a real wall: +X maps to image right, uniform scale.
{
  const radius = 2, count = 5, depth = 0.25, scale = 75, xc = 320;
  const wall = flutedWall({ radius, height: 5, count, depth, phaseDeg: 9, band, maxTriangles: 2000 });
  const front = ring(wall, count * 8, FULL)
    .filter(v => v.z > 0 && Math.abs(v.x) > 0.1 * radius && Math.abs(v.x) < 0.8 * radius);
  const by = sign => front.reduce((a, b) => sign * (radial(b) - radial(a)) > 1e-6 ? b : a);
  const crest = by(1), floor = by(-1);
  out.front = { count, xc, truth: 9, crestX: xc + scale * crest.x, floorX: xc + scale * floor.x,
                crestRpx: scale * radial(crest), floorRpx: scale * radial(floor), outerRpx: scale * radius };
}

// Emitted relief range on the full-depth ring, aligned and half a sample off grid.
{
  const relief = (segmentsPerFlute, offGrid) => {
    const radii = ring(flutedWall({ radius: 2, height: 5, count: 8, depth: 0.25, segmentsPerFlute, band,
      phaseDeg: offGrid ? 180 / (8 * segmentsPerFlute) : 0, maxTriangles: 4000 }), 8 * segmentsPerFlute, FULL)
      .map(radial);
    return (Math.max(...radii) - Math.min(...radii)) / 0.25;
  };
  out.relief = { aligned: relief(8, false), halfSample: relief(8, true), denserHalfSample: relief(16, true) };
}

// Wall seat ring (y = 0, no relief) against a full, unrotated LatheGeometry of the sleeve section.
{
  const R = 17;
  const lathe = N => {
    const geometry = new THREE.LatheGeometry(SLEEVE.map(([r, y]) => new THREE.Vector2(r, y)), N);
    const p = geometry.getAttribute('position'), k = SLEEVE.findIndex(([r]) => r === R);
    return Array.from({ length: N }, (_, j) =>
      new THREE.Vector3().fromBufferAttribute(p, j * SLEEVE.length + k));
  };
  const seat = (count, segmentsPerFlute) => ring(flutedWall({ radius: R, height: 5, count, depth: 0.5,
    phaseDeg: 0, segmentsPerFlute, band, maxTriangles: 4000 }), count * segmentsPerFlute, 0);
  const error = (a, b, shift) => Math.max(...a.map((v, j) => {
    const w = b[(j - shift + b.length) % b.length];
    return Math.hypot(v.x - w.x, v.z - w.z);
  }));
  const a = lathe(64), b = seat(8, 8);
  const c = lathe(70), d = seat(7, 10);
  out.seat = {
    R, N: 64, reindexed: error(a, b, 16), unshifted: error(a, b, 0), oppositeShift: error(a, b, -16),
    sagitta: R - Math.min(...a.map((v, j) => radial(v.clone().add(a[(j + 1) % 64]).multiplyScalar(0.5)))),
    indivisibleN: 70, indivisibleBest: Math.min(...c.map((_, shift) => error(c, d, shift))),
  };
}
console.log(JSON.stringify(out));
"""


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


_FADE_PROBE = """
const params = { radius: 2, height: 5, count: 8, depth: 0.25, phaseDeg: 0,
  band: { start: 0.6, end: 4, fade: 0.5 }, maxTriangles: 2000 };
const { radius, height, count, depth, band } = params;
const { start, end, fade } = band;
const sectors = count * 8, stride = sectors + 1;
const smooth = t => t * t * (3 - 2 * t);
const target = y => radius - depth * smooth(Math.max(0, Math.min(1, (y - start) / fade, (end - y) / fade)));
const heights = mesh => Array.from({ length: mesh.getAttribute('position').count / stride },
  (_, row) => mesh.getAttribute('position').getY(row * stride));
// Column 0 is the groove floor at phaseDeg 0; its vertical edges are real mesh edges.
function floorRadius(mesh, y) {
  const p = mesh.getAttribute('position'), ys = heights(mesh);
  const row = Math.min(ys.findIndex(h => h > y), ys.length - 1) - 1;
  const r = k => Math.hypot(p.getX(k * stride), p.getZ(k * stride));
  return r(row) + (y - ys[row]) / (ys[row + 1] - ys[row]) * (r(row + 1) - r(row));
}
const throws = options => {
  try { flutedWall(options); return false; } catch (e) { return e instanceof RangeError; }
};
const out = { walls: {} };
const wall = n => n === undefined ? flutedWall(params)
  : flutedWall({ ...params, segmentsPerFade: n, maxTriangles: 4000 });
for (const n of [undefined, 2, 4, 8]) {
  const mesh = wall(n), p = mesh.getAttribute('position'), n3 = mesh.getAttribute('normal');
  const uv = mesh.getAttribute('uv'), ys = heights(mesh);
  const seams = ys.every((_, row) => [0, 1, 2].every(axis =>
    p.array[3 * (row * stride + sectors) + axis] === p.array[3 * row * stride + axis] &&
    n3.array[3 * (row * stride + sectors) + axis] === n3.array[3 * row * stride + axis]) &&
    uv.getX(row * stride + sectors) === 1 && uv.getY(row * stride + sectors) === uv.getY(row * stride));
  const peak = Math.max(...Array.from({ length: 2001 }, (_, k) => k / 2000).flatMap(t =>
    [start + t * fade, end - t * fade].map(y => Math.abs(floorRadius(mesh, y) - target(y)) / depth)));
  out.walls[n ?? 'default'] = {
    ys, v: ys.map((_, row) => uv.getY(row * stride)), triangles: mesh.getIndex().count / 3, seams, peak,
    floor: ys.map((_, row) => Math.hypot(p.getX(row * stride), p.getZ(row * stride))),
    crest: ys.map((_, row) => Math.hypot(p.getX(row * stride + 4), p.getZ(row * stride + 4))),
    atFifth: [start + 0.2 * fade, end - 0.2 * fade].map(y => floorRadius(mesh, y)),
    positions: Array.from(p.array),
  };
}
const bottle = bottleWall.getAttribute('position');
const fine = out.walls[4].triangles;
const shifted = flutedWall({ ...params, segmentsPerFade: 4, phaseDeg: 3 * 360 / sectors });
const full = heights(shifted).findIndex(y => Math.abs(y - (start + fade)) < 1e-6);
const radiusAt = i => Math.hypot(shifted.getAttribute('position').getX(full * stride + i),
                                 shifted.getAttribute('position').getZ(full * stride + i));
out.bottle = { triangles: bottleWall.getIndex().count / 3,
               sameAsFour: Array.from(bottle.array).every((x, i) => x === out.walls[4].positions[i]) &&
                           bottle.count * 3 === out.walls[4].positions.length };
out.phase = { floor: radiusAt(3), crest: radiusAt(7), unshifted: radiusAt(0) };
out.budget = { exact: !throws({ ...params, segmentsPerFade: 4, maxTriangles: fine }),
               oneLess: throws({ ...params, segmentsPerFade: 4, maxTriangles: fine - 1 }) };
out.accepted = [0, 1, 3, 6, 16, 4.5, -4, NaN, Infinity, '4', null, true, [4]]
  .filter(n => !throws({ ...params, segmentsPerFade: n, maxTriangles: 1e6 })).map(String);
const tiny = { ...params, band: { start, end, fade: 2e-5 }, maxTriangles: 1e6 };
out.spacing = { coarse: !throws(tiny), fine: throws({ ...tiny, segmentsPerFade: 8 }) };
for (const n of [undefined, 2, 4, 8]) delete out.walls[n ?? 'default'].positions;
out.defaultSame = wall(undefined).getAttribute('position').array.every((x, i) =>
  x === wall(2).getAttribute('position').array[i]);
console.log(JSON.stringify(out));
"""


class DetailWallTest(unittest.TestCase):
    def test_native_choices_links_to_early_wall_method(self) -> None:
        guide = (BUILD / "detail_construction.md").read_text(encoding="utf-8")
        self.assertRegex(guide, r"\| Repeated details \|[^\n]*\n\| [^\n]+\]\(geometry_patterns\.md"
                                r"#continuous-relief-on-a-turned-wall\)")
        self.assertIn("function flutedWall(", wall_recipe())

    def test_literal_wall_is_indexed_with_inward_relief_and_outward_faces(self) -> None:
        result = run_with_three(_PROBE)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_faceted_dial_aperture_clearance_is_measured_from_the_plate_points(self) -> None:
        prose, parts, calls = timer_example()
        holes = calls["shoulder_plate"]["holes"]
        steps = calls["shoulder_plate"].get("hole_steps", 16)
        (index, (cx, cy, radius, _)), = [(i, h) for i, h in enumerate(holes) if h[2] == h[3]]
        loop = parts["plate"]["holes"][index]
        self.assertEqual(len(loop), steps)
        clear = clear_radius([tuple(p) for p in loop], (cx, cy))
        self.assertAlmostEqual(clear_radius(float32(loop), (cx, cy)), clear, delta=1e-5)
        self.assertLess(clear, radius - 0.3, "A 16-step circle clears less than its authored radius")

        stated = re.search(r"cos\(π\s*/\s*(\d+)\)\s*≈\s*(\d+\.\d+)", prose)
        self.assertIsNotNone(stated, "State the faceted aperture's clear radius before the example")
        self.assertEqual(int(stated[1]), steps)
        self.assertAlmostEqual(float(stated[2]), clear, delta=5e-4)

        grip, sleeve = parts["grip"], parts["sleeve"]
        reach = math.hypot(grip["placement"]["radius"] / 2 + grip["instanceScale"][0] / 2,
                           grip["instanceScale"][2] / 2)
        self.assertLess(max(r for r, _ in sleeve["points"]), clear)
        self.assertLess(reach, clear, "The dial grip must clear the emitted aperture, not the authored circle")

    def test_front_view_phase_sampling_and_lathe_seat_follow_the_emitted_wall(self) -> None:
        prose = " ".join(wall_prose().split())
        for formula in ("phaseDeg = alphaDeg − 90", "alphaDeg − 90 − 180 / count", "360 / count",
                        "R * (1 − cos(π / N))", "lathe index − N/4"):
            with self.subTest(formula=formula):
                self.assertIn(formula, prose)
        _, parts, calls = timer_example()
        probe = _SAMPLING_PROBE.replace("SLEEVE_POINTS", json.dumps(parts["sleeve"]["points"]))
        result = run_with_three(probe)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        out = json.loads(result.stdout)

        front = out["front"]
        period = 360 / front["count"]

        def phase(x: float, rpx: float, crest: bool) -> float:
            alpha = math.degrees(math.asin((x - front["xc"]) / rpx))
            return (alpha - 90 - (180 / front["count"] if crest else 0)) % period

        for name, x, rpx, crest in (("crest", front["crestX"], front["crestRpx"], True),
                                    ("floor", front["floorX"], front["floorRpx"], False)):
            with self.subTest(landmark=name):
                self.assertGreater(abs(x - front["xc"]), 0.1 * rpx, "Use a noncentral landmark")
                self.assertLess(circular_gap(phase(x, rpx, crest), front["truth"], period), 1e-3)
                mirrored = 2 * front["xc"] - x
                self.assertGreater(circular_gap(phase(mirrored, rpx, crest), front["truth"], period), 5)
        outer = phase(front["floorX"], front["outerRpx"], False)
        self.assertGreater(circular_gap(outer, front["truth"], period), 1,
                           "A recessed floor divided by the outer radius gives a biased angle")

        relief = out["relief"]
        self.assertAlmostEqual(relief["aligned"], 1, delta=1e-5)
        self.assertAlmostEqual(relief["halfSample"], math.cos(math.pi / 8), delta=1e-5)
        self.assertGreater(relief["denserHalfSample"], relief["halfSample"])
        stated = re.search(r"(\d+\.\d)%", prose)
        self.assertIsNotNone(stated, "State the off-grid relief range")
        self.assertAlmostEqual(float(stated[1]) / 100, relief["halfSample"], delta=5e-4)

        seat = out["seat"]
        self.assertEqual(calls["stepped_sleeve"]["segments"], seat["N"])
        self.assertLess(seat["reindexed"], 1e-4, "Reindexing by N/4 must land on the lathe ring")
        self.assertAlmostEqual(seat["unshifted"], seat["R"] * math.sqrt(2), delta=1e-4)
        self.assertAlmostEqual(seat["oppositeShift"], 2 * seat["R"], delta=1e-4)
        self.assertAlmostEqual(seat["sagitta"], seat["R"] * (1 - math.cos(math.pi / seat["N"])), delta=1e-5)
        half_step = 2 * seat["R"] * math.sin(math.pi / (2 * seat["indivisibleN"]))
        self.assertAlmostEqual(seat["indivisibleBest"], half_step, delta=1e-4,
                               msg="With N not divisible by 4, no reindex meets the lathe")
        self.assertIn("128", prose)
        stepped_sleeve(**{**calls["stepped_sleeve"], "segments": 128})
        with self.assertRaisesRegex(ValueError, "12..128"):
            stepped_sleeve(**{**calls["stepped_sleeve"], "segments": 129})

    def test_denser_fades_bend_the_rendered_floor_within_budget(self) -> None:
        result = run_with_three(_FADE_PROBE)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        out = json.loads(result.stdout)
        radius, height, depth, start, end, fade, sectors = 2, 5, 0.25, 0.6, 4, 0.5, 64

        def smooth(t: float) -> float:
            return t * t * (3 - 2 * t)

        walls = out["walls"]
        self.assertTrue(out["defaultSame"], "Omitting segmentsPerFade must keep the two-segment wall")
        self.assertEqual(walls["default"]["ys"], walls["2"]["ys"])
        for n in (2, 4, 8):
            wall = walls[str(n)]
            with self.subTest(segmentsPerFade=n):
                knots = [j / n for j in range(n + 1)]
                expected = [0, *(start + fade * t for t in knots),
                            *(end - fade * t for t in knots[::-1]), height]
                self.assertEqual(len(wall["ys"]), 2 * n + 4)
                self.assertEqual(wall["triangles"], 2 * sectors * (2 * n + 3))
                for actual, y, v in zip(wall["ys"], expected, wall["v"]):
                    self.assertAlmostEqual(actual, y, delta=1e-6)
                    self.assertAlmostEqual(v, actual / height, delta=1e-6, msg="V follows actual height")
                self.assertTrue(all(b - a >= height * 1e-6 for a, b in zip(wall["ys"], wall["ys"][1:])))
                self.assertTrue(wall["seams"], "Seam copies positions, normals and V; U closes at 1")
                fades = [0, *knots, *knots[::-1], 0]
                for r, crest, t in zip(wall["floor"], wall["crest"], fades):
                    self.assertAlmostEqual(r, radius - depth * smooth(t), delta=2e-6)
                    self.assertAlmostEqual(crest, radius, delta=2e-6)

        target = radius - depth * smooth(0.2)
        chamfer = radius - depth * 0.2
        for end_index in (0, 1):
            with self.subTest(fade_end=("rising", "falling")[end_index]):
                coarse, dense = walls["2"]["atFifth"][end_index], walls["4"]["atFifth"][end_index]
                self.assertAlmostEqual(coarse, chamfer, delta=1e-5,
                                       msg="Two segments render a straight chamfer")
                self.assertGreater(abs(dense - chamfer), 0.05 * depth,
                                   "Four segments must bend off the chamfer")
                self.assertAlmostEqual(dense, radius - depth * (0.8 * smooth(0.25)), delta=1e-5)
                self.assertLess(abs(dense - target), 0.25 * abs(coarse - target))

        self.assertTrue(out["bottle"]["sameAsFour"], "The printed bottle wall uses four segments per fade")
        self.assertEqual(out["bottle"]["triangles"], walls["4"]["triangles"])
        self.assertLessEqual(out["bottle"]["triangles"], 2000)
        self.assertGreater(walls["8"]["triangles"], 2000)
        self.assertEqual(out["budget"], {"exact": True, "oneLess": True})
        self.assertAlmostEqual(out["phase"]["floor"], radius - depth, delta=2e-6)
        self.assertAlmostEqual(out["phase"]["crest"], radius, delta=2e-6)
        self.assertGreater(out["phase"]["unshifted"], radius - depth + 0.01)
        self.assertEqual(out["accepted"], [], "segmentsPerFade accepts only 2, 4 or 8")
        self.assertEqual(out["spacing"], {"coarse": True, "fine": True},
                         "Each new ring keeps the minimum ring spacing")

        prose = " ".join(wall_prose().split())
        self.assertIn("rowCount = 2 * segmentsPerFade + 4", prose)
        peaks = re.search(r"(\d+\.\d)%, (\d+\.\d)% and (\d+\.\d)% of `depth`", prose)
        self.assertIsNotNone(peaks, "State the measured peak fade error for 2, 4 and 8 segments")
        for stated, n in zip(peaks.groups(), (2, 4, 8)):
            self.assertAlmostEqual(float(stated) / 100, walls[str(n)]["peak"], delta=5e-4)

    def test_denser_fades_keep_the_literal_wall_invariants(self) -> None:
        wrap = ("const printed = flutedWall;\n"
                "flutedWall = options => printed({ segmentsPerFade: 4, ...options });\n")
        result = run_with_three(wrap + _PROBE)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_timer_grip_phase_offsets_the_rib_set_by_half_a_pitch(self) -> None:
        _, parts, calls = timer_example()
        grip, call = parts["grip"], calls["radial_grip"]
        self.assertEqual((grip["id"], grip["parent"], grip["count"]), ("timer-dial-grip", "timer-dial", 48))
        unphased = radial_grip(**{**call, "phase_deg": 0})
        self.assertEqual({**grip, "placement": {**grip["placement"], "startAngleDeg": 0}}, unphased,
                         "Phase moves only the start angle")
        pitch = 360 / grip["count"]
        start = grip["placement"]["startAngleDeg"]
        # The emitter places instance i at startAngleDeg + i * 360 / count.
        ribs = [start + i * pitch for i in range(grip["count"])]
        for angle in ribs:
            self.assertAlmostEqual(circular_gap(angle, 0, pitch), pitch / 2, delta=1e-9,
                                   msg="Each rib must sit midway between phase-zero ribs")


if __name__ == "__main__":
    unittest.main()
