"""Run the local study adapter and viewer contracts on real Three."""

from __future__ import annotations

import json
import math
import re
import subprocess
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

if __package__:
    from .showcase_test_support import showcase_root
else:
    from showcase_test_support import showcase_root

STUDIES = Path(__file__).resolve().parents[2] / "grimoire/build/studies"
ADAPTER = STUDIES / "geometry.mjs"
# Startup failures are written to #status, which renders inside these containers.
STATUS_PATH = ("main", "#stage", "#status")
HIDDEN = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden")
WEBGL_MESSAGE = re.compile(r"status\.textContent = '([^']+)'")
# Thrown by the failing stand-ins below; it must never reach the page.
DETAIL = "private build detail"


class StartupMarkup(HTMLParser):
    """Collect the viewer's startup handlers, the initial status line and the page stylesheet."""

    def __init__(self) -> None:
        super().__init__()
        self.viewer_onerror = ""
        self.viewer_onload = ""
        self.status = ""
        self.style = ""
        self._in_style = False
        self._in_status = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        found = dict(attrs)
        if tag == "script" and found.get("src") == "./viewer.mjs":
            self.viewer_onerror = found.get("onerror") or ""
            self.viewer_onload = found.get("onload") or ""
        self._in_style = tag == "style"
        self._in_status = found.get("id") == "status"

    def handle_endtag(self, tag: str) -> None:
        if tag == "style":
            self._in_style = False
        self._in_status = False

    def handle_data(self, data: str) -> None:
        if self._in_style:
            self.style += data
        if self._in_status:
            self.status += data


def ellipse(cx: float, cy: float, rx: float, ry: float) -> list[list[float]]:
    return [[cx + rx * math.cos(i * math.tau / 32), cy + ry * math.sin(i * math.tau / 32)]
            for i in range(32)]


# Hand-authored Python-side fragments; no generated study modules are needed here.
FIXTURE = {
    "sleeve": {"points": [[5, 1], [5, 2.5], [5.5, 3], [6.5, 3], [7, 3.5], [7, 5.5],
                          [6.5, 6], [2.5, 6], [2, 5.5], [2, -1.5], [2.5, -2],
                          [4.5, -2], [5, -1.5], [5, 1]], "segments": 64},
    "plate": {"points": [[-7, -2], [-7, 3], [-5, 5], [5, 5], [7, 3], [7, -3],
                         [5, -5], [-5, -5]], "depth": 2.25,
              "holes": [ellipse(-3, 1, 1.5, 0.8), ellipse(3, -1, 0.8, 1.2)]},
    "grip": {"id": "fixture-grip", "parent": "pivot", "material": "rubber", "level": "micro",
             "primitive": "box", "count": 8, "instanceScale": [1.25, 4, 1.75],
             "placement": {"mode": "radial", "axis": [0, 1, 0], "radius": 18, "startAngleDeg": 22.5}},
}

