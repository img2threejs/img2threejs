// How a composed skill behaves inside someone else's scene: their camera, clock, scale, sound and lights.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { createWeaponSkill, createCameraFx, createDestruction, createFire, META, PRESETS, QUALITY } from '../runtime/vfx/index.mjs';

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
    return { length, duration: length/rate, getChannelData: () => data };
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

// Same start, no effect: whatever the controls do on their own is the reference.
const orbit = () => {
  const camera = view(), controls = new OrbitControls(camera);
  controls.target.set(0, 1.5, 0); controls.enableDamping = true; controls.update();
  return { camera, controls };
};
const full = c => [...poseOf(c), ...c.projectionMatrix.elements];

test('commands between frames never leave a kick for the controls, whatever the command, order or skill', () => {
  const at = [1.518, 1.388]; // in the middle of each kick
  const commands = {
    play: (s, i, now) => { s.stop(); s.play(now); },
    pause: (s, i, now) => s.pause(now),
    resume: (s, i, now) => { s.pause(now); s.play(now); },
    seek: (s, i, now) => s.seek(at[i], now),
    'seek, pause and resume': (s, i, now) => { s.seek(at[i], now); s.pause(now); s.play(now); },
    stop: s => s.stop(),
    dispose: s => s.dispose(),
  };
  const names = Object.keys(commands);
  for (const first of names) for (const second of names) for (const flip of [false, true]) {
    const label = `${first}, ${second}${flip ? ', other skill first' : ''}`;
    const { camera, controls } = orbit(), ref = orbit(), s = stage();
    const skills = ['thunder-judgment', 'solar-eruption'].map((preset, i) =>
      createWeaponSkill(THREE, { ...s, spiritModel: undefined, camera, preset, seed: i+1, quality: 'mobile' }));
    const order = flip ? [1, 0] : [0, 1];
    let now = 0, kicked = 0;
    const frame = () => {
      controls.update(); ref.controls.update();
      for (const i of order) skills[i].advance(now);
      kicked = Math.max(kicked, apart(full(camera), full(ref.camera)));
      camera.updateMatrixWorld(); // what the renderer does
      order.map(i => skills[i]).find(skill => skill.stats().state !== 'disposed')?.restoreCamera(); // one call clears the whole camera
      assert.ok(apart(full(camera), full(ref.camera)) < 1e-9, `${label}: the controls kept the kick`);
      now += .004;
    };
    skills.forEach((skill, i) => { skill.play(0); skill.seek(at[i], now); });
    frame();
    assert.ok(kicked > .01, `${label}: the kick is still on screen`);
    for (const [i, name] of [[order[0], first], [order[1], second]]) {
      commands[name](skills[i], i, now);
      assert.deepEqual(full(camera), full(ref.camera), `${label}: ${name} moved the camera between frames`);
    }
    frame(); frame();
    for (const skill of skills) skill.dispose();
    frame();
  }
});

test('a paused frame looks the same on every render, and its kick never returns through another skill', () => {
  const s = stage(), camera = view(), home = full(camera);
  const make = (preset, seed) => createWeaponSkill(THREE, { ...s, spiritModel: undefined, camera, preset, seed });
  const a = make('thunder-judgment', 1), b = make('solar-eruption', 2);
  a.seek(1.518, 0);
  const shots = [0, 1, 2].map(now => {
    a.advance(now);
    const shot = full(camera);
    a.restoreCamera();
    assert.deepEqual(full(camera), home);
    return shot;
  });
  assert.ok(apart(shots[0], home) > .01, 'the paused frame carries its kick');
  assert.deepEqual(shots[1], shots[0]);
  assert.deepEqual(shots[2], shots[0]);
  b.play(3); // nothing of its own to show yet
  assert.deepEqual(full(camera), home);
  b.advance(3);
  assert.deepEqual(full(camera), home, 'the kick of a skill that is not drawn came back');
  b.restoreCamera(); a.dispose(); b.dispose();
  assert.deepEqual(full(camera), home);
});

test('a raycast right after the frame starts from the camera the host sees', () => {
  const s = stage(), dolly = new THREE.Group(), camera = view(), ray = new THREE.Raycaster();
  dolly.position.set(3, 0, 0); dolly.add(camera); s.scene.add(dolly); s.scene.updateMatrixWorld(true);
  const world = camera.matrixWorld.clone(), inverse = camera.matrixWorldInverse.clone();
  const skill = createWeaponSkill(THREE, { ...s, camera });
  skill.seek(1.518, 0); skill.advance(0);
  s.scene.updateMatrixWorld(); // what the renderer does
  assert.ok(apart(camera.matrixWorld.elements, world.elements) > .01);
  skill.restoreCamera();
  ray.setFromCamera(new THREE.Vector2(), camera);
  assert.ok(ray.ray.origin.distanceTo(new THREE.Vector3().setFromMatrixPosition(world)) < 1e-12);
  assert.deepEqual(camera.matrixWorld.elements, world.elements);
  assert.deepEqual(camera.matrixWorldInverse.elements, inverse.elements);
  skill.dispose();
});

