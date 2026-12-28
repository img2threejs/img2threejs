// How a composed skill behaves inside someone else's scene: their camera, clock, scale, sound and lights.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { createWeaponSkill, createCameraFx, createDestruction, META, PRESETS, QUALITY } from '../runtime/vfx/index.mjs';

function stage({ scale = 1 } = {}) {
  const scene = new THREE.Scene(), parent = new THREE.Group(), weapon = new THREE.Group(), ground = new THREE.Object3D();
  parent.scale.setScalar(scale);
  scene.add(parent); parent.add(weapon, ground);
  const spiritModel = new THREE.Mesh(new THREE.IcosahedronGeometry(1, 1), new THREE.MeshStandardMaterial());
  spiritModel.visible = false; spiritModel.position.y = 2.5; parent.add(spiritModel);
  scene.updateMatrixWorld(true);
  const world = (v, x, y, z) => v.set(x, y, z).applyMatrix4(parent.matrixWorld);
  const anchors = { ground, spirit: ground, samplePose(t) { weapon.position.y = 1 + t; },
    sampleBlade(t, a, b) { const k = t*6; world(a, Math.cos(k), 2+Math.sin(k), 0); world(b, 2.4*Math.cos(k), 2+2.4*Math.sin(k), 0); } };
  return { scene, parent, weapon, ground, spiritModel, anchors };
}
const view = () => {
  const camera = new THREE.PerspectiveCamera(40, 1.5, .1, 100);
  camera.position.set(0, 3, 11); camera.lookAt(0, 1.5, 0);
  return camera;
};
const poseOf = c => [...c.position.toArray(), ...c.quaternion.toArray(), c.fov];
const apart = (a, b) => Math.max(...a.map((x, i) => Math.abs(x - b[i])));

class FakeAudio extends EventTarget {
  state = 'running'; currentTime = 0; sampleRate = 8000; destination = {}; started = 0; buffers = 0;
  move(state) { this.state = state; this.dispatchEvent(new Event('statechange')); }
  resume() { this.move('running'); return Promise.resolve(); }
  createBuffer(_channels, length, rate) {
    this.buffers++;
    const data = new Float32Array(length);
    return { duration: length/rate, getChannelData: () => data };
  }
  node(extra) { return { connect: to => to, disconnect() {}, ...extra }; }
  createWaveShaper() { return this.node(); }
  createGain() { return this.node({ gain: { value: 1, setValueAtTime() {}, linearRampToValueAtTime() {} } }); }
  createBufferSource() { return this.node({ playbackRate: { value: 1 }, start: () => { this.started++; }, stop() {} }); }
}

test('orbit controls never inherit the camera kick', () => {
  const s = stage(), camera = view(), controls = new OrbitControls(camera);
  controls.target.set(0, 1.5, 0); controls.enableDamping = true; controls.update();
  const skill = createWeaponSkill(THREE, { ...s, camera });
  const home = poseOf(camera);
  let kicked = 0;
  for (let round = 0; round < 3; round++) {
    skill.play(round*20);
    for (let t = 0; t < 6; t += 1/60) {
      controls.update();
      skill.advance(round*20 + t);
      kicked = Math.max(kicked, apart(poseOf(camera), home)); // the frame on screen
      skill.restoreCamera();
      assert.ok(apart(poseOf(camera), home) < 1e-9, `the host camera moved at ${t}`);
    }
  }
  assert.ok(kicked > .05, 'the kick is still on screen');
  skill.dispose();
});

test('two skills share one camera in any order, with or without restoring', () => {
  for (const restore of [false, true]) {
    const s = stage(), camera = view(), home = poseOf(camera);
    const a = createWeaponSkill(THREE, { ...s, camera, spiritModel: undefined });
    const b = createWeaponSkill(THREE, { ...s, camera, spiritModel: undefined, preset: 'solar-eruption', seed: 5 });
    let kicked = 0;
    for (let round = 0; round < 3; round++) {
      a.play(round*20); b.play(round*20);
      for (let t = 0; t < 6; t += 1/60) {
        a.advance(round*20 + t); b.advance(round*20 + t);
        kicked = Math.max(kicked, apart(poseOf(camera), home));
        if (restore) { a.restoreCamera(); b.restoreCamera(); assert.deepEqual(poseOf(camera), home); }
      }
      assert.deepEqual(poseOf(camera), home, `drift after round ${round}`);
    }
    assert.ok(kicked > .05);
    a.seek(1.51, 100); b.seek(1.36, 100);
    a.dispose(); b.dispose();
    assert.deepEqual(poseOf(camera), home);
  }
});