PROBE = """
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import * as THREE from 'three';
import { lathe, plate, grip } from './geometry.mjs';

const fixture = JSON.parse(readFileSync(new URL('./fixture.json', import.meta.url), 'utf8'));
const material = new THREE.MeshStandardMaterial(); // FrontSide: probe both directions.
const vec = values => new THREE.Vector3(...values);
function near(actual, expected) {
  assert.ok(Math.abs(actual - expected) < 1e-5, `${actual} != ${expected}`);
}
function nearVec(actual, expected) {
  near(actual.distanceTo(vec(expected)), 0);
}
function hits(mesh, origin, direction) {
  mesh.updateWorldMatrix(true, false);
  return new THREE.Raycaster(vec(origin), vec(direction)).intersectObject(mesh, false);
}
function surface(mesh, origin, direction, distance, outward) {
  const [hit] = hits(mesh, origin, direction);
  assert.ok(hit, `missing surface from ${origin} along ${direction}`);
  near(hit.distance, distance);
  assert.ok(hit.face.normal.dot(vec(outward).normalize()) > 0.99,
    `face normal ${hit.face.normal.toArray()} != ${outward} at ${hit.point.toArray()}`);
}

test('sleeve has two outer steps, open bore and opposed rim bevels', () => {
  const geometry = lathe(fixture.sleeve);
  const sleeve = new THREE.Mesh(geometry, material);
  assert.equal(geometry.index.count, 64 * 13 * 6);
  for (const side of [-1, 1]) {
    assert.deepEqual(hits(sleeve, [0, side * 10, 0], [0, -side, 0]), []);
  }
  surface(sleeve, [12, 0, 0], [-1, 0, 0], 7, [1, 0, 0]);
  surface(sleeve, [12, 4, 0], [-1, 0, 0], 5, [1, 0, 0]);
  surface(sleeve, [0, 0, 0], [1, 0, 0], 2, [-1, 0, 0]);
  surface(sleeve, [4, 10, 0], [0, -1, 0], 4, [0, 1, 0]);
  surface(sleeve, [4, -10, 0], [0, 1, 0], 8, [0, -1, 0]);
  surface(sleeve, [2.25, 10, 0], [0, -1, 0], 4.25, [-Math.SQRT1_2, Math.SQRT1_2, 0]);
  surface(sleeve, [2.25, -10, 0], [0, 1, 0], 8.25, [-Math.SQRT1_2, -Math.SQRT1_2, 0]);
  surface(sleeve, [6.75, 10, 0], [0, -1, 0], 4.25, [Math.SQRT1_2, Math.SQRT1_2, 0]);
  surface(sleeve, [4.75, -10, 0], [0, 1, 0], 8.25, [Math.SQRT1_2, -Math.SQRT1_2, 0]);
  sleeve.rotation.x = Math.PI / 2; // The same local +Y datum can point along +Z.
  assert.deepEqual(hits(sleeve, [0, 0, 10], [0, 0, -1]), []);
  surface(sleeve, [4, 0, 10], [0, 0, -1], 4, [0, 1, 0]);
});

test('plate preserves silhouette and through holes with real reveal depth', () => {
  const geometry = plate(fixture.plate);
  const panel = new THREE.Mesh(geometry, material);
  geometry.computeBoundingBox();
  nearVec(geometry.boundingBox.min, [-7, -5, 0]);
  nearVec(geometry.boundingBox.max, [7, 5, 2.25]);
  for (const [x, y] of [[-3, 1], [3, -1], [-6.75, 4.75]]) {
    assert.deepEqual(hits(panel, [x, y, 8], [0, 0, -1]), []);
    assert.deepEqual(hits(panel, [x, y, -8], [0, 0, 1]), []);
  }
  surface(panel, [0, 0, 8], [0, 0, -1], 5.75, [0, 0, 1]);
  surface(panel, [0, 0, -8], [0, 0, 1], 8, [0, 0, -1]);
  // Probe a chord midpoint, not a vertex shared by two different face normals.
  const c = Math.cos(Math.PI / 16), s = Math.sin(Math.PI / 16);
  surface(panel, [-3, 1 + 0.4 * s, 0.9], [1, 0, 0], 0.75 * (1 + c), [-0.8 * s, -1.5 * (1 - c), 0]);
  surface(panel, [3 + 0.4 * s, -1, 1.4], [0, -1, 0], 0.6 * (1 + c), [-1.2 * (1 - c), 0.8 * s, 0]);
});

test('grip has physical dimensions, signed phase, even pitch and air gaps', () => {
  const ring = grip(fixture.grip, material);
  assert.equal(ring.count, 8);
  assert.equal(ring.geometry.index.count, 36);
  const matrix = new THREE.Matrix4();
  const centers = [];
  for (let i = 0; i < 8; i++) {
    const angle = Math.PI / 8 + i * Math.PI / 4;
    const [c, s] = [Math.cos(angle), Math.sin(angle)];
    ring.getMatrixAt(i, matrix);
    const center = new THREE.Vector3().setFromMatrixPosition(matrix);
    centers.push(center);
    nearVec(center, [9 * c, 0, -9 * s]);
    nearVec(vec([1, 0, 0]).applyMatrix4(matrix).sub(center), [1.25 * c, 0, -1.25 * s]);
    nearVec(vec([0, 1, 0]).applyMatrix4(matrix).sub(center), [0, 4, 0]);
    nearVec(vec([0, 0, 1]).applyMatrix4(matrix).sub(center), [1.75 * s, 0, 1.75 * c]);
  }
  for (let i = 0; i < 8; i++) near(centers[i].distanceTo(centers[(i + 1) % 8]), 18 * Math.sin(Math.PI / 8));
  ring.rotateX(Math.PI / 2);
  const x = 9 * Math.cos(Math.PI / 8), y = 9 * Math.sin(Math.PI / 8);
  surface(ring, [x, y, 10], [0, 0, -1], 8, [0, 1, 0]);
  assert.deepEqual(hits(ring, [9, 0, 10], [0, 0, -1]), []);
  assert.deepEqual(hits(ring, [9, 0, -10], [0, 0, 1]), []);
});
"""