test('the kick is lifted before the host writes its authored camera pose', () => {
  const s = stage(), camera = view(), seen = [];
  const authored = poseOf(camera);
  s.anchors.samplePose = () => seen.push(poseOf(camera));
  const skill = createWeaponSkill(THREE, { ...s, camera });
  for (const t of [1.51, 1.515, 1.52, 1.53]) { skill.seek(t, 0); skill.advance(0); }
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

test('no combination of cues puts more effect lights in the scene than the tier allows', () => {
  const fire = (id, at, light, duration = 1) => ({ id, at, anchor: 'ground', vfx: { fire: { light, duration } } });
  const lightning = { leadIn: false }, bolt = { id: 'bolt', at: .1, anchor: 'ground', vfx: { lightning } };
  const cases = {
    'one cue with both': [[{ id: 'both', at: .1, anchor: 'ground', vfx: { fire: { light: 55 }, lightning } }], 2],
    'overlapping fires and a bolt': [[bolt, fire('a', .2, 20), fire('b', .3, 90), fire('c', .4, 60)], 3],
    'one fire': [[fire('a', .2, 40)], 1],
    'fires in turn': [[fire('a', .2, 40, .3), fire('b', .5, 40, .3)], 1],
    'fire without light': [[fire('a', .2, 0)], 0],
  };
  for (const [name, [cues, wanted]] of Object.entries(cases)) for (const quality of Object.keys(QUALITY)) {
    const s = stage(), skill = createWeaponSkill(THREE, { ...s, quality, preset: { duration: 2, cues } });
    const label = `${name} on ${quality}`, lamps = [];
    s.scene.traverseVisible(o => { if (o.isLight) lamps.push(o); });
    assert.equal(lamps.length, Math.min(wanted, QUALITY[quality].lights), label);
    assert.equal(skill.stats().lamps, lamps.length, label);
    assert.equal(skill.stats().lights, 0, label);
    let most = 0;
    for (let t = 0; t < 2; t += 1/30) {
      skill.seek(t, 0);
      const lit = lamps.filter(lamp => lamp.intensity > 0).length;
      assert.equal(skill.stats().lights, lit, `${label} at ${t}`);
      most = Math.max(most, lit);
    }
    assert.equal(most, lamps.length, `${label}: every reserved light is used`);
    skill.dispose();
  }
  // With one lamp left for two fires, the stronger one gets it.
  const s = stage(), cues = [bolt, fire('strong', .2, 90), fire('weak', .4, 20)];
  const skill = createWeaponSkill(THREE, { ...s, quality: 'mobile', preset: { duration: 2, cues } });
  skill.seek(.6, 0);
  let firelight = 0;
  s.scene.traverseVisible(o => { if (o.isLight && o.color.getHex() === 0xff984a) firelight = o.intensity; });
  assert.ok(firelight > 40, `${firelight}`);
  skill.dispose();
});

// Fire lamps only: a lightning lamp is meant to jump.
const firelight = parent => { const out = []; parent.traverse(o => { if (o.isPointLight && o.color.getHex() === 0xff984a) out.push([o.intensity, ...o.position.toArray()]); }); return out; };
// The only light that may appear within a frame or two: a burst is authored to reach full strength in the first 2.6%
// of its duration. That excuses a rise during those frames, on a lamp standing at the burst. It never excuses a cut.
const blasts = (cues, from, to, x, xOf) => cues.some(cue => { const { mode, duration, radius = 1.04 } = cue.vfx.fire ?? {};
  return mode === 'burst' && to > cue.at && from < cue.at + .026*duration && Math.abs(x - xOf(cue) + radius*.38) < .01; });

test('a fire lamp never moves or jumps while it is lit, played or sought', () => {
  const fire = (id, at, rest) => ({ id, at, anchor: 'ground', vfx: { fire: { light: 24, duration: 2.5, embers: false, ...rest } } });
  const bolt = { id: 'bolt', at: 0, anchor: 'ground', vfx: { lightning: { leadIn: false, duration: .1 } } };
  // [cues, the sides one mobile lamp must light, in order]
  const cases = {
    'two equal fires': [[bolt, fire('left', .12), fire('right', .33)], ['left']],
    'a blast beside a long fire': [[bolt, fire('left', .12, { duration: 4 }), fire('right', 1.4, { mode: 'burst', duration: 1, light: 60 })], ['left', 'right', 'left']],
    'a fire that outlasts another': [[bolt, fire('left', .12, { duration: 1 }), fire('right', .6, { duration: 3 })], ['left', 'right']],
    'a stronger fire on the same spot': [[bolt, fire('left', .12), { ...fire('second', 1, { light: 60 }), anchor: 'left' }], ['left']],
    'one fire right after another': [[bolt, fire('left', .12, { duration: 1 }), fire('right', 1.12)], ['left', 'right']],
    'a third fire on one spot hides the first': [[bolt, fire('a', .12, { duration: 3 }), fire('b', .4, { light: 12 }), fire('c', 1.196)], ['left']],
    'a third fire back on the first of two sites': [[bolt, fire('left', .12, { duration: 3 }), fire('right', .4, { light: 12 }), { ...fire('again', 1.196), anchor: 'left' }], ['left']],
    'a fire hidden by two newer ones for a while': [[fire('left', .1, { duration: 4 }), fire('right', 1, { duration: 1 }), fire('ground', 1.3, { duration: 1 })], null],
  };
  for (const [name, { cues }] of Object.entries(PRESETS)) {
    const fires = cues.filter(cue => cue.vfx.fire).map(({ id, at, anchor, vfx }) => ({ id, at, anchor, vfx: { fire: vfx.fire } }));
    if (fires.length) cases[name] = [fires, null];
  }
  for (const [name, [cues, order]] of Object.entries(cases)) for (const quality of Object.keys(QUALITY)) for (const hz of [60, 120]) {
    const s = stage(), left = new THREE.Object3D(), right = new THREE.Object3D();
    left.position.x = -3; right.position.x = 3; s.parent.add(left, right); s.scene.updateMatrixWorld(true);
    const skill = createWeaponSkill(THREE, { ...s, quality, seed: 267, preset: { duration: 4.2, cues }, anchors: { ...s.anchors, left, right } });
    const label = `${name} on ${quality} at ${hz} Hz`, seen = [], sides = [];
    const xOf = ({ id, anchor }) => ({ left: -3, right: 3 })[id] ?? ({ left: -3, right: 3 })[anchor] ?? 0;
    const step = 5 * 60/hz * (name in PRESETS ? Math.max(...cues.map(cue => cue.vfx.fire.light ?? 0))/24 : 1);
    skill.play(0);
    for (let i = 0; skill.stats().state === 'playing'; i++) {
      skill.advance(i/hz);
      const { position, lights, lamps } = skill.stats(), now = firelight(s.parent), before = seen.at(-1)?.[1] ?? now;
      seen.push([position, now]);
      assert.ok(lamps <= QUALITY[quality].lights && lights <= lamps, `${label}: ${lights} of ${lamps} lights`);
      now.forEach(([power, x, ...rest], k) => {
        const [old, ...from] = before[k], text = `${label}, lamp ${k} at ${position.toFixed(3)}: ${before[k]} to ${now[k]}`;
        // The phoenix strike hides the kindling on the same spot; its light shifts within that fire's base.
        if (power > 0 && old > 0) assert.ok(apart([x, ...rest], from) < (name in PRESETS ? .6 : .1), `moved while lit: ${text}`);
        const side = x < 0 ? 'left' : 'right';
        const flash = power > old && blasts(cues, seen.at(-2)?.[0] ?? 0, position, x, xOf);
        if (!flash) assert.ok(Math.abs(power - old) < step, `jumped: ${text}`);
        if (power > 1 && sides.at(-1) !== side) sides.push(side);
      });
    }
    if (order && quality === 'mobile') assert.deepEqual(sides, order, label);
    for (const [position, lamps] of [...seen].reverse()) if (position < skill.duration) {
      skill.seek(position, 0);
      assert.deepEqual(firelight(s.parent), lamps, `${label}: seek to ${position}`);
    }
    skill.dispose();
  }
});

test('a second strike on the same spot never darkens the floor', () => {
  const fire = (id, at, light, duration = 2.5) => ({ id, at, anchor: 'ground', vfx: { fire: { light, duration, embers: false } } });
  const bolt = { id: 'bolt', at: 0, anchor: 'ground', vfx: { lightning: { leadIn: false, duration: .1 } } };
  const cases = {
    'the third fire hides the first': [bolt, fire('a', .12, 24, 3), fire('b', .4, 12), fire('c', 1.196, 24)],
    'the second fire outshines the first': [bolt, fire('a', .12, 24), fire('c', 1, 60)],
  };
  for (const [name, cues] of Object.entries(cases)) for (const hz of [60, 120]) {
    const s = stage(), skill = createWeaponSkill(THREE, { ...s, quality: 'mobile', seed: 267, preset: { duration: 4, cues } });
    skill.play(0);
    for (let i = 0; i < hz*1.7; i++) {
      const t = skill.advance(i/hz);
      if (t > .6) assert.ok(firelight(s.parent)[0][0] > 16, `${name} at ${hz} Hz: ${firelight(s.parent)[0][0]} at ${t}`);
    }
    skill.dispose();
  }
});

test('no timeline cuts, moves or overspends its fire lamps', () => {
  let state = 485;
  const random = () => (state = (Math.imul(state, 1664525) + 1013904223) >>> 0) / 2**32, pick = list => list[Math.floor(random()*list.length)];
  const spots = [-3, 0, 3, 6].map(x => { const o = new THREE.Object3D(); o.position.x = x; return o; });
  let cuts = 0, handed = 0;
  for (let run = 0; run < 600; run++) {
    const shared = run % 3; // all on one spot, each on its own, or mixed
    const cues = Array.from({ length: 1 + run % 4 }, (_, i) => ({ id: `${i}`, at: pick([0, .1, .12, .33, .4, .72, 1, 1.05, 1.196, 1.2, 1.7]),
      anchor: spots[[0, i, Math.floor(random()*2)][shared]], vfx: { fire: { embers: false, light: pick([0, 1, 12, 24, 24, 60]),
        duration: pick([.8, 1, 1.5, 2.5, 3]), mode: random() < .15 ? 'burst' : 'plume' } } })).sort((a, b) => a.at - b.at);
    const [quality, maxLights, maxActive] = pick([['mobile', 1], ['mobile', 1], ['mobile', 2], ['desktop', 2, 3], ['cinematic', 3, 4], ['mobile', 1, 1]]);
    const parent = new THREE.Group(); parent.add(...spots);
    const fx = createFire(THREE, parent, { quality, seed: run, cues, maxLights, maxActive });
    const at = position => { fx.draw(cues, position); return firelight(parent); };
    const peak = Math.max(...cues.map(cue => cue.vfx.fire.light));
    for (const hz of [60, 120]) {
      const seen = [];
      for (let i = 0; i <= hz*4.8; i++) seen.push([i/hz, at(i/hz)]);
      for (const [n, [position, lamps]] of seen.entries()) if (n) lamps.forEach(([power, ...place], k) => {
        const [old, ...from] = seen[n-1][1][k], change = Math.abs(power - old);
        const text = `run ${run} at ${hz} Hz, lamp ${k} of ${lamps.length} on ${quality} at ${position.toFixed(4)}: ${old} to ${power}\n${
          JSON.stringify(cues.map(({ at, anchor, vfx }) => [at, anchor.position.x, vfx.fire.mode, vfx.fire.duration, vfx.fire.light]))}`;
        // Passing between fires on one spot, a lamp shifts within their base. Another spot is three units away.
        if (power > 0 && old > 0) assert.ok(apart(place, from) < .35, `moved while lit: ${text}`);
        // The steepest a frame may be: two hand-overs of .24 s at once, a flame's own course and its breathing.
        const steepest = peak/hz * (2*1.5/.24 + 1.44 + (power > old ? 1.5/(.15*.8) : 1.5/(.52*.8)));
        if (!(power > old && blasts(cues, seen[n-1][0], position, place[0], cue => cue.anchor.position.x)))
          assert.ok(change <= steepest + .17, `too fast: ${text}`);
        // A true cut stays however short the frame is, so halve it towards the larger step. Below .16 a lamp is switched off.
        if (change < 1) return;
        let [a, b, p, q] = [seen[n-1][0], position, old, power];
        while (b - a > 1e-6) {
          const middle = (a+b)/2, m = at(middle)[k][0];
          if (Math.abs(m-p) > Math.abs(q-m)) [b, q] = [middle, m]; else [a, p] = [middle, m];
        }
        cuts++;
        assert.ok(Math.abs(q-p) < .17, `cut: ${p} to ${q} at ${b}, ${text}`);
      });
      for (const [position, lamps] of seen.reverse()) assert.deepEqual(at(position), lamps, `run ${run}: seek to ${position}`);
    }
    handed += Number(cues.length > 2 && fx.lamps > 0);
    assert.ok(fx.lamps <= maxLights, `run ${run}: ${fx.lamps} lamps`);
    fx.dispose();
    assert.equal(firelight(parent).length, 0);
  }
  assert.ok(cuts > 10000 && handed > 200, `the sweep exercised ${cuts} steps and ${handed} crowded timelines`);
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

test('an immediate first play finishes the sound already being built and starts nothing twice', async () => {
  const hit = { duration: 2, cues: [{ id: 'hit', at: 0, anchor: 'ground', vfx: { sound: { preset: 'heavy-impact' } } }] };
  const make = preset => {
    const context = new FakeAudio(), sizes = [], create = context.createBuffer.bind(context);
    context.createBuffer = (channels, length, rate) => { sizes.push(length); return create(channels, length, rate); };
    return { context, sizes, skill: createWeaponSkill(THREE, { ...stage(), preset, audio: { context, spatial: false } }) };
  };
  const sorted = sizes => [...sizes].sort((a, b) => a - b);
  for (const preset of [hit, 'thunder-judgment']) {
    // Hasty: the click that unlocks is followed at once by play.
    const hasty = make(preset);
    await hasty.skill.unlockSound();
    hasty.skill.play(0); hasty.skill.advance(1.6);
    assert.ok(hasty.context.started > 0);
    for (let i = 0; i < 40; i++) await new Promise(resolve => setTimeout(resolve)); // let the background work end
    // Patient: what one complete preparation makes is the reference.
    const calm = make(preset);
    await calm.skill.unlockSound();
    assert.equal(calm.skill.prepareSound(), calm.skill.prepareSound(), 'one preparation for everyone');
    assert.equal(await calm.skill.prepareSound(), true);
    const once = sorted(calm.sizes);
    calm.skill.play(0); calm.skill.advance(1.6);
    assert.ok(calm.context.started > 0);
    assert.deepEqual(sorted(calm.sizes), once, 'nothing is synthesized after waiting');
    assert.deepEqual(sorted(hasty.sizes), once, 'a layer or mix was built twice');
    hasty.skill.dispose(); calm.skill.dispose();
    assert.equal(await calm.skill.prepareSound(), false);
  }
  const silent = createWeaponSkill(THREE, stage());
  assert.equal(await silent.prepareSound(), false);
  silent.dispose();
});

test('one refused allocation costs one attempt, not the sounds after it and never the picture', async t => {
  const warn = t.mock.method(console, 'warn', () => {});
  const preset = { duration: 2, cues: [{ id: 'hit', at: 0, anchor: 'ground', vfx: { sound: { preset: 'heavy-impact' }, shockwave: {} } }] };
  const make = refuse => {
    const context = new FakeAudio(), create = context.createBuffer.bind(context);
    let calls = 0;
    context.createBuffer = (...size) => { if (++calls === refuse) throw new RangeError('refused'); return create(...size); };
    return { context, skill: createWeaponSkill(THREE, { ...stage(), preset, audio: { context, spatial: false } }) };
  };
  // Six layers, then the mix as the control case.
  for (const refuse of [7, 1, 2]) {
    const patient = make(refuse);
    const [a, b] = await Promise.allSettled([patient.skill.prepareSound(), patient.skill.prepareSound()]);
    assert.match(`${a.reason} ${b.reason}`, /refused.*refused/);
    assert.equal(await patient.skill.prepareSound(), true, `retry after allocation ${refuse}`);
    assert.equal(patient.context.buffers, 7, 'finished layers are kept');
    assert.equal(await patient.skill.unlockSound(), true);
    patient.skill.play(0);
    assert.equal(patient.context.started, 1);
    patient.skill.dispose();

    // Play does not wait, so the refusal can land inside the frame.
    const hasty = make(refuse);
    await hasty.skill.unlockSound();
    hasty.skill.play(0); hasty.skill.advance(.1);
    assert.equal(hasty.skill.stats().position, .1);
    assert.ok(hasty.skill.stats().drawCalls > 0, 'the picture goes on');
    hasty.skill.stop(); hasty.context.started = 0;
    hasty.skill.play(1);
    assert.equal(hasty.context.started, 1, `play after allocation ${refuse}`);
    hasty.skill.dispose();
  }
  assert.ok(warn.mock.callCount() > 0, 'a skipped sound is reported');

  // A source that would not start must not break the next command either.
  const { context, skill } = make(0), source = context.createBufferSource.bind(context);
  context.createBufferSource = () => {
    let started = false;
    return { ...source(), start() { if (context.started++ === 0) throw new RangeError('refused'); started = true; },
      stop() { if (!started) throw new Error('never started'); } };
  };
  await skill.unlockSound(); await skill.prepareSound();
  skill.play(0); skill.pause(.1); skill.seek(0, .2); skill.stop(); skill.play(1);
  assert.equal(context.started, 2);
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
