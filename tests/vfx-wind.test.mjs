import assert from 'node:assert/strict';
import { test } from 'node:test';
import * as THREE from 'three';
import { CATALOGUE, META, PRESETS, QUALITY, WEAPON_VFX_MODULES, createWeaponSkill } from '../runtime/vfx/index.mjs';

async function stage(quality = 'mobile', options = {}) {
  const { createWind } = await import('../runtime/vfx/wind.mjs');
  const parent = new THREE.Group(), anchor = new THREE.Group();
  parent.add(anchor);
  const wind = createWind(THREE, parent, { quality, seed: 17, ...options });
  return { parent, anchor, wind };
}

const cue = (anchor, look, params = {}, at = 0) => ({ at, anchor, vfx: { wind: { look, duration: 1, ...params } } });

function picture(parent) {
  const meshes = [];
  parent.updateMatrixWorld(true);
  parent.traverseVisible(node => { if (node.isMesh) meshes.push(node); });
  return meshes.map(({ geometry: g, matrixWorld }) => ({
    matrix: matrixWorld.toArray(), draw: g.drawRange.count, instances: g.instanceCount,
    attributes: Object.fromEntries(Object.entries(g.attributes).map(([key, attr]) => [key,
      [...(attr.isInstancedBufferAttribute ? attr.array.slice(0, g.instanceCount * attr.itemSize)
        : g.instanceCount === undefined && g.index ? attr.array.slice(0, (g.index.getX(g.drawRange.count - 1) + 1) * attr.itemSize) : attr.array)]])),
  }));
}

function extent(parent) {
  const points = [];
  parent.updateMatrixWorld(true);
  parent.traverseVisible(node => {
    const g = node.geometry;
    if (!g || g.isInstancedBufferGeometry) return;
    const { position } = g.attributes;
    for (let i = 0; i < g.drawRange.count; i++) points.push(new THREE.Vector3()
      .fromBufferAttribute(position, g.index.getX(i)).applyMatrix4(node.matrixWorld));
  });
  assert.ok(points.length > 0);
  return new THREE.Box3().setFromPoints(points);
}

test('blade leaves its sampled launch point, advances, widens and retires before a later cut', async () => {
  const { parent, anchor, wind } = await stage();
  anchor.position.set(12, 1, 0);
  const first = cue(anchor, 'blade', { duration: .4, speed: 5, heading: 0 });
  first.sampleWind = (t, socket, out) => { assert.equal(t, 0); assert.equal(socket, anchor); out.set(0, 1, 0); };
  const second = cue(anchor, 'blade', { duration: .4, heading: 90 }, .48);
  try {
    wind.draw([first, second], .04);
    const a = extent(parent);
    assert.ok(a.max.x < 4, 'moving socket did not drag the launched crescent');
    wind.draw([first, second], .18);
    const b = extent(parent);
    assert.ok(b.max.z - a.max.z > .3);
    assert.ok(b.max.x - b.min.x > a.max.x - a.min.x);
    wind.draw([first, second], .44);
    assert.equal(wind.stats().drawCalls, 0);
    wind.draw([first, second], .55);
    const launched = extent(parent);
    assert.ok(launched.min.x > 8 && launched.max.x > 12, 'the longer wake and advancing edge belong to the second launch');
  } finally { wind.dispose(); }
});

test('the ordinary composed weapon mount uses the historical blade tip without moving the current pose', () => {
  const parent = new THREE.Group(), weapon = new THREE.Group();
  parent.add(weapon);
  const launches = [];
  const skill = createWeaponSkill(THREE, { parent, weapon, anchors: {
    samplePose(t) { weapon.position.x = 12 * t; },
    sampleBlade(t, base, tip) { launches.push(t); base.set(0, 1, 0); tip.set(0, 2, 0); },
  }, preset: { duration: 2, cues: [{ id: 'cut', at: .35, anchor: 'weapon', vfx: { wind: { look: 'blade' } } }] } });
  try {
    skill.seek(.72, 0);
    assert.deepEqual(launches, [.35]);
    assert.equal(weapon.position.x, .72 * 12);
    assert.ok(extent(parent).max.x < 4, 'blade did not follow the live weapon');
  } finally { skill.dispose(); }
});

test('whirl occupies three dimensions and gust is a low, wide, directed front', async () => {
  const { parent, anchor, wind } = await stage();
  try {
    wind.draw([cue(anchor, 'whirl')], .42);
    const whirl = extent(parent).getSize(new THREE.Vector3());
    assert.ok(whirl.y > 1.6 && Math.min(whirl.x, whirl.z) > .9, whirl.toArray());
    const gust = [cue(anchor, 'gust', { speed: 7, heading: 0 })];
    wind.draw(gust, .08);
    const early = extent(parent);
    wind.draw(gust, .36);
    const late = extent(parent);
    const size = late.getSize(new THREE.Vector3());
    assert.ok(late.max.z > early.max.z + .6);
    assert.ok(size.x > 3 * size.y && size.y < .85, size.toArray());
    assert.ok(late.min.y >= 0);
  } finally { wind.dispose(); }
});