# The viewer runs unchanged except that its GPU classes come from this shim.
SHIM = """
export * from 'three';
export class WebGLRenderer {
  constructor() { this.domElement = globalThis.__canvas; }
  setPixelRatio() {}
  setSize() {}
  render() {}
}
export class PMREMGenerator {
  fromScene() { return { texture: null }; }
  dispose() {}
}
"""

# Smallest surfaces the inspection tools must tell apart: relief, two printed sheets, glass.
STAND_IN = """
import * as THREE from 'three';

function create() {
  const root = new THREE.Group();
  const map = new THREE.Texture();
  const mesh = (name, material) => {
    const part = new THREE.Mesh(new THREE.BoxGeometry(20, 20, 20), material);
    part.name = name;
    root.add(part);
  };
  mesh('solid', new THREE.MeshStandardMaterial({ color: 0x224466, metalness: 0.6, bumpMap: map }));
  mesh('label', new THREE.MeshStandardMaterial({ map, transparent: true, alphaTest: 0.07, depthWrite: false }));
  mesh('cutout', new THREE.MeshStandardMaterial({ map, alphaTest: 0.04 }));
  mesh('glass', new THREE.MeshPhysicalMaterial({ transparent: true, opacity: 0.3, depthWrite: false }));
  root.userData.setDetail = t => { root.userData.detail = t; };
  return root;
}
export { create as createLensModel, create as createRadioModel };
"""

# A minimal page for viewer.mjs: just enough DOM for the real module to start.
FAKE_PAGE = """
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { test } from 'node:test';
import * as THREE from 'three';

const html = readFileSync(new URL('./index.html', import.meta.url), 'utf8');
const root = new EventTarget();
class Element extends EventTarget {
  constructor(extra) {
    super();
    // Three r186 OrbitControls listens on ownerDocument as well as getRootNode().
    Object.assign(this, { style: {}, dataset: {}, attributes: {}, clientWidth: 840, clientHeight: 735,
      ownerDocument: root }, extra);
  }
  setAttribute(name, value) { this.attributes[name] = value; }
  append() {}
  getRootNode() { return root; }
  get valueAsNumber() { return Number(this.value); }
}
const elements = new Map();
const element = id => elements.get(id) ?? elements.set(id, new Element()).get(id);
const buttons = [...html.matchAll(/data-view="(\\w+)"/g)].map(([, view]) => new Element({ dataset: { view } }));
globalThis.document = { querySelector: element, querySelectorAll: () => buttons };
globalThis.window = { devicePixelRatio: 1 };
globalThis.location = { search: '' };
globalThis.ResizeObserver = class { observe() {} };
globalThis.__canvas = new Element();
"""

# Boot the real viewer the way the page does, then fire the script element's load handler:
# a module script fires load once its evaluation has ended, whether or not it threw.
BOOT_PROBE = FAKE_PAGE + """
const boot = JSON.parse(readFileSync(new URL('./boot.json', import.meta.url), 'utf8'));
const status = element('#status');
status.textContent = boot.status;
const started = await import('./viewer.mjs').then(() => true, () => false);
new Function(boot.onload).call(new Element());
writeFileSync(new URL('./state.json', import.meta.url), JSON.stringify({
  started, ready: window.__IMG2THREEJS_READY__ ?? null, hidden: status.hidden ?? false, text: status.textContent,
}));
"""

