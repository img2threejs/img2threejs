import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';
import { after, before, test } from 'node:test';
import { pathToFileURL } from 'node:url';

const shots = process.env.IMG2_ACTION_EVIDENCE;
const build = dirname(createRequire(import.meta.url).resolve('three'));
const paths = new Map([
  ['/three/three.module.js', join(build, 'three.module.js')],
  ['/three/three.core.js', join(build, 'three.core.js')],
  ...['docs/examples/action-runtime.mjs', 'runtime/scripts/detail-budget.mjs', 'runtime/scripts/action-fx.mjs']
    .map(path => [`/${path}`, new URL(`../${path}`, import.meta.url)]),
]);
const html = `<!doctype html><html lang="en"><meta charset="utf-8"><title>Action runtime</title>
<style>h1{margin:0 0 12px;line-height:40px} canvas{display:block}</style>
<h1>Action runtime</h1><main></main><script type="module">
  import * as THREE from '/three/three.module.js';
  import { mountActionRuntime } from '/docs/examples/action-runtime.mjs';
  const host = document.querySelector('main');
  if (location.search === '?same-frame') requestAnimationFrame(() => host.querySelector('button').click());
  window.example = mountActionRuntime(THREE, host);
</script></html>`;
const browserArgs = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--autoplay-policy=user-gesture-required'];
let server, url, browser;

