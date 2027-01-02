import assert from 'node:assert/strict';
import { test } from 'node:test';
import * as THREE from 'three';

const detail = () => import('../runtime/scripts/detail-budget.mjs');
const fx = () => import('../runtime/scripts/action-fx.mjs');
const triangleList = n => new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 9), 3));

// Web Audio scheduling boundary. The browser integration renders the real graph, while this
// probe makes node lifetime, context state and each scheduled time/offset observable.
class AudioProbe extends EventTarget {
  state = 'suspended';
  currentTime = 0;
  sampleRate = 8000;
  destination = {};
  sources = [];
  gains = [];
  buffers = [];
  resumeCalls = 0;
  subscriptions = 0;
  addEventListener(type, ...args) {
    assert.equal(type, 'statechange');
    this.subscriptions++;
    return super.addEventListener(type, ...args);
  }
  removeEventListener(type, ...args) {
    assert.equal(type, 'statechange');
    this.subscriptions--;
    return super.removeEventListener(type, ...args);
  }
  transition(state) {
    this.state = state;
    this.dispatchEvent(new Event('statechange'));
  }
  resume() {
    this.resumeCalls++;
    return new Promise((resolve, reject) => { this.resolveResume = resolve; this.rejectResume = reject; });
  }
  createBuffer(channels, length, rate) {
    assert.equal(channels, 1);
    assert.equal(rate, this.sampleRate);
    const samples = new Float32Array(length);
    const buffer = { duration: length / rate, getChannelData: index => {
      assert.equal(index, 0);
      return samples;
    } };
    this.buffers.push(buffer);
    return buffer;
  }
  createBufferSource() {
    const source = { stopped: 0, disconnected: 0, starts: [],
      connect(to) { this.output = to; return to; },
      start(...args) { this.starts.push(args); },
      stop() { this.stopped++; },
      disconnect() { this.disconnected++; },
    };
    this.sources.push(source);
    return source;
  }
  createGain() {
    const volume = { disconnected: 0, gain: { value: 1 },
      connect(to) { this.output = to; return to; },
      disconnect() { this.disconnected++; },
    };
    this.gains.push(volume);
    return volume;
  }
}

function viewport(camera, distance) {
  camera.position.z = distance;
  return { width: 400, height: 400 };
}

test('counts each actual draw range including independently submitted, overlapping groups', async () => {
  const { countSubmittedTriangles } = await detail();
  const root = new THREE.Group();
  const visible = new THREE.MeshBasicMaterial();
  const hidden = new THREE.MeshBasicMaterial({ visible: false });
  const wire = new THREE.MeshBasicMaterial({ wireframe: true });
  const indexed = triangleList(5).setIndex(Array.from({ length: 15 }, (_, i) => i));
  indexed.addGroup(0, 6, 0);  // intersection [3,6): 1 triangle
  indexed.addGroup(6, 3, 1);  // hidden
  indexed.addGroup(9, 99, 0); // intersection [9,14): 1 complete triangle
  indexed.addGroup(3, 6, 0);  // re-submitted [3,9): 2 triangles
  indexed.addGroup(3, 9, 2);  // missing material
  indexed.addGroup(3, 9, 3);  // wireframe lines
  indexed.setDrawRange(3, 11);
  const instanced = new THREE.InstancedMesh(indexed, [visible, hidden, , wire], 4);
  instanced.count = 3;
  const single = new THREE.Mesh(indexed, visible); // ignores groups; floor(11/3)
  const plain = new THREE.Mesh(triangleList(2), visible);
  plain.geometry.setDrawRange(1, 4); // 1 complete triangle
  const branch = new THREE.Group();
  branch.visible = false;
  branch.add(new THREE.Mesh(triangleList(100), visible));
  const hiddenMesh = new THREE.Mesh(triangleList(100), hidden);
  hiddenMesh.add(new THREE.Mesh(triangleList(2), visible)); // material visibility is not inherited
  root.add(instanced, single, plain, branch, hiddenMesh, new THREE.Mesh(triangleList(2), [visible]), new THREE.LineSegments(triangleList(2), new THREE.LineBasicMaterial()));
  assert.equal(countSubmittedTriangles(root), 18);
  instanced.count = 0;
  assert.equal(countSubmittedTriangles(root), 6);
  root.visible = false;
  assert.equal(countSubmittedTriangles(root), 0);
});

