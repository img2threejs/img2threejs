import assert from 'node:assert/strict';
import { test } from 'node:test';

const ids = ['lightning', 'fire', 'smoke', 'weapon-trail', 'shockwave', 'destruction',
  'energy', 'particles', 'atmosphere', 'spirit', 'camera-fx', 'sound', 'wind'];
const names = ['thunder-judgment', 'soul-reaper', 'phoenix-rebirth', 'frost-shatter', 'void-collapse', 'solar-eruption', 'gale-dance'];

async function fixture() {
  const { createWeaponSkill } = await import('../runtime/vfx/weapon-skill.mjs');
  const { META, PRESETS } = await import('../runtime/vfx/index.mjs');
  const created = [], drawn = [], triggered = [];
  const weapon = {}, camera = { x: 7 }, ground = {};
  let pose;
  const audio = {};
  const anchors = { ground, samplePose: at => { pose = at; }, sampleBlade() {} };
  const modules = Object.fromEntries(ids.map(id => {
    function create(THREE, parent, options) {
      assert.equal(options.weapon, weapon);
      assert.equal(options.camera, camera);
      const instance = { id, ...options, disposed: 0, visible: false, offset: 0, canceled: 0 };
      created.push(instance);
      return {
        draw(cues, position) {
          assert.equal(pose, position, 'pose must be evaluated before effects');
          const live = cues.find(cue => cue.vfx[id] && cue.at <= position && position < cue.at + cue.vfx[id].duration);
          instance.visible = !!live;
          if (id === 'camera-fx') {
            const next = live ? 2 : 0;
            camera.x += next - instance.offset;
            instance.offset = next;
          }
          drawn.push({ id, cues, position, quality: options.quality });
        },
        clear() { instance.visible = false; camera.x -= instance.offset; instance.offset = 0; },
        dispose() { instance.disposed++; },
        stats() { return { drawCalls: Number(instance.visible), triangles: 2 * Number(instance.visible), particles: 0, lights: 0 }; },
        trigger(cue, lateBy) { if (cue.sound) triggered.push({ cue, lateBy }); },
        cancel() { instance.canceled++; },
      };
    }
    create.META = id === 'destruction' ? { id, params: {
      ...META[id].params,
      // Custom registries can expose strength/radius ranges unlike the built-in factory.
      intensity: { type: 'number', min: 0, max: 1.1, default: 0.5 },
      radius: { type: 'number', min: 0.04, max: 6, default: 1 },
    } } : META[id];
    return [id, create];
  }));
  const make = options => createWeaponSkill({}, { parent: {}, weapon, camera, anchors, modules, audio, ...options });
  return { make, PRESETS, created, drawn, triggered, weapon, camera, ground, modules, anchors };
}

function sample(drawn, id = 'lightning') {
  return drawn.findLast(draw => draw.id === id);
}

test('play, pause, seek, resume, natural replay and stop use one action timeline', async () => {
  const { make, drawn, created, triggered } = await fixture();
  const skill = make();
  skill.play(10);
  assert.equal(sample(drawn).position, 0);
  assert.equal(skill.advance(11), 1);
  skill.pause(11.25);
  const paused = sample(drawn);
  assert.equal(paused.position, 1.25);
  assert.equal(skill.advance(30), 1.25);
  assert.equal(sample(drawn), paused);
  assert.deepEqual(triggered.map(({ cue }) => cue.id), ['engraving-charge']);
  skill.seek(1.6, 31);
  assert.equal(sample(drawn).position, 1.6);
  assert.deepEqual(triggered.map(({ cue }) => cue.id), ['engraving-charge']);
  skill.play(40);
  assert.equal(sample(drawn).position, 1.6);
  assert.ok(Math.abs(skill.advance(40.25) - 1.85) < 1e-12);
  skill.advance(60);
  assert.equal(skill.stats().drawCalls, 0);
  skill.play(61);
  assert.equal(sample(drawn).position, 0);
  skill.stop();
  assert.equal(skill.stats().position, 0);
  assert.equal(skill.stats().drawCalls, 0);
  assert.ok(created.find(entry => entry.id === 'sound').canceled > 0);
  skill.play(0);
  assert.equal(sample(drawn).position, 0);
  skill.dispose();
});