test('the kick is lifted before the host writes its authored camera pose', () => {
  const s = stage(), camera = view(), seen = [];
  const authored = poseOf(camera);
  s.anchors.samplePose = () => seen.push(poseOf(camera));
  const skill = createWeaponSkill(THREE, { ...s, camera });
  for (const t of [1.51, 1.515, 1.52, 1.53]) skill.seek(t, 0);
  assert.ok(apart(poseOf(camera), authored) > .01);
  for (const pose of seen) assert.deepEqual(pose, authored);
  skill.dispose();
});

test('the camera kick follows the scale of its parent', () => {
  const throwOf = scale => {
    const parent = new THREE.Group(), camera = view(); parent.scale.setScalar(scale); parent.updateMatrixWorld(true);
    const at = camera.position.clone(), fx = createCameraFx(THREE, camera, { parent });
    fx.draw([{ at: 0, vfx: { 'camera-fx': {} } }], .02);
    return camera.position.distanceTo(at);
  };
  assert.ok(throwOf(1) > .02);
  assert.ok(Math.abs(throwOf(.1) / throwOf(1) - .1) < 1e-6);
});

test('an adaptive downgrade keeps the spirit a ghost, and replay and disposal still work', () => {
  for (const [preset, t] of [['thunder-judgment', 3.6], ['soul-reaper', 2.5], ['phoenix-rebirth', 2]]) {
    const s = stage(), original = s.spiritModel.material;
    const skill = createWeaponSkill(THREE, { ...s, preset, quality: 'adaptive', qualityHint: 'desktop' });
    const ghost = label => {
      assert.equal(s.spiritModel.visible, true, `${preset} ${label}`);
      assert.notEqual(s.spiritModel.material, original, `${preset} ${label}`);
      assert.equal(s.spiritModel.material.transparent, true, `${preset} ${label}`);
    };
    skill.seek(t, 0); skill.play(0); skill.advance(.001, .016); ghost('before');
    for (let i = 1; i <= 4; i++) skill.advance(.001 + i*.03, .03);
    assert.equal(skill.stats().quality, 'mobile');
    ghost('after the downgrade');
    skill.stop(); skill.play(2); skill.advance(2 + skill.hostTime(t), .016); ghost('on replay');
    skill.dispose();
    assert.equal(s.spiritModel.material, original);
    assert.equal(s.spiritModel.visible, false);
  }
});

test('a frame timestamp slightly older than the click holds the position; a different clock still fails', () => {
  const s = stage(), skill = createWeaponSkill(THREE, s);
  skill.play(10);
  assert.equal(skill.advance(9.98), 0);
  assert.equal(skill.advance(10.5), .5);
  assert.equal(skill.advance(10.4), .5);
  assert.equal(skill.advance(10.6), 10.6 - 10);
  skill.pause(10.55);
  assert.equal(skill.stats().state, 'paused');
  skill.play(20);
  assert.throws(() => skill.advance(3), /monotonic/);
  skill.dispose();
});

test('steady frames between fast and slow forget an old stutter', () => {
  const s = stage(), skill = createWeaponSkill(THREE, { ...s, quality: 'adaptive', qualityHint: 'cinematic' });
  let now = 0;
  skill.play(0);
  for (let i = 0; i < 200; i++) { const dt = i % 25 ? .0208 : .026; now += dt; skill.advance(now, dt); }
  assert.equal(skill.stats().quality, 'cinematic');
  skill.dispose();
});

test('effect lights stay in the scene, dark, so the host never recompiles its materials', () => {
  for (const preset of ['thunder-judgment', 'solar-eruption', 'phoenix-rebirth']) for (const quality of Object.keys(QUALITY)) {
    const s = stage(), skill = createWeaponSkill(THREE, { ...s, preset, quality });
    const census = () => { let present = 0, lit = 0; s.scene.traverseVisible(o => { if (o.isLight) { present++; lit += Number(o.intensity > 0); } }); return [present, lit]; };
    const [present, idle] = census();
    assert.ok(present > 0, `${preset} ${quality}`);
    assert.equal(idle, 0);
    let brightest = 0;
    for (let t = 0; t <= skill.duration; t += 1/30) {
      skill.seek(t, 0);
      const [now, lit] = census();
      assert.equal(now, present, `${preset} ${quality} light count changed at ${t}`);
      assert.equal(lit, skill.stats().lights);
      assert.ok(lit <= QUALITY[quality].lights);
      brightest = Math.max(brightest, lit);
    }
    assert.ok(brightest > 0);
    skill.stop();
    assert.deepEqual(census(), [present, 0]);
    skill.dispose();
    assert.deepEqual(census(), [0, 0]);
  }
});

