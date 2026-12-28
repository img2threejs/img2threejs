import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';
import { after, before, test } from 'node:test';
import { pathToFileURL } from 'node:url';

const evidence = process.env.IMG2_VFX_MOTION_EVIDENCE;
const build = dirname(createRequire(import.meta.url).resolve('three'));
const routes = new Map(['three.module.js', 'three.core.js'].map(file => [`/three/${file}`, join(build, file)]));
for (const path of ['runtime/scripts/action-fx.mjs', 'tests/vfx-motion-scene.mjs',
  ...['core', 'weapon-trail', 'spirit', 'camera-fx', 'sound'].map(id => `runtime/vfx/${id}.mjs`)]) {
  routes.set(`/${path}`, new URL(`../${path}`, import.meta.url));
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
    await page.evaluate(id => import('/tests/vfx-motion-scene.mjs').then(({ showMotion }) => showMotion(id, 'mobile', 390, 296)), id);
    if (evidence) await page.screenshot({ path: join(evidence, `${id}-mobile.png`) });
    t.diagnostic(JSON.stringify(result));
  });
}

test('layered hammer contact is not the baseline', { timeout: 25_000 }, async t => {
  const page = await open(t, 800, 520);
  const result = await page.evaluate(() => import('/tests/vfx-motion-scene.mjs').then(({ layered }) => layered()));
  assert.notEqual(result.impact, result.baseline);
  assert.equal(result.audio, true);
  if (evidence) await page.screenshot({ path: join(evidence, 'layered-hammer-contact.png') });
});

test('OfflineAudioContext: peak, timing, layer substitution, deterministic pitch, tails and cancellation', { timeout: 35_000 }, async t => {
  const page = await open(t, 1500, 296);
  const result = await page.evaluate(async () => {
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
    // Save 16-bit PCM for true-peak measurement and optional listening analysis.
    const wav = new DataView(new ArrayBuffer(44 + heavy.length * 2));
    const str = (offset, s) => [...s].forEach((c, i) => wav.setUint8(offset + i, c.charCodeAt(0)));
    str(0, 'RIFF'); wav.setUint32(4, wav.byteLength - 8, true); str(8, 'WAVE'); str(12, 'fmt ');
    wav.setUint32(16, 16, true); wav.setUint16(20, 1, true); wav.setUint16(22, 1, true);
    wav.setUint32(24, rate, true); wav.setUint32(28, rate*2, true); wav.setUint16(32, 2, true); wav.setUint16(34, 16, true);
    str(36, 'data'); wav.setUint32(40, heavy.length * 2, true);
    for (let i = 0; i < heavy.length; i++) wav.setInt16(44 + i*2, Math.round(heavy[i]*32767), true);
    const bytes = new Uint8Array(wav.buffer);
    let binary = '';
    for (let i = 0; i < bytes.length; i += 16384) binary += String.fromCharCode(...bytes.subarray(i, i+16384));
    return { all, same: measure((await render(17)).getChannelData(0)).hash, other: measure((await render(42)).getChannelData(0)).hash,
      overload: [0, 1].map(c => measure(overload.getChannelData(c)).peak),
      voices: [0, 1].map(c => rms(voices.getChannelData(c), 0.05, 0.10)),
      pan: [0, 1].map(c => rms(panned.getChannelData(c), 0.02, 0.18)),
      mutePeak: measure(muted.getChannelData(0)).peak,
      latePeak: measure(late.getChannelData(0)).peak,
      cancelTail: rms(cancelled.getChannelData(0), 0.23, 0.45),
      phoneRms: rms(phone.getChannelData(0), 0.015, 0.11),
      replacedPeak: measure(replaced.getChannelData(0)).peak, wav: btoa(binary) };
  });
  const { wav, ...stats } = result;
  t.diagnostic(JSON.stringify(stats));
  assert.equal(Object.keys(stats.all).length, 10);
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
  assert.ok(stats.replacedPeak < hit.peak * 0.92 && stats.replacedPeak > 0.015);
  if (evidence) {
    await writeFile(join(evidence, 'heavy-impact.wav'), Buffer.from(wav, 'base64'));
    await writeFile(join(evidence, 'audio-metrics.json'), JSON.stringify(stats, null, 2) + '\n');
    await page.screenshot({ path: join(evidence, 'sound-desktop.png') });
    await page.setViewportSize({ width: 390, height: 336 });
    await page.evaluate(() => window.drawAudio([0.012]));
    await page.screenshot({ path: join(evidence, 'sound-mobile.png') });
  }
});