VIEWER_PROBE = FAKE_PAGE + """
await import('./viewer.mjs');

const viewer = window.__IMG2THREEJS_VIEWER__;
const { camera } = viewer;
const press = key => __canvas.dispatchEvent(Object.assign(new Event('keydown', { cancelable: true }), { key }));
const pose = () => {
  camera.updateMatrixWorld(true);
  return [...camera.matrixWorld.elements, ...camera.projectionMatrix.elements];
};
const roll = () => {
  camera.updateMatrixWorld(true);
  const [right, up] = [0, 1].map(i => new THREE.Vector3().setFromMatrixColumn(camera.matrixWorld, i));
  return THREE.MathUtils.radToDeg(Math.atan2(right.y, up.y));
};
const near = (actual, expected) => actual.forEach((value, i) => assert.ok(
  Math.abs(value - expected[i]) < 1e-6, `element ${i}: ${value} != ${expected[i]}`));
test('a successful start hides the status line', () => {
  assert.equal(element('#status').hidden, true);
});

const parts = () => Object.fromEntries(viewer.model.children.map(part => [part.name, part]));
const looks = () => Object.fromEntries(Object.entries(parts()).map(([name, part]) => [name, part.material]));

test('leaving the fixed pose keeps its tilt and framing, and returning is exact', () => {
  viewer.setView('fixed');
  const fixed = pose();
  const tilt = roll();
  assert.ok(Math.abs(tilt) > 25);
  press('+');
  press('-');
  near(pose(), fixed);
  press('ArrowLeft');
  assert.ok(Math.abs(roll() - tilt) < 6, `one orbit step turned the image from ${tilt} to ${roll()}`);
  assert.equal(camera.view.enabled, true);
  for (let i = 0; i < 12; i++) press('ArrowLeft');
  assert.ok(Math.abs(roll()) < 1e-6, 'the photo tilt eases out away from the photo angle');
  for (const view of ['front', 'right', 'rear', 'left', 'macro', 'inspect']) viewer.setView(view);
  viewer.setClay(true);
  viewer.setClay(false);
  viewer.setView('fixed');
  assert.deepEqual(pose(), fixed);
});

test('clay swaps materials only and restores the exact originals', () => {
  viewer.select('lens');
  const original = looks();
  const geometry = Object.values(parts()).map(part => part.geometry);
  const before = Object.values(original).map(m => [m.color.getHex(), m.opacity, m.version]);
  viewer.setClay(true);
  viewer.setClay(true);
  const clay = looks();
  assert.notEqual(clay.solid, original.solid);
  assert.deepEqual([clay.solid.map, clay.solid.bumpMap, clay.solid.metalness], [null, null, 0]);
  assert.ok(clay.solid.roughness > 0.7 && !clay.solid.transparent);
  assert.deepEqual([clay.label.visible, clay.cutout.visible], [false, false]);
  assert.ok(clay.glass.visible && clay.glass.transparent && !clay.glass.depthWrite && clay.glass.opacity < 0.3);
  assert.equal(element('#clay').attributes['aria-pressed'], 'true');
  viewer.setDetail(0.5);
  assert.equal(looks().solid, clay.solid);
  const lens = viewer.model;
  viewer.select('radio');
  for (const part of lens.children) assert.equal(part.material, original[part.name]);
  assert.equal(looks().label.visible, false);
  viewer.select('lens');
  element('#clay').dispatchEvent(new Event('click'));
  for (const [name, part] of Object.entries(parts())) {
    assert.equal(part.material, original[name]);
    assert.equal(part.visible, true);
  }
  assert.deepEqual(Object.values(parts()).map(part => part.geometry), geometry);
  assert.deepEqual(Object.values(original).map(m => [m.color.getHex(), m.opacity, m.version]), before);
  assert.equal(element('#clay').attributes['aria-pressed'], 'false');
});

test('the inspect preset lifts the lens cap, shows it on the slider, and gives it back', () => {
  viewer.select('lens');
  const slider = element('#detail');
  const state = () => [viewer.model.userData.detail, Number(slider.value)];
  viewer.setDetail(0.25);
  viewer.setView('inspect');
  assert.deepEqual(state(), [1, 1]);
  viewer.setView('front');
  assert.deepEqual(state(), [0.25, 0.25]);
  viewer.setView('inspect');
  slider.value = 0.6;
  slider.dispatchEvent(new Event('input'));
  viewer.setView('macro');
  assert.deepEqual(state(), [0.6, 0.6]);
  viewer.select('radio');
  viewer.setDetail(0.3);
  viewer.setView('inspect');
  assert.deepEqual(state(), [0.3, 0.3]);
});
"""


# Startup faults after the module files themselves were served successfully.
THROWS_ON_IMPORT = STAND_IN + f"\nthrow new Error('{DETAIL}');\n"
THROWS_ON_BUILD = (f"export function createLensModel() {{ throw new Error('{DETAIL}'); }}\n"
                   "export { createLensModel as createRadioModel };\n")