test('projected size, zoom, hysteresis and near identity; only owns the cached alternate', async () => {
  const { createDetailBudget } = await detail();
  const original = new THREE.PlaneGeometry(2, 2, 16, 16);
  const material = new THREE.MeshBasicMaterial();
  const mesh = new THREE.Mesh(original, material);
  const sibling = new THREE.Mesh(original, material);
  const parent = new THREE.Group();
  parent.add(mesh);
  const camera = new THREE.PerspectiveCamera(90, 1, 0.1, 100);
  const disposed = [];
  original.addEventListener('dispose', () => disposed.push('original'));
  let builds = 0;
  const controller = createDetailBudget(THREE, mesh, {
    nearPixels: 100, hysteresis: 0.2, segments: 2, maxTriangles: 8,
    build(segments) {
      assert.equal(segments, 2);
      builds++;
      const alternate = new THREE.PlaneGeometry(2, 2, segments, segments);
      alternate.addEventListener('dispose', () => disposed.push('alternate'));
      return alternate;
    },
  });
  const update = distance => controller.update(camera, viewport(camera, distance));
  assert.equal(update(2), 'original');
  assert.equal(mesh.geometry, original);
  assert.equal(update(4.5), 'original'); // 88.9px: keep original until <=80px
  assert.equal(builds, 0);
  assert.equal(update(6), 'reduced');
  const alternate = mesh.geometry;
  assert.equal(alternate.index.count / 3, 8);
  assert.equal(sibling.geometry, original);
  assert.equal(update(4.5), 'reduced');
  assert.equal(update(4), 'original'); // 100px exact up threshold
  assert.equal(mesh.geometry, original);
  assert.equal(mesh.material, material);
  assert.equal(mesh.parent, parent);
  assert.equal(update(6), 'reduced');
  assert.equal(mesh.geometry, alternate);
  camera.zoom = 2;
  camera.updateProjectionMatrix();
  assert.equal(update(6), 'original');
  assert.equal(update(-6), 'original');
  camera.zoom = 1;
  camera.updateProjectionMatrix();
  assert.equal(update(6), 'reduced');
  assert.equal(controller.update(camera, { width: 0, height: 400 }), 'original');
  assert.equal(update(6), 'reduced');
  const manual = new THREE.PlaneGeometry();
  mesh.geometry = manual;
  assert.equal(update(2), 'external');
  controller.dispose();
  controller.dispose();
  assert.equal(mesh.geometry, manual);
  assert.equal(builds, 1);
  assert.deepEqual(disposed, ['alternate']);
});

test('orthographic zoom selects actual geometry; disposal restores original while reduced', async () => {
  const { countSubmittedTriangles, createDetailBudget } = await detail();
  const original = new THREE.PlaneGeometry(2, 2, 10, 10);
  const mesh = new THREE.Mesh(original, new THREE.MeshBasicMaterial());
  const camera = new THREE.OrthographicCamera(-10, 10, 10, -10, 0.1, 100);
  camera.position.z = 5;
  const controller = createDetailBudget(THREE, mesh, { nearPixels: 80, segments: 1, maxTriangles: 2,
    build: n => new THREE.PlaneGeometry(2, 2, n, n) });
  assert.throws(() => createDetailBudget(THREE, mesh, { nearPixels: 80, segments: 1, maxTriangles: 2, build() {} }), /already/);
  assert.equal(controller.update(camera, { width: 400, height: 400 }), 'reduced');
  assert.equal(countSubmittedTriangles(mesh), 2);
  controller.dispose();
  assert.equal(mesh.geometry, original);
  assert.equal(countSubmittedTriangles(mesh), 200);
});

test('disposal during build rejects the alternate and leaves the original installed', async () => {
  const { createDetailBudget } = await detail();
  const original = new THREE.PlaneGeometry(2, 2, 4, 4);
  const mesh = new THREE.Mesh(original, new THREE.MeshBasicMaterial());
  const camera = new THREE.PerspectiveCamera(60, 1, 0.1, 100);
  const size = viewport(camera, 50);
  const disposals = [];
  let builds = 0;
  original.addEventListener('dispose', () => disposals.push('original'));
  const controller = createDetailBudget(THREE, mesh, { nearPixels: 200, segments: 1, maxTriangles: 2,
    build(segments) {
      builds++;
      controller.dispose();
      const alternate = new THREE.PlaneGeometry(2, 2, segments, segments);
      alternate.addEventListener('dispose', () => disposals.push('alternate'));
      return alternate;
    },
  });

  assert.equal(controller.update(camera, size), 'disposed');
  assert.equal(mesh.geometry, original);
  assert.deepEqual(disposals, ['alternate']);
  assert.equal(controller.update(camera, size), 'disposed');
  controller.dispose();
  assert.equal(mesh.geometry, original);
  assert.deepEqual(disposals, ['alternate']);
  assert.equal(builds, 1);
});