test('light reaches as far across a scaled scene', () => {
  const sample = scale => {
    const s = stage({ scale }), skill = createWeaponSkill(THREE, s);
    skill.seek(1.505, 0);
    let lamp; s.scene.traverse(o => { if (o.isLight && o.intensity > 0) lamp ??= [o.intensity, o.distance, o.getWorldPosition(new THREE.Vector3()).length()]; });
    skill.dispose();
    return lamp;
  };
  const one = sample(1), tenth = sample(.1);
  for (const [i, power] of [2, 1, 1].entries()) assert.ok(Math.abs(tenth[i] / one[i] / .1**power - 1) < 1e-6, `${i}: ${tenth} against ${one}`);
});

const authorized = async (options = {}) => {
  const context = new FakeAudio(), s = stage();
  const skill = createWeaponSkill(THREE, { ...s, audio: { context, spatial: false }, ...options });
  assert.equal(await skill.unlockSound(), true);
  let host = 0;
  const run = () => { context.started = 0; host += 20; skill.stop(); skill.play(host); for (let t = 0; t < 2; t += .05) { context.currentTime = host + t; skill.advance(host + t); } return context.started; };
  return { context, skill, run };
};

test('sound returns by itself after an interruption, but only if the user had allowed it', async () => {
  const { context, skill, run } = await authorized();
  const normal = run();
  assert.ok(normal > 0);
  context.move('interrupted');
  assert.equal(run(), 0);
  context.move('running');
  assert.equal(run(), normal);
  skill.dispose();
  const silent = new FakeAudio(), other = createWeaponSkill(THREE, { ...stage(), audio: { context: silent } });
  silent.move('suspended'); silent.move('running');
  other.play(0); other.advance(1.6);
  assert.equal(silent.started, 0, 'a running context alone is not consent');
  other.dispose();
});

test('mute stops every voice and unmute brings them back', async () => {
  const { skill, run } = await authorized();
  const normal = run();
  assert.ok(normal > 0);
  skill.setMuted(true);
  assert.equal(run(), 0);
  skill.setMuted(false);
  assert.equal(run(), normal);
  skill.dispose();
});

test('sound mixes are ready before contact and are built in short slices', async () => {
  const { context, skill, run } = await authorized();
  let turns = 0, last = -1;
  for (let still = 0; still < 20;) { await new Promise(resolve => setTimeout(resolve)); if (context.buffers !== last) { last = context.buffers; turns++; still = 0; } else still++; }
  assert.ok(context.buffers > 3 && turns > 2, `${context.buffers} buffers over ${turns} turns`);
  run();
  assert.equal(context.buffers, last, 'nothing is synthesized while playing');
  skill.dispose();
});

test('one cue can be switched off by name without moving the others', () => {
  const at = options => { const s = stage(), skill = createWeaponSkill(THREE, { ...s, ...options }); skill.seek(1.52, 0); const n = skill.stats().drawCalls, host = skill.hostTime(2); skill.dispose(); return [n, host]; };
  const [all, host] = at({}), [without, same] = at({ effects: { contact: false } });
  assert.ok(without < all, `${without} of ${all}`);
  assert.equal(same, host);
  assert.throws(() => at({ effects: { contact: true } }), /contact/);
  assert.throws(() => at({ effects: { lightning: true } }), /lightning/);
});

test('a preset can be the caller\'s own definition', () => {
  const s = stage();
  const mine = { duration: 1, cues: [{ id: 'hit', at: .4, anchor: 'ground', hitStop: .1, vfx: { shockwave: { duration: .5 } } }] };
  const skill = createWeaponSkill(THREE, { ...s, preset: mine });
  assert.equal(skill.duration, 1);
  assert.ok(Math.abs(skill.hostTime(.6) - .7) < 1e-12);
  skill.seek(.5, 0);
  assert.ok(skill.stats().drawCalls > 0);
  skill.dispose();
  const bad = [[{ ...mine, duration: 0 }, /duration/], [{ duration: 1 }, /cues/], [{ ...mine, cues: [mine.cues[0], mine.cues[0]] }, /hit/],
    [{ ...mine, cues: [{ ...mine.cues[0], at: -1 }] }, /hit/], [{ ...mine, cues: [{ ...mine.cues[0], hitStop: NaN }] }, /hit/],
    [{ ...mine, cues: [{ id: 'hit', at: 0 }] }, /hit/], [{ ...mine, cues: [{ ...mine.cues[0], vfx: { nothing: {} } }] }, /nothing/]];
  for (const [preset, error] of bad) assert.throws(() => createWeaponSkill(THREE, { ...stage(), preset }), error);
  assert.throws(() => createWeaponSkill(THREE, { ...stage(), preset: 'no-such' }), /no-such/);
});

