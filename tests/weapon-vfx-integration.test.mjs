import assert from 'node:assert/strict';
import { test } from 'node:test';
import * as THREE from 'three';

const load = () => import('../runtime/vfx/index.mjs');

function stage() {
  const parent = new THREE.Group(), ground = new THREE.Group(), weapon = new THREE.Group();
  const camera = new THREE.PerspectiveCamera();
  const spiritModel = new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshBasicMaterial());
  spiritModel.visible = false;
  spiritModel.position.y = 2;
  parent.add(ground, weapon, spiritModel);
  let pose = -1;
  const anchors = { ground, spirit: ground, samplePose(t) { pose = t; weapon.position.y = 1 + t; },
    sampleBlade(t, a, b) { a.set(t, 1 + t, 0); b.set(t, 2 + t, 0); } };
  return { parent, ground, weapon, camera, spiritModel, anchors, pose: () => pose };
}

function picture(parent) {
  const visible = [];
  const snap = n => Math.round(n * 1e6) / 1e6;
  parent.traverseVisible(node => {
    if (!node.isMesh && !node.isPoints && !node.isLight) return;
    const g = node.geometry;
    visible.push([node.type, ...node.position.toArray().map(snap), ...node.quaternion.toArray().map(snap), node.count,
      node.isLight ? snap(node.intensity) : undefined, g?.drawRange.count, g?.instanceCount,
      ...Object.values(g?.attributes ?? {}).map(attribute => [...attribute.array.slice(0, 9)].map(snap))]);
  });
  return visible;
}

test('exports thirteen real factories and the same metadata read by the director', async () => {
  const { META, WEAPON_VFX_MODULES, CATALOGUE, QUALITY, createWind } = await load();
  assert.equal(Object.keys(WEAPON_VFX_MODULES).length, 13);
  assert.equal(typeof createWind, 'function');
  assert.equal(WEAPON_VFX_MODULES.wind, createWind);
  for (const [id, create] of Object.entries(WEAPON_VFX_MODULES)) {
    const actual = await import(`../runtime/vfx/${id}.mjs`);
    assert.equal(typeof create, 'function');
    assert.equal(META[id], actual.META);
    assert.equal(META[id].id, id);
  }
  assert.deepEqual(CATALOGUE, { quality: QUALITY, modules: Object.values(META) });
  assert.doesNotThrow(() => JSON.stringify(CATALOGUE));
});

test('every live preset clears and replays, with seek, hit-stop and exact visible resource budgets', async () => {
  const { createWeaponSkill, PRESETS, QUALITY } = await load();
  for (const [preset, data] of Object.entries(PRESETS)) for (const quality of Object.keys(QUALITY)) {
    const a = stage(), b = stage();
    const live = createWeaponSkill(THREE, { ...a, preset, quality });
    const seek = createWeaponSkill(THREE, { ...b, preset, quality });
    const label = `${preset}/${quality}`;
    live.play(10);
    let now;
    for (const time of data.cues.map(x => x.at + .068)) {
      now = 10 + live.hostTime(time);
      live.advance(now);
      seek.seek(time, 0);
      const res = live.stats();
      assert.ok(Math.abs(a.pose() - b.pose()) < 1e-12, label);
      assert.deepEqual(picture(a.parent), picture(b.parent), label);
      for (const key of ['particles', 'lights', 'debris']) assert.ok(res[key] <= QUALITY[quality][key], `${label} ${key}=${res[key]}`);
    }
    live.pause(now);
    assert.equal(live.advance(30), live.stats().position, label);
    live.stop();
    assert.equal(live.stats().drawCalls, 0, label);
    live.play(31);
    live.advance(31 + live.hostTime(live.duration));
    assert.equal(live.stats().state, 'ended', label);
    live.play(60);
    assert.equal(live.stats().position, 0, label);
    for (const [skill, scene] of [[live, a], [seek, b]]) {
      skill.dispose(); skill.dispose();
      assert.deepEqual(scene.parent.children, [scene.ground, scene.weapon, scene.spiritModel], label);
      assert.equal(scene.spiritModel.visible, false, label);
      scene.spiritModel.geometry.dispose(); scene.spiritModel.material.dispose();
    }
  }
});