test('refuses unsupported or invalid swaps, disposes failures only on transferred geometry, and never retries per frame', async () => {
  const { createDetailBudget } = await detail();
  const camera = new THREE.PerspectiveCamera(60, 1, 0.1, 100);
  const size = viewport(camera, 50);
  for (const [reason, makeCandidate] of [
    ['over-budget', () => new THREE.PlaneGeometry(2, 2, 8, 8)],
    ['incompatible-attributes', () => triangleList(2)],
    ['invalid-geometry', () => new THREE.PlaneGeometry(2, 2).setIndex([0, 1, 999])],
    ['not-lighter', () => new THREE.PlaneGeometry(2, 2, 4, 4)],
    ['factory-error', () => { throw Error('assembly failed'); }],
    ['original-geometry', original => original],
  ]) {
    const original = new THREE.PlaneGeometry(2, 2, 4, 4);
    const mesh = new THREE.Mesh(original, new THREE.MeshBasicMaterial());
    let attempts = 0, disposals = 0;
    const budget = createDetailBudget(THREE, mesh, { nearPixels: 200, segments: 2, maxTriangles: reason === 'over-budget' ? 4 : 32,
      build() {
        attempts++;
        const candidate = makeCandidate(original);
        candidate.addEventListener('dispose', () => disposals++);
        return candidate;
      },
    });
    assert.equal(budget.update(camera, size), 'original');
    assert.equal(budget.update(camera, size), 'original');
    assert.equal(budget.reason, reason);
    assert.equal(mesh.geometry, original);
    assert.equal(attempts, 1);
    budget.dispose();
    assert.equal(disposals, ['factory-error', 'original-geometry'].includes(reason) ? 0 : 1);
  }
  const geometry = new THREE.PlaneGeometry(2, 2);
  const material = new THREE.MeshBasicMaterial();
  for (const mesh of [new THREE.SkinnedMesh(geometry, material), new THREE.InstancedMesh(geometry, material, 2), new THREE.Mesh(geometry, [material]), new THREE.Mesh(geometry.clone().setIndex([0, 1, 2]), material)]) {
    if (!mesh.isSkinnedMesh && !mesh.isInstancedMesh && !Array.isArray(mesh.material)) mesh.geometry.setDrawRange(0, 3);
    const budget = createDetailBudget(THREE, mesh, { nearPixels: 100, segments: 2, maxTriangles: 2, build: () => assert.fail('unsupported topology reached factory') });
    assert.equal(budget.update(camera, size), 'original');
    assert.equal(budget.reason, 'unsupported-topology');
    budget.dispose();
  }
});

test('one timeline drives visual samples and ordered sounds with explicit transport boundaries', async () => {
  const { createActionClock } = await fx();
  const sounds = [], frames = [];
  const audio = { trigger(cue, late) { sounds.push([cue.id, late]); }, cancel() { sounds.push('cancel'); }, dispose() { sounds.push('disposed'); } };
  const visual = { draw(cues, position) { frames.push([cues.map(cue => cue.id), position]); }, clear() { frames.push('clear'); }, dispose() { frames.push('disposed'); } };
  const entries = [{ at: 0.5, id: 'first' }, { at: 0, id: 'zero' }, { at: 0.5, id: 'second' }, { at: 1.25, id: 'last' }];
  const clock = createActionClock({ duration: 2, cues: entries }, { audio, visual });
  entries[0].at = 1.75; // input timing is snapshotted
  clock.play(10);
  assert.deepEqual(sounds, [['zero', 0]]);
  clock.advance(10.5);
  clock.advance(10.5);
  assert.deepEqual(sounds, [['zero', 0], ['first', 0], ['second', 0]]);
  assert.deepEqual(frames.at(-1), [['zero', 'first', 'second', 'last'], 0.5]);
  assert.throws(() => clock.advance(10.25), /monotonic/);
  clock.pause(10.75);
  assert.equal(clock.position, 0.75);
  assert.equal(sounds.at(-1), 'cancel');
  clock.advance(40);
  assert.equal(clock.position, 0.75);
  clock.play(50);
  clock.advance(50.75);
  assert.deepEqual(sounds.at(-1), ['last', 0.25]);
  clock.seek(0.5, 51);
  assert.equal(sounds.at(-1), 'cancel');
  assert.equal(frames.at(-1)[1], 0.5);
  clock.advance(51.25);
  assert.equal(sounds.at(-1), 'cancel'); // exact seek destination is not replayed
  clock.advance(52.5);
  assert.equal(clock.state, 'ended');
  assert.equal(frames.at(-1), 'clear');
  clock.play(53);
  assert.deepEqual(sounds.at(-1), ['zero', 0]);
  clock.stop();
  assert.equal(clock.position, 0);
  assert.equal(frames.at(-1), 'clear');
  clock.dispose();
  clock.dispose();
  clock.play(54);
  assert.equal(sounds.at(-1), 'disposed');
  assert.equal(frames.at(-1), 'disposed');
});

test('rejects ambiguous timeline bounds and draws an empty seek endpoint without emitting', async () => {
  const { createActionClock } = await fx();
  for (const [duration, at] of [[0, 0], [1, 1], [1, -1], [1, NaN]]) {
    assert.throws(() => createActionClock({ duration, cues: [{ at }] }), RangeError);
  }
  const sounds = [];
  const clock = createActionClock({ duration: 1, cues: [{ at: 0.5 }] }, { audio: { trigger: cue => sounds.push(cue.at), cancel() {}, dispose() {} } });
  clock.seek(1, 12);
  assert.equal(clock.state, 'ended');
  assert.equal(clock.position, 1);
  assert.deepEqual(sounds, []);
  clock.play(13);
  clock.advance(13.5);
  assert.deepEqual(sounds, [0.5]);
});

