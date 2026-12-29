import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { test } from 'node:test';

const three = dirname(createRequire(import.meta.url).resolve('three'));
const entry = '/docs/examples/weapon-ultimate.html';
const assets = /^(?:\/docs\/examples\/weapon-ultimate\.(?:html|mjs)|\/runtime\/vfx\/[a-z-]+\.mjs|\/runtime\/scripts\/action-fx\.mjs)$/;
const browserArgs = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--autoplay-policy=user-gesture-required'];
const presets = [['Thunder Judgment', 5.45], ['Soul Reaper', 4.86], ['Phoenix Rebirth', 4.45],
  ['Frost Shatter', 4.68], ['Void Collapse', 5.05], ['Solar Eruption', 4.65], ['Gale Dance', 4.58]];

test('the 390px touch deck can play, pause, seek and replay every preset, unlock audio and dispose', { timeout: 120_000 }, async t => {
  const server = createServer(async (req, res) => {
    const pathname = new URL(req.url, 'http://localhost').pathname;
    const path = assets.test(pathname) ? new URL(`..${pathname}`, import.meta.url)
      : /^\/node_modules\/three\/build\/three\.(?:module|core)\.js$/.test(pathname) ? join(three, pathname.split('/').at(-1)) : null;
    try {
      if (!path) throw new Error('Not found');
      const body = await readFile(path);
      res.writeHead(200, { 'Content-Type': path.toString().endsWith('.html') ? 'text/html' : 'text/javascript' }).end(body);
    } catch {
      if (!res.headersSent) res.writeHead(404);
      res.end();
    }
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  t.after(() => new Promise(resolve => server.close(resolve)));
  const cloak = process.env.IMG2_ACTION_CLOAK_MODULE;
  const browser = cloak ? await (await import(pathToFileURL(cloak))).launch({ args: browserArgs, stealthArgs: false })
    : await chromium.launch({ args: browserArgs });
  t.after(() => browser.close());
  const page = await browser.newPage({ viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, reducedMotion: 'reduce' });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
  const response = await page.goto(`http://127.0.0.1:${server.address().port}${entry}`);
  assert.equal(response.status(), 200);
  const quality = page.getByLabel('Quality'), seek = page.getByLabel('Seek');
  const play = page.getByRole('button', { name: 'Play', exact: true });
  await play.waitFor({ timeout: 5000 });
  assert.equal(await quality.inputValue(), 'adaptive');
  assert.equal(await page.getByLabel('Reduced motion').isChecked(), true);
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 390);
  const stage = page.locator('canvas');
  const box = await stage.boundingBox();
  assert.ok(box && box.width >= 360 && box.height >= 320);
  const canvasCenter = { x: box.x + box.width / 2, y: box.y + box.height / 2 };
  const before = await page.evaluate(() => window.weaponUltimate.camera.position.toArray());
  const cdp = await page.context().newCDPSession(page);
  for (const [type, offset] of [['touchStart', 0], ['touchMove', 38], ['touchEnd', null]]) {
    await cdp.send('Input.dispatchTouchEvent', { type, touchPoints: offset === null ? [] : [{ x: canvasCenter.x + offset, y: canvasCenter.y }] });
  }
  assert.notDeepEqual(await page.evaluate(() => window.weaponUltimate.camera.position.toArray()), before);
  await quality.selectOption('mobile');
  for (const [name, duration] of presets) {
    await page.getByRole('button', { name, exact: true }).tap({ force: true });
    assert.equal(Number(await seek.getAttribute('max')), duration, `${name} must select its actual timeline`);
    const weapon = await page.evaluate(() => window.weaponUltimate.weapon.name);
    assert.equal(weapon, name === 'Gale Dance' ? 'Nine-rib folding fan' : 'Stormforged warhammer');
    // Advance the host clock by one frame even when first-use shader compilation
    // blocks the software renderer longer than the authored action.
    const transport = await page.evaluate(() => {
      const [playButton, pauseButton] = document.querySelectorAll('.ultimate-buttons button');
      const d = window.weaponUltimate;
      let time = performance.now();
      Object.defineProperty(performance, 'now', { configurable: true, value: () => time });
      try {
        playButton.click();
        const playing = d.stats().state;
        time += 16.67;
        pauseButton.click();
        return { playing, paused: d.stats().state };
      } finally {
        delete performance.now;
      }
    });
    assert.deepEqual(transport, { playing: 'playing', paused: 'paused' });
    const saved = await seek.inputValue();
    assert.equal(await page.evaluate(() => window.weaponUltimate.stats().state), 'paused');
    assert.equal(await seek.inputValue(), saved);
    await seek.focus();
    await seek.press('End');
    assert.equal(await seek.inputValue(), await seek.getAttribute('max'));
    const restarted = await page.evaluate(() => {
      document.querySelector('.ultimate-buttons button:last-child').click();
      const { state, position } = window.weaponUltimate.stats();
      // Recorded; a running action would only slow the next tap on a software renderer.
      document.querySelectorAll('.ultimate-buttons button')[1].click();
      return { state, position };
    });
    assert.deepEqual(restarted, { state: 'playing', position: 0 });
  }
  // Frames with a cut, the whirl and the gust: every wind shader has to compile and reach the picture.
  const contributions = time => page.evaluate(time => {
    const d = window.weaponUltimate, gl = d.renderer.getContext(), ratio = d.renderer.getPixelRatio();
    d.renderer.setPixelRatio(.4); // enough pixels to judge, few enough for a software renderer
    const { drawingBufferWidth: w, drawingBufferHeight: h } = gl;
    const read = () => {
      d.renderer.render(d.scene, d.camera);
      const pixels = new Uint8Array(w * h * 4);
      gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
      return pixels;
    };
    d.seek(time);
    const visible = [], full = read(), share = {};
    d.effects.traverseVisible(node => { if (node.isMesh) visible.push(node); });
    const wind = node => node.material.uniforms?.pigment, pieces = node => node.geometry.isInstancedBufferGeometry;
    for (const [part, test] of Object.entries({ effects: () => true, strokes: node => wind(node) && !pieces(node),
      pieces: node => wind(node) && pieces(node) })) {
      const hidden = visible.filter(test);
      for (const node of hidden) node.visible = false;
      const bare = read();
      for (const node of hidden) node.visible = true;
      let changed = 0;
      for (let i = 0; i < full.length; i += 4) if (Math.abs(full[i] - bare[i]) + Math.abs(full[i + 1] - bare[i + 1]) > 16) changed++;
      share[part] = changed / (w * h);
    }
    d.renderer.setPixelRatio(ratio);
    return share;
  }, time);
  await page.getByRole('button', { name: 'Gale Dance', exact: true }).tap({ force: true });
  for (const tier of ['mobile', 'desktop']) {
    await quality.selectOption(tier);
    for (const [look, time] of [['cut', .38], ['whirl', 2.05], ['gust', 3.35]]) {
      for (const [part, share] of Object.entries(await contributions(time))) {
        assert.ok(share > .004, `${tier} ${look}: ${part} change ${(100 * share).toFixed(2)} % of the picture`);
      }
    }
    assert.deepEqual(errors, [], `${tier} wind shaders compile`);
  }
  await quality.selectOption('mobile');
  await page.evaluate(() => {
    window.startedVoices = 0;
    const start = AudioBufferSourceNode.prototype.start;
    AudioBufferSourceNode.prototype.start = function (...args) {
      window.startedVoices++;
      return start.apply(this, args);
    };
  });
  await page.getByRole('button', { name: 'Enable sound' }).tap();
  await page.getByRole('button', { name: 'Sound enabled' }).waitFor();
  await page.getByRole('button', { name: 'Thunder Judgment', exact: true }).tap();
  const priorVoices = await page.evaluate(() => window.startedVoices);
  await play.tap();
  assert.ok(await page.evaluate(prior => window.startedVoices > prior, priorVoices),
    'preset change retains unlock and plays the zero-time charge');
  const mute = page.getByRole('button', { name: 'Mute', exact: true });
  await mute.tap();
  assert.equal(await page.getByRole('button', { name: 'Unmute' }).getAttribute('aria-pressed'), 'true');
  const resetView = page.getByRole('button', { name: 'Reset view' });
  const projectedExtent = times => page.evaluate(async times => {
    const { Vector3 } = await import('/node_modules/three/build/three.module.js');
    const d = window.weaponUltimate, v = new Vector3();
    let farthest = 0;
    for (const t of times) {
      d.seek(t);
      d.hammer.traverse(part => {
        if (!part.isMesh) return;
        const p = part.geometry.attributes.position;
        for (let i = 0; i < p.count; i++) {
          v.fromBufferAttribute(p, i).applyMatrix4(part.matrixWorld).project(d.camera);
          farthest = Math.max(farthest, Math.abs(v.x), Math.abs(v.y));
        }
      });
    }
    return farthest;
  }, times);
  await resetView.tap();
  const portrait = await projectedExtent([1.31, 1.36, 1.40]);
  assert.ok(portrait < .98, `portrait commitment should leave room for the whole grip, NDC ${portrait}`);
  await page.setViewportSize({ width: 800, height: 520 });
  await resetView.tap();
  const windupInside = await projectedExtent([1.15, 1.24, 1.27]);
  assert.ok(windupInside < .98, `windup should leave framing room, NDC ${windupInside}`);
  await page.evaluate(() => window.weaponUltimate.dispose());
  assert.equal(await stage.count(), 0);
  assert.deepEqual(errors, []);
});
