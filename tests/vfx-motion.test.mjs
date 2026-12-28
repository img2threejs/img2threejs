import assert from 'node:assert/strict';
import { test } from 'node:test';
import * as THREE from 'three';
import { createActionClock } from '../runtime/scripts/action-fx.mjs';
import { QUALITY, readParams } from '../runtime/vfx/core.mjs';

const names = { 'weapon-trail': 'createWeaponTrail', spirit: 'createSpirit', 'camera-fx': 'createCameraFx' };
const blank = { drawCalls: 0, triangles: 0, particles: 0, lights: 0 };
const blade = (t, base, tip) => {
  base.set(0.7 * Math.cos(12 * t), 0.7 * Math.sin(12 * t), 0);
  tip.copy(base).multiplyScalar(3);
};

function setup(id, factory, options) {
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(40);
  camera.position.set(0, 2, 7);
  const model = new THREE.Mesh(new THREE.IcosahedronGeometry(1, 1), new THREE.MeshBasicMaterial());
  model.visible = false;
  const anchor = new THREE.Object3D();
  scene.add(anchor, model);
  const fx = factory(THREE, id === 'camera-fx' ? camera : scene, { model, ...options });
  const cue = { at: 0, anchor, sampleBlade: blade, vfx: { [id]: {} } };
  function snapshot() {
    const objects = [];
    scene.traverseVisible(o => {
      if (!o.geometry) return;
      const g = o.geometry;
      const count = g.isInstancedBufferGeometry ? g.instanceCount : g.drawRange.count;
      const uniforms = Object.entries(o.material.uniforms ?? {}).map(([key, u]) =>
        [key, u.value?.isColor ? u.value.toArray() : u.value]);
      objects.push([count, o.material.opacity, uniforms, ...Object.entries(g.attributes).map(([key, a]) =>
        [key, Array.from(a.array.subarray(0, a.isInstancedBufferAttribute ? count * a.itemSize : a.array.length))])]);
    });
    return { objects, camera: [...camera.position, ...camera.quaternion, camera.fov] };
  }
  return { scene, model, camera, cue, fx, snapshot };
}

for (const [id, name] of Object.entries(names)) {
  const module = () => import(`../runtime/vfx/${id}.mjs`);
  test(`${id}: META defaults, tier bounds, saturation and expiry`, async () => {
    const { META, [name]: factory } = await module();
    assert.deepEqual(JSON.parse(JSON.stringify(META)), META);
    assert.equal(META.id, id);
    const { duration } = readParams(META);
    assert.ok(duration > 0);
    const costs = [];
    for (const [quality, limit] of Object.entries(QUALITY)) {
      const { fx, model, cue } = setup(id, factory, { quality });
      fx.draw([cue], 0.14);
      const stats = fx.stats();
      costs.push(stats.triangles);
      assert.equal(Object.keys(stats).length, 4);
      if (id !== 'camera-fx') assert.ok(stats.triangles > 0);
      fx.draw(Array(12).fill(cue), 0.14);
      assert.ok(fx.stats().particles <= limit.particles && fx.stats().lights <= limit.lights);
      fx.clear();
      assert.deepEqual(fx.stats(), blank);
      assert.equal(model.visible, false);
      fx.draw([cue], 0.14);
      fx.draw([cue], duration);
      assert.deepEqual(fx.stats(), blank);
      assert.equal(model.visible, false);
      fx.dispose();
      fx.dispose();
      fx.draw([cue], 0.14);
      assert.deepEqual(fx.stats(), blank);
    }
    if (id !== 'camera-fx') assert.ok(costs[0] < costs[1] && costs[1] < costs[2], costs);
  });

  test(`${id}: direct = stepped buffers or camera; different seed changes it`, async () => {
    const { [name]: factory } = await module();
    const direct = setup(id, factory, { seed: 17 });
    const stepped = setup(id, factory, { seed: 17 });
    const other = setup(id, factory, { seed: 32 });
    const clock = createActionClock({ duration: 2, cues: [stepped.cue] }, { visual: stepped.fx });
    clock.play(0);
    for (const t of [0.025, 0.05, 0.1, 0.14]) clock.advance(t);
    direct.fx.draw([direct.cue], 0.14);
    other.fx.draw([other.cue], 0.14);
    assert.deepEqual(direct.snapshot(), stepped.snapshot());
    assert.notDeepEqual(other.snapshot(), direct.snapshot());
    clock.dispose();
    direct.fx.dispose();
    other.fx.dispose();
  });
}

