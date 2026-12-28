import assert from 'node:assert/strict';
import { test } from 'node:test';
import * as THREE from 'three';

const detail = () => import('../runtime/scripts/detail-budget.mjs');
const fx = () => import('../runtime/scripts/action-fx.mjs');
const triangleList = n => new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 9), 3));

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
