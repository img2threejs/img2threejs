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

test('lightning: ultimate adds strike paths and a brighter contact without exceeding tier limits', async () => {
  const [meta, create] = await moduleFor('lightning');
  for (const quality of Object.keys(QUALITY)) {
    const layer = new THREE.Group(), anchor = new THREE.Object3D();
    const fx = create(THREE, layer, { quality, maxActive: 1000 });
    const at = 0.22 * readParams(meta).duration;
    const draw = (options, time, count = 1) => {
      fx.draw(Array.from({ length: count }, () => ({ at: 0, anchor, vfx: { lightning: options } })), time);
      return {
        stats: fx.stats(),
        light: snapshot(layer).reduce((sum, object) => sum + (object.intensity ?? 0), 0),
      };
    };
    const standard = draw({}, at);
    const ultimate = draw({ mass: 1 }, at);
    assert.ok(ultimate.stats.triangles > standard.stats.triangles);
    assert.ok(ultimate.light > standard.light);
    assert.ok(draw({ mass: 1 }, at - 0.1).light < ultimate.light * .2);
    assert.ok(draw({ mass: 1 }, at + 0.12).light < ultimate.light * .5);
    const stress = draw({ mass: 1 }, at, 30).stats;
    assert.ok(stress.drawCalls <= 32 && stress.triangles <= 40_000 && stress.lights <= QUALITY[quality].lights);
    fx.dispose();
  }
});

test('shockwave: dust adds lofted geometry after the short dustless leading edge', async () => {
  const [, create] = await moduleFor('shockwave');
  const layer = new THREE.Group(), anchor = new THREE.Object3D();
  const fx = create(THREE, layer);
  const draw = (dust, at) => {
    fx.draw([{ at: 0, anchor, vfx: { shockwave: { dust } } }], at);
    return fx.stats();
  };
  assert.ok(draw(0, .05).triangles > 0);
  assert.equal(draw(0, .35).drawCalls, 0);
  assert.ok(draw(1, .35).triangles > 0);
  fx.dispose();
});

test('energy: fitting a hammer follows the socket rotation', async () => {
  const [, create] = await moduleFor('energy');
  const layer = new THREE.Group(), anchor = new THREE.Object3D();
  const fx = create(THREE, layer);
  const cue = { at: 0, anchor, vfx: { energy: { shape: 'hammer' } } };
  fx.draw([cue], .7);
  const initial = snapshot(layer);
  anchor.rotation.set(.2, .6, -.25);
  fx.draw([cue], .7);
  assert.notDeepEqual(snapshot(layer), initial);
  fx.dispose();
});

test('fire: impact birth throws embers beyond a normal plume', async () => {
  const [, create] = await moduleFor('fire');
  const layer = new THREE.Group(), anchor = new THREE.Object3D();
  const fx = create(THREE, layer, { seed: 44 });
  const spread = mode => {
    fx.draw([{ at: 0, anchor, vfx: { fire: { mode, clearance: .3 } } }], .15);
    let max = 0;
    layer.traverseVisible(object => {
      if (!object.isPoints) return;
      const { position } = object.geometry.attributes;
      for (let i = 0; i < object.geometry.drawRange.count; i++) {
        max = Math.max(max, Math.hypot(position.getX(i), position.getZ(i)));
      }
    });
    return max;
  };
  assert.ok(spread('burst') > spread('plume') * 1.8);
  fx.dispose();
});

// Rebuilds each centreline from the drawn index buffer, so only submitted geometry is judged.
function centrelines(layer) {
  const paths = [];
  layer.traverseVisible(({ isMesh, geometry }) => {
    if (!isMesh) return;
    const { position } = geometry.attributes, index = geometry.index.array;
    const at = i => new THREE.Vector3().fromBufferAttribute(position, i);
    for (let i = 0, last = -1; i < geometry.drawRange.count; i += 6) {
      if (index[i] !== last) paths.push([at(index[i])]);
      last = index[i+2];
      paths.at(-1).push(at(last));
    }
  });
  return paths;
}

const degrees = 180 / Math.PI;
for (const quality of Object.keys(QUALITY)) {
  test(`lightning: ${quality} channels never fold and keep bounded turns over 200 seeds`, async () => {
    const [meta, create] = await moduleFor('lightning');
    const anchor = new THREE.Object3D();
    const worst = { turn: 0, heading: 0, detour: 0, branch: 0, low: Infinity }, joints = { count: 0, sharp: 0, bent: 0 };
    for (let seed = 1; seed <= 200; seed++) {
      const layer = new THREE.Group(), fx = create(THREE, layer, { quality, seed });
      for (const mode of meta.params.mode.values) {
        // Both weights, the contact and a re-strike; every fifth seed uses the roughest allowed setting.
        for (const [mass, fraction] of [[0, .24], [1, .24], [1, .6]]) {
          const jitter = seed % 5 ? .85 : meta.params.jitter.max;
          fx.draw([{ at: 0, anchor, vfx: { lightning: { mode, mass, jitter, height: 8.8, reach: 5.75 } } }], fraction*1.1);
          const paths = centrelines(layer);
          assert.ok(paths.length > 5);
          for (const [i, path] of paths.entries()) {
            const chord = path.at(-1).clone().sub(path[0]);
            let previous, length = 0;
            for (let j = 1; j < path.length; j++) {
              const step = path[j].clone().sub(path[j-1]);
              length += step.length();
              worst.heading = Math.max(worst.heading, step.angleTo(chord)*degrees);
              if (previous) {
                const turn = step.angleTo(previous)*degrees;
                worst.turn = Math.max(worst.turn, turn);
                joints.count++; joints.sharp += Number(turn > 40); joints.bent += Number(turn > 4);
              }
              worst.low = Math.min(worst.low, path[j].y);
              previous = step;
            }
            worst.detour = Math.max(worst.detour, length/chord.length());
            // A child starts exactly on an earlier channel and must leave along its travel direction.
            for (const parent of paths.slice(0, i)) {
              const k = parent.findIndex(point => point.distanceToSquared(path[0]) < 1e-10);
              if (k <= 0 || k === parent.length-1) continue;
              worst.branch = Math.max(worst.branch, chord.angleTo(parent.at(-1).clone().sub(parent[0]))*degrees);
              break;
            }
          }
        }
      }
      fx.dispose();
    }
    const report = JSON.stringify({ worst, joints });
    assert.ok(worst.heading < 70, `segment backtracks or runs sideways: ${report}`);
    assert.ok(worst.turn <= 50, `turn exceeds 50 degrees: ${report}`);
    assert.ok(joints.sharp < joints.count*.03, `too many sharp corners: ${report}`);
    assert.ok(joints.bent > joints.count*.5, `channels are too straight: ${report}`);
    assert.ok(worst.detour < 1.4, `channel wanders from its target: ${report}`);
    assert.ok(worst.branch > 5 && worst.branch < 65, `branch angle is not acute: ${report}`);
    assert.ok(worst.low > 0, `channel dips below the ground: ${report}`);
  });
}