test('trail collapses stationary histories, cuts reversals, and resolves a transformed parent', async () => {
  const { createWeaponTrail } = await import('../runtime/vfx/weapon-trail.mjs');
  const { fx, scene, cue } = setup('weapon-trail', createWeaponTrail);
  scene.position.set(8, -3, 4);
  scene.rotation.y = 0.4;
  cue.sampleBlade = (t, base, tip) => {
    const x = 4 * (0.16 - Math.abs(0.16 - t));
    base.set(x, -1, 0);
    tip.set(x, 1, 0);
  };
  fx.draw([cue], 0.22);
  const mesh = scene.children.find(o => o.isMesh && o.visible);
  const g = mesh.geometry, v = new THREE.Vector3();
  scene.updateMatrixWorld();
  assert.ok(g.drawRange.count >= 6);
  for (let i = 0; i < g.drawRange.count; i++) {
    v.fromBufferAttribute(g.attributes.position, g.index?.getX(i) ?? i).applyMatrix4(mesh.matrixWorld);
    assert.ok(Math.abs(v.z) < 1e-5 && v.x >= 0.399 - 1e-5 && v.x <= 0.64 + 1e-5, v.toArray());
  }
  cue.sampleBlade = (_, base, tip) => { base.set(0, 0, 0); tip.set(0, 1, 0); };
  fx.draw([cue], 0.2);
  assert.deepEqual(fx.stats(), blank);
  fx.dispose();
});

test('spirit samples a current skinned pose and restores exact borrowed materials, including array identity', async () => {
  const { createSpirit } = await import('../runtime/vfx/spirit.mjs');
  const scene = new THREE.Scene(), geometry = new THREE.BoxGeometry();
  const count = geometry.attributes.position.count;
  geometry.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(new Uint16Array(count * 4), 4));
  geometry.setAttribute('skinWeight', new THREE.Float32BufferAttribute(Float32Array.from({ length: count * 4 }, (_, i) => i % 4 ? 0 : 1), 4));
  const original = Array.from({ length: 6 }, () => new THREE.MeshBasicMaterial({ opacity: 0.73 }));
  let disposed = 0;
  const bone = new THREE.Bone(), skin = new THREE.SkinnedMesh(geometry, original);
  for (const material of original) material.addEventListener('dispose', () => disposed++);
  skin.add(bone);
  scene.add(skin);
  skin.bind(new THREE.Skeleton([bone]));
  skin.visible = false;
  const fx = createSpirit(THREE, scene, { model: skin, quality: 'mobile' });
  const cues = [{ at: 0, vfx: { spirit: {} } }];
  const centroids = [];
  for (const x of [0, 2]) {
    bone.position.x = x;
    fx.draw(cues, 0.7);
    const cloud = scene.children.find(o => o.geometry?.isInstancedBufferGeometry).geometry;
    const a = cloud.attributes.center.array;
    centroids.push(a[0]);
    assert.notEqual(skin.material, original);
    assert.equal(skin.visible, true);
  }
  assert.ok(Math.abs(centroids[1] - centroids[0] - 2) < 1e-5);
  fx.clear();
  assert.equal(skin.material, original);
  assert.equal(skin.visible, false);
  fx.draw(cues, 0.3);
  fx.dispose();
  assert.equal(skin.material, original);
  assert.equal(disposed, 0);
  assert.ok(original.every(m => m.opacity === 0.73 && m.depthWrite));
  assert.equal(skin.parent, scene);
});

test('camera reduced motion keeps directional translation only; restore supports a newly authored base', async () => {
  const { createCameraFx } = await import('../runtime/vfx/camera-fx.mjs');
  const { camera, cue, fx } = setup('camera-fx', createCameraFx, { reducedMotion: true });
  cue.vfx['camera-fx'] = { yaw: 90 };
  const zero = camera.position.clone(), quaternion = camera.quaternion.clone();
  const projection = camera.projectionMatrix.clone();
  fx.draw([cue], 0.03);
  assert.ok(camera.position.x > zero.x);
  assert.ok(Math.abs(camera.position.z - zero.z) < 1e-10);
  assert.ok(camera.quaternion.equals(quaternion) && camera.projectionMatrix.equals(projection));
  fx.restore();
  assert.ok(camera.position.equals(zero));
  camera.position.x += 2;
  fx.draw([cue], 0.03);
  fx.dispose();
  assert.equal(camera.position.x, 2);
  assert.ok(camera.quaternion.equals(quaternion));
});