const buffers = parent => { const out = []; parent.traverseVisible(o => { for (const a of Object.values(o.geometry?.attributes ?? {})) out.push(...a.array.slice(0, 60)); }); return out; };

test('the seed reaches the effects', () => {
  const draw = seed => { const s = stage(), skill = createWeaponSkill(THREE, { ...s, seed }); skill.seek(1.6, 0); const got = buffers(s.parent); skill.dispose(); return got; };
  assert.deepEqual(draw(3), draw(3));
  assert.notDeepEqual(draw(3), draw(4));
});

test('disposing a void skill frees everything it created', () => {
  const s = stage(), born = new Set(), before = new Set([s.spiritModel.geometry, s.spiritModel.material]);
  const skill = createWeaponSkill(THREE, { ...s, preset: 'void-collapse' });
  for (const t of [.3, .9, 1.4, 2.1, 2.6]) {
    skill.seek(t, 0);
    s.parent.traverse(o => { for (const thing of [o.geometry, o.material]) if (thing && !before.has(thing)) born.add(thing); });
  }
  assert.ok([...born].some(x => x.name === 'Event horizon' || x.uniforms?.behind), 'the vortex lens was drawn');
  const kept = new Set(born);
  for (const thing of born) thing.addEventListener('dispose', () => kept.delete(thing));
  skill.dispose();
  assert.deepEqual([...kept].map(x => x.type), []);
  assert.equal(s.parent.children.length, 3);
});

test('the shared light and debris limits hold across modules', () => {
  const layer = (id, field) => {
    const create = () => { let live = false; return { draw() { live = true; }, clear() { live = false; }, dispose() {},
      stats() { return { drawCalls: Number(live), triangles: 0, particles: 0, lights: 0, debris: 0, [field]: live ? QUALITY.mobile[field] : 0 }; } }; };
    create.META = META[id];
    return create;
  };
  for (const field of ['lights', 'debris']) {
    const s = stage(), other = Object.fromEntries(Object.keys(META).filter(id => !['energy', 'smoke', 'sound', 'camera-fx'].includes(id)).map(id => [id, false]));
    const used = new Set(PRESETS['thunder-judgment'].cues.flatMap(cue => Object.keys(cue.vfx)));
    for (const id of Object.keys(other)) if (!used.has(id)) delete other[id];
    const skill = createWeaponSkill(THREE, { ...s, quality: 'mobile', effects: other, modules: { energy: layer('energy', field), smoke: layer('smoke', field) } });
    skill.seek(.25, 0);
    assert.equal(skill.stats()[field], QUALITY.mobile[field]);
    assert.equal(skill.stats().drawCalls, 1, field);
    skill.dispose();
  }
});

test('a cue can be mounted on its own anchor', () => {
  const place = own => {
    const s = stage(), elsewhere = new THREE.Object3D(); elsewhere.position.set(5, 0, 0); s.parent.add(elsewhere); s.scene.updateMatrixWorld(true);
    const skill = createWeaponSkill(THREE, { ...s, anchors: { ...s.anchors, ...(own && { contact: elsewhere }) } });
    skill.seek(1.505, 0);
    let x; s.parent.traverseVisible(o => { if (o.isLight && o.intensity > 0) x ??= o.getWorldPosition(new THREE.Vector3()).x; });
    skill.dispose();
    return x;
  };
  assert.ok(Math.abs(place(true) - place(false) - 5) < 1e-6);
});

test('the depth texture reaches the smoke', () => {
  const s = stage(), depthTexture = new THREE.DepthTexture(4, 4), skill = createWeaponSkill(THREE, { ...s, depthTexture });
  let soft = 0; s.parent.traverse(o => { if (o.material?.uniforms?.opaqueDepth?.value === depthTexture) soft++; });
  assert.ok(soft > 0);
  skill.dispose();
});