test('ring follows a nested moving attachment in world space and reuses a bounded pool', async () => {
  const { createActionClock, createRingVisuals } = await fx();
  const scene = new THREE.Scene();
  const socketParent = new THREE.Group();
  socketParent.position.x = 3;
  const socket = new THREE.Object3D();
  socket.position.y = 2;
  socketParent.add(socket);
  const layer = new THREE.Group();
  layer.position.x = -3;
  layer.rotation.z = 0.3;
  scene.add(socketParent, layer);
  const visual = createRingVisuals(THREE, layer, { maxActive: 1 });
  const [ring] = layer.children;
  let released = 0;
  ring.geometry.addEventListener('dispose', () => released++);
  ring.material.addEventListener('dispose', () => released++);
  const cues = [0, 0.25].map((at, i) => ({ at, anchor: socket, visual: { duration: 0.5, color: i ? 0xffaa00 : 0xffffff } }));
  const clock = createActionClock({ duration: 1, cues }, { visual });
  assert.equal(ring.visible, false);
  clock.play(0);
  assert.equal(ring.visible, true);
  assert.ok(ring.getWorldPosition(new THREE.Vector3()).distanceTo(socket.getWorldPosition(new THREE.Vector3())) < 1e-10);
  socketParent.position.x = 8;
  clock.advance(0.375);
  assert.ok(ring.getWorldPosition(new THREE.Vector3()).distanceTo(new THREE.Vector3(8, 2, 0)) < 1e-10);
  assert.equal(ring.material.color.getHex(), 0xffaa00);
  assert.equal(layer.children[0], ring);
  clock.advance(0.75);
  assert.equal(ring.visible, false);
  clock.seek(0.25, 1);
  assert.equal(ring.visible, true);
  clock.stop();
  assert.equal(ring.visible, false);
  clock.dispose();
  assert.equal(layer.children.length, 0);
  assert.equal(released, 2);
});

test('audio unlock is explicit and shared across concurrent gestures, with retry after refused resume', async () => {
  const { createActionAudio } = await fx();
  const ctx = new AudioProbe();
  const audio = createActionAudio({ context: ctx });
  const cue = { sound: {} };
  assert.deepEqual([audio.unlocked, audio.muted, ctx.subscriptions, ctx.resumeCalls], [false, false, 1, 0]);
  audio.trigger(cue, 0);
  assert.deepEqual([ctx.sources.length, ctx.gains.length, ctx.buffers.length], [0, 0, 0]);

  const first = audio.unlock();
  const concurrent = audio.unlock();
  audio.trigger(cue, 0);
  assert.equal(ctx.resumeCalls, 1);
  assert.equal(ctx.sources.length, 0);
  const refused = Error('gesture refused');
  ctx.rejectResume(refused);
  await assert.rejects(first, refused);
  await assert.rejects(concurrent, refused);
  assert.equal(audio.unlocked, false);
  const interrupted = audio.unlock();
  ctx.resolveResume(); // a browser can resolve resume but be interrupted before the promise callback
  assert.equal(await interrupted, false);
  const retry = audio.unlock();
  assert.equal(ctx.resumeCalls, 3);
  ctx.transition('running');
  ctx.resolveResume();
  assert.equal(await retry, true);
  assert.equal(await audio.unlock(), true);
  assert.equal(ctx.resumeCalls, 3);
  audio.dispose();
  audio.dispose();
  assert.deepEqual([ctx.subscriptions, audio.unlocked, await audio.unlock()], [0, false, false]);

  const pending = new AudioProbe();
  const disposedDuringResume = createActionAudio({ context: pending });
  const resolution = disposedDuringResume.unlock();
  disposedDuringResume.dispose();
  pending.transition('running');
  pending.resolveResume();
  assert.equal(await resolution, false);
  assert.equal(disposedDuringResume.unlocked, false);
});