test('wind rejects unknown look/kind/parameters, non-finite values, and invalid pool options', async () => {
  const { parent, anchor, wind } = await stage();
  const { createWind } = await import('../runtime/vfx/wind.mjs');
  for (const options of [{ quality: 'potato' }, { maxActive: 0 }, { maxActive: 1.2 }, { maxActive: 9 }]) {
    assert.throws(() => createWind(THREE, parent, options), RangeError);
  }
  try {
    for (const [params, name] of [[{ look: 'cloud' }, 'look'], [{ carried: 'paper' }, 'carried'], [{ density: -1 }, 'density'],
      [{ size: Infinity }, 'size'], [{ color: '#fff' }, 'color'], [{ direction: 'east' }, 'direction'],
      [{ body: .19 }, 'body'], [{ body: 2.1 }, 'body'], [{ grit: -.1 }, 'grit'], [{ grit: 1.1 }, 'grit'], [{ dustColor: '#bad' }, 'dustColor']]) {
      assert.throws(() => wind.draw([cue(anchor, 'gust', params)], .2), new RegExp(`wind[.:] .*${name}|wind\\.${name}`));
    }
    wind.draw([cue(anchor, 'gust', { density: 0 })], .2);
    assert.equal(wind.stats().particles, 0);
  } finally { wind.dispose(); }
});

test('wind body thickens the travelling sheet, and zero grit removes chips without removing petals', async () => {
  const { parent, anchor, wind } = await stage();
  const render = params => {
    wind.draw([cue(anchor, 'blade', params)], .17);
    const [brush, cargo] = picture(parent);
    const colors = [];
    parent.traverseVisible(node => {
      if (node.isMesh) colors.push(node.material.uniforms.dustTint.value.getHexString());
    });
    return { width: brush.attributes.ink[5], path: brush.attributes.position, colors,
      kinds: cargo.attributes.pieceShape.filter((_, i) => i % 4 === 0) };
  };
  try {
    const thin = render({ body: .5, grit: 1 });
    const full = render({ body: 1.5, grit: 1, dustColor: '#8d7663' });
    assert.ok(Math.abs(full.width / thin.width - 3) < 1e-4);
    assert.deepEqual(full.path, thin.path, 'body changes depth, not the travel path');
    assert.ok(full.kinds.includes(3), 'stone chips are visible at full grit');
    const clean = render({ body: 1.5, grit: 0 });
    assert.deepEqual(clean.kinds, full.kinds.filter(kind => kind !== 3));
    assert.deepEqual(full.colors, ['8d7663', '8d7663']);
    assert.deepEqual(clean.colors, thin.colors, 'the separate dust tint resets on the next cue');
  } finally { wind.dispose(); }
});

test('carried petals and leaves are distinct; seed, seeks and uniform scale preserve the analytic field', async () => {
  const a = await stage(), b = await stage(), c = await stage('mobile', { seed: 81 });
  const make = (anchor, carried = 'petals') => [cue(anchor, 'blade', { carried }), cue(anchor, 'whirl', { carried }, .2), cue(anchor, 'gust', { carried }, .55)];
  const points = [.07, .30, .59, .91, 1.34, 1.59];
  try {
    const forward = new Map(points.map(t => { a.wind.draw(make(a.anchor), t); return [t, picture(a.parent)]; }));
    for (const t of [...points].reverse()) {
      b.wind.draw(make(b.anchor), t);
      assert.deepEqual(picture(b.parent), forward.get(t));
    }
    c.wind.draw(make(c.anchor), .91);
    assert.notDeepEqual(picture(c.parent), forward.get(.91));
    b.wind.draw(make(b.anchor, 'leaves'), .91);
    assert.notDeepEqual(picture(b.parent), forward.get(.91));
    a.wind.draw(make(a.anchor), .91);
    const unit = extent(a.parent);
    a.parent.scale.setScalar(2.5);
    a.wind.draw(make(a.anchor), .91);
    const scaled = extent(a.parent);
    assert.ok(scaled.min.distanceTo(unit.min.multiplyScalar(2.5)) < 1e-6);
    assert.ok(scaled.max.distanceTo(unit.max.multiplyScalar(2.5)) < 1e-6);
  } finally { for (const { wind } of [a, b, c]) wind.dispose(); }
});