NO_WEBGL = SHIM.replace("constructor() { this.domElement = globalThis.__canvas; }",
                        f"constructor() {{ throw new Error('{DETAIL}'); }}")


class DetailStudioTest(unittest.TestCase):
    def run_probe(self, files: dict[str, str], read: str = "") -> str:
        modules = showcase_root() / "node_modules"
        self.assertTrue((modules / "three/package.json").is_file(), f"Three.js missing in {modules}")
        with tempfile.TemporaryDirectory(prefix="img2threejs-detail-studio-") as tmp:
            work = Path(tmp)
            (work / "node_modules").symlink_to(modules, target_is_directory=True)
            for name, content in files.items():
                (work / name).write_text(content, encoding="utf-8")
            result = subprocess.run(["node", "--test", "probe.mjs"], cwd=work,
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            return (work / read).read_text(encoding="utf-8") if read else ""

    def boot(self, page: StartupMarkup, study: str = STAND_IN, shim: str = SHIM) -> dict[str, object]:
        viewer = (STUDIES / "viewer.mjs").read_text(encoding="utf-8")
        state = self.run_probe({
            "viewer.mjs": viewer.replace("from 'three';", "from './three-shim.mjs';"),
            "index.html": (STUDIES / "index.html").read_text(encoding="utf-8"),
            "three-shim.mjs": shim,
            "lens.mjs": study,
            "radio.mjs": study,
            "boot.json": json.dumps({"status": page.status, "onload": page.viewer_onload}),
            "probe.mjs": BOOT_PROBE,
        }, read="state.json")
        return json.loads(state)

    def test_adapter_on_real_three(self) -> None:
        self.run_probe({
            ADAPTER.name: ADAPTER.read_text(encoding="utf-8"),
            "fixture.json": json.dumps(FIXTURE, allow_nan=False),
            "probe.mjs": PROBE,
        })

    def test_viewer_inspection_tools_on_real_three(self) -> None:
        viewer = (STUDIES / "viewer.mjs").read_text(encoding="utf-8")
        self.run_probe({
            "viewer.mjs": viewer.replace("from 'three';", "from './three-shim.mjs';"),
            "index.html": (STUDIES / "index.html").read_text(encoding="utf-8"),
            "three-shim.mjs": SHIM,
            "lens.mjs": STAND_IN,
            "radio.mjs": STAND_IN,
            "probe.mjs": VIEWER_PROBE,
        })

    def test_clean_capture_keeps_startup_failures_visible(self) -> None:
        page = StartupMarkup()
        page.feed((STUDIES / "index.html").read_text(encoding="utf-8"))
        self.assertRegex(page.viewer_onerror, r"querySelector\('#status'\)\.textContent\s*=\s*'[^']+'")
        for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", page.style):
            for selector in selectors.split(","):
                words = selector.split()
                if words[:1] == [".clean"] and words[-1] in STATUS_PATH:
                    self.assertNotRegex(body, HIDDEN, f"{selector.strip()} hides startup failures in clean captures")

    def test_startup_failures_after_a_successful_load_reach_the_status_line(self) -> None:
        page = StartupMarkup()
        page.feed((STUDIES / "index.html").read_text(encoding="utf-8"))
        webgl = WEBGL_MESSAGE.search((STUDIES / "viewer.mjs").read_text(encoding="utf-8"))
        self.assertIsNotNone(webgl, "viewer.mjs no longer reports a missing WebGL context")

        started = self.boot(page)
        self.assertEqual(started, {"started": True, "ready": True, "hidden": True, "text": page.status})

        for name, study in (("module throws", THROWS_ON_IMPORT), ("model throws", THROWS_ON_BUILD)):
            with self.subTest(name):
                failed = self.boot(page, study)
                self.assertEqual([failed["started"], failed["ready"], failed["hidden"]], [False, None, False])
                self.assertNotIn(failed["text"], (page.status, webgl[1]))
                self.assertIn("README.md", failed["text"])
                self.assertNotIn(DETAIL, failed["text"])

        no_webgl = self.boot(page, shim=NO_WEBGL)
        self.assertEqual(no_webgl, {"started": False, "ready": None, "hidden": False, "text": webgl[1]})
