import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { test } from 'node:test';
import * as THREE from 'three';
import { QUALITY, readParams } from '../runtime/vfx/core.mjs';
import { createActionClock } from '../runtime/scripts/action-fx.mjs';

const ids = ['smoke', 'particles', 'atmosphere', 'destruction'];
const zero = { drawCalls: 0, triangles: 0, particles: 0, lights: 0 };
const load = async id => {
  const mod = await import(`../runtime/vfx/${id}.mjs`);
  return [mod.META, mod[`create${id[0].toUpperCase()}${id.slice(1)}`]];
};
function make(id, factory, options) {
  const scene = new THREE.Scene();
  const anchor = new THREE.Object3D();
  scene.add(anchor);
  const effect = factory(THREE, scene, options);
  const cues = [{ at: 0.25, anchor, vfx: { [id]: {} } }];
  return { scene, anchor, effect, cues };
}
function pose(scene) {
  const hash = createHash('sha256');
  scene.traverseVisible(mesh => {
    if (!mesh.isMesh) return;
    const count = mesh.count ?? mesh.geometry.instanceCount ?? 1;
    hash.update(JSON.stringify({ count, p: mesh.position, r: mesh.rotation.toArray(), s: mesh.scale }));
    const arrays = [mesh.instanceMatrix, mesh.instanceColor, ...Object.values(mesh.geometry.attributes)];
    for (const attr of arrays) {
      if (!attr) continue;
      const end = attr.isInstancedBufferAttribute ? count * attr.itemSize : attr.array.length;
      hash.update(Buffer.from(attr.array.buffer, attr.array.byteOffset, end * attr.array.BYTES_PER_ELEMENT));
    }
    const uniforms = mesh.material.uniforms;
    if (uniforms) for (const { value } of Object.values(uniforms)) if (!value?.isTexture) hash.update(JSON.stringify(value));
  });
  return hash.digest('hex');
}

for (const id of ids) {
  test(`${id}: JSON META validates, renders defaults, expires, clears, and preserves caller objects`, async () => {
    const [meta, factory] = await load(id);
    assert.equal(meta.id, id);
    assert.deepEqual(JSON.parse(JSON.stringify(meta)), meta);
    assert.throws(() => readParams(meta, { duration: -1 }), RangeError);
    assert.throws(() => readParams(meta, { unknown: 1 }), RangeError);
    const { duration } = readParams(meta);
    const { scene, anchor, effect, cues } = make(id, factory);
    effect.draw(cues, 0.24);
    assert.deepEqual(effect.stats(), zero);
    effect.draw(cues, 0.46);
    assert.ok(effect.stats().triangles > 0);
    effect.clear();
    assert.deepEqual(effect.stats(), zero);
    effect.draw(cues, 0.46);
    assert.ok(effect.stats().triangles > 0);
    effect.draw(cues, cues[0].at + duration);
    assert.deepEqual(effect.stats(), zero);
    effect.draw(cues, cues[0].at + duration + 0.1);
    assert.deepEqual(effect.stats(), zero);
    effect.dispose();
    effect.dispose();
    effect.draw(cues, 0.46);
    assert.deepEqual(effect.stats(), zero);
    assert.deepEqual(scene.children, [anchor]);
  });

  test(`${id}: direct draw, stepped action clock and reverse seek yield the same pose; seed matters`, async () => {
    const [, factory] = await load(id);
    const a = make(id, factory, { seed: 141 });
    const b = make(id, factory, { seed: 141 });
    const c = make(id, factory, { seed: 142 });
    const at = 0.5;
    a.effect.draw(a.cues, at);
    const result = pose(a.scene);
    const clock = createActionClock({ duration: 4, cues: b.cues }, { visual: b.effect });
    clock.play(0);
    for (let frame = 1; frame <= 30; frame++) clock.advance(frame / 60);
    assert.equal(pose(b.scene), result);
    clock.seek(2, 1);
    clock.seek(at, 1);
    assert.equal(pose(b.scene), result);
    c.effect.draw(c.cues, at);
    assert.notEqual(pose(c.scene), result);
    a.effect.dispose();
    clock.dispose();
    c.effect.dispose();
  });

  test(`${id}: overlapping maximum cues stay within all quality limits; mobile does less work`, async () => {
    const [meta, factory] = await load(id);
    const counts = [];
    for (const quality of Object.keys(QUALITY)) {
      const { scene, anchor, effect } = make(id, factory, { quality, maxActive: 8 });
      const params = Object.fromEntries(Object.entries(meta.params)
        .filter(([, rule]) => Number.isFinite(rule.max)).map(([name, rule]) => [name, rule.max]));
      const cues = Array.from({ length: 24 }, (_, i) => ({ at: i / 1000, anchor, vfx: { [id]: params } }));
      effect.draw(cues, 0.31);
      const stats = effect.stats();
      assert.ok(stats.drawCalls > 0 && stats.triangles > 0);
      assert.ok(stats.particles <= QUALITY[quality].particles);
      assert.ok(stats.lights <= QUALITY[quality].lights);
      if (id === 'destruction') {
        let debris = 0, groundTriangles = 0;
        scene.traverseVisible(mesh => {
          if (mesh.isInstancedMesh) debris += mesh.count;
          else if (mesh.isMesh && !mesh.geometry.isInstancedBufferGeometry) {
            groundTriangles = Math.max(groundTriangles, mesh.geometry.attributes.position.count/3);
          }
        });
        assert.ok(debris > 0 && debris <= QUALITY[quality].debris);
        assert.ok(groundTriangles <= { mobile: 232, desktop: 612, cinematic: 867 }[quality]);
      }
      counts.push(stats.triangles);
      effect.dispose();
    }
    assert.ok(counts[0] < counts[1] && counts[1] < counts[2], counts.join(', '));
  });
}