before(async () => {
  const modules = new Map(await Promise.all([...paths].map(async ([route, path]) => [route, await readFile(path)])));
  server = createServer((req, res) => {
    if (req.url === '/' || req.url === '/?same-frame') res.writeHead(200, { 'Content-Type': 'text/html' }).end(html);
    else if (modules.has(req.url)) res.writeHead(200, { 'Content-Type': 'text/javascript' }).end(modules.get(req.url));
    else res.writeHead(404).end();
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  url = `http://127.0.0.1:${server.address().port}`;
  // CI already provisions Playwright's Chromium. Local runs can point to an installed CloakBrowser.
  if (process.env.IMG2_ACTION_CLOAK_MODULE) {
    const { launch } = await import(pathToFileURL(process.env.IMG2_ACTION_CLOAK_MODULE));
    browser = await launch({ args: browserArgs, stealthArgs: false });
  } else {
    const { chromium } = await import('playwright-core');
    browser = await chromium.launch({ args: browserArgs });
  }
  if (shots) await mkdir(shots, { recursive: true });
});

after(async () => {
  await browser?.close();
  if (server) await new Promise(resolve => server.close(resolve));
});

async function openExample(t, query = '') {
  const page = await browser.newPage({ viewport: { width: 900, height: 680 } });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  t.after(async () => { await page.close(); assert.deepEqual(errors, []); });
  await page.goto(`${url}/${query}`);
  await page.locator('output').waitFor();
  return page;
}

test('actual WebGL draws fewer triangles and the example exposes working playback controls', { timeout: 30_000 }, async t => {
  const page = await openExample(t);
  const canvas = page.locator('canvas');
  const selector = page.getByLabel('View');
  const budget = page.getByLabel('Triangle budget');
  async function check(tier, triangles, image) {
    await page.waitForFunction(({ tier, triangles }) =>
      document.querySelector('output').value.includes(`${tier} · ${triangles} triangles`), { tier, triangles });
    const result = await page.evaluate(() => {
      const { renderer } = window.example;
      const gl = renderer.getContext();
      return { drawCount: renderer.info.render.triangles, size: [gl.drawingBufferWidth, gl.drawingBufferHeight], webgl: gl instanceof WebGL2RenderingContext };
    });
    assert.deepEqual(result, { drawCount: triangles, size: [720, 480], webgl: true });
    if (shots) {
      const png = await canvas.screenshot({ path: join(shots, `${image}.png`) });
      assert.deepEqual([png.readUInt32BE(16), png.readUInt32BE(20)], [720, 480]);
    }
  }
  await budget.uncheck();
  await check('off', 9216, 'near-original');
  await budget.check();
  await check('original', 9216, 'near-budget');
  await selector.selectOption('Far');
  await check('reduced', 1152, 'far-budget');
  await selector.selectOption('Orbit');
  await check('reduced', 1152, 'orbit-budget');
  const reduced = shots && await measure(page);
  await budget.uncheck();
  await check('off', 9216, 'orbit-original');
  if (shots) {
    const original = await measure(page);
    await writeFile(join(shots, 'frame-cost.json'), JSON.stringify({ reduced, original }, null, 2));
  }
  await budget.check();
  await page.getByRole('button', { name: 'Play', exact: true }).click();
  await page.waitForFunction(() => window.example.clock.position >= 0.54 && window.example.clock.position < 0.95 &&
    window.example.scene.children.some(object => object.isMesh && object.geometry.type === 'RingGeometry' && object.visible));
  await page.getByRole('button', { name: 'Pause', exact: true }).click();
  assert.equal(await page.evaluate(() => window.example.clock.state), 'paused');
  const seek = page.getByRole('slider', { name: 'Seek' });
  await seek.focus();
  await seek.press('Home');
  for (let i = 0; i < 3; i++) await seek.press('PageUp');
  await selector.selectOption('Near');
  await check('original', 9264, 'near-action');
  await seek.focus();
  await seek.press('End');
  assert.equal(await page.evaluate(() => window.example.clock.state), 'ended');
  assert.equal(await page.evaluate(() => window.example.scene.children.filter(object => object.geometry?.type === 'RingGeometry' && object.visible).length), 0);
  await page.waitForFunction(() => document.querySelector('input[type=range]').valueAsNumber === 0);
  await seek.press('ArrowRight');
  await seek.press('Home');
  assert.equal(await page.evaluate(() => window.example.clock.position), 0);
  await page.getByRole('button', { name: 'Resume', exact: true }).click();
  assert.equal(await page.evaluate(() => window.example.clock.state), 'playing');
  await page.getByRole('button', { name: 'Stop', exact: true }).click();
  assert.deepEqual(await page.evaluate(() => [window.example.clock.state, window.example.clock.position]), ['stopped', 0]);
  assert.equal(await page.getByRole('button', { name: 'Mute', exact: true }).isEnabled(), false);
  await page.getByRole('button', { name: 'Enable sound' }).click();
  await page.getByRole('button', { name: 'Sound enabled' }).waitFor();
  await page.getByRole('button', { name: 'Mute', exact: true }).click();
  await page.getByRole('button', { name: 'Unmute', exact: true }).click();
  await page.getByRole('button', { name: 'Mute', exact: true }).waitFor();
  await page.evaluate(() => window.example.dispose());
  assert.equal(await canvas.count(), 0);
});

test('play in an earlier callback of the same animation frame does not freeze; natural end rewinds the slider', { timeout: 15_000 }, async t => {
  const page = await openExample(t, '?same-frame');
  await page.waitForFunction(() => window.example.clock.position > 0.04 && window.example.clock.state === 'playing');
  await page.getByRole('button', { name: 'Play', exact: true }).click();
  await page.waitForFunction(() => window.example.clock.state === 'ended');
  assert.equal(await page.getByRole('slider', { name: 'Seek' }).inputValue(), '0');
});

async function measure(page) {
  return page.evaluate(() => {
    const { renderer, scene, camera } = window.example;
    const gl = renderer.getContext();
    const samples = [];
    for (let i = 0; i < 35; i++) {
      const start = performance.now();
      renderer.render(scene, camera);
      gl.finish();
      if (i >= 5) samples.push(performance.now() - start);
    }
    samples.sort((a, b) => a - b);
    const ext = gl.getExtension('WEBGL_debug_renderer_info');
    return { triangles: renderer.info.render.triangles, driver: ext && gl.getParameter(ext.UNMASKED_RENDERER_WEBGL),
      medianMs: (samples[14] + samples[15]) / 2, p95Ms: samples[28], samplesMs: samples };
  });
}

test('indexed groups, visibility, instances and nonindexed draws match real renderer draw totals', { timeout: 15_000 }, async t => {
  const page = await openExample(t);
  const result = await page.evaluate(async () => {
    const THREE = await import('/three/three.module.js');
    const { countSubmittedTriangles } = await import('/runtime/scripts/detail-budget.mjs');
    const { renderer, camera } = window.example;
    const scene = new THREE.Scene(), hidden = new THREE.Group();
    const visible = new THREE.MeshBasicMaterial(), invisible = new THREE.MeshBasicMaterial({ visible: false });
    const sheet = new THREE.PlaneGeometry(1, 1, 4, 1);
    sheet.addGroup(0, 12, 0);
    sheet.addGroup(12, 6, 1);
    sheet.addGroup(18, 6, 0);
    sheet.setDrawRange(3, 18); // 3 + (hidden) + 1 triangles, twice
    const instances = new THREE.InstancedMesh(sheet, [visible, invisible], 3);
    instances.count = 2;
    const plain = new THREE.Mesh(new THREE.PlaneGeometry().toNonIndexed(), visible);
    plain.geometry.setDrawRange(0, 3);
    hidden.visible = false;
    hidden.add(new THREE.Mesh(new THREE.PlaneGeometry(), visible));
    scene.add(plain, hidden, instances, new THREE.LineSegments(new THREE.EdgesGeometry(sheet), new THREE.LineBasicMaterial()));
    renderer.render(scene, camera);
    return [countSubmittedTriangles(scene), renderer.info.render.triangles];
  });
  assert.deepEqual(result, [9, 9]);
});

test('real OfflineAudioContext verifies cue sync, peak/headroom, voice cap and transport cancellation', { timeout: 15_000 }, async t => {
  const page = await openExample(t);
  const offline = await page.evaluate(async () => {
    const { createActionAudio, createActionClock } = await import('/runtime/scripts/action-fx.mjs');
    const rate = 48000;
    const context = new OfflineAudioContext(1, rate, rate);
    const audio = createActionAudio({ context, maxVoices: 1 });
    // Pulse continues after the pause so an uncancelled source would corrupt the silence window.
    const buffer = context.createBuffer(1, rate / 4, rate);
    const waveform = buffer.getChannelData(0);
    waveform.fill(0.2);
    waveform[24] = 0.9;
    const probe = [], at = block => block * 128 / rate;
    const cues = [{ at: 0, sound: { buffer } },
      { at: at(75), visual: true, sound: { buffer, gain: 0.5 } },
      { at: at(75), sound: { buffer, gain: 1 } },
      { at: at(150), visual: true, sound: {} },
      { at: at(225), visual: true, sound: { buffer } }];
    const clock = createActionClock({ duration: 1, cues }, {
      audio, visual: { draw(timeline, pos) {
        if (timeline.some(cue => cue.at === pos && cue.visual)) probe.push([pos, context.currentTime]);
      }, clear() {}, dispose() {} },
    });
    // Clock starts locked, so the cue at zero must remain silent even though audio is later unlocked.
    clock.play(0);
    await audio.unlock();
    const blocks = [75, 90, 120, 180, 225, 270, 315];
    const gates = blocks.map(block => context.suspend(at(block)));
    const rendering = context.startRendering();
    for (let i = 0; i < blocks.length; i++) {
      await gates[i];
      const time = context.currentTime;
      if (blocks[i] === 90) clock.pause(time);
      else if (blocks[i] === 120) clock.play(time);
      else if (blocks[i] === 225) clock.seek(at(225), time); // destination cue is never fired
      else if (blocks[i] === 270) { audio.setMuted(true); clock.stop(); clock.play(time); }
      else if (blocks[i] === 315) clock.dispose();
      else clock.advance(time);
      await context.resume();
    }
    const frames = (await rendering).getChannelData(0);
    function peak(from, to) {
      let max = 0, index = from;
      for (let i = from; i < to; i++) if (Math.abs(frames[i]) > max) { max = Math.abs(frames[i]); index = i; }
      return { max, index };
    }
    const windows = {
      locked: peak(0, 75 * 128), pulse: peak(75 * 128, 90 * 128), paused: peak(90 * 128, 180 * 128),
      resumed: peak(180 * 128, 225 * 128), seekAndMute: peak(225 * 128, frames.length),
    };
    return { probe, windows };
  });
  assert.equal(offline.windows.locked.max, 0);
  assert.equal(offline.windows.pulse.index, 75 * 128 + 24);
  assert.ok(Math.abs(offline.windows.pulse.max - 0.45) < 0.0001, 'one voice, gain 0.5');
  assert.equal(offline.windows.paused.max, 0);
  assert.ok(offline.windows.resumed.max > 0.05 && offline.windows.resumed.max < 1);
  assert.ok(offline.windows.resumed.index - 180 * 128 < 0.02 * 48000, 'seeded peak within 20ms of resumed cue');
  assert.equal(offline.windows.seekAndMute.max, 0);
  assert.ok(offline.probe.some(([position, time]) => position === 0.2 && time === 0.2));
  if (shots) await writeFile(join(shots, 'audio-sync.json'), JSON.stringify(offline, null, 2));
});
