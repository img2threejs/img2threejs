import * as THREE from '/three/three.module.js';
import { createActionClock } from '/runtime/scripts/action-fx.mjs';
import { createWeaponTrail } from '/runtime/vfx/weapon-trail.mjs';
import { createSpirit } from '/runtime/vfx/spirit.mjs';
import { createCameraFx } from '/runtime/vfx/camera-fx.mjs';
import { createSound } from '/runtime/vfx/sound.mjs';

const contact = 0.30;
const tracks = {
  'weapon-trail': [0.135, contact, 0.37, 0.48, 0.70],
  spirit: [0.19, 0.38, 0.77, 1.53, 1.96],
  'camera-fx': [0.27, contact + 0.025, 0.40, 0.60, 0.93],
};
const labels = ['01  BIRTH / ANTICIPATION', '02  CONTACT', '03  EXPANSION', '04  DECAY', '05  END'];
const impact = (t) => {
  const u = THREE.MathUtils.clamp((t - 0.02) / (contact - 0.02), 0, 1);
  return 1.30 - 2.36 * u ** 2.2 + 0.12 * Math.sin(20 * Math.max(0, t - contact)) * Math.exp(-10 * Math.max(0, t - contact));
};

function board(width, height) {
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  document.body.replaceChildren(canvas);
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = '#101521';
  ctx.fillRect(0, 0, width, height);
  ctx.font = '12px monospace';
  ctx.fillStyle = '#e3edff';
  return ctx;
}

