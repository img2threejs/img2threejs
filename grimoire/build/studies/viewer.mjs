import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { createLensModel } from './lens.mjs';
import { createRadioModel } from './radio.mjs';

const studies = {
  lens: {
    create: createLensModel, detail: 'Lift the cap', backdrop: 0xffffff,
    // Native calibration: width, height, yaw, elevation, roll, distance, FOV, dx, dy.
    fixed: [840, 735, -59.54, 0, 31.03, 182.3, 31.77, 9.36, -20.85],
    // Side-on enough to read the ribs, silver ring, fine flutes and capped edge together.
    macro: { target: [-22, 6, 8], yaw: -68, elevation: 20, distance: 104 },
    inspect: {
      label: 'Optics', detail: 1, note: 'Cap lifted to show the glass and iris.',
      target: [0, 0, 20], yaw: -26, elevation: 16, distance: 92,
    },
  },
  radio: {
    create: createRadioModel, detail: 'Turn the tuner', backdrop: 0xf4f0e8,
    fixed: [830, 565, -16.666, 36.381, 7.377, 393.555, 17.084, -5.644, -0.648],
    macro: { target: [40, 4, 22], yaw: -14, elevation: 16, distance: 122 },
    inspect: { label: 'Grille', target: [-24, -8, 20], yaw: 0, elevation: 0, distance: 58 },
  },
};
const orbits = { front: 0, right: 90, rear: 180, left: 270 };
// Orbiting this far from the photo angle levels its roll and recentres its offset.
const TILT_EASE = 1.2;
// Clay takes less environment fill so the movable key light can model the relief.
const FILL = { lit: 0.68, clay: 0.3 };
const { degToRad, radToDeg } = THREE.MathUtils;
const params = new URLSearchParams(location.search);
const clean = params.get('clean') === '1';
const stage = document.querySelector('#stage');
const modelInput = document.querySelector('#model');
const detailInput = document.querySelector('#detail');
const lightInput = document.querySelector('#light');
const viewButtons = document.querySelectorAll('[data-view]');
const clayButton = document.querySelector('#clay');
const inspectButton = document.querySelector('#inspect');
const note = document.querySelector('#note');
const status = document.querySelector('#status');

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(32, 1, 0.5, 2500);
let renderer;
try {
  renderer = new THREE.WebGLRenderer({ antialias: true });
} catch (error) {
  status.textContent = 'WebGL is unavailable. Open the studies in a WebGL-enabled browser.';
  throw error;
}
renderer.setPixelRatio(clean ? 1 : Math.min(window.devicePixelRatio, 2));
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 0.95;
const canvas = renderer.domElement;
canvas.tabIndex = clean ? -1 : 0;
canvas.setAttribute('aria-label', 'Interactive 3D model');
canvas.setAttribute('aria-describedby', 'orbit-help');
stage.append(canvas);

const pmrem = new THREE.PMREMGenerator(renderer);
const room = new RoomEnvironment();
scene.environment = pmrem.fromScene(room, 0.035).texture;
scene.environmentIntensity = FILL.lit;
room.dispose();
pmrem.dispose();
const key = new THREE.DirectionalLight(0xfff7eb, 2.4);
const rim = new THREE.DirectionalLight(0xeaf2ff, 0.75);
rim.position.set(65, 90, -130);
scene.add(key, rim, new THREE.HemisphereLight(0xfffaf3, 0xb6aca0, 0.28));

const controls = new OrbitControls(camera, canvas);
controls.enablePan = false;
const direction = new THREE.Vector3();
const corner = new THREE.Vector3();
const right = new THREE.Vector3();
const up = new THREE.Vector3();
const spherical = new THREE.Spherical();
const requestedView = params.get('view');
const isView = name => ['fixed', 'macro', 'inspect'].includes(name) || Object.hasOwn(orbits, name);
let view = isView(requestedView) ? requestedView : 'fixed';
let study;
let width, height;
// What the last preset adds to a plain orbit camera: an overview's distance and screen room
// (no distance for close views) and, for fixed, the photo direction.
let framing = { distance: 0, room: 0, photo: null };
let detail = 0;
let detailBeforePreset = null;
let clay = false;
const standIns = new Map();
const dressed = new Map();

function standIn(material) {
  const printed = (material.map || material.alphaMap) && (material.transparent || material.alphaTest > 0);
  const clear = material.transparent || material.transmission > 0;
  const kind = !material.visible || printed ? 'hidden' : clear ? 'glass' : 'solid';
  const id = `${kind}:${material.side}`;
  if (!standIns.has(id)) {
    const options = { name: `Clay ${kind}`, color: 0x8f897f, roughness: 0.86, metalness: 0, side: material.side };
    // Printed sheets draw nothing, and glass stays see-through instead of becoming a solid card.
    if (kind === 'hidden') options.visible = false;
    if (kind === 'glass') {
      Object.assign(options, { color: 0xbdb8ae, roughness: 0.25, transparent: true, opacity: 0.09, depthWrite: false });
    }
    standIns.set(id, new THREE.MeshStandardMaterial(options));
  }
  return standIns.get(id);
}

