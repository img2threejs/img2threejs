import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { test } from 'node:test';
import * as THREE from 'three';
import { QUALITY, readParams } from '../runtime/vfx/core.mjs';
import { createActionClock } from '../runtime/scripts/action-fx.mjs';

const ids = ['smoke', 'particles', 'atmosphere', 'destruction'];
const zero = { drawCalls: 0, triangles: 0, particles: 0, lights: 0 };
const zeroDebris = { ...zero, debris: 0 };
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
    const depleted = id === 'destruction' ? zeroDebris : zero;
    effect.draw(cues, 0.24);
    assert.deepEqual(effect.stats(), depleted);
    effect.draw(cues, 0.46);
    assert.ok(effect.stats().triangles > 0);
    effect.clear();
    assert.deepEqual(effect.stats(), depleted);
    effect.draw(cues, 0.46);
    assert.ok(effect.stats().triangles > 0);
    effect.draw(cues, cues[0].at + duration);
    assert.deepEqual(effect.stats(), depleted);
    effect.draw(cues, cues[0].at + duration + 0.1);
    assert.deepEqual(effect.stats(), depleted);
    effect.dispose();
    effect.dispose();
    effect.draw(cues, 0.46);
    assert.deepEqual(effect.stats(), depleted);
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
  assert.deepEqual(a.effect.stats(), zeroDebris);
  a.effect.draw(a.cues, .1);
  assert.deepEqual(a.effect.stats(), zeroDebris);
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

function slabsOf(scene) {
  let ground;
  scene.traverseVisible(mesh => { if (mesh.isMesh && mesh.geometry.attributes.aPivot) ground = mesh; });
  const { position, aSurface, aPivot } = ground.geometry.attributes, slabs = new Map();
  for (let i = 0; i < position.count; i += 3) {
    const kind = aSurface.getX(i);
    if (kind !== 1 && kind !== 2) continue;
    const key = `${aPivot.getX(i)}:${aPivot.getY(i)}`;
    const slab = slabs.get(key) ?? { outline: [], tops: [], bottoms: [] };
    slabs.set(key, slab);
    for (let j = i; j < i+3; j++) (kind === 2 && aSurface.getY(j) === 1 ? slab.bottoms : slab.tops).push(position.getY(j));
    // Each top triangle is center, next corner, corner.
    if (kind === 1) slab.outline.push([position.getX(i+2), position.getZ(i+2)]);
  }
  return [...slabs.values()];
}
const cross = (a, b, c) => (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);
const between = (a, b) => Math.hypot(a[0]-b[0], a[1]-b[1]);
const edgesOf = outline => outline.map((p, k) => [p, outline[(k+1)%outline.length]]);
const areaOf = outline => edgesOf(outline).reduce((sum, [a, b]) => sum+(a[0]*b[1]-b[0]*a[1])/2, 0);
const contains = (outline, p) => edgesOf(outline).reduce((inside, [a, b]) =>
  (a[1] > p[1]) !== (b[1] > p[1]) && p[0] < (b[0]-a[0])*(p[1]-a[1])/(b[1]-a[1])+a[0] ? !inside : inside, false);
const collide = (a, b) => a.some(p => contains(b, p)) || b.some(p => contains(a, p))
  || edgesOf(a).some(([p, q]) => edgesOf(b).some(([r, s]) => cross(p,q,r)*cross(p,q,s) < 0 && cross(r,s,p)*cross(r,s,q) < 0));