test('audio schedules caller buffers at context time with latency correction, trimming and headroom', async () => {
  const { createActionAudio } = await fx();
  const ctx = new AudioProbe();
  ctx.state = 'running';
  ctx.currentTime = 3.25;
  const output = {};
  const audio = createActionAudio({ context: ctx, destination: output, maxVoices: 2 });
  await audio.unlock();
  const long = { duration: 1.4 };
  const short = { duration: 0.125 };
  for (const [sound, lateBy] of [
    [undefined, 0], [{ gain: 0 }, 0], [{ gain: -0.5 }, 0], [{ gain: NaN }, 0],
    [{ gain: Infinity }, 0], [{ buffer: long }, 0.5], [{ buffer: short }, 0.125],
  ]) audio.trigger({ sound }, lateBy);
  assert.deepEqual([ctx.sources.length, ctx.gains.length, ctx.buffers.length], [0, 0, 0]);

  audio.trigger({ sound: { buffer: long, gain: 2 } }, 0.125);
  audio.trigger({ sound: { buffer: short, gain: 0.6 } }, 0.0625);
  audio.trigger({ sound: {} }, 0);
  assert.equal(ctx.sources.length, 2);
  assert.equal(ctx.buffers.length, 0);
  const [held, finished] = ctx.sources;
  const [loud, soft] = ctx.gains;
  assert.equal(held.buffer, long);
  assert.equal(finished.buffer, short);
  assert.deepEqual(held.starts, [[3.25, 0.125, 0.375]]);
  assert.deepEqual(finished.starts, [[3.25, 0.0625, 0.0625]]);
  assert.deepEqual([loud.gain.value, soft.gain.value], [0.5, 0.3]);
  assert.equal(held.output, loud);
  assert.equal(finished.output, soft);
  assert.equal(loud.output, output);
  assert.equal(soft.output, output);

  ctx.currentTime = 3.3125;
  audio.trigger({ sound: { buffer: short } }, 0);
  assert.equal(ctx.sources.length, 3, 'ended time releases capacity before the browser dispatches onended');
  assert.deepEqual([finished.onended, finished.stopped, finished.disconnected, soft.disconnected], [null, 0, 1, 1]);
  const natural = ctx.sources[2];
  const onended = natural.onended;
  onended();
  onended(); // a queued stale handler cannot disconnect/stop again
  assert.deepEqual([natural.onended, natural.stopped, natural.disconnected, ctx.gains[2].disconnected], [null, 0, 1, 1]);
  audio.cancel();
  audio.cancel();
  assert.deepEqual([held.onended, held.stopped, held.disconnected, loud.disconnected], [null, 1, 1, 1]);
  audio.dispose();
});

test('noise fallback is cached, deterministic, short, enveloped and dropped when stale', async () => {
  const { createActionAudio } = await fx();
  const rendered = [];
  for (const _run of [0, 1]) {
    const ctx = new AudioProbe();
    ctx.state = 'running';
    const audio = createActionAudio({ context: ctx });
    await audio.unlock();
    audio.trigger({ sound: {} }, 0.125); // below the caller-buffer limit but past the builtin transient
    assert.equal(ctx.sources.length, 0);
    audio.trigger({ sound: {} }, 0);
    audio.trigger({ sound: {} }, 0.04);
    assert.equal(ctx.buffers.length, 1);
    assert.equal(ctx.sources[0].buffer, ctx.sources[1].buffer);
    assert.deepEqual(ctx.sources[0].starts, [[0, 0, 0.09]]);
    assert.equal(ctx.sources[1].starts[0][2], 0.09 - 0.04);
    assert.equal(ctx.gains[0].gain.value, 0.35 / 4);
    const samples = ctx.buffers[0].getChannelData(0);
    assert.equal(samples.length, 720);
    assert.equal(Math.abs(samples[0]), 0);
    assert.equal(Math.abs(samples.at(-1)), 0);
    assert.ok(samples.every(Number.isFinite));
    const peak = Math.max(...samples.map(Math.abs));
    assert.ok(peak > 0.2 && peak < 0.8);
    assert.ok(samples.some(sample => sample > 0.1) && samples.some(sample => sample < -0.1));
    assert.ok(samples.slice(-100).every(sample => Math.abs(sample) < 0.001));
    rendered.push(samples);
    audio.dispose();
  }
  assert.deepEqual(rendered[0], rendered[1]);
});

test('mute, suspend and disposal cut active nodes, and real playback never queues a missed sound', async () => {
  const { createActionAudio } = await fx();
  const ctx = new AudioProbe();
  ctx.state = 'running';
  const cue = { sound: { buffer: { duration: 0.25 } } };
  const audio = createActionAudio({ context: ctx, maxVoices: 1 });
  await audio.unlock();
  audio.trigger(cue, 0);
  audio.setMuted(true);
  assert.equal(audio.muted, true);
  assert.equal(ctx.sources[0].stopped, 1);
  audio.trigger(cue, 0);
  audio.setMuted(false);
  assert.equal(audio.muted, false);
  assert.equal(ctx.sources.length, 1);
  audio.trigger(cue, 0);
  ctx.transition('running'); // no cancellation on an unchanged/running state event
  assert.equal(audio.unlocked, true);
  assert.equal(ctx.sources[1].stopped, 0);
  ctx.transition('suspended');
  assert.equal(audio.unlocked, false);
  assert.equal(ctx.sources[1].stopped, 1);
  audio.trigger(cue, 0);
  ctx.transition('running'); // state recovery alone does not unlock or queue old playback
  audio.trigger(cue, 0);
  assert.equal(ctx.sources.length, 2);
  await audio.unlock();
  ctx.state = 'interrupted'; // renderer observes the inactive state before the event callback
  audio.trigger(cue, 0);
  assert.equal(ctx.sources.length, 2);
  ctx.transition('running');
  audio.trigger(cue, 0);
  assert.equal(ctx.sources.length, 3);
  ctx.transition('closed');
  assert.deepEqual([ctx.sources[2].stopped, ctx.sources[2].disconnected, ctx.gains[2].disconnected], [0, 1, 1]);
  audio.dispose();
  audio.setMuted(true);
  audio.trigger(cue, 0);
  assert.deepEqual([ctx.sources.length, ctx.subscriptions, audio.muted, audio.unlocked], [3, 0, false, false]);
});

