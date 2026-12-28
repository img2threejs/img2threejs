import assert from 'node:assert/strict';
import { test } from 'node:test';
import * as THREE from 'three';
import { createActionClock } from '../runtime/scripts/action-fx.mjs';
import { QUALITY, readParams } from '../runtime/vfx/core.mjs';

const samples = { lightning: 0.24, energy: 0.46, fire: 0.30, shockwave: 0.20 };
const empty = { drawCalls: 0, triangles: 0, particles: 0, lights: 0 };
const factoryName = id => `create${id[0].toUpperCase()}${id.slice(1)}`;

async function moduleFor(id) {
  const module = await import(`../runtime/vfx/${id}.mjs`);
  return [module.META, module[factoryName(id)]];
}

function snapshot(root) {
  const state = [];
  root.traverseVisible(object => {
    const uniforms = object.material?.uniforms;
    const attributes = object.geometry?.attributes;
    state.push({
      transform: [...object.position, ...object.quaternion, ...object.scale],
      uniforms: Object.entries(uniforms ?? {}).map(([key, { value }]) => [key, value?.toArray?.() ?? value]),
      buffers: Object.entries(attributes ?? {}).filter(([, attribute]) => attribute.usage === THREE.DynamicDrawUsage)
        .map(([key, attribute]) => [key, Array.from(attribute.array)]),
      range: object.geometry?.drawRange.count,
      intensity: object.isLight ? object.intensity : undefined,
    });
  });
  return state;
}

for (const [id, moment] of Object.entries(samples)) {
  test(`${id}: plain metadata validates defaults, ranges and unknown fields`, async () => {
    const [meta, create] = await moduleFor(id);
    assert.equal(meta.id, id);
    assert.deepEqual(JSON.parse(JSON.stringify(meta)), meta);
    assert.equal(meta.params.duration.type, 'number');
    assert.ok(readParams(meta).duration > 0);
    assert.throws(() => readParams(meta, { duration: 0 }), RangeError);
    assert.throws(() => readParams(meta, { nonexistent: 1 }), RangeError);
    assert.throws(() => create(THREE, new THREE.Group(), { quality: 'ultra' }), RangeError);
    assert.throws(() => create(THREE, new THREE.Group(), { maxActive: 0 }), RangeError);
  });

  test(`${id}: deterministic clock seek, prior sampling and seed`, async () => {
    const [meta, create] = await moduleFor(id);
    const parent = new THREE.Group();
    parent.position.set(5, 1, -2);
    parent.rotation.y = Math.PI / 3;
    const anchor = new THREE.Object3D();
    anchor.position.set(-2, 0.4, 1);
    const cue = { at: 0, anchor, vfx: { [id]: {} } };
    const target = moment * readParams(meta).duration;
    const render = (seed, stepped) => {
      const layer = new THREE.Group();
      parent.add(layer);
      const fx = create(THREE, layer, { seed });
      const clock = createActionClock({ duration: readParams(meta).duration + 1, cues: [cue] }, { visual: fx });
      if (stepped) {
        clock.play(0);
        for (let i = 1; i < 20; i++) clock.advance(target * i / 20);
        clock.advance(target);
      } else clock.seek(target, 0);
      assert.ok(fx.stats().drawCalls > 0, 'default parameters must render a visible draw');
      const result = snapshot(layer);
      clock.seek(readParams(meta).duration, target + 1);
      assert.deepEqual(fx.stats(), empty);
      clock.seek(target, target + 2);
      assert.deepEqual(snapshot(layer), result, 'seek after expiration must restore same buffers and uniforms');
      clock.dispose();
      parent.remove(layer);
      return result;
    };
    const result = render(1234, false);
    assert.deepEqual(render(1234, true), result);
    assert.notDeepEqual(render(8765, false), result);
  });

  test(`${id}: saturated tiers, lifetime, caller ownership and idempotence`, async () => {
    const [meta, create] = await moduleFor(id);
    const results = [];
    for (const [quality, limits] of Object.entries(QUALITY)) {
      const parent = new THREE.Group();
      const anchor = new THREE.Object3D();
      parent.add(anchor);
      const fx = create(THREE, parent, { quality, maxActive: 1000 });
      const cues = Array.from({ length: 30 }, () => ({ at: 1, anchor, vfx: { [id]: {} } }));
      const duration = readParams(meta).duration;
      fx.draw(cues, 0.999);
      assert.deepEqual(fx.stats(), empty);
      fx.draw(cues, 1 + moment * duration);
      const stats = fx.stats();
      results.push(stats);
      assert.ok(stats.drawCalls > 0 && stats.drawCalls <= 32, JSON.stringify(stats));
      assert.ok(stats.triangles > 0 && stats.triangles <= 40_000, JSON.stringify(stats));
      assert.ok(stats.particles <= limits.particles && stats.lights <= limits.lights, JSON.stringify(stats));
      fx.draw(cues, 1 + duration + 0.001);
      assert.deepEqual(fx.stats(), empty);
      fx.draw(cues, 1 + moment * duration);
      fx.clear();
      assert.deepEqual(fx.stats(), empty);
      fx.dispose();
      fx.dispose();
      fx.draw(cues, 1 + moment * duration);
      assert.deepEqual(fx.stats(), empty);
      assert.deepEqual(parent.children, [anchor]);
    }
    assert.ok(results[0].triangles < results[1].triangles && results[1].triangles < results[2].triangles);
  });
}

test('lightning: all modes produce distinct bolt geometry', async () => {
  const [meta, create] = await moduleFor('lightning');
  const layer = new THREE.Group(), anchor = new THREE.Object3D();
  const fx = create(THREE, layer);
  const results = meta.params.mode.values.map(mode => {
    fx.draw([{ at: 0, anchor, vfx: { lightning: { mode } } }], 0.24 * readParams(meta).duration);
    return JSON.stringify(snapshot(layer));
  });
  fx.dispose();
  assert.equal(new Set(results).size, 3);
});