test('destruction: 120 seeds break one disc into chunky, near-convex, matching slabs on every tier', async () => {
  const [, factory] = await load('destruction');
  for (const quality of Object.keys(QUALITY)) for (let seed = 1; seed <= 120; seed++) {
    const { scene, effect, cues } = make('destruction', factory, { quality, seed, maxActive: 1 });
    effect.draw(cues, .5);
    const slabs = slabsOf(scene), at = `${quality} seed ${seed}`;
    assert.ok(slabs.length >= { mobile: 8, desktop: 20, cinematic: 32 }[quality], `${at}: ${slabs.length} slabs`);
    let shared = 0, seams = 0;
    for (const { outline, tops, bottoms } of slabs) {
      const area = areaOf(outline), size = Math.sqrt(area);
      let diameter = 0;
      for (const p of outline) for (const q of outline) diameter = Math.max(diameter, between(p,q));
      assert.ok(area > 0, `${at}: outline folds over itself`);
      assert.ok(diameter < .29 && diameter > .06, `${at}: diameter ${diameter}`);
      assert.ok(diameter/size < 2.4, `${at}: sliver ${diameter/size}`);
      assert.ok(Math.max(...tops)-Math.min(...tops) < 1e-6, `${at}: original surface is not flat`);
      assert.ok(Math.min(...tops)-Math.max(...bottoms) >= .034, `${at}: paper-thin slab`);
      outline.forEach((p, k) => {
        const a = outline.at(k-1), b = outline[(k+1)%outline.length], turn = cross(a,p,b);
        if (turn < 0) assert.ok(-turn/between(a,b) <= Math.min(.017, .12*diameter), `${at}: notch ${-turn/between(a,b)} in ${diameter}`);
        const angle = Math.acos(((a[0]-p[0])*(b[0]-p[0])+(a[1]-p[1])*(b[1]-p[1]))/between(a,p)/between(b,p));
        if (turn > 0) assert.ok(angle > .5, `${at}: razor tip of ${angle} rad`);
      });
    }
    for (let i = 0; i < slabs.length; i++) for (let j = i+1; j < slabs.length; j++) {
      assert.ok(!collide(slabs[i].outline, slabs[j].outline), `${at}: slabs ${i} and ${j} overlap before lifting`);
    }
    slabs.forEach(({ outline }, i) => edgesOf(outline).forEach(([a, b]) => {
      seams++;
      const near = (p, q) => between(p,q) < .016;
      if (slabs.some((other, j) => j !== i && edgesOf(other.outline).some(([c, d]) => near(a,d) && near(b,c)))) shared++;
    }));
    assert.ok(shared/seams > .3, `${at}: only ${shared}/${seams} edges match a neighbour`);
    const areas = slabs.map(({ outline }) => areaOf(outline));
    assert.ok(Math.max(...areas)/Math.min(...areas) < 9, `${at}: size ratio ${Math.max(...areas)/Math.min(...areas)}`);
    const byReach = slabs.map(({ outline }) => [Math.hypot(...outline.reduce((s, p) => [s[0]+p[0]/outline.length, s[1]+p[1]/outline.length], [0,0])), areaOf(outline)])
      .sort((a, b) => a[0]-b[0]), third = Math.floor(byReach.length/3);
    const mean = list => list.reduce((sum, [, area]) => sum+area, 0)/list.length;
    assert.ok(mean(byReach.slice(0, third)) < mean(byReach.slice(-third)), `${at}: inner slabs are not smaller`);
    effect.dispose();
  }
});

test('destruction: every settled rock leaves the contact point visible from a low camera on any side', async () => {
  const [, factory] = await load('destruction');
  const m = new THREE.Matrix4(), point = new THREE.Vector3();
  for (const quality of ['mobile', 'desktop']) for (let seed = 1; seed <= 100; seed++) {
    const { scene, effect, cues } = make('destruction', factory, { quality, seed, maxActive: 1 });
    const params = [{ duration: 6 }, { duration: 6, radius: 6.55, force: 1.42 }, { duration: 6, radius: 2, force: .4 }][seed%3];
    cues[0].vfx.destruction = params;
    effect.draw(cues, .25+3.45);
    scene.updateMatrixWorld(true);
    scene.traverseVisible(mesh => {
      if (!mesh.isInstancedMesh) return;
      const attr = mesh.geometry.attributes.position;
      for (let i = 0; i < mesh.count; i++) {
        mesh.getMatrixAt(i, m);
        m.premultiply(mesh.matrixWorld);
        // tan(20 degrees): the sight line to the contact point from a camera that low.
        for (let j = 0; j < attr.count; j++) {
          point.fromBufferAttribute(attr, j).applyMatrix4(m);
          assert.ok(point.y <= .364*Math.hypot(point.x,point.z)+1e-5, `${quality} seed ${seed}: rock at ${point.toArray()} hides the contact point`);
        }
      }
    });
    effect.dispose();
  }
});
