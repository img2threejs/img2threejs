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
  return meshes.map(({ geometry: g, material, matrixWorld }) => ({
    matrix: matrixWorld.toArray(), draw: g.drawRange.count, instances: g.instanceCount,
    uniforms: Object.fromEntries(Object.entries(material.uniforms).map(([key, { value }]) => [key, value.toArray?.() ?? value])),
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

// Every carried piece of the visible winds. Its kind and seed identify it from one frame to the next.
const KINDS = { '-1': 'fleck', 0: 'dust', 1: 'petal', 2: 'leaf', 3: 'stone' };
function pieces(parent) {
  const all = [];
  parent.updateMatrixWorld(true);
  parent.traverseVisible(node => {
    const g = node.geometry;
    if (!g?.isInstancedBufferGeometry) return;
    const { centerSize: c, pieceShape: k } = g.attributes;
    if (!k) return;
    for (let i = 0; i < g.instanceCount; i++) {
      const at = new THREE.Vector3().fromBufferAttribute(c, i);
      all.push({ id: `${node.id} ${k.getX(i)} ${k.getZ(i)}`, kind: KINDS[k.getX(i)], alpha: k.getY(i), half: c.getW(i),
        x: at.x, y: at.y, z: at.z, axis: Math.hypot(at.x, at.z), world: at.clone().applyMatrix4(node.matrixWorld) });
    }
  });
  return all;
}
const mean = (rows, read) => rows.reduce((sum, row) => sum + read(row), 0) / rows.length;
const loose = row => row.kind === 'petal' || row.kind === 'stone';

// Pieces a viewer could still see in one frame and that are missing in the next.
function lost(before, after) {
  const left = new Set(after.map(({ id }) => id));
  return before.filter(({ id, kind, alpha }) => alpha > (kind === 'dust' ? .12 : .2) && !left.has(id));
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

test('a copy of Gale Dance behaves like its name: the same optional trails, the same refused overrides', () => {
  const copy = JSON.parse(JSON.stringify(PRESETS['gale-dance']));
  const make = (preset, options = {}) => {
    const parent = new THREE.Group(), weapon = new THREE.Group(), ground = new THREE.Group();
    parent.add(weapon, ground);
    return createWeaponSkill(THREE, { parent, weapon, anchors: { ground }, preset, ...options });
  };
  const seen = ['gale-dance', copy].map(preset => {
    const skill = make(preset);
    try { return [.2, .35, 2, 3.1].map(t => { skill.seek(t, 0); return skill.stats(); }); }
    finally { skill.dispose(); }
  });
  assert.deepEqual(seen[0], seen[1]);
  for (const preset of ['gale-dance', copy]) {
    assert.throws(() => make(preset, { effects: { 'weapon-trail': { nonsense: 1 } } }), /weapon-trail: unknown parameter nonsense/);
    assert.throws(() => make(preset, { effects: { 'gale-release': { 'weapon-trail': { duration: -1 } } } }), /weapon-trail\.duration/);
  }
  const strict = { ...copy, cues: copy.cues.map(({ optional, ...row }) => row) };
  assert.throws(() => make(strict), /Missing anchors\.sampleBlade/);
  assert.throws(() => make({ ...copy, cues: [{ ...copy.cues[0], optional: ['fire'] }] }), /can only list its own effects/);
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

test('heading turns the travel, roll stands the crescent up, and floor is where pieces settle', async () => {
  const { parent, anchor, wind } = await stage();
  const middle = params => {
    wind.draw([cue(anchor, 'blade', { speed: 8, ...params })], .5);
    return extent(parent).getCenter(new THREE.Vector3());
  };
  try {
    const ahead = middle({ heading: 0 }), across = middle({ heading: 90 }), back = middle({ heading: 180 });
    assert.ok(ahead.z > 1 && Math.abs(ahead.x) < .5, ahead.toArray());
    assert.ok(across.x > 1 && Math.abs(across.z) < .5, across.toArray());
    assert.ok(back.z < -1, back.toArray());
    const span = roll => {
      wind.draw([cue(anchor, 'blade', { roll, grit: 0 })], .2);
      const lip = parent.children.find(node => node.visible && node.isGroup && node !== anchor).children[0].geometry.attributes.position;
      const box = new THREE.Box3().setFromArray(lip.array.slice(0, 21 * 2 * 3));
      return box.getSize(new THREE.Vector3());
    };
    const flat = span(0), upright = span(90);
    assert.ok(flat.x > 2 * flat.y && upright.y > 2 * upright.x, 'the leading edge turns with roll');
    for (const look of ['blade', 'whirl', 'gust']) for (const floor of [-.8, .7]) {
      wind.draw([cue(anchor, look, { floor })], .85);
      const low = Math.min(...pieces(parent).map(({ y }) => y));
      assert.ok(low >= floor && low < floor + .15, `${look} settles on ${floor}, not ${low}`);
    }
  } finally { wind.dispose(); }
});

test('size scales every carried piece, and the newest winds win a full pool', async () => {
  const { parent, anchor, wind } = await stage('desktop', { maxActive: 1 });
  try {
    const halves = size => {
      wind.draw([cue(anchor, 'gust', { size, density: 1, grit: 1 })], .3);
      return new Map(pieces(parent).map(row => [row.id, row]));
    };
    const one = halves(1), half = halves(.5);
    for (const kind of ['dust', 'fleck', 'petal', 'stone']) {
      const rows = [...half.values()].filter(row => row.kind === kind && one.has(row.id) && one.get(row.id).half < .09);
      if (kind !== 'dust') assert.ok(rows.length > 3, kind);
      for (const row of rows) assert.ok(Math.abs(one.get(row.id).half / row.half - 2) < 1e-3, kind);
    }
    const dust = map => mean([...map.values()].filter(({ kind }) => kind === 'dust'), row => row.half);
    assert.ok(Math.abs(dust(one) / dust(half) - 2) < .05, 'dust');
    const away = new THREE.Group();
    away.position.x = 40; parent.add(away);
    wind.draw([cue(anchor, 'whirl'), cue(away, 'whirl', {}, .1)], .4);
    assert.ok(pieces(parent).every(({ world }) => world.x > 20), 'the older wind gives way');
  } finally { wind.dispose(); }
});

test('the whirl is a hollow funnel of evenly spaced strands that builds, peaks and unwinds', async () => {
  for (const quality of Object.keys(QUALITY)) {
    const { parent, anchor, wind } = await stage(quality);
    const params = { duration: 1.12, radius: 2.6, height: 5, speed: 9.7, density: 1 };
    const at = t => { wind.draw([cue(anchor, 'whirl', params)], t); return pieces(parent); };
    try {
      const peak = at(.5), air = peak.filter(({ kind, y }) => (kind === 'dust' || kind === 'fleck') && y > .4);
      const wall = [];
      for (let from = .5; from < 4.5; from += .5) {
        const band = air.filter(({ y }) => y >= from && y < from + .5).map(({ axis }) => axis).sort((a, b) => a - b);
        assert.ok(band.length > 8, `${quality}: the wall is filled at ${from}`);
        const edge = band[Math.floor(band.length * .75)];
        wall.push(edge);
        assert.ok(band.filter(r => r > .78 * edge).length / band.length > .6, `${quality}: most air is on the wall at ${from}`);
      }
      assert.ok(wall.at(-1) > 2.4 * wall[0], `${quality}: narrow foot, wide mouth ${wall}`);
      const heavy = peak.filter(row => loose(row) && row.y > 1);
      assert.ok(heavy.length > 5 && mean(heavy, row => row.axis) > 1, `${quality}: petals and stones orbit the wall`);

      // Strands: stored back half first, then front half, each twelve to sixteen long spirals.
      const brush = parent.children.find(node => node.visible && node.isGroup && node !== anchor).children[0].geometry;
      const { position, ink } = brush.attributes, rows = { mobile: 21, desktop: 29, cinematic: 37 }[quality];
      const ribbons = brush.drawRange.count / 6 / (rows - 1), strands = ribbons / 2;
      assert.ok(Number.isInteger(strands) && strands >= 12 && strands <= 16, `${quality}: ${strands} strands`);
      const crossing = [];
      for (let k = 0; k < strands; k++) {
        const path = Array.from({ length: rows }, (_, s) => new THREE.Vector3().fromBufferAttribute(position, (k * rows + s) * 2));
        assert.ok(path.every((point, s) => !s || point.y > path[s - 1].y), 'a strand only climbs');
        assert.ok(path[0].y < .7 && path.at(-1).y > 3.8, 'a strand runs from the foot to the mouth');
        let turned = 0;
        for (let s = 1; s < rows; s++) {
          const step = Math.atan2(path[s].z, path[s].x) - Math.atan2(path[s - 1].z, path[s - 1].x);
          turned += Math.atan2(Math.sin(step), Math.cos(step));
        }
        assert.ok(turned > .7 * 2 * Math.PI, 'a strand winds around the axis');
        assert.ok(ink.getZ(k * rows * 2) < .01 && ink.getZ((k * rows + rows - 1) * 2) < .01, 'its ends fade out');
        const above = path.findIndex(({ y }) => y > 2), a = path[above - 1], b = path[above];
        crossing.push(a.clone().lerp(b, (2 - a.y) / (b.y - a.y)));
      }
      const axis = { x: mean(crossing, ({ x }) => x), z: mean(crossing, ({ z }) => z) }; // the funnel leans
      const bearings = crossing.map(({ x, z }) => (Math.atan2(z - axis.z, x - axis.x) + 2 * Math.PI) % (2 * Math.PI)).sort((a, b) => a - b);
      const even = 2 * Math.PI / strands;
      bearings.forEach((angle, k) => {
        const gap = (bearings[(k + 1) % strands] - angle + 2 * Math.PI) % (2 * Math.PI);
        assert.ok(Math.abs(gap - even) < .2 * even, `${quality}: gap ${gap} against ${even}`);
      });

      const early = at(.03), late = at(1.02);
      assert.ok(Math.max(...early.map(({ y }) => y)) < .6 * Math.max(...peak.map(({ y }) => y)), 'it builds from the floor');
      const spread = rows => mean(rows.filter(loose), row => row.axis), height = rows => mean(rows.filter(loose), row => row.y);
      assert.ok(spread(late) > 1.9 * spread(peak), `${quality}: it opens, ${spread(peak)} to ${spread(late)}`);
      assert.ok(height(late) < .6 * height(peak), `${quality}: its load falls, ${height(peak)} to ${height(late)}`);
    } finally { wind.dispose(); }
  }
});

test('no visible piece or stroke is cut off, at the end of a cue or in the middle of one', async () => {
  for (const quality of ['mobile', 'desktop']) for (const look of ['blade', 'whirl', 'gust']) {
    const { parent, anchor, wind } = await stage(quality);
    const cues = [cue(anchor, look, { density: 1, grit: 1, opacity: 1 })];
    try {
      let before = [];
      for (let frame = 0; frame <= 61; frame++) {
        wind.draw(cues, frame / 60);
        const after = pieces(parent);
        assert.deepEqual(lost(before, after).map(({ kind, alpha }) => [kind, alpha]), [], `${quality} ${look} frame ${frame}`);
        before = after;
      }
      assert.equal(before.length, 0);
      wind.draw(cues, .9999);
      parent.traverseVisible(node => {
        const g = node.geometry;
        if (!g?.attributes.ink) return;
        for (let i = 0; i < g.drawRange.count; i++) assert.ok(g.attributes.ink.getZ(g.index.getX(i)) < .02, `${look} stroke`);
      });
    } finally { wind.dispose(); }
  }
});

test('Gale Dance never drops a visible piece of wind between two frames', () => {
  for (const quality of ['mobile', 'desktop']) {
    const parent = new THREE.Group(), weapon = new THREE.Group(), ground = new THREE.Group();
    parent.add(weapon, ground);
    const skill = createWeaponSkill(THREE, { parent, weapon, anchors: { ground }, preset: 'gale-dance', quality, seed: 76 });
    try {
      let before = [];
      for (let frame = 0; frame <= skill.duration * 60; frame++) {
        skill.seek(Math.min(frame / 60, skill.duration), 0);
        const after = pieces(parent).map(row => ({ ...row, id: row.id.split(' ').slice(1).join(' ') })); // slots shift as cues end
        assert.equal(lost(before, after).length, 0, `${quality} at ${(frame / 60).toFixed(2)} s`);
        before = after;
      }
    } finally { skill.dispose(); }
  }
});

test('overlapping winds thin every layer alike, inside their share and whatever room is left', async () => {
  for (const count of [2, 3]) {
    const { parent, anchor, wind } = await stage('mobile');
    const alone = await stage('mobile');
    const winds = Array.from({ length: count }, (_, i) => cue(anchor, ['gust', 'whirl', 'blade'][i], { density: 1, grit: 1, duration: 1.4 }, .3 + .12 * i));
    const tally = parent => {
      const seen = {};
      for (const { kind } of pieces(parent)) seen[kind] = (seen[kind] ?? 0) + 1;
      return seen;
    };
    try {
      const t = .85, free = {};
      for (const row of winds) {
        alone.wind.draw([{ ...row, anchor: alone.anchor }], t);
        for (const [kind, n] of Object.entries(tally(alone.parent))) free[kind] = (free[kind] ?? 0) + n;
      }
      wind.draw(winds, t);
      const crowded = tally(parent), shares = Object.keys(free).map(kind => crowded[kind] / free[kind]);
      assert.ok(wind.stats().particles <= .45 * QUALITY.mobile.particles, `${wind.stats().particles} particles`);
      assert.ok(Math.min(...shares) > .6 / count, `every layer remains: ${JSON.stringify([free, crowded])}`);
      assert.ok(Math.max(...shares) < 1.45 * Math.min(...shares), `and by a like share: ${JSON.stringify([free, crowded])}`);
      let before = [];
      for (let frame = 0; frame <= 125; frame++) {
        wind.draw(winds, frame / 60);
        const after = pieces(parent).map(row => ({ ...row, id: row.id.split(' ').slice(1).join(' ') }));
        assert.equal(lost(before, after).length, 0, `${count} winds, frame ${frame}`);
        before = after;
      }
      wind.draw(winds, t, { particles: 120, debris: 3 });
      const { particles, debris } = wind.stats();
      assert.ok(particles > 60 && particles <= 120 && debris <= 3, `a small remainder is respected: ${particles}, ${debris}`);
      assert.deepEqual(Object.keys(tally(parent)).sort(), Object.keys(free).sort(), 'no layer is missing in a small remainder');
      wind.draw(winds, t, { particles: 0, debris: 0 });
      assert.equal(wind.stats().particles, 0);
    } finally { wind.dispose(); alone.wind.dispose(); }
  }
});

test('up to three winds on mobile and four on desktop push no layer of an older preset off the screen', () => {
  for (const [name, preset] of Object.entries(PRESETS)) {
    if (name === 'gale-dance') continue;
    for (const [quality, count] of [['mobile', 1], ['mobile', 2], ['mobile', 3], ['desktop', 4]]) {
      const contact = preset.cues.find(({ hitStop }) => hitStop)?.at ?? 1.4;
      const winds = Array.from({ length: count }, (_, i) => ({ id: `wind-${i}`, at: contact + .12 * i, anchor: 'ground',
        vfx: { wind: { look: ['gust', 'whirl', 'gust', 'blade'][i], density: 1, grit: 1, duration: 1.4 } } }));
      const cleared = [];
      let drawing = false;
      const modules = Object.fromEntries(Object.entries(WEAPON_VFX_MODULES).map(([id, create]) => [id, (...args) => {
        const instance = create(...args), { clear } = instance;
        instance.clear = () => { if (drawing) cleared.push(id); clear(); };
        return instance;
      }]));
      const parent = new THREE.Group(), weapon = new THREE.Group(), ground = new THREE.Group();
      parent.add(weapon, ground);
      const skill = createWeaponSkill(THREE, { parent, weapon, modules, quality, seed: 5,
        spiritModel: new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshBasicMaterial()),
        anchors: { ground, sampleBlade(t, base, tip) { base.set(t, 1, 0); tip.set(t, 2, 0); } },
        preset: { ...preset, cues: [...preset.cues, ...winds] } });
      try {
        drawing = true;
        for (let t = contact - .1; t < contact + 1.9; t += .05) {
          skill.seek(t, 0);
          const { particles, debris } = skill.stats();
          assert.ok(particles <= QUALITY[quality].particles && debris <= QUALITY[quality].debris);
        }
        assert.deepEqual([...new Set(cleared)], [], `${name} with ${count} on ${quality}`);
      } finally { drawing = false; skill.dispose(); }
    }
  }
});

test('only the used part of each buffer is sent to the GPU', async () => {
  const { parent, anchor, wind } = await stage();
  try {
    wind.draw([cue(anchor, 'gust', { density: .4 })], .2);
    let checked = 0;
    parent.traverseVisible(({ geometry: g }) => {
      if (!g) return;
      for (const [name, attr] of Object.entries(g.attributes)) {
        if (g.isInstancedBufferGeometry && !attr.isInstancedBufferAttribute) continue;
        const used = g.isInstancedBufferGeometry ? g.instanceCount : g.index.getX(g.drawRange.count - 1) + 1;
        assert.deepEqual(attr.updateRanges, [{ start: 0, count: used * attr.itemSize }], name);
        assert.ok(used * attr.itemSize < .6 * attr.array.length, name);
        checked++;
      }
    });
    assert.equal(checked, 7);
  } finally { wind.dispose(); }
});

test('a launched blade keeps its origin with only an authored pose, in playback and after a seek', () => {
  const parent = new THREE.Group(), weapon = new THREE.Group();
  parent.add(weapon);
  const skill = createWeaponSkill(THREE, { parent, weapon, anchors: { samplePose(t) { weapon.position.x = 12 * t; } },
    preset: { duration: 2, cues: [{ id: 'cut', at: .5, anchor: 'weapon', vfx: { wind: { look: 'blade', duration: 1 } } }] } });
  const origin = () => parent.children.find(node => node !== weapon && node.isGroup && node.visible).position.x;
  try {
    skill.seek(.9, 0);
    assert.ok(Math.abs(origin() - 6) < 1e-6, `launched at 6, drawn at ${origin()}`);
    assert.equal(weapon.position.x, 12 * .9, 'the current pose is put back');
    skill.stop(); skill.play(0);
    for (let t = 0; t < .9; t += .05) skill.advance(t);
    skill.advance(.9);
    assert.ok(Math.abs(origin() - 6) < 1e-6);
    assert.ok(Math.abs(weapon.position.x - 12 * .9) < 1e-6);
  } finally { skill.dispose(); }
});

// The same pieces in two frames, whichever slot draws them: none is lost, no petal or stone changes size by a fifth.
const follow = parent => pieces(parent).map(row => ({ ...row, id: row.id.split(' ').slice(1).join(' ') }));
function assertSteady(before, after, where) {
  assert.deepEqual(lost(before, after).map(({ kind, alpha }) => [kind, alpha]), [], `${where}: pieces lost`);
  const now = new Map(after.map(row => [row.id, row]));
  for (const row of before) {
    const { id, kind, alpha, half } = row, next = now.get(id);
    if (!next || !loose(row) || Math.min(alpha, next.alpha) < .2) continue;
    assert.ok(Math.max(half / next.half, next.half / half) < 1.2, `${where}: a ${kind} goes from ${half} to ${next.half}`);
  }
}

test('identical dense gusts lose no visible stone and no big piece changes size at once, also when the pool overflows', async () => {
  for (const [quality, count, size] of [['mobile', 2, 1], ['mobile', 3, 1], ['desktop', 2, 1], ['desktop', 3, 1],
    ['mobile', 2, 3], ['mobile', 4, 3], ['mobile', 5, 1], ['desktop', 5, 1]]) {
    const { parent, anchor, wind } = await stage(quality, { seed: 1 }), where = `${count} ${quality} gusts of size ${size}`;
    const cues = Array.from({ length: count }, (_, i) => cue(anchor, 'gust', { density: 1, grit: 1, size, duration: 1.6 }, .12 * i));
    try {
      let before = [], most = 0;
      for (let frame = 0; frame <= (1.6 + .12 * count) * 60; frame++) {
        wind.draw(cues, frame / 60);
        const after = follow(parent), { particles, debris } = wind.stats();
        assertSteady(before, after, `${where}, frame ${frame}`);
        assert.ok(particles <= .45 * QUALITY[quality].particles && debris <= QUALITY[quality].debris, where);
        most = Math.max(most, debris);
        before = after;
      }
      assert.ok(most > 0, where);
    } finally { wind.dispose(); }
  }
});

test('big pieces keep their size while destruction throws its rocks, at a shared contact and in mid-wind', () => {
  const gale = PRESETS['gale-dance'];
  const wreck = { duration: 3, cues: [{ id: 'wind', at: 0, anchor: 'ground', vfx: { wind: { look: 'gust', size: 3, duration: 2 } } },
    { id: 'break', at: .6, anchor: 'ground', vfx: { destruction: { duration: 1.2 } } }] };
  for (const [preset, quality, seed] of [[gale, 'mobile', 76], [gale, 'mobile', 2], [gale, 'desktop', 76], [wreck, 'mobile', 3], [wreck, 'desktop', 3]]) {
    const parent = new THREE.Group(), weapon = new THREE.Group(), ground = new THREE.Group();
    parent.add(weapon, ground);
    const skill = createWeaponSkill(THREE, { parent, weapon, anchors: { ground }, preset, quality, seed });
    try {
      let before = [];
      for (let frame = 0; frame <= preset.duration * 60; frame++) {
        skill.seek(Math.min(frame / 60, preset.duration), 0);
        const after = follow(parent);
        assertSteady(before, after, `${preset === gale ? 'Gale Dance' : 'mid-wind'} ${quality} seed ${seed} at ${(frame / 60).toFixed(3)} s`);
        assert.ok(skill.stats().debris <= QUALITY[quality].debris);
        before = after;
      }
    } finally { skill.dispose(); }
  }
});

test('wind leaves destruction at least the rocks it can throw in every tier', async () => {
  const { createDestruction } = await import('../runtime/vfx/destruction.mjs');
  for (const quality of Object.keys(QUALITY)) {
    const parent = new THREE.Group(), anchor = new THREE.Group(), rubble = createDestruction(THREE, parent, { quality, seed: 3 });
    const { parent: air, wind, anchor: ground } = await stage(quality);
    const cues = [{ at: 0, anchor, vfx: { destruction: { pieces: 140, duration: 2 }, wind: { look: 'gust', size: 3, density: 1, grit: 1, duration: 2 } } }];
    try {
      let rocks = 0, chips = 0;
      for (let t = .05; t < 2; t += .05) {
        rubble.draw(cues, t); rocks = Math.max(rocks, rubble.stats().debris);
        wind.draw([{ ...cues[0], anchor: ground }], t); chips = Math.max(chips, wind.stats().debris);
      }
      assert.ok(rocks > 0 && chips > 0 && rocks + chips <= QUALITY[quality].debris, `${quality}: ${rocks} rocks and ${chips} chips`);
      assert.ok(air.children.length > 1);
    } finally { rubble.dispose(); wind.dispose(); }
  }
});

test('wind keeps to the debris that is left, whatever took the rest', async () => {
  const { anchor, wind } = await stage('mobile');
  try {
    for (const debris of [30, 9, 2, 0]) {
      wind.draw([cue(anchor, 'gust', { density: 1, grit: 1, size: 3 }), cue(anchor, 'whirl', { density: 1, grit: 1, size: 3 }, .1)], .4, { particles: 2000, debris });
      const used = wind.stats().debris;
      assert.ok(used <= debris && (used > 0 || debris < 3), `${used} of ${debris}`);
    }
  } finally { wind.dispose(); }
});

test('only the winds that are drawn share the room', async () => {
  const { anchor, wind } = await stage('mobile');
  const at = count => { wind.draw(Array.from({ length: count }, () => cue(anchor, 'gust', { density: 1, grit: 1, duration: 1.6 })), .37); return wind.stats(); };
  try {
    const four = at(4), many = at(33);
    assert.ok(four.particles > 700, `${four.particles}`);
    assert.ok(Math.abs(many.particles - four.particles) < 30 && many.drawCalls === four.drawCalls, JSON.stringify([four, many]));
  } finally { wind.dispose(); }
});

test('a gust opens in the middle on desktop after contact and keeps its billows at the sides', async () => {
  const dust = async (quality, t) => {
    const { parent, anchor, wind } = await stage(quality, { seed: 76 });
    try {
      wind.draw([cue(anchor, 'gust', { density: 1, duration: 1.6, radius: 5 })], t);
      const rows = pieces(parent).filter(({ kind }) => kind === 'dust'), reach = Math.max(...rows.map(({ x }) => Math.abs(x)));
      const strength = part => mean(rows.filter(({ x }) => part(Math.abs(x) / reach)), ({ alpha }) => alpha);
      return strength(x => x < .15) / strength(x => x > .6);
    } finally { wind.dispose(); }
  };
  assert.ok(await dust('desktop', .1) > .7, 'the contact is whole');
  assert.ok(await dust('desktop', .7) < .45, 'then the middle is thin');
  assert.ok(await dust('mobile', .7) > .7, 'the smaller mobile dust stays');
});

test('every wind geometry has a fixed sort center before its first frame', async () => {
  const { parent, anchor, wind } = await stage('mobile');
  const spheres = () => {
    const all = [];
    parent.traverse(({ geometry }) => { if (geometry) all.push(geometry.boundingSphere); });
    return all;
  };
  try {
    const first = spheres();
    assert.equal(first.length, 8);
    for (const sphere of first) assert.deepEqual([...sphere.center, sphere.radius], [0, 0, 0, Infinity]);
    wind.draw([cue(anchor, 'blade'), cue(anchor, 'gust')], .4);
    assert.ok(spheres().every((sphere, i) => sphere === first[i]));
  } finally { wind.dispose(); }
});

// GLSL ES leaves smoothstep undefined unless its first edge is the lower one, and pow undefined for a negative base.
// Edges are compared for many values of the names in them; a base has to be nonnegative by its own form.
function undefinedMath(source) {
  const found = [], text = source.replace(/\/\/.*/g, '');
  for (const { 0: call, 1: name, index } of text.matchAll(/\b(smoothstep|pow)\(/g)) {
    const args = [''];
    let depth = 1, i = index + call.length;
    for (; depth; i++) {
      const c = text[i];
      depth += c === '(' ? 1 : c === ')' ? -1 : 0;
      if (c === ',' && depth === 1) args.push(''); else if (depth) args[args.length - 1] += c;
    }
    const [a, b] = args.map(arg => arg.trim());
    if (name === 'pow') {
      const known = /^(?:max\(0\.,|abs\(|noise\(|[\d.]+$)/;
      const made = new RegExp(`float (?:[^;]*, )?${a.replace(/\W/g, '\\$&')} = ([^;]*);`).exec(text)?.[1];
      if (!known.test(a) && !(made && known.test(made))) found.push(text.slice(index, i));
      continue;
    }
    const names = [...new Set(`${a} ${b}`.match(/(?<![\w.])[a-z]\w*/gi) ?? [])].filter(word => word !== 'max' && word !== 'min');
    const edges = new Function('max', 'min', ...names, `return [${a}, ${b}];`);
    for (let k = 0; k < 40; k++) {
      const [low, high] = edges(Math.max, Math.min, ...names.map((_, n) => (k * (.618 + .137 * n)) % 1));
      if (!(low < high)) { found.push(text.slice(index, i)); break; }
    }
  }
  return found;
}

test('no wind shader reverses the edges of smoothstep or raises a possibly negative number to a power', async () => {
  for (const bad of ['float far = smoothstep(.12,-.30,wall);', 'smoothstep(edge+.2, edge, x)', 'float lip = exp(-46.*pow(x-edge,2.));',
    'pow(1.-abs(wall), 2.)', 'float grain = x; float y = pow(grain, 3.);']) assert.equal(undefinedMath(bad).length, 1, bad);
  const { parent, wind } = await stage('desktop');
  try {
    let checked = 0;
    parent.traverse(({ material }) => {
      if (!material) return;
      for (const source of [material.vertexShader, material.fragmentShader]) {
        assert.deepEqual(undefinedMath(source), []);
        checked += (source.match(/\b(?:smoothstep|pow)\(/g) ?? []).length;
      }
    });
    assert.ok(checked > 60, `${checked} calls`);
  } finally { wind.dispose(); }
});