function undress() {
  for (const [part, [original, stock]] of dressed) if (part.material === stock) part.material = original;
  dressed.clear();
}

// Only material references change, so visibility, geometry and textures are never at risk.
function dress() {
  undress();
  if (!clay) return;
  study.model.traverse(part => {
    if (!part.material) return;
    const original = part.material;
    part.material = Array.isArray(original) ? original.map(standIn) : standIn(original);
    dressed.set(part, [original, part.material]);
  });
}

function render() {
  renderer.render(scene, camera);
}

function aim(yaw, elevation) {
  const a = degToRad(yaw), e = degToRad(elevation);
  direction.set(Math.sin(a) * Math.cos(e), Math.sin(e), Math.cos(a) * Math.cos(e));
}

// Each bounding-box corner as screen-right, screen-up and toward-camera offsets from the target.
function* boxCorners() {
  const { min, max } = study.bounds;
  right.set(direction.z, 0, -direction.x).normalize();
  up.crossVectors(direction, right);
  for (const x of [min.x, max.x]) for (const y of [min.y, max.y]) for (const z of [min.z, max.z]) {
    corner.set(x, y, z).sub(controls.target);
    yield [Math.abs(right.dot(corner)), Math.abs(up.dot(corner)), direction.dot(corner)];
  }
}

// Fit the box in both screen axes, including perspective depth.
function frameBounds() {
  const vertical = 0.84 * Math.tan(degToRad(camera.fov / 2));
  const horizontal = vertical * camera.aspect;
  let distance = 0;
  for (const [x, y, z] of boxCorners()) distance = Math.max(distance, z + Math.max(x / horizontal, y / vertical));
  return distance;
}

// The converse: how far the box reaches toward the frame edge (1) from a given distance.
function frameReach(distance) {
  const vertical = Math.tan(degToRad(camera.fov / 2));
  const horizontal = vertical * camera.aspect;
  let reach = 0;
  for (const [x, y, z] of boxCorners()) {
    reach = Math.max(reach, Math.max(x / horizontal, y / vertical) / (distance - z));
  }
  return reach;
}

// Idempotent, so it can follow OrbitControls' own lookAt without the image jumping.
function applyFraming() {
  const { distance, photo } = framing;
  camera.clearViewOffset();
  camera.aspect = width / height;
  camera.fov = 32;
  camera.zoom = 1;
  camera.lookAt(controls.target);
  let weight = 0;
  if (photo) {
    const [w, h, , , tilt, , fov, dx, dy] = study.fixed;
    const scale = Math.min(width / w, height / h);
    const turned = direction.copy(camera.position).sub(controls.target).angleTo(photo);
    weight = Math.max(0, 1 - Math.max(0, turned - 1e-6) / TILT_EASE);
    // Keep the native frame within a narrower or taller viewport without cropping.
    camera.fov = radToDeg(2 * Math.atan(Math.tan(degToRad(fov / 2)) * height / (scale * h)));
    camera.rotateZ(degToRad(tilt) * weight);
    camera.setViewOffset(width, height, -dx * scale * weight, -dy * scale * weight, width, height);
  }
  if (distance) {
    // Zoom out, never in, when an orbit or a narrower stage needs more room than the preset did.
    // The preset distance is used, so the user's own zoom is left alone.
    direction.copy(camera.position).sub(controls.target).normalize();
    const reach = frameReach(distance);
    // The photo pose may fill more of the frame than other angles; that allowance eases out too.
    framing.room ||= Math.max(0.95, reach);
    camera.zoom = Math.min(1, THREE.MathUtils.lerp(0.95, framing.room, weight) / reach);
  }
  camera.updateProjectionMatrix();
}

function placeCamera() {
  framing = { distance: 0, room: 0, photo: null };
  camera.aspect = width / height;
  camera.fov = 32;
  controls.target.copy(study.center);
  let distance, closest = 1.05;
  if (view === 'fixed') {
    const [, , yaw, elevation, , nativeDistance] = study.fixed;
    controls.target.set(0, 0, 0);
    aim(yaw, elevation);
    framing.photo = direction.clone();
    distance = nativeDistance;
  } else if (view === 'macro' || view === 'inspect') {
    const close = study[view];
    controls.target.set(...close.target);
    aim(close.yaw, close.elevation);
    distance = close.distance * Math.max(1, 1 / camera.aspect);
    closest = 0.45;
  } else {
    aim(orbits[view], 12);
    distance = frameBounds();
  }
  if (view !== 'macro' && view !== 'inspect') framing.distance = distance;
  // Never clamp a preset on the first orbit input.
  controls.minDistance = Math.min(study.radius * closest, distance * 0.6);
  controls.maxDistance = distance * 2.5;
  camera.position.copy(controls.target).addScaledVector(direction, distance);
  applyFraming();
}

