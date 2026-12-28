import assert from 'node:assert/strict';
import { test } from 'node:test';
import * as THREE from 'three';
import { createWeaponSkill, PRESETS, createEnergy, createDestruction, createWeaponTrail, createSpirit } from '../runtime/vfx/index.mjs';
import { HORIZON } from '../runtime/vfx/energy.mjs';
import { createPoseSampler, IMPACT, ULTIMATE_BEATS } from '../docs/examples/weapon-ultimate.mjs';

const HEAD = [1.37, .65, .58], GRIP_Y = [-3.12, -.64];
const at = (preset, t) => {
  const position = new THREE.Vector3(), quaternion = new THREE.Quaternion();
  createPoseSampler(THREE).pose(preset, t, position, quaternion);
  return { position, quaternion, point: (x, y, z) => new THREE.Vector3(x, y, z).applyQuaternion(quaternion).add(position) };
};

for (const preset of ['void-collapse', 'soul-reaper', 'phoenix-rebirth']) {
  test(`${preset}: the striking face is on the burst centre at contact, and never sinks through the floor before it`, () => {
    const hit = ULTIMATE_BEATS[preset].contact, pose = at(preset, hit);
    const faces = [-1, 1].map(side => pose.point(side * 1.34, 0, 0));
    const face = faces.sort((a, b) => a.y - b.y)[0];
    assert.ok(Math.hypot(face.x - IMPACT[0], face.z - IMPACT[2]) < .12, `off centre: ${face.toArray()}`);
    assert.ok(face.y > -.2 && face.y < .06, `hovering or buried: ${face.y}`);
    for (let t = 0; t < hit - .02; t += 1 / 60) {
      const p = at(preset, t);
      for (const x of [-1.34, 1.34]) for (const y of [-.6, .6]) assert.ok(p.point(x, y, 0).y > -.05, `${t}: head under the floor`);
    }
  });
}

// Skill with the real example anchors, without a renderer.
function skillFor(preset, quality = 'desktop') {
  const parent = new THREE.Group(), weapon = new THREE.Group();
  const model = new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshStandardMaterial());
  parent.add(weapon, model);
  const sampler = createPoseSampler(THREE), anchors = sampler.anchors(weapon);
  parent.add(...sampler.mounts);
  const skill = createWeaponSkill(THREE, { parent, weapon, preset, quality, spiritModel: model, seed: 76,
    anchors: { ...anchors, samplePose: t => { sampler.pose(preset, t, weapon.position, weapon.quaternion); sampler.placeMounts(preset, t); },
      sampleBlade: (t, a, b) => sampler.blade(preset, t, a, b) } });
  return { skill, parent, weapon };
}

test('void-collapse: the hole is a sphere that never touches the hammer or the floor', () => {
  const { skill, parent, weapon } = skillFor('void-collapse');
  let seen = 0;
  const local = new THREE.Vector3(), center = new THREE.Vector3(), scale = new THREE.Vector3();
  for (let t = .1; t < 1.96; t += 1 / 60) {
    skill.seek(t, 0);
    const lens = parent.getObjectByName('Event horizon');
    if (!lens?.visible || !lens.parent.visible || lens.material.uniforms.opacity.value < .05) continue;
    seen++;
    parent.updateMatrixWorld(true);
    lens.getWorldPosition(center); lens.getWorldScale(scale);
    const radius = scale.x * HORIZON;
    assert.ok(center.y > radius * .98, `${t.toFixed(2)}: cut by the floor`);
    local.copy(center).sub(weapon.position).applyQuaternion(weapon.quaternion.clone().invert());
    const gap = (x, y, z) => Math.hypot(x, y, z);
    const head = gap(...['x', 'y', 'z'].map((k, i) => Math.max(0, Math.abs(local[k]) - HEAD[i])));
    const grip = gap(Math.max(0, Math.abs(local.x) - .24), Math.max(0, GRIP_Y[0] - local.y, local.y - GRIP_Y[1]), Math.max(0, Math.abs(local.z) - .24));
    assert.ok(Math.min(head, grip) > radius * 1.05, `${t.toFixed(2)}: hammer is ${Math.min(head, grip)} from a hole of radius ${radius}`);
  }
  assert.ok(seen > 60);
  skill.dispose();
});

