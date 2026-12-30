import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';
import { after, before, test } from 'node:test';
import { pathToFileURL } from 'node:url';

const evidence = process.env.IMG2_VFX_MOTION_EVIDENCE;
const baseline = process.env.IMG2_VFX_MOTION_BASELINE;
const build = dirname(createRequire(import.meta.url).resolve('three'));
const routes = new Map(['three.module.js', 'three.core.js'].map(file => [`/three/${file}`, join(build, file)]));
for (const path of ['runtime/scripts/action-fx.mjs', 'tests/vfx-motion-scene.mjs',
  ...['core', 'weapon-trail', 'spirit', 'camera-fx', 'sound'].map(id => `runtime/vfx/${id}.mjs`)]) {
  routes.set(`/${path}`, new URL(`../${path}`, import.meta.url));
  if (baseline && path.startsWith('runtime/vfx/')) routes.set(`/baseline/${path}`, join(baseline, path));
}
const html = `<!doctype html><html lang="en"><meta charset="utf-8"><title>VFX motion probe</title>
<style>body{margin:0;background:#121725;color:#dce7ff;font:14px system-ui} canvas{display:block}</style>
<canvas width="2" height="2"></canvas><script>document.querySelector('canvas').getContext('2d').fillRect(0,0,2,2)</script></html>`;
let server, browser, url;