function fixture(width, height, mode) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
  renderer.setSize(width, height, false);
  renderer.setClearColor(0x151829);
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(0x101222, 0.065);
  const camera = new THREE.PerspectiveCamera(36, width / height, 0.05, 40);
  camera.position.set(2.8, 2.8, 7.4);
  camera.lookAt(0, 1.38, 0);
  const anchor = new THREE.Object3D();
  const pivot = new THREE.Group();
  pivot.position.set(-0.40, 1.52, 0);
  scene.add(anchor, pivot, new THREE.HemisphereLight(0xbccfff, 0x3b293a, 1.85));
  const key = new THREE.DirectionalLight(0xf0ccab, 2.8);
  key.position.set(3, 6, 4);
  scene.add(key);
  const rim = new THREE.DirectionalLight(0x6a9cff, 2.5);
  rim.position.set(-2, 3, -4);
  scene.add(rim);
  const iron = new THREE.MeshStandardMaterial({ color: 0x546683, metalness: 0.38, roughness: 0.38 });
  const gold = new THREE.MeshStandardMaterial({ color: 0xc38c54, metalness: 0.36, roughness: 0.4 });
  const obsidian = new THREE.MeshStandardMaterial({ color: 0x202030, roughness: 0.85 });
  const slate = new THREE.MeshStandardMaterial({ color: 0x31374c, roughness: 0.91 });
  const glow = new THREE.MeshBasicMaterial({ color: 0xefa065, toneMapped: false });
  function mesh(geometry, material, parent, x, y, z) {
    const object = new THREE.Mesh(geometry, material);
    parent.add(object);
    object.position.set(x, y, z);
    return object;
  }
  mesh(new THREE.CylinderGeometry(4.1, 4.5, 0.18, 12), obsidian, scene, 0, -0.14, 0);
  const tile = new THREE.CylinderGeometry(0.42, 0.44, 0.12, 6);
  for (let row = -4; row <= 4; row++) for (let column = -5; column <= 5; column++) {
    const x = (column + (row % 2) * 0.5) * 0.75, z = row * 0.64;
    if (x*x + z*z < 14) mesh(tile, slate, scene, x, -0.085 + 0.018 * Math.cos(column*5.6 + row), z).rotation.y = Math.PI / 6;
  }
  // Neutral runic crystal; the spirit module never contains model data.
  const model = new THREE.Group();
  model.position.set(mode === 'spirit' ? 0 : 0.85, mode === 'spirit' ? 1.63 : 1.23, mode === 'spirit' ? 0 : -0.95);
  model.rotation.y = 0.42;
  model.scale.setScalar(mode === 'spirit' ? 1 : 0.72);
  const crystal = new THREE.MeshStandardMaterial({ color: 0x4c95d1, emissive: 0x203e8f, emissiveIntensity: 1.25, metalness: 0.29, roughness: 0.36 });
  mesh(new THREE.OctahedronGeometry(0.82), crystal, model, 0, 0.12, 0).scale.set(0.85, 1.44, 0.85);
  const shard = new THREE.OctahedronGeometry(0.27);
  for (const [x, z] of [[0.77, 0.08], [-0.73, 0.04], [0.025, 0.76]]) {
    const s = mesh(shard, crystal, model, x, -0.17, z);
    s.scale.y = 1.65;
    s.rotation.z = -0.32 * Math.sign(x);
  }
  model.visible = false;
  scene.add(model);
  // Stylized hammer fixture, not a reconstruction of either owner weapon.
  if (mode !== 'spirit') {
    mesh(new THREE.CylinderGeometry(0.095, 0.07, 1.68, 8), iron, pivot, 0.67, 0, 0).rotation.z = Math.PI / 2;
    mesh(new THREE.CylinderGeometry(0.106, 0.106, 0.64, 8), obsidian, pivot, 0.22, 0, 0).rotation.z = Math.PI / 2;
    for (const x of [-0.16, 0, 0.15, 0.29, 0.44, 0.57, 1.22]) {
      mesh(new THREE.CylinderGeometry(0.113, 0.113, 0.026, 8), gold, pivot, x, 0, 0).rotation.z = Math.PI / 2;
    }
    mesh(new THREE.BoxGeometry(0.62, 0.85, 0.55), iron, pivot, 1.42, 0, 0);
    for (const y of [-0.45, 0.45]) {
      mesh(new THREE.CylinderGeometry(0.39, 0.34, 0.17, 8), gold, pivot, 1.42, y, 0);
      mesh(new THREE.CylinderGeometry(0.315, 0.34, 0.085, 8), iron, pivot, 1.42, y + Math.sign(y) * 0.11, 0);
    }
    mesh(new THREE.OctahedronGeometry(0.21), glow, pivot, 1.42, 0, 0.27).scale.set(0.85, 1, 0.35);
  }
  function sampleBlade(t, base, tip) {
    const a = impact(t), x = Math.cos(a), y = Math.sin(a);
    base.set(-0.40 + 0.66*x, 1.52 + 0.66*y, 0);
    tip.set(-0.40 + 1.77*x, 1.52 + 1.77*y, 0);
  }
  const cues = [
    { at: 0.02, sampleBlade, anchor, vfx: { 'weapon-trail': { duration: 0.65, width: 1.3, color: '#ff9447' } } },
    { at: mode === 'all' ? 0.065 : 0, anchor, vfx: { spirit: { color: '#6fbbff' } } },
    { at: contact, anchor, vfx: { 'camera-fx': { kick: 0.22, yaw: -30, shake: 2.6, fov: 4 } }, sound: { preset: 'heavy-impact' } },
  ].sort((a, b) => a.at-b.at);
  function render(t) {
    pivot.rotation.z = impact(t);
    renderer.render(scene, camera);
  }
  function make(id, quality, seed) {
    const options = { quality, seed, model };
    return id === 'spirit' ? createSpirit(THREE, scene, options) : id === 'weapon-trail' ? createWeaponTrail(THREE, scene, options)
      : createCameraFx(THREE, camera, options);
  }
  function dispose() {
    scene.traverse(o => {
      o.geometry?.dispose();
      o.material?.dispose();
    });
    if (!pivot.children.length) { iron.dispose(); gold.dispose(); glow.dispose(); }
    renderer.dispose();
    renderer.forceContextLoss();
  }
  return { renderer, model, cues, make, render, dispose };
}

function pixels(canvas) {
  const png = canvas.toDataURL('image/png');
  let hash = 2166136261;
  for (let i = 0; i < png.length; i++) hash = Math.imul(hash ^ png.charCodeAt(i), 16777619);
  return `${png.length}:${hash >>> 0}`;
}