test('offline scheduling can be armed before rendering and never resumes the context itself', async () => {
  const { createActionAudio } = await fx();
  const ctx = new AudioProbe();
  ctx.startRendering = () => assert.fail('caller owns rendering');
  const audio = createActionAudio({ context: ctx, maxVoices: 8 });
  assert.equal(ctx.subscriptions, 0);
  assert.equal(await audio.unlock(), true);
  assert.equal(ctx.resumeCalls, 0);
  for (let i = 0; i < 9; i++) audio.trigger({ sound: {} }, 0);
  assert.equal(ctx.sources.length, 8);
  ctx.state = 'closed';
  ctx.currentTime = 1;
  audio.trigger({ sound: {} }, 0);
  assert.equal(ctx.sources.length, 8);
  audio.dispose();
  assert.equal(ctx.subscriptions, 0);
  assert.ok(ctx.sources.every(node => node.stopped === 0 && node.disconnected === 1));
});

test('public numeric caps reject each malformed budget, pool and timeline limit', async () => {
  const { createDetailBudget } = await detail();
  const { createActionAudio, createActionClock, createRingVisuals } = await fx();
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(1, 1, 4, 4), new THREE.MeshBasicMaterial());
  const options = { nearPixels: 100, hysteresis: 0, segments: 1, maxTriangles: 2, build: () => new THREE.PlaneGeometry() };
  const cases = {
    nearPixels: [0, -1, NaN, Infinity], hysteresis: [-0.01, NaN, 1, 1.01],
    segments: [0, 1.5, 257], maxTriangles: [0, 1.5, Number.MAX_SAFE_INTEGER + 1], build: [null],
  };
  for (const [field, values] of Object.entries(cases)) for (const value of values) {
    assert.throws(() => createDetailBudget(THREE, mesh, { ...options, [field]: value }), RangeError, field);
  }
  const first = createDetailBudget(THREE, mesh, { ...options, segments: 256, hysteresis: 0.999 });
  first.dispose();
  assert.equal(first.update(new THREE.Camera()), 'disposed');
  createDetailBudget(THREE, mesh, options).dispose();
  for (const value of [0, 1.5, 9, Infinity]) {
    assert.throws(() => createActionAudio({ context: new AudioProbe(), maxVoices: value }), /maxVoices/);
  }
  for (const value of [0, 1.5, 17, NaN]) {
    assert.throws(() => createRingVisuals(THREE, new THREE.Group(), { maxActive: value }), /maxActive/);
  }
  const layer = new THREE.Group();
  createRingVisuals(THREE, layer, { maxActive: 16 }).dispose();
  assert.equal(layer.children.length, 0);
  for (const input of [
    { duration: Infinity, cues: [] }, { duration: 1, cues: {} },
    { duration: 1, cues: Array.from({ length: 1025 }, () => ({ at: 0 })) },
  ]) assert.throws(() => createActionClock(input), RangeError);
  createActionClock({ duration: 1, cues: Array.from({ length: 1024 }, () => ({ at: 0 })) }).dispose();
  const clock = createActionClock({ duration: 1, cues: [] });
  assert.throws(() => clock.play(-0.01), RangeError);
  assert.throws(() => clock.play(Infinity), RangeError);
  clock.play(2);
  assert.throws(() => clock.advance(NaN), RangeError);
  assert.throws(() => clock.pause(-1), RangeError);
  assert.throws(() => clock.seek(-1, 2), RangeError);
  assert.throws(() => clock.seek(0, Infinity), RangeError);
  assert.throws(() => clock.seek(1.0001, 2), RangeError);
  clock.seek(1, 2.5);
  assert.equal(clock.state, 'ended');
});

test('orthographic boundary uses both viewport dimensions and refuses unsupported or clipped projections', async () => {
  const { createDetailBudget } = await detail();
  const original = new THREE.PlaneGeometry(2, 2, 10, 10);
  const mesh = new THREE.Mesh(original, new THREE.MeshBasicMaterial());
  const parent = new THREE.Group();
  parent.add(mesh);
  const camera = new THREE.OrthographicCamera(-4, 4, 4, -4, 0.125, 100);
  camera.position.z = 4;
  let builds = 0;
  const budget = createDetailBudget(THREE, mesh, { nearPixels: 100, hysteresis: 0.2, segments: 1, maxTriangles: 2,
    build(n) { builds++; return new THREE.PlaneGeometry(2, 2, n, n); },
  });
  const sample = (width, height) => budget.update(camera, { width, height });
  for (const invalid of [undefined, 0, -1, Infinity, NaN]) {
    assert.equal(sample(invalid, 320), 'original');
    assert.equal(sample(320, invalid), 'original');
  }
  assert.equal(budget.update(camera), 'original');
  assert.equal(budget.update(undefined, { width: 320, height: 320 }), 'original');
  assert.equal(budget.update(new THREE.Camera(), { width: 320, height: 320 }), 'original');
  assert.equal(budget.update(new THREE.ArrayCamera([camera]), { width: 320, height: 320 }), 'original');
  assert.equal(sample(200, 321), 'original');
  assert.equal(builds, 0);
  assert.equal(sample(200, 320), 'reduced', 'inclusive reduced boundary at 80 pixels');
  assert.equal(sample(399, 200), 'reduced');
  assert.equal(sample(400, 200), 'original', 'inclusive restore boundary at 100 pixels');
  parent.scale.set(3, 1, 1);
  assert.equal(sample(200, 200), 'original');
  parent.scale.set(1, 1, 1);
  assert.equal(sample(200, 200), 'reduced');
  parent.position.z = camera.position.z - camera.near;
  assert.equal(sample(200, 200), 'original', 'a corner on the near plane is not eligible');
  parent.position.z = 0;
  assert.equal(sample(200, 200), 'reduced');
  parent.scale.set(0, 0, 0);
  assert.equal(sample(200, 200), 'original', 'degenerate footprint retains the exact original');
  budget.dispose();
  assert.equal(mesh.geometry, original);
  assert.equal(builds, 1);
});