function markView() {
  for (const button of viewButtons) button.setAttribute('aria-pressed', String(button.dataset.view === view));
}

function applyDetail(t) {
  // The model always poses with its own materials in place.
  undress();
  study.model.userData.setDetail(t);
  dress();
  detail = t;
  detailInput.value = t;
}

// A preset that had to move the detail slider gives the earlier value back when left.
function presetDetail() {
  const wanted = study[view]?.detail;
  if (wanted !== undefined) {
    detailBeforePreset ??= detail;
    applyDetail(wanted);
  } else if (detailBeforePreset !== null) {
    applyDetail(detailBeforePreset);
    detailBeforePreset = null;
  }
  note.textContent = detailBeforePreset === null ? '' : study[view].note;
}

function setView(name) {
  if (!isView(name)) return;
  view = name;
  presetDetail();
  placeCamera();
  markView();
  render();
}

function setDetail(t = 0) {
  detailBeforePreset = null;
  note.textContent = '';
  applyDetail(t);
  render();
}

function setClay(enabled) {
  clay = Boolean(enabled);
  clayButton.setAttribute('aria-pressed', String(clay));
  scene.environmentIntensity = clay ? FILL.clay : FILL.lit;
  dress();
  render();
}

function setLight(t = 0.35) {
  const angle = degToRad(-58 + 116 * t);
  key.position.set(145 * Math.sin(angle), 110, 145 * Math.cos(angle));
  lightInput.value = t;
  if (study) render();
}

function select(id) {
  if (!Object.hasOwn(studies, id) || studies[id] === study) return;
  if (study) {
    undress();
    scene.remove(study.model);
  }
  study = studies[id];
  if (!study.model) {
    study.model = study.create();
    study.bounds = new THREE.Box3().setFromObject(study.model);
    study.center = study.bounds.getCenter(new THREE.Vector3());
    study.radius = study.bounds.getSize(new THREE.Vector3()).length() / 2;
  }
  detailBeforePreset = null;
  applyDetail(0);
  scene.add(study.model);
  scene.background = new THREE.Color(clean ? study.backdrop : 0xf7f5ef);
  modelInput.value = id;
  inspectButton.textContent = study.inspect.label;
  document.querySelector('#detail-label').textContent = study.detail;
  setView(view || 'fixed');
}

function resize() {
  const w = stage.clientWidth, h = stage.clientHeight;
  if (!w || !h || (width === w && height === h)) return;
  width = w;
  height = h;
  renderer.setSize(w, h, false);
  if (!study) return;
  if (view) placeCamera();
  else applyFraming();
  render();
}

controls.addEventListener('change', () => {
  if (view) {
    view = null;
    markView();
  }
  applyFraming();
  render();
});
canvas.addEventListener('keydown', event => {
  const { key } = event;
  spherical.setFromVector3(direction.copy(camera.position).sub(controls.target));
  switch (key) {
    case 'ArrowLeft': spherical.theta -= 0.13; break;
    case 'ArrowRight': spherical.theta += 0.13; break;
    case 'ArrowUp': spherical.phi -= 0.13; break;
    case 'ArrowDown': spherical.phi += 0.13; break;
    case '+': case '=': spherical.radius *= 0.9; break;
    case '-': spherical.radius /= 0.9; break;
    default: return;
  }
  event.preventDefault();
  camera.position.copy(controls.target).add(direction.setFromSpherical(spherical.makeSafe()));
  controls.update();
});
for (const button of viewButtons) button.addEventListener('click', () => setView(button.dataset.view));
modelInput.addEventListener('change', () => select(modelInput.value));
detailInput.addEventListener('input', () => setDetail(detailInput.valueAsNumber));
clayButton.addEventListener('click', () => setClay(!clay));
lightInput.addEventListener('input', () => setLight(lightInput.valueAsNumber));
new ResizeObserver(resize).observe(stage);
resize();
setLight();
select(Object.hasOwn(studies, params.get('model')) ? params.get('model') : 'lens');
status.hidden = true;
window.__IMG2THREEJS_VIEWER__ = {
  scene, camera, renderer, get model() { return study.model; }, setView, setDetail, setLight, setClay, render, select,
};
window.__IMG2THREEJS_READY__ = true;