test('overlap counts every carried piece within all tiers, including alongside full mobile debris', async () => {
  for (const [quality, limits] of Object.entries(QUALITY)) {
    const { wind, anchor, parent: layer } = await stage(quality, { maxActive: 8 });
    const cues = Array.from({ length: 9 }, (_, i) => cue(anchor, ['blade', 'whirl', 'gust'][i % 3], { size: 3 }, i / 100));
    try {
      wind.draw(cues, .35);
      const stats = wind.stats();
      assert.ok(stats.particles > stats.debris && stats.particles <= limits.particles, quality);
      assert.ok(stats.debris > 0 && stats.debris <= limits.debris, quality);
      let large = 0, spawned = 0;
      layer.traverseVisible(node => {
        const g = node.geometry;
        if (!g?.isInstancedBufferGeometry) return;
        const { centerSize, pieceShape } = g.attributes;
        for (let i = 0; i < g.instanceCount; i++) {
          spawned++;
          if (pieceShape.getX(i) !== 0 && centerSize.getW(i) >= .104) large++;
        }
      });
      assert.equal(stats.debris, large, quality);
      assert.ok(stats.particles > spawned && spawned > large, quality);
      assert.equal(stats.lights, 0);
      assert.ok(stats.drawCalls > 2 && stats.drawCalls <= 16, quality);
    } finally { wind.dispose(); }
    const parent = new THREE.Group(), ground = new THREE.Group();
    parent.add(ground, anchor);
    const full = PRESETS['thunder-judgment'];
    const preset = { ...full, cues: full.cues.map(row => row.id !== 'contact' ? row : ({ ...row,
      vfx: { ...row.vfx, wind: { look: 'gust', size: 3 } } })) };
    const make = preset => createWeaponSkill(THREE, { parent, weapon: anchor, anchors: { ground, sampleBlade() {} }, quality, preset });
    const baseline = make(full);
    baseline.seek(1.73, 0);
    const before = baseline.stats();
    baseline.dispose();
    const skill = make(preset);
    try {
      skill.seek(1.73, 0);
      const live = skill.stats();
      assert.ok(live.drawCalls > before.drawCalls, `${quality}: a full preset must still draw wind`);
      assert.ok(live.debris >= before.debris && live.debris <= limits.debris);
      assert.ok(live.particles <= limits.particles && live.lights <= limits.lights);
    } finally { skill.dispose(); }
  }
});

test('clear and repeated disposal hide wind and free every owned geometry and material once', async () => {
  const { parent, anchor, wind } = await stage();
  const borrowed = new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshBasicMaterial());
  anchor.add(borrowed);
  let borrowerDisposals = 0;
  borrowed.geometry.addEventListener('dispose', () => borrowerDisposals++);
  borrowed.material.addEventListener('dispose', () => borrowerDisposals++);
  try {
    const owned = new Map();
    parent.traverse(node => {
      if (!node.isMesh || node === borrowed) return;
      for (const asset of [node.geometry, node.material]) if (!owned.has(asset)) {
        owned.set(asset, 0);
        asset.addEventListener('dispose', () => owned.set(asset, owned.get(asset) + 1));
      }
    });
    for (const look of ['blade', 'whirl', 'gust']) wind.draw([cue(anchor, look)], .3);
    assert.ok(owned.size > 0);
    wind.clear();
    assert.deepEqual(wind.stats(), { drawCalls: 0, triangles: 0, particles: 0, lights: 0, debris: 0 });
    wind.dispose(); wind.dispose();
    assert.ok([...owned.values()].every(count => count === 1));
    assert.equal(borrowerDisposals, 0);
    assert.deepEqual(parent.children, [anchor]);
    assert.deepEqual(anchor.children, [borrowed]);
  } finally { wind.dispose(); borrowed.geometry.dispose(); borrowed.material.dispose(); }
});

test('Gale Dance keeps its wind on original weapon and ground anchors without a historical trail sampler', () => {
  const parent = new THREE.Group(), weapon = new THREE.Group(), ground = new THREE.Group();
  parent.add(weapon, ground);
  const skill = createWeaponSkill(THREE, { parent, weapon, anchors: { ground }, preset: 'gale-dance' });
  try {
    skill.seek(.31,0);
    const cut = extent(parent);
    assert.ok(cut.max.x - cut.min.x > 2);
  } finally { skill.dispose(); }
});

test('wind public registries and gale-dance expose the same factory and a quiet gap before the largest hit', () => {
  assert.equal(typeof WEAPON_VFX_MODULES.wind, 'function');
  assert.equal(CATALOGUE.modules.find(meta => meta.id === 'wind'), META.wind);
  const { cues } = PRESETS['gale-dance'];
  assert.deepEqual(cues.filter(c => c.vfx.wind && c.vfx.wind.look === 'blade').length, 3);
  const whirl = cues.find(c => c.vfx.wind?.look === 'whirl');
  const gust = cues.find(c => c.vfx.wind?.look === 'gust');
  assert.ok(gust.at - (whirl.at + whirl.vfx.sound.duration) >= .16);
  assert.ok(cues.every(c => c === gust || !c.vfx.sound || c.vfx.sound.gain < gust.vfx.sound.gain));
  assert.equal(gust.anchor, 'ground');
  for (const cue of cues.filter(c => c.vfx.wind)) assert.ok(cue.hitStop > 0, cue.id);
  for (const effect of ['weapon-trail', 'destruction', 'particles', 'smoke', 'shockwave', 'camera-fx', 'sound']) {
    assert.ok(cues.some(c => c.vfx[effect]), effect);
  }
});