test('topology and buffer checks reject invalid geometry without damaging valid variants', async () => {
  const { createDetailBudget, countSubmittedTriangles } = await detail();
  const camera = new THREE.OrthographicCamera(-6, 6, 6, -6, 0.1, 100);
  camera.position.z = 4;
  const material = new THREE.MeshBasicMaterial();
  const sample = budget => budget.update(camera, { width: 200, height: 200 });
  const target = () => new THREE.PlaneGeometry(2, 2, 2, 2);
  const reduced = () => new THREE.PlaneGeometry(2, 2, 1, 1);
  const configure = (geometry, edit) => { edit(geometry); return geometry; };
  const rejects = [
    ['unsupported-topology', configure(target(), g => g.addGroup(0, 3)), reduced],
    ['unsupported-topology', configure(target(), g => g.setDrawRange(1, Infinity)), reduced],
    ['unsupported-topology', configure(target(), g => { g.morphAttributes.position = [g.attributes.position.clone()]; }), reduced],
    ['unsupported-topology', configure(target(), g => g.deleteAttribute('position')), reduced],
    ['unsupported-topology', configure(target(), g => g.setIndex([0, 1, 2, 3])), reduced],
    ['unsupported-topology', configure(target(), g => g.setIndex([])), reduced],
    ['unsupported-topology', configure(target(), g => g.setAttribute('extra', new THREE.InstancedBufferAttribute(new Float32Array(9), 1))), reduced],
    ['unsupported-topology', configure(target(), g => g.setAttribute('extra', new THREE.InterleavedBufferAttribute(new THREE.InterleavedBuffer(new Float32Array(9), 1), 1, 0))), reduced],
    ['invalid-geometry', target(), () => null],
    ['invalid-geometry', target(), () => configure(reduced(), g => g.setIndex([0, 1, 2, 3]))],
    ['invalid-geometry', target(), () => configure(reduced(), g => g.setIndex([]))],
    ['invalid-geometry', target(), () => configure(reduced(), g => g.attributes.normal.setX(0, Infinity))],
    ['invalid-geometry', target(), () => configure(reduced(), g => g.setAttribute('normal', new THREE.Float32BufferAttribute([1, 1, 1], 3)))],
    ['invalid-geometry', target(), () => configure(reduced(), g => g.setIndex(new THREE.Float32BufferAttribute([0, 1, 2], 1)))],
    ['invalid-geometry', target(), () => configure(reduced(), g => g.setIndex(new THREE.Uint16BufferAttribute([0, 1, 2], 1, true)))],
    ['incompatible-attributes', target(), () => configure(reduced(), g => { g.attributes.normal.normalized = true; })],
    ['incompatible-attributes', target(), () => configure(reduced(), g => { g.attributes.normal.gpuType = THREE.IntType; })],
    ['incompatible-attributes', target(), () => configure(reduced(), g => g.setAttribute('normal', new THREE.Int16BufferAttribute(g.attributes.normal.array, 3)))],
    ['incompatible-attributes', target(), () => configure(reduced(), g => g.setAttribute('uv', new THREE.Float32BufferAttribute(Array(12).fill(0), 3)))],
    ['incompatible-attributes', target(), () => configure(reduced(), g => g.setAttribute('other', g.attributes.uv).deleteAttribute('uv'))],
    ['over-budget', target(), () => configure(target(), g => g.setIndex([0, 1, 2]))], // 9 allocated vertices with only one submitted triangle
  ];
  for (const [reason, geometry, build] of rejects) {
    const mesh = new THREE.Mesh(geometry, material);
    const budget = createDetailBudget(THREE, mesh, { nearPixels: 120, segments: 1, maxTriangles: 2, build });
    assert.equal(sample(budget), 'original', reason);
    assert.equal(budget.reason, reason);
    assert.equal(mesh.geometry, geometry);
    budget.dispose();
  }
  for (const integerType of [THREE.Uint8BufferAttribute, THREE.Uint16BufferAttribute, THREE.Uint32BufferAttribute, null]) {
    const mesh = new THREE.Mesh(target(), material);
    const budget = createDetailBudget(THREE, mesh, { nearPixels: 120, segments: 1, maxTriangles: 2, build() {
      const geometry = reduced();
      if (!integerType) return geometry.toNonIndexed();
      return geometry.setIndex(new integerType(geometry.index.array, 1));
    } });
    assert.equal(sample(budget), 'reduced');
    assert.equal(countSubmittedTriangles(mesh), 2);
    budget.dispose();
  }
  const notMesh = new THREE.Line(target(), new THREE.LineBasicMaterial());
  const budget = createDetailBudget(THREE, notMesh, { nearPixels: 120, segments: 1, maxTriangles: 2, build: reduced });
  assert.equal(sample(budget), 'original');
  assert.equal(budget.reason, 'unsupported-topology');
  budget.dispose();
});