test('energy vortex: streaks are smooth curves that thin out toward the core', () => {
  for (const quality of ['mobile', 'desktop', 'cinematic']) {
    const parent = new THREE.Group(), anchor = new THREE.Object3D();
    parent.add(anchor);
    const fx = createEnergy(THREE, parent, { quality });
    fx.draw([{ at: 0, anchor, vfx: { energy: { duration: 1, shape: 'vortex' } } }], .4);
    const { geometry } = parent.children[1].children[0];
    const { position, ribbon } = geometry.attributes, index = geometry.index.array;
    let start = -1, last = -1, line = [];
    const lines = [];
    for (let i = 0; i < index.length; i += 6) {
      if (index[i] !== last) { start = index[i]; lines.push(line = [start]); }
      line.push(last = index[i + 2]);
    }
    const p = i => new THREE.Vector3().fromBufferAttribute(position, i), radius = i => Math.hypot(position.getX(i), position.getZ(i));
    for (const line of lines) {
      let worst = 0;
      for (let i = 2; i < line.length; i++) {
        worst = Math.max(worst, p(line[i]).sub(p(line[i-1])).angleTo(p(line[i-1]).sub(p(line[i-2]))) * 180 / Math.PI);
      }
      assert.ok(worst < 9, `${quality}: ${worst} degree corner`);
      const inner = line.reduce((a, b) => radius(b) < radius(a) ? b : a);
      const widest = Math.max(...line.map(i => ribbon.getY(i)));
      assert.ok(ribbon.getY(inner) < widest * .3, `${quality}: streak does not thin out at the core`);
    }
    fx.dispose();
  }
});

function litRows(mesh) {
  const { position } = mesh.geometry.attributes, rows = mesh.geometry.drawRange.count / 6 + 1;
  return Array.from({ length: rows }, (_, i) => {
    const a = new THREE.Vector3().fromBufferAttribute(position, i*2), b = new THREE.Vector3().fromBufferAttribute(position, i*2 + 1);
    return { width: a.distanceTo(b), middle: a.lerp(b, .5) };
  });
}

test('soul-reaper: each slash is a crescent with two tapered ends whose tip rides on the striking face', () => {
  const { skill, parent, weapon } = skillFor('soul-reaper');
  for (const [t, side] of [[.80, -1], [1.17, 1], [1.76, -1]]) {
    skill.seek(t, 0);
    const trails = [];
    parent.traverseVisible(o => { if (o.isMesh && o.geometry.attributes.heat && o.geometry.attributes.uv && o.geometry.drawRange.count) trails.push(o); });
    const rows = litRows(trails.at(-1)), widest = Math.max(...rows.map(row => row.width));
    assert.ok(widest > .5, `${t}: too thin to read, ${widest}`);
    assert.ok(rows[0].width < widest * .12, `${t}: hard-cut leading edge`);
    assert.ok(rows.at(-1).width < widest * .12, `${t}: hard-cut tail`);
    const tip = rows[0].middle.clone().sub(weapon.position).applyQuaternion(weapon.quaternion.clone().invert());
    assert.ok(Math.abs(tip.x - side * 1.33) < .25 && Math.abs(tip.y) < 1 && Math.abs(tip.z) < .7, `${t}: arc floats apart, ${tip.toArray()}`);
  }
  skill.dispose();
});

test('soul-reaper: three slashes, each stronger than the last', () => {
  const cuts = PRESETS['soul-reaper'].cues.filter(cue => /^slash-/.test(cue.id)).map(cue => cue.vfx['weapon-trail']);
  assert.equal(cuts.length, 3);
  const power = cuts.map(cut => cut.opacity * cut.glow * cut.width);
  assert.ok(power[0] > .4 && power[1] > power[0] * 1.2 && power[2] > power[1] * 1.6, String(power));
});

test('weapon-trail: taper is opt-in', () => {
  const parent = new THREE.Group(), fx = createWeaponTrail(THREE, parent);
  const blade = (t, a, b) => { a.set(t * 9, 0, 0); b.set(t * 9, 1, 0); };
  const rows = taper => {
    fx.draw([{ at: 0, sampleBlade: blade, vfx: { 'weapon-trail': { ...(taper === undefined ? {} : { taper }) } } }], .2);
    return litRows(parent.children.find(o => o.visible));
  };
  const plain = rows(), pointed = rows(1);
  assert.ok(plain[0].width > .5);
  assert.ok(pointed[0].width < .02 && pointed.at(-1).width < .02);
  fx.dispose();
});

test('phoenix-rebirth: the fire builds from kindling to the bird without a gap', () => {
  const { skill, parent } = skillFor('phoenix-rebirth');
  const strength = t => {
    skill.seek(t, 0);
    let sum = 0;
    parent.traverseVisible(o => { const u = o.material?.uniforms; if (u?.gain && u?.turbulence) sum += u.gain.value * o.scale.x * o.scale.y; });
    return sum;
  };
  const samples = Array.from({ length: 44 }, (_, i) => strength(.55 + i / 50));
  let peak = 0;
  for (const [i, value] of samples.entries()) {
    peak = Math.max(peak, value);
    assert.ok(value > .25 && value > .8 * peak, `fire dies at ${(.55 + i/50).toFixed(2)}: ${value} after ${peak}`);
  }
  assert.ok(samples.at(-1) > samples[8] * 1.6);
  skill.dispose();
});