test('contact audio fires once, hit-stop has exact boundaries, and pause preserves remaining hold', async () => {
  const { make, PRESETS, drawn, triggered, ground } = await fixture();
  const { at, hitStop } = PRESETS['thunder-judgment'].cues.find(cue => cue.id === 'contact');
  const skill = make();
  const impacts = () => triggered.filter(({ cue }) => cue.id === 'contact');
  skill.play(100);
  assert.ok(skill.advance(100 + at - 0.001) < at);
  assert.deepEqual(triggered.map(({ cue }) => cue.id), ['engraving-charge', 'fall']);
  assert.equal(impacts().length, 0);
  assert.equal(skill.advance(100 + at), at);
  assert.equal(impacts().length, 1);
  assert.equal(impacts()[0].cue.at, at);
  assert.equal(impacts()[0].lateBy, 0);
  assert.equal(impacts()[0].cue.anchor, ground);
  skill.pause(100 + at + hitStop / 2);
  assert.equal(sample(drawn).position, at);
  skill.play(200);
  assert.equal(skill.advance(200 + hitStop / 2), at);
  assert.equal(impacts().length, 1);
  assert.ok(skill.advance(200 + hitStop / 2 + 0.001) > at);
  skill.seek(at, 300);
  assert.equal(skill.advance(300 + hitStop), at);
  assert.equal(impacts().length, 1);
  skill.stop();
  skill.play(500);
  assert.equal(skill.advance(500 + at + hitStop + 0.05), at + 0.05);
  assert.equal(impacts().length, 2);
  assert.ok(Math.abs(impacts()[1].lateBy - (hitStop + 0.05)) < 1e-12);
  skill.dispose();
});

test('intensity scales strength and square-root radius, clamps META bounds, and respects cue overrides', async () => {
  const { make, drawn } = await fixture();
  const skill = make({ intensity: 100, effects: { lightning: false, contact: { destruction: { intensity: 0.4, radius: 3 } } } });
  skill.seek(1.5, 0);
  const { cues } = sample(drawn, 'destruction');
  const first = cues.find(cue => cue.id === 'contact').vfx;
  assert.equal(first.destruction.intensity, 1.1);
  assert.equal(first.destruction.radius, 6);
  assert.equal(first.lightning, undefined);
  skill.dispose();
  const quiet = make({ intensity: 0 });
  quiet.seek(1.5, 0);
  const params = sample(drawn, 'destruction').cues.find(cue => cue.id === 'contact').vfx.destruction;
  assert.equal(params.intensity, 0);
  assert.equal(params.radius, 0.04);
  quiet.dispose();
});

test('adaptive quality sheds only after slow frames without restarting motion or sound', async () => {
  const { make, drawn, created, triggered } = await fixture();
  const skill = make({ quality: 'adaptive', qualityHint: 'cinematic' });
  assert.equal(skill.stats().quality, 'cinematic');
  skill.play(0);
  for (const [now, dt] of [[0.2, 0.03], [0.4, 0.01], [0.6, 0.03], [0.8, 0.01]]) skill.advance(now, dt);
  assert.equal(skill.stats().quality, 'cinematic');
  skill.advance(1.5, 0.03);
  assert.deepEqual(triggered.map(({ cue }) => cue.id), ['engraving-charge', 'fall', 'contact']);
  for (const now of [1.55, 1.6, 1.65]) skill.advance(now, 0.03);
  assert.equal(skill.stats().quality, 'desktop');
  assert.equal(sample(drawn).quality, 'desktop');
  assert.ok(sample(drawn).position >= 1.5);
  for (const now of [1.7, 1.75, 1.8, 1.85]) skill.advance(now, 0.03);
  assert.equal(skill.stats().quality, 'mobile');
  assert.ok(sample(drawn).position > 1.5);
  assert.deepEqual(triggered.map(({ cue }) => cue.id), ['engraving-charge', 'fall', 'contact']);
  assert.equal(created.filter(entry => entry.id === 'sound').length, 1);
  skill.dispose();
  assert.ok(created.every(entry => entry.disposed === 1));
});

test('a missing module names the module and fails before acquiring any effects', async () => {
  const { make, modules, created } = await fixture();
  delete modules.lightning;
  assert.throws(() => make(), /missing.*lightning/i);
  assert.equal(created.length, 0);
});