before(async () => {
  server = createServer(async (req, res) => {
    if (req.url === '/') return res.writeHead(200, { 'Content-Type': 'text/html' }).end(html);
    try {
      const file = routes.get(req.url);
      if (file) {
        const body = await readFile(file);
        return res.writeHead(200, { 'Content-Type': 'text/javascript' }).end(body);
      }
    } catch (error) {
      if (error.code !== 'ENOENT') throw error;
    }
    res.writeHead(404).end();
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  url = `http://127.0.0.1:${server.address().port}`;
  const args = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'];
  if (process.env.IMG2_ACTION_CLOAK_MODULE) {
    const { launch } = await import(pathToFileURL(process.env.IMG2_ACTION_CLOAK_MODULE));
    browser = await launch({ args, stealthArgs: false });
  } else {
    const { chromium } = await import('playwright-core');
    browser = await chromium.launch({ args });
  }
  if (evidence) await mkdir(evidence, { recursive: true });
});

after(async () => {
  await browser?.close();
  if (server) await new Promise(resolve => server.close(resolve));
});

async function open(t, width, height) {
  const page = await browser.newPage({ viewport: { width, height } });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('console', message => {
    if (message.type() === 'error' && /THREE|WebGLProgram/.test(message.text())) errors.push(message.text());
  });
  t.after(async () => { await page.close(); assert.deepEqual(errors, []); });
  await page.goto(url);
  return page;
}

test('preflight captures a readable screenshot from a real browser', async t => {
  const page = await open(t, 390, 256);
  const png = await page.screenshot(evidence ? { path: join(evidence, 'preflight.png') } : {});
  assert.deepEqual([png.readUInt32BE(16), png.readUInt32BE(20)], [390, 256]);
});

for (const id of ['weapon-trail', 'spirit', 'camera-fx']) {
  test(`${id}: real GPU resources, deterministic pixels, expiry and desktop/mobile evidence`, { timeout: 45_000 }, async t => {
    const page = await open(t, 1500, 296);
    const result = await page.evaluate(async id => {
      const { showMotion } = await import('/tests/vfx-motion-scene.mjs');
      return showMotion(id, 'desktop', 300, 256);
    }, id);
    assert.equal(result.direct, result.stepped);
    assert.equal(result.direct, result.sameSeed);
    assert.notEqual(result.direct, result.otherSeed);
    assert.notEqual(result.direct, result.unmodified);
    assert.equal(result.end, result.baseline);
    assert.equal(result.clear, result.baseline);
    assert.equal(result.clearDraw, result.endDraw);
    assert.deepEqual(result.memoryAfter, result.memoryBefore);
    if (id !== 'camera-fx') {
      assert.ok(result.addedTriangles > 0 && result.loadedGeometries > result.memoryBefore.geometries);
      assert.equal(result.visibleTriangles, result.addedTriangles);
    }
    if (evidence) await page.screenshot({ path: join(evidence, `${id}-desktop.png`) });
    await page.setViewportSize({ width: 390, height: 336 });
    const mobile = await page.evaluate(id => import('/tests/vfx-motion-scene.mjs').then(({ showMotion }) => showMotion(id, 'mobile', 390, 296)), id);
    if (evidence) await page.screenshot({ path: join(evidence, `${id}-mobile.png`) });
    t.diagnostic(JSON.stringify({ ...result, mobileTrailEnergy: mobile.trailEnergy }));
    if (id === 'weapon-trail') {
      for (const track of [result.trailEnergy, mobile.trailEnergy]) {
        assert.ok(track[0].lit >= 20 && track[1].lit > track[0].lit, track);
        assert.ok(track[1].energy >= track[3].energy * 0.14, track);
        assert.ok(track[2].energy > track[1].energy && track[3].energy > track[2].energy, track);
      }
    }
  });
}

test('layered hammer contact is not the baseline', { timeout: 25_000 }, async t => {
  const page = await open(t, 800, 520);
  const result = await page.evaluate(() => import('/tests/vfx-motion-scene.mjs').then(({ layered }) => layered()));
  assert.notEqual(result.impact, result.baseline);
  assert.equal(result.audio, true);
  if (evidence) await page.screenshot({ path: join(evidence, 'layered-hammer-contact.png') });
  if (!evidence) return;
  for (const [quality, width, height] of [['desktop', 1350, 644], ['mobile', 390, 336]]) {
    await page.setViewportSize({ width, height });
    const frames = await page.evaluate(quality => import('/tests/vfx-motion-scene.mjs').then(m => m.sequence(quality)), quality);
    assert.equal(new Set(frames).size, 6);
    await page.screenshot({ path: join(evidence, `layered-sequence-${quality}.png`), fullPage: true });
    if (baseline) {
      await page.setViewportSize({ width: quality === 'mobile' ? 390 : 900, height: 336 });
      await page.evaluate(quality => import('/tests/vfx-motion-scene.mjs').then(m => m.comparisons(quality, true)), quality);
      await page.screenshot({ path: join(evidence, `before-after-${quality}.png`), fullPage: true });
    }
  }
  await page.setViewportSize({ width: 900, height: 350 });
  await page.evaluate(() => import('/tests/vfx-motion-scene.mjs').then(m => m.comparisons('desktop', false)));
  await page.screenshot({ path: join(evidence, 'slash-vs-heavy.png') });
  const curve = await page.evaluate(() => import('/tests/vfx-motion-scene.mjs').then(m => m.cameraCurve()));
  assert.ok(curve.peak.ms > 0 && curve.peak.ms <= 50 && curve.peak.delta >= 0.35);
  await page.screenshot({ path: join(evidence, 'heavy-contact-camera-curve.png') });
  await writeFile(join(evidence, 'heavy-contact-camera-curve.json'), JSON.stringify(curve, null, 2) + '\n');
});

test('OfflineAudioContext: peak, timing, layer substitution, deterministic pitch, tails and cancellation', { timeout: 35_000 }, async t => {
  const page = await open(t, 1500, 296);
  const result = await page.evaluate(async saveWavs => {
    const { createSound, PRESETS } = await import('/runtime/vfx/sound.mjs');
    const { createActionClock } = await import('/runtime/scripts/action-fx.mjs');
    const rate = 48000, seconds = 2.6;
    const rms = (data, from, to) => Math.sqrt(data.subarray(from * rate, to * rate).reduce((a, x) => a + x*x, 0) / ((to-from)*rate));
    const measure = (data, offset = 0) => {
      let peak = 0, peakAt = 0, onset = -1;
      for (let i = 0; i < data.length; i++) {
        const amplitude = Math.abs(data[i]);
        if (onset < 0 && amplitude >= 0.01) onset = i / rate;
        if (amplitude > peak) { peak = amplitude; peakAt = i / rate; }
      }
      return { peak, peakAt: peakAt + offset, onset, tail: rms(data, 0.65-offset, 1-offset),
        hash: data.reduce((hash, x) => Math.imul(hash ^ (x * 1e8 | 0), 16777619), 2166136261) >>> 0 };
    };
    async function render(seed, { mode, preset = 'heavy-impact', late = 0 } = {}) {
      const context = new OfflineAudioContext(2, rate * seconds, rate);
      const filter = context.createBiquadFilter();
      filter.type = 'highpass'; filter.frequency.value = 230;
      const destination = mode === 'phone' ? filter : context.destination;
      if (mode === 'phone') filter.connect(context.destination);
      const audio = createSound({ context, destination, seed, maxVoices: 2 });
      await audio.unlock();
      const filler = context.createBuffer(1, rate * 2, rate);
      filler.getChannelData(0).fill(9);
      const silent = context.createBuffer(1, rate / 4, rate);
      const cue = { at: 0, sound: { preset } };
      if (mode === 'transport') {
        const clock = createActionClock({ duration: 4, cues: [cue] }, { audio });
        clock.play(0);
        const suspended = context.suspend(0.14).then(() => { clock.pause(0.14); return context.resume(); });
        const rendered = await context.startRendering();
        await suspended;
        clock.dispose();
        return rendered;
      }
      if (mode === 'muted') audio.setMuted(true);
      if (mode === 'buffer' || mode === 'voices') cue.sound.buffer = filler;
      if (mode === 'voices') {
        filler.getChannelData(0).fill(0.1);
        cue.sound.gain = 1;
      }
      if (mode === 'replacement') cue.sound.buffer = { transient: silent };
      if (mode === 'panned') cue.sound.position = { x: -1, y: 0, z: -0.25 };
      audio.trigger(cue, late);
      if (mode === 'buffer' || mode === 'voices') {
        audio.trigger(cue, late);
        audio.trigger({ at: 0, sound: { buffer: filler, gain: 1, position: { x: 1, y: 0, z: 0 } } }, 0);
      }
      const rendered = await context.startRendering();
      audio.dispose();
      return rendered;
    }
    const all = {};
    let heavy;
    for (const preset of PRESETS) {
      const data = (await render(17, { preset })).getChannelData(0);
      all[preset] = measure(data);
      if (preset === 'heavy-impact') heavy = data;
    }
    const overload = await render(17, { mode: 'buffer' });
    const voices = await render(17, { mode: 'voices' });
    const panned = await render(17, { mode: 'panned' });
    const muted = await render(17, { mode: 'muted' });
    const late = await render(17, { late: 0.62 });
    const cancelled = await render(17, { mode: 'transport' });
    const phone = await render(17, { mode: 'phone' });
    const replaced = await render(17, { mode: 'replacement' });
    const canvas = document.createElement('canvas');
    document.body.replaceChildren(canvas);
    canvas.width = innerWidth;
    canvas.height = innerHeight;
    const ctx = canvas.getContext('2d');
    window.drawAudio = (moments = [0, 0.012, 0.18, 0.75, 2.35]) => {
      canvas.width = innerWidth; canvas.height = innerHeight;
      const width = canvas.width / moments.length;
      const labels = moments.length === 1 ? ['CONTACT / HEAVY IMPACT'] : ['BIRTH', 'CONTACT', 'BODY', 'TAIL', 'END'];
      for (const [i, moment] of moments.entries()) {
        const left = i * width;
        ctx.fillStyle = '#101623'; ctx.fillRect(left, 0, width-1, canvas.height);
        ctx.fillStyle = '#aec9f1'; ctx.font = '13px monospace';
        ctx.fillText(`${labels[i]}  ${moment.toFixed(3)} s`, left + 12, 24);
        ctx.strokeStyle = '#324260'; ctx.beginPath(); ctx.moveTo(left, 145); ctx.lineTo(left+width, 145); ctx.stroke();
        ctx.strokeStyle = '#ffc28b'; ctx.beginPath();
        for (let x = 0; x < width; x++) {
          const index = Math.round(rate * (moment-0.012 + 0.080*x/width));
          const sample = heavy[index] ?? 0;
          ctx.lineTo(left+x, 145 - sample * 125);
        }
        ctx.stroke();
      }
    };
    window.drawAudio();
    function pcm(data) {
      if (!saveWavs) return undefined;
      const wav = new DataView(new ArrayBuffer(44 + data.length * 2));
      const str = (offset, s) => [...s].forEach((c, i) => wav.setUint8(offset + i, c.charCodeAt(0)));
      str(0, 'RIFF'); wav.setUint32(4, wav.byteLength - 8, true); str(8, 'WAVE'); str(12, 'fmt ');
      wav.setUint32(16, 16, true); wav.setUint16(20, 1, true); wav.setUint16(22, 1, true);
      wav.setUint32(24, rate, true); wav.setUint32(28, rate*2, true); wav.setUint16(32, 2, true); wav.setUint16(34, 16, true);
      str(36, 'data'); wav.setUint32(40, data.length * 2, true);
      for (let i = 0; i < data.length; i++) wav.setInt16(44 + i*2, Math.round(data[i]*32767), true);
      const bytes = new Uint8Array(wav.buffer);
      let binary = '';
      for (let i = 0; i < bytes.length; i += 16384) binary += String.fromCharCode(...bytes.subarray(i, i+16384));
      return btoa(binary);
    }
    async function renderTimeline(duration, events, landmarks) {
      const context = new OfflineAudioContext(1, rate * duration, rate);
      const audio = createSound({ context, seed: 17, maxVoices: 6, spatial: false });
      await audio.unlock();
      const cues = events.map(([at, preset, gain, pitch = 1]) => ({ at, sound: { preset, gain, pitch } }));
      const clock = createActionClock({ duration, cues }, { audio });
      const dispatch = [];
      const steps = cues.map(({ at, sound }) => context.suspend(at).then(() => {
        clock.advance(at);
        dispatch.push({ at, preset: sound.preset, gain: sound.gain, pitch: sound.pitch, renderedAt: context.currentTime });
        return context.resume();
      }));
      clock.play(0);
      const data = (await context.startRendering()).getChannelData(0);
      await Promise.all(steps);
      clock.dispose();
      const windows = landmarks.map(([name, start, end]) => {
        const segment = data.subarray(Math.round(start*rate), Math.round(end*rate));
        const { peak, peakAt, onset } = measure(segment, start);
        return { name, start, end, peak, peakAt, onset: onset < 0 ? null : onset + start, rms: rms(data, start, end) };
      });
      const { peak, peakAt } = measure(data);
      return { duration, peak, peakAt, dispatch, windows, wav: pcm(data) };
    }
    const thunder = await renderTimeline(3.80, [
      [0.03, 'electric-charge', 0.69], [0.77, 'air-rip', 0.75, 1.16],
      [0.96, 'heavy-impact', 0.92], [1.025, 'stone-break', 0.59, 0.90],
      [1.30, 'debris', 0.54], [1.47, 'thunder', 0.69, 0.93],
    ], [['charge', 0.03, 0.77], ['air rip', 0.77, 0.96], ['strike', 0.96, 1.025],
      ['fracture', 1.025, 1.30], ['debris', 1.30, 1.47], ['thunder tail', 1.60, 3.12]]);
    const reaper = await renderTimeline(3.75, [
      [0.10, 'slash', 0.58, 1.16], [0.64, 'slash', 0.69, 1.03], [1.18, 'slash', 0.97, 0.87],
      [1.29, 'heavy-impact', 0.78, 1.04],
    ], [['slash 1', 0.10, 0.46], ['slash 2', 0.64, 1.00], ['slash 3', 1.18, 1.54]]);
    return { all, same: measure((await render(17)).getChannelData(0)).hash, other: measure((await render(42)).getChannelData(0)).hash,
      overload: [0, 1].map(c => measure(overload.getChannelData(c)).peak),
      voices: [0, 1].map(c => rms(voices.getChannelData(c), 0.05, 0.10)),
      pan: [0, 1].map(c => rms(panned.getChannelData(c), 0.02, 0.18)),
      mutePeak: measure(muted.getChannelData(0)).peak,
      latePeak: measure(late.getChannelData(0)).peak,
      cancelTail: rms(cancelled.getChannelData(0), 0.23, 0.45),
      phoneRms: rms(phone.getChannelData(0), 0.015, 0.11),
      replacedPeak: measure(replaced.getChannelData(0)).peak, thunder, reaper, wav: pcm(heavy) };
  }, Boolean(evidence));
  const { wav, thunder: { wav: thunderWav, ...thunder }, reaper: { wav: reaperWav, ...reaper }, ...stats } = result;
  stats.thunder = thunder;
  stats.reaper = reaper;
  t.diagnostic(JSON.stringify(stats));
  if (evidence) {
    await writeFile(join(evidence, 'heavy-impact.wav'), Buffer.from(wav, 'base64'));
    await writeFile(join(evidence, 'thunder-judgment.wav'), Buffer.from(thunderWav, 'base64'));
    await writeFile(join(evidence, 'soul-reaper.wav'), Buffer.from(reaperWav, 'base64'));
    await writeFile(join(evidence, 'audio-metrics.json'), JSON.stringify(stats, null, 2) + '\n');
    await page.screenshot({ path: join(evidence, 'sound-desktop.png') });
    await page.setViewportSize({ width: 390, height: 336 });
    await page.evaluate(() => window.drawAudio([0.012]));
    await page.screenshot({ path: join(evidence, 'sound-mobile.png') });
  }
  assert.equal(Object.keys(stats.all).length, 11);
  assert.ok(stats.all['wind-whirl'].tail > 0.0015);
  assert.ok(Object.values(stats.all).every(({ peak }) => peak >= 0.025 && peak < 0.95));
  const hit = stats.all['heavy-impact'];
  assert.ok(hit.onset < 0.009 && hit.peakAt < 0.045 && hit.tail > 0.0015);
  assert.equal(hit.hash, stats.same);
  assert.notEqual(hit.hash, stats.other);
  assert.deepEqual(stats.overload.map(p => p.toFixed(3)), Array(2).fill(stats.overload[0].toFixed(3)));
  assert.ok(stats.overload[0] > 0.2 && stats.overload[0] < 0.95);
  assert.ok(stats.voices.every(rms => Math.abs(rms - 0.2) < 1e-5), stats.voices);
  assert.ok(stats.pan[0] > 1.7 * stats.pan[1]);
  assert.equal(stats.mutePeak, 0);
  assert.ok(stats.latePeak > 0.0015);
  assert.ok(stats.cancelTail < 1e-6);
  assert.ok(stats.phoneRms > 0.015);
  assert.ok(stats.phoneRms > 0.12, stats.phoneRms);
  assert.ok(hit.tail > 0.04, hit.tail);
  assert.ok(stats.replacedPeak < hit.peak * 0.92 && stats.replacedPeak > 0.015);
  for (const mix of [thunder, reaper]) {
    assert.ok(mix.peak < 0.95);
    assert.ok(mix.dispatch.every(({ at, renderedAt }) => Math.abs(renderedAt - at) <= 128 / 48000));
    assert.ok(mix.windows.every(window => window.rms > 0.012 && window.onset !== null));
  }
  assert.ok(thunder.peakAt >= 0.95 && thunder.peakAt < 1.01);
  assert.ok(reaper.windows[2].rms > 1.75 * Math.max(reaper.windows[0].rms, reaper.windows[1].rms));
  assert.ok(reaper.windows[2].peak > Math.max(reaper.windows[0].peak, reaper.windows[1].peak));
});