test('phoenix-rebirth: the frame held at contact already shows fire breaking out at the strike point', () => {
  for (const quality of ['mobile', 'desktop', 'cinematic']) {
    const { skill, parent } = skillFor('phoenix-rebirth', quality);
    const fires = t => {
      skill.seek(t, 0);
      const found = { burst: [], plume: [] };
      parent.traverseVisible(o => { const u = o.material?.uniforms; if (u?.gain && u?.turbulence) found[u.burst.value ? 'burst' : 'plume'].push(u.gain.value); });
      return found;
    };
    const contact = ULTIMATE_BEATS['phoenix-rebirth'].contact, { burst, plume } = fires(contact);
    assert.equal(burst.length, 1, `${quality}: no burst in the held frame`);
    assert.ok(burst[0] > .5, `${quality}: the burst is still faint at contact: ${burst[0]}`);
    assert.ok(Math.max(...plume) > .5, `${quality}: the burst must not replace the column`);
    assert.equal(fires(contact - 1/30).burst.length, 0, `${quality}: the burst gives the strike away two frames early`);
    skill.dispose();
  }
});

test('phoenix-rebirth: the last second still carries embers', () => {
  const { skill } = skillFor('phoenix-rebirth', 'mobile');
  for (const t of [3.3, 3.7, 4.1]) { skill.seek(t, 0); assert.ok(skill.stats().particles > 12, `${t}: ${skill.stats().particles}`); }
  skill.dispose();
});

test('spirit flame: the release throws streaks along their own motion instead of round puffs', () => {
  const parent = new THREE.Group(), model = new THREE.Mesh(new THREE.BoxGeometry(), new THREE.MeshStandardMaterial());
  parent.add(model);
  const fx = createSpirit(THREE, parent, { model, quality: 'mobile' });
  const cloud = () => parent.children.find(o => o.geometry?.isInstancedBufferGeometry).geometry.attributes;
  const draw = (flame, t) => fx.draw([{ at: 0, vfx: { spirit: { duration: 2, release: .4, flame } } }], t);
  draw(true, 1.6);
  const { streak, center } = cloud(), before = center.array.slice(), v = streak.array.slice();
  draw(true, 1.6 + 1/240);
  let aligned = 0, moving = 0;
  for (let i = 0; i < center.count; i++) {
    const d = [0, 1, 2].map(k => cloud().center.array[i*3 + k] - before[i*3 + k]), s = [0, 1, 2].map(k => v[i*streak.itemSize + k]);
    const speed = Math.hypot(...s);
    if (speed < .5) continue;
    moving++;
    if (d.reduce((sum, x, k) => sum + x*s[k], 0) > .9 * speed * Math.hypot(...d)) aligned++;
  }
  assert.ok(moving > 100, `${moving} embers move`);
  assert.ok(aligned > moving * .9, `${aligned}/${moving} streaks follow their motion`);
  draw(false, 1.6);
  assert.ok(cloud().streak.array.every(x => x === 0), 'other spirits keep their look');
  fx.dispose();
});

test('destruction freeze: ice grows as pointed crystals rooted in the floor', () => {
  const parent = new THREE.Group(), anchor = new THREE.Object3D();
  parent.add(anchor);
  const fx = createDestruction(THREE, parent);
  const cue = motion => [{ at: 0, anchor, vfx: { destruction: { motion, duration: 1.2, pieces: 27 } } }];
  const rocks = () => { const list = []; parent.traverseVisible(o => { if (o.isInstancedMesh && o.count) list.push(o); }); return list; };
  fx.draw(cue('freeze'), .9);
  const m = new THREE.Matrix4(), v = new THREE.Vector3();
  for (const mesh of rocks()) {
    const { position } = mesh.geometry.attributes;
    let top = -Infinity, low = Infinity;
    for (let i = 0; i < position.count; i++) { top = Math.max(top, position.getY(i)); low = Math.min(low, position.getY(i)); }
    const span = y => { let r = 0; for (let i = 0; i < position.count; i++) if (Math.abs(position.getY(i) - y) < 1e-6) r = Math.max(r, Math.hypot(position.getX(i), position.getZ(i))); return r; };
    assert.ok(span(top) < .25 * Math.max(.4, span(low)), 'flat top');
    for (let i = 0; i < mesh.count; i++) {
      mesh.getMatrixAt(i, m);
      let floor = Infinity;
      for (let k = 0; k < position.count; k++) floor = Math.min(floor, v.fromBufferAttribute(position, k).applyMatrix4(m).y);
      assert.ok(floor < 0 && floor > -.6, `crystal ${i} base at ${floor}`);
    }
  }
  const ice = rocks()[0].geometry;
  fx.draw(cue('shatter'), .2);
  assert.notEqual(rocks()[0].geometry, ice, 'the shatter keeps its own stones');
  fx.dispose();
});