test('seven presets validate against META and their authored story beats are distinct', async () => {
  const { make, PRESETS, drawn, created, ground } = await fixture();
  assert.deepEqual(Object.keys(PRESETS).sort(), [...names].sort());
  const rhythms = new Set();
  for (const name of names) {
    drawn.length = created.length = 0;
    const skill = make({ preset: name });
    skill.play(0);
    const { cues } = drawn[0];
    rhythms.add(cues.map(cue => cue.at).join(','));
    assert.deepEqual(created.map(entry => entry.id).sort(), [...new Set(cues.flatMap(cue => Object.keys(cue.vfx)))].sort());
    assert.ok(cues.every(cue => cue.at >= 0 && cue.at < skill.duration));
    skill.dispose();
  }
  assert.equal(rhythms.size, 7);
  const thunder = PRESETS['thunder-judgment'].cues;
  const contact = thunder.find(cue => cue.id === 'contact');
  assert.deepEqual(thunder.map(cue => Math.round((cue.at - contact.at) * 1000)), [-1500, -1500, -800, -260, 0, 50, 150, 500, 1500, 3000]);
  const soul = PRESETS['soul-reaper'].cues.filter(cue => /^slash-[123]$/.test(cue.id));
  assert.equal(soul.length, 3);
  for (const key of ['opacity', 'width', 'duration']) {
    assert.ok(soul[2].vfx['weapon-trail'][key] > 1.6 * Math.max(...soul.slice(0, 2).map(cue => cue.vfx['weapon-trail'][key])));
  }
  const skill = make();
  skill.seek(1.5, 0);
  const cues = sample(drawn).cues;
  assert.equal(cues.find(cue => cue.id === 'contact').anchor, ground);
  assert.equal(typeof cues.find(cue => cue.id === 'fall').sampleBlade, 'function');
  skill.dispose();
});

test('a module that reports no debris is not charged with the debris of the one before it', async () => {
  const { make, modules, PRESETS } = await fixture();
  const report = (id, stats) => {
    const base = modules[id], create = (...args) => ({ ...base(...args), stats });
    create.META = base.META;
    return [id, create];
  };
  const quiet = (out = {}) => Object.assign(out, { drawCalls: 1, triangles: 2, particles: 30, lights: 0 });
  const skill = make({ quality: 'mobile', preset: PRESETS['thunder-judgment'], modules: { ...modules, ...Object.fromEntries([
    report('destruction', (out = {}) => Object.assign(quiet(out), { debris: 20 })),
    report('shockwave', quiet), report('particles', quiet), report('smoke', quiet),
  ]) } });
  skill.seek(1.6, 0);
  const { particles, debris } = skill.stats();
  assert.deepEqual([particles, debris], [120, 20], 'all four layers stay');
  skill.dispose();
});

test('an adapter written for 2.6.0 is called as before; only one that asks gets the budget and a reused stats object', async () => {
  const { make, modules, PRESETS } = await fixture();
  const calls = {}, seen = [];
  const adapter = (id, extra) => {
    const base = modules[id], create = (...args) => ({ ...base(...args), ...extra(calls[id] = []) });
    create.META = base.META;
    return [id, create];
  };
  const own = (debris, log) => ({
    draw(...args) { log.push(args.length); },
    stats(out = {}) { log.push(arguments.length); return Object.freeze(Object.assign(out, { drawCalls: 1, triangles: 2, particles: 25, lights: 0, debris })); },
  });
  const skill = make({ quality: 'mobile', preset: PRESETS['thunder-judgment'], modules: { ...modules, ...Object.fromEntries([
    adapter('destruction', log => own(20, log)), adapter('smoke', log => own(3, log)),
    adapter('shockwave', log => ({ budgeted: true,
      draw(cues, position, remaining) { log.push(arguments.length); seen.push({ ...remaining }); },
      stats(out) { log.push(out); return Object.assign(out, { drawCalls: 1, triangles: 2, particles: 30, lights: 0 }); } })),
    adapter('particles', log => own(0, log)),
  ]) } });
  skill.seek(1.6, 0); skill.seek(1.7, 0);
  for (const id of ['destruction', 'particles', 'smoke']) assert.deepEqual(calls[id], [2, 0, 2, 0], `${id}: draw(timeline, t) and stats()`);
  const [first, out, , again] = calls.shockwave;
  assert.equal(first, 3);
  assert.equal(out, again, 'the same object every frame');
  assert.deepEqual(seen, [{ particles: 1975, debris: 10 }, { particles: 1975, debris: 10 }]);
  const { particles, debris } = skill.stats();
  assert.deepEqual([particles, debris], [105, 23]);
  skill.dispose();
  // Two that ask share one stats object; the second reports no debris and must not inherit the first one's.
  const shared = debris => () => ({ budgeted: true, stats: out => Object.assign(out, { drawCalls: 1, triangles: 2, particles: 30, lights: 0 }, debris && { debris }) });
  const pair = make({ quality: 'mobile', preset: PRESETS['thunder-judgment'], modules: { ...modules,
    ...Object.fromEntries([adapter('destruction', shared(20)), adapter('smoke', shared(0))]) } });
  pair.seek(1.6, 0);
  assert.deepEqual([pair.stats().particles, pair.stats().debris], [60, 20], 'both stay');
  pair.dispose();
});