test('particles: contact emits a dense immediate spray, then sparks rebound and cool', async () => {
  const [, factory] = await load('particles');
  const { scene, effect, cues } = make('particles', factory);
  cues[0].vfx.particles = { count: 240, speed: 6, spread: 1, gravity: 18, drag: 0, duration: 3 };
  effect.draw(cues, 0.25);
  assert.ok(effect.stats().particles >= 120, 'contact is sparse');
  const { geometry } = scene.children.find(node => node.isMesh && node.visible);
  const { centerSize, velocityLife, kindSpin } = geometry.attributes;
  const falling = new Map();
  let bounced = false;
  for (let i = 15; i <= 70; i++) {
    effect.draw(cues, 0.25 + i / 100);
    for (let j = 0; j < geometry.instanceCount; j++) {
      if (kindSpin.getX(j) !== 0) continue;
      const height = centerSize.getY(j);
      assert.ok(height >= 0);
      const id = kindSpin.getW(j), heat = kindSpin.getZ(j);
      if (velocityLife.getY(j) < -.2 && height < .09) falling.set(id, heat);
      if (velocityLife.getY(j) > .2 && height < .13 && falling.has(id)) bounced ||= heat < falling.get(id)*.7;
    }
  }
  assert.ok(bounced, 'no sampled spark cooled across a downward-to-upward ground bounce');
  effect.dispose();
});

test('smoke: fast eruption rises above the skirt on mobile and desktop', async () => {
  const [, factory] = await load('smoke');
  for (const quality of ['mobile', 'desktop']) {
    const { scene, effect, cues } = make('smoke', factory, { quality });
    effect.draw(cues, 0.4);
    const { geometry } = scene.children.find(node => node.isMesh && node.visible);
    const centers = geometry.attributes.centerWidth;
    const indices = Array.from({ length: geometry.instanceCount }, (_, i) => i);
    assert.ok(indices.some(i => centers.getY(i) > 2.4), `${quality}: no tower at +0.15 s`);
    assert.ok(indices.some(i => Math.hypot(centers.getX(i), centers.getZ(i)) > 2.2 && centers.getY(i) < 1.3),
      `${quality}: no ground jet at +0.15 s`);
    effect.dispose();
  }
});

test('destruction: cooled residue is opt-in, seekable, capped and removed by clear or dispose', async () => {
  const [, factory] = await load('destruction');
  const a = make('destruction', factory, { seed: 91, quality: 'mobile', maxActive: 2 });
  const b = make('destruction', factory, { seed: 91, quality: 'mobile', maxActive: 2 });
  for (const fixture of [a, b]) {
    const { anchor, cues } = fixture;
    cues[0].vfx.destruction = { duration: .6, lastingDamage: true };
    cues.push({ at: .4, anchor, vfx: { destruction: { duration: .6, lastingDamage: true } } });
    cues.push({ at: .5, anchor, vfx: { destruction: { duration: .6, lastingDamage: true } } });
  }
  a.effect.draw(a.cues, 2);
  assert.equal(a.effect.stats().drawCalls, 2);
  assert.equal(a.effect.stats().particles, 0);
  const cooled = pose(a.scene);
  b.effect.draw(b.cues, .48);
  b.effect.draw(b.cues, .84);
  b.effect.draw(b.cues, 2);
  assert.equal(pose(b.scene), cooled);
  a.effect.clear();
  assert.deepEqual(a.effect.stats(), zero);
  a.effect.draw(a.cues, .1);
  assert.deepEqual(a.effect.stats(), zero);
  a.effect.draw(a.cues, 2);
  assert.equal(pose(a.scene), cooled);
  a.effect.dispose();
  b.effect.dispose();
  assert.deepEqual(a.scene.children, [a.anchor]);
});

test('destruction: rotating rocks contact the ground through bounce and rest without sinking', async () => {
  const [, factory] = await load('destruction');
  const { scene, anchor, effect, cues } = make('destruction', factory);
  anchor.position.set(1, 0.75, -2);
  cues[0].vfx.destruction = { duration: 6 };
  const m = new THREE.Matrix4(), point = new THREE.Vector3();
  let airborne = false;
  for (const age of [0.15, 0.25, 0.45, 0.8, 1.4, 2.4, 3.5, 4.5]) {
    effect.draw(cues, 0.25 + age);
    scene.updateMatrixWorld(true);
    let rocks = 0;
    scene.traverseVisible(mesh => {
      if (!mesh.isInstancedMesh) return;
      const attr = mesh.geometry.attributes.position;
      for (let i = 0; i < mesh.count; i++) {
        rocks++;
        mesh.getMatrixAt(i, m);
        m.premultiply(mesh.matrixWorld);
        let bottom = Infinity;
        for (let j = 0; j < attr.count; j++) bottom = Math.min(bottom, point.fromBufferAttribute(attr, j).applyMatrix4(m).y);
        assert.ok(bottom >= 0.75 - 1e-5, `sank to ${bottom} at ${age}`);
        airborne ||= bottom > 1;
        if (age >= 3.5) assert.ok(bottom <= 0.75 + 1e-5, `floating at ${bottom} at ${age}`);
      }
    });
    assert.ok(rocks > 0);
  }
  assert.ok(airborne);
  effect.dispose();
});