test('ring fills only valid slots, applies predictable fade/scale and releases shared geometry once', async () => {
  const { createRingVisuals } = await fx();
  const layer = new THREE.Group();
  const anchor = new THREE.Object3D();
  const visual = createRingVisuals(THREE, layer, { maxActive: 2 });
  const [first, second] = layer.children;
  assert.equal(first.geometry.index.count / 3, 48);
  assert.equal(first.geometry, second.geometry);
  assert.notEqual(first.material, second.material);
  assert.equal(first.material.depthTest, true);
  assert.equal(first.material.depthWrite, false);
  assert.equal(first.material.transparent, true);
  assert.equal(first.material.blending, THREE.AdditiveBlending);
  assert.equal(first.material.side, THREE.DoubleSide);
  assert.equal(first.material.forceSinglePass, true);
  assert.equal(first.material.toneMapped, false);
  assert.deepEqual(layer.children.map(ring => ring.visible), [false, false]);
  const entries = [
    { at: 0, anchor, visual: { duration: 2, color: 0x2244ff } },
    { at: 1.5, anchor, visual: { duration: 1, size: 2 } },
    { at: 1.6, anchor, visual: { duration: 2.01 } },
    { at: 1.7, anchor, visual: { duration: 0 } },
    { at: 1.8, anchor, visual: { size: Infinity } },
    { at: 1.9, anchor, visual: { size: 0 } },
    { at: 1.94, visual: {} },
    { at: 1.96, anchor },
    { at: 2.1, anchor, visual: {} },
  ];
  visual.draw(entries, 1.99);
  assert.deepEqual(layer.children.map(ring => ring.visible), [true, true]);
  assert.equal(first.material.color.getHex(), 0x71e9ff);
  assert.equal(second.material.color.getHex(), 0x2244ff);
  visual.draw(entries, 2);
  assert.deepEqual(layer.children.map(ring => ring.visible), [true, false]);
  assert.ok(Math.abs(first.scale.x - 2.9) < 1e-12);
  assert.equal(first.material.opacity, 0.25);
  visual.draw(entries, 2.1);
  assert.deepEqual(layer.children.map(ring => ring.visible), [true, true]);
  assert.equal(first.scale.x, 0.65);
  assert.equal(first.material.opacity, 1);
  visual.clear();
  assert.deepEqual(layer.children.map(ring => ring.visible), [false, false]);
  let geometryDisposals = 0;
  first.geometry.addEventListener('dispose', () => geometryDisposals++);
  visual.dispose();
  visual.dispose();
  visual.draw(entries, 2.1);
  assert.deepEqual([layer.children.length, geometryDisposals], [0, 1]);
});

test('the clock skips audio at the exact pause/seek boundary and does not leak a timestamp between runs', async () => {
  const { createActionClock } = await fx();
  const audioEvents = [];
  const audio = { cancel() {}, dispose() {}, trigger(cue, late) { audioEvents.push([cue.at, late]); } };
  const clock = createActionClock({ duration: 2, cues: [{ at: 0 }, { at: 0.4 }, { at: 0.75 }] }, { audio });
  clock.play(0);
  clock.pause(0.4);
  assert.deepEqual([clock.position, clock.state], [0.4, 'paused']);
  clock.play(10);
  clock.play(14);
  assert.equal(clock.advance(10.125), 0.525);
  assert.deepEqual(audioEvents, [[0, 0]]);
  clock.seek(0.75, 12.5);
  assert.equal(clock.state, 'playing');
  clock.advance(12.625);
  assert.deepEqual(audioEvents, [[0, 0]]);
  clock.stop();
  clock.play(3);
  assert.deepEqual(audioEvents, [[0, 0], [0, 0]]);
  clock.seek(0.25, 4);
  clock.advance(4.25);
  assert.equal(audioEvents.length, 3);
  assert.equal(audioEvents[2][0], 0.4);
  assert.ok(Math.abs(audioEvents[2][1] - 0.1) < 1e-12);
  clock.pause(10);
  assert.deepEqual([clock.position, clock.state], [2, 'ended']);
});