export function showMotion(id, quality, width, height) {
  const f = fixture(width, height, id), { renderer, cues, model } = f;
  const count = quality === 'mobile' ? 1 : 5;
  const c = board(width*count, height+40);
  const canvas = renderer.domElement;
  const signature = (t) => { f.render(t); return pixels(canvas); };
  const endTime = tracks[id][4];
  const visibleTime = tracks[id][2];
  model.visible = true; f.render(visibleTime); model.visible = false;
  const memoryBefore = { ...renderer.info.memory, programs: renderer.info.programs.length };
  const baseline = signature(endTime);
  const endDraw = renderer.info.render.calls;
  const unmodified = signature(visibleTime);
  const baselineTriangles = renderer.info.render.triangles;
  const fx = f.make(id, quality, 17);
  fx.draw(cues, visibleTime);
  const visibleTriangles = fx.stats().triangles;
  const direct = signature(visibleTime);
  const addedTriangles = renderer.info.render.triangles - baselineTriangles;
  const loadedGeometries = renderer.info.memory.geometries;
  const clock = createActionClock({ duration: 3, cues }, { visual: fx });
  clock.play(0);
  for (let i = 1; i < 14; i++) clock.advance(i * visibleTime / 14);
  clock.advance(visibleTime);
  const stepped = signature(visibleTime);
  for (let i = 0; i < count; i++) {
    const index = count === 1 ? 1 : i;
    const t = tracks[id][index];
    clock.seek(t, 1);
    f.render(t);
    c.drawImage(canvas, i*width, 40);
    c.fillText(`${labels[index]} / ${t.toFixed(3)} s`, i*width + 10, 16);
    c.fillText(`${id.toUpperCase()} · ${quality.toUpperCase()}`, i*width + 10, 33);
  }
  fx.draw(cues, endTime);
  const end = signature(endTime);
  fx.draw(cues, visibleTime);
  fx.clear();
  const clear = signature(endTime);
  const clearDraw = renderer.info.render.calls;
  clock.dispose();
  f.render(endTime);
  const memoryAfter = { ...renderer.info.memory, programs: renderer.info.programs.length };
  function variant(seed) {
    const alternative = f.make(id, quality, seed);
    alternative.draw(cues, visibleTime);
    const result = signature(visibleTime);
    alternative.dispose();
    return result;
  }
  const sameSeed = variant(17), otherSeed = variant(31);
  f.dispose();
  return { direct, stepped, sameSeed, otherSeed, baseline, unmodified, end, clear, clearDraw, endDraw,
    memoryAfter, memoryBefore, loadedGeometries, visibleTriangles, addedTriangles };
}

export async function layered() {
  const f = fixture(800, 480, 'all'), { renderer, cues } = f;
  const c = board(800, 520);
  const adapters = ['weapon-trail', 'spirit', 'camera-fx'].map(id => f.make(id, 'desktop', 17));
  const t = contact + 0.027;
  f.render(t);
  const baseline = pixels(renderer.domElement);
  const context = new OfflineAudioContext(1, 48000, 48000);
  const audio = createSound({ context, seed: 17 });
  await audio.unlock();
  const visual = {
    draw: (cues, t) => adapters.forEach(fx => fx.draw(cues, t)),
    clear: () => adapters.forEach(fx => fx.clear()),
    dispose: () => adapters.forEach(fx => fx.dispose()),
  };
  const clock = createActionClock({ duration: 3, cues }, { visual, audio });
  clock.play(0);
  clock.advance(contact);
  clock.advance(t);
  f.render(t);
  const impactFrame = pixels(renderer.domElement);
  const rendered = await context.startRendering();
  c.fillText(`HAMMER CONTACT /  ${t.toFixed(3)} s  /  TRAIL + SPIRIT + CAMERA + IMPACT AUDIO`, 20, 24);
  c.drawImage(renderer.domElement, 0, 40);
  clock.dispose();
  f.dispose();
  return { baseline, impact: impactFrame, audio: rendered.getChannelData(0).some(x => Math.abs(x) > 0.05) };
}