test('only `budgeted: true` asks for the budget, and it is read once for both calls', async () => {
  const { make, modules, PRESETS } = await fixture();
  const adapt = markers => ({ ...modules, ...Object.fromEntries(Object.entries(markers).map(([id, extend]) => {
    const base = modules[id], create = (...args) => extend(base(...args));
    create.META = base.META;
    return [id, create];
  })) });
  const figures = { drawCalls: 1, triangles: 2, particles: 25, lights: 0, debris: 5 };
  // A 2.6.0 adapter may carry a field of that name for its own use and return a frozen object.
  for (const budgeted of ['legacy', {}, 'true', 1]) {
    const calls = [], own = instance => ({ ...instance, budgeted,
      draw(...args) { calls.push(args.length); }, stats(...args) { calls.push(args.length); return Object.freeze({ ...figures }); } });
    const skill = make({ quality: 'mobile', preset: PRESETS['thunder-judgment'], modules: adapt({ destruction: own, smoke: own }) });
    skill.seek(1.6, 0); skill.seek(1.7, 0);
    assert.deepEqual(calls, [2, 0, 2, 0, 2, 0, 2, 0], `budgeted: ${JSON.stringify(budgeted)}`);
    assert.deepEqual([skill.stats().particles, skill.stats().debris], [50, 10]);
    skill.dispose();
  }
  let reads = 0;
  const calls = [], skill = make({ quality: 'mobile', preset: PRESETS['thunder-judgment'], modules: adapt({ destruction: instance =>
    Object.defineProperty({ ...instance, draw(...args) { calls.push(args.length); },
      stats(...args) { calls.push(args.length); return Object.assign(args[0] ?? {}, figures); } },
    'budgeted', { get: () => reads++ % 2 === 0 }) }) }); // true for one draw, false for the next
  skill.seek(1.6, 0); skill.seek(1.7, 0);
  assert.deepEqual([reads, calls], [2, [3, 1, 2, 0]]);
  skill.dispose();
});

test('camera remains additive and restores on seek out, stop and idempotent dispose', async () => {
  const { make, camera, created, drawn } = await fixture();
  const skill = make();
  skill.seek(1.5, 0);
  assert.equal(camera.x, 9);
  camera.x += 5; // a separate host camera move while the effect is active
  skill.seek(1.5, 1);
  assert.equal(camera.x, 14);
  skill.seek(0, 2);
  assert.equal(camera.x, 12);
  skill.seek(1.5, 3);
  skill.stop();
  assert.equal(camera.x, 12);
  skill.seek(1.5, 4);
  skill.dispose();
  skill.dispose();
  assert.equal(camera.x, 12);
  assert.ok(created.every(entry => entry.disposed === 1));
  const count = drawn.length;
  skill.play(5);
  skill.advance(6);
  assert.equal(drawn.length, count);
});

test('without sound authorization the silent visual works without a Sound adapter', async () => {
  const { make, modules, created, triggered, drawn } = await fixture();
  delete modules.sound;
  const skill = make({ audio: undefined });
  skill.play(0);
  skill.advance(1.5);
  assert.ok(sample(drawn).cues.find(cue => cue.id === 'contact').vfx.lightning);
  assert.equal(created.some(entry => entry.id === 'sound'), false);
  assert.equal(triggered.length, 0);
  skill.dispose();
});