test('keeps higher-priority layers when independently valid modules would exceed the shared budget', async () => {
  const { createWeaponSkill, META } = await load();
  function layer(id) {
    const create = () => {
      let live = false;
      return { draw() { live = true; }, clear() { live = false; }, dispose() {},
        stats() { return { drawCalls: Number(live), triangles: 0, debris: 0, lights: 0, particles: live ? 1500 : 0 }; } };
    };
    create.META = META[id];
    return create;
  }
  const { parent, weapon, anchors } = stage();
  const skill = createWeaponSkill(THREE, { parent, weapon, anchors, quality: 'mobile', modules: { energy: layer('energy'), smoke: layer('smoke') },
    effects: { lightning: false, 'weapon-trail': false, shockwave: false, destruction: false, particles: false,
      spirit: false, atmosphere: false, fire: false } });
  skill.seek(.25, 0);
  assert.equal(skill.stats().particles, 1500);
  assert.equal(skill.stats().drawCalls, 1);
  skill.dispose();
});

test('shared stats count flying stones, not smoke, and clear them at the end', async () => {
  const { createWeaponSkill, QUALITY } = await load();
  const scene = stage();
  const skill = createWeaponSkill(THREE, { ...scene, quality: 'mobile' });
  skill.seek(1.75, 0);
  let stones = 0;
  scene.parent.traverseVisible(node => { if (node.isInstancedMesh) stones += node.count; });
  assert.ok(stones > 0);
  assert.equal(skill.stats().debris, stones);
  assert.ok(skill.stats().debris <= QUALITY.mobile.debris);
  assert.ok(skill.stats().particles > stones);
  skill.seek(skill.duration, 0);
  assert.equal(skill.stats().debris, 0);
  skill.dispose();
});

test('the void vortex tightens toward its socket before release', async () => {
  const { createEnergy } = await load();
  const parent = new THREE.Group(), anchor = new THREE.Group();
  parent.add(anchor);
  const fx = createEnergy(THREE, parent, { quality: 'mobile' });
  const cues = [{ at: 0, anchor, vfx: { energy: { duration: 1, shape: 'vortex' } } }];
  const radiusAt = t => {
    fx.draw(cues, t);
    const { position } = parent.children[1].children[0].geometry.attributes;
    let max = 0;
    for (let i = 0; i < position.count; i++) max = Math.max(max, Math.hypot(position.getX(i), position.getZ(i)));
    return max;
  };
  assert.ok(radiusAt(.84) < .47 * radiusAt(.30));
  fx.dispose();
});

test('the flagship preview lands the bright bolt at the exact held impact frame', async () => {
  const { createWeaponSkill } = await load();
  const skill = createWeaponSkill(THREE, { ...stage(), quality: 'mobile' });
  skill.seek(1.5, 0);
  assert.equal(skill.stats().lights, 1);
  assert.ok(skill.stats().drawCalls > 1);
  skill.dispose();
});

test('real camera changes are additive, reduced motion suppresses rotation, and stop restores the authored view', async () => {
  const { createWeaponSkill } = await load();
  for (const reducedMotion of [false, true]) {
    const scene = stage(), { camera } = scene;
    const q = camera.quaternion.clone(), fov = camera.fov;
    const skill = createWeaponSkill(THREE, { ...scene, reducedMotion });
    skill.seek(1.52, 0);
    skill.advance(0); // the frame that renders the new position
    assert.notEqual(camera.position.lengthSq(), 0);
    assert.equal(camera.quaternion.equals(q), reducedMotion);
    assert.equal(camera.fov === fov, reducedMotion);
    camera.position.set(1, 2, 3);
    skill.seek(1.51, 1);
    skill.stop();
    assert.deepEqual(camera.position.toArray(), [1, 2, 3]);
    assert.ok(camera.quaternion.equals(q));
    assert.equal(camera.fov, fov);
    skill.dispose();
  }
});
