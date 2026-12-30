import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { test } from 'node:test';
import { openBrowser } from './vfx-page.mjs';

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

test('Gale Dance draws the same picture whichever frame a fresh instance drew first, on both tiers', { timeout: 120_000 }, async t => {
  const browser = await openBrowser();
  t.after(() => browser.close());
  const { page, errors } = await browser.page(entry, { viewport: { width: 390, height: 844 }, reducedMotion: 'reduce' });
  for (const tier of ['mobile', 'desktop']) {
    const differing = await page.evaluate(tier => {
      const d = window.weaponUltimate, gl = d.renderer.getContext(), select = document.querySelector('select');
      select.value = tier;
      select.dispatchEvent(new Event('change'));
      d.renderer.setPixelRatio(.4); // enough pixels to judge, few enough for a software renderer
      const times = [.71, 1.26, 2.05, 3.10, 3.35], visit = order => {
        d.setPreset('gale-dance');
        const seen = new Map(order.map(time => {
          d.seek(time);
          const pixels = new Uint8Array(gl.drawingBufferWidth * gl.drawingBufferHeight * 4);
          gl.readPixels(0, 0, gl.drawingBufferWidth, gl.drawingBufferHeight, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
          return [time, pixels];
        }));
        return times.map(time => seen.get(time));
      };
      const forward = visit(times), found = [];
      if (d.stats().quality !== tier || forward.some(pixels => new Set(pixels).size < 40)) return ['no picture'];
      for (const order of [[...times].reverse(), [2.05, 3.35, .71, 3.10, 1.26]]) visit(order).forEach((pixels, i) => {
        let changed = 0;
        for (let k = 0; k < pixels.length; k += 4) if ([0, 1, 2].some(c => pixels[k + c] !== forward[i][k + c])) changed++;
        if (changed) found.push(`${times[i]} s, visited in the order ${order}: ${changed} pixels`);
      });
      return found;
    }, tier);
    assert.deepEqual(differing, [], `${tier}: the picture depends on what was drawn before`);
  }
  assert.deepEqual(errors, []);
});

test('the demo says when its effects are ready, and an automatic drop in quality then builds no shader', { timeout: 120_000 }, async t => {
  const browser = await openBrowser();
  t.after(() => browser.close());
  const { page, errors } = await browser.page(entry, { viewport: { width: 640, height: 420 }, reducedMotion: 'reduce' });
  const early = await page.evaluate(() => {
    window.weaponUltimate.renderer.setPixelRatio(.4);
    window.weaponUltimate.setPreset('gale-dance');
    return { ready: window.weaponUltimate.ready, text: document.querySelector('.ultimate-ready').textContent, quality: window.weaponUltimate.stats().quality };
  });
  assert.equal(early.ready, false);
  assert.match(early.text, /^Preparing effects.*may stutter/);
  assert.equal(early.quality, 'desktop');
  await page.waitForFunction(() => window.weaponUltimate.ready, null, { timeout: 90_000 });
  assert.equal(await page.locator('.ultimate-ready').textContent(), 'Effects ready');
  assert.deepEqual(await page.evaluate(() => [window.weaponUltimate.stats().state, window.weaponUltimate.stats().quality]), ['stopped', 'desktop']);
  await page.evaluate(() => {
    const gl = window.weaponUltimate.renderer.getContext(), link = gl.linkProgram.bind(gl);
    window.links = 0;
    gl.linkProgram = program => { window.links++; link(program); };
    // Frames that take too long, whatever the machine, until the skill lowers its quality.
    const slow = () => {
      if (window.weaponUltimate.stats().quality !== 'desktop') return;
      for (const from = performance.now(); performance.now() - from < 45;);
      requestAnimationFrame(slow);
    };
    slow();
  });
  await page.getByRole('button', { name: 'Play', exact: true }).click();
  await page.waitForFunction(() => window.weaponUltimate.stats().quality === 'mobile', null, { timeout: 20_000 });
  assert.equal(await page.evaluate(() => {
    for (const time of [.38, 1.26, 2.05, 3.1, 3.35]) window.weaponUltimate.seek(time);
    return window.links;
  }), 0);
  assert.deepEqual(errors, []);
});

test('preparation cut short by Play, a seek or a quality change goes on at rest and leaves the picture alone', { timeout: 240_000 }, async t => {
  const browser = await openBrowser();
  t.after(() => browser.close());
  const { page, errors } = await browser.page(entry, { viewport: { width: 640, height: 420 }, reducedMotion: 'reduce' });
  const line = page.locator('.ultimate-ready');
  const isReady = () => page.waitForFunction(() => window.weaponUltimate.ready, null, { timeout: 100_000 });
  await page.evaluate(() => {
    const d = window.weaponUltimate, gl = d.renderer.getContext(), link = gl.linkProgram.bind(gl), render = d.renderer.render.bind(d.renderer);
    d.renderer.setPixelRatio(.4);
    window.links = 0;
    gl.linkProgram = program => { window.links++; link(program); };
    // What each task leaves on the canvas while `watch` holds a picture: only that same picture will do.
    window.read = () => {
      const pixels = new Uint8Array(gl.drawingBufferWidth * gl.drawingBufferHeight * 4);
      gl.readPixels(0, 0, gl.drawingBufferWidth, gl.drawingBufferHeight, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
      return pixels;
    };
    window.hidden = 0; // background draws, one pixel each
    d.renderer.render = (scene, camera) => {
      render(scene, camera);
      if (d.renderer.getScissorTest()) window.hidden++;
      const watch = window.watch;
      if (!watch || watch.pending) return;
      watch.pending = true;
      queueMicrotask(() => {
        watch.pending = false; watch.tasks++;
        const { state, position } = d.stats(), pixels = window.read();
        if (state !== watch.state || position !== watch.position) watch.wrong.push(`${state} at ${position}`);
        if (pixels.some((value, i) => value !== watch.pixels[i])) watch.wrong.push('another picture');
      });
    };
  });
  const watchRest = () => page.evaluate(() => {
    const d = window.weaponUltimate, { state, position } = d.stats();
    d.renderer.render(d.scene, d.camera);
    window.watch = { state, position, pixels: window.read(), tasks: 0, wrong: [] };
    return { state, position, ready: d.ready, colours: new Set(window.watch.pixels).size };
  });
  const watched = () => page.evaluate(() => { const { tasks, wrong } = window.watch; window.watch = undefined; return { tasks, wrong }; });

  // Seek first, change the quality, stay paused. The apparition borrows a model that the spare tier also needs.
  await page.evaluate(() => {
    window.weaponUltimate.setPreset('thunder-judgment');
    const seek = document.querySelector('input[type=range]');
    seek.value = 3.3;
    seek.dispatchEvent(new Event('input'));
    document.querySelector('select').dispatchEvent(new Event('change'));
  });
  const paused = await watchRest();
  assert.deepEqual([paused.state, paused.ready], ['paused', false]);
  assert.ok(Math.abs(paused.position - 3.3) < .01 && paused.colours > 40, 'a paused picture to keep');
  assert.match(await line.textContent(), /^Preparing effects/);
  await isReady();
  assert.equal(await line.textContent(), 'Effects ready');
  const still = await watched();
  assert.deepEqual(still.wrong, []);
  assert.ok(still.tasks > 10, `${still.tasks} background tasks`);

  // Play at once and wait for the end: not ready while it runs, ready some time after.
  await page.getByLabel('Quality').selectOption('mobile');
  await page.evaluate(() => {
    window.weaponUltimate.setPreset('gale-dance');
    document.querySelector('.ultimate-buttons button').click();
  });
  await page.waitForFunction(() => /^Effects not ready yet/.test(document.querySelector('.ultimate-ready').textContent), null, { timeout: 20_000 });
  assert.deepEqual(await page.evaluate(() => [window.weaponUltimate.stats().state, window.weaponUltimate.ready]), ['playing', false]);
  await page.waitForFunction(() => window.weaponUltimate.stats().state === 'ended', null, { timeout: 60_000 });
  const ended = await watchRest();
  assert.deepEqual([ended.state, ended.ready], ['ended', false]);
  await isReady();
  assert.equal(await line.textContent(), 'Effects ready');
  assert.deepEqual((await watched()).wrong, []);
  const linksLater = () => page.evaluate(() => {
    window.links = 0;
    for (const time of [.38, 1.26, 2.05, 3.1, 3.35]) window.weaponUltimate.seek(time);
    return window.links;
  });
  assert.equal(await linksLater(), 0, 'ready means that nothing is left to build');

  // Play halfway through, drop a tier and pause: the new tier is prepared from its first cue.
  await page.evaluate(() => { document.querySelector('select').value = 'adaptive'; window.weaponUltimate.setPreset('gale-dance'); window.hidden = 0; });
  await page.waitForFunction(() => window.hidden > 2, null, { timeout: 60_000 });
  await page.evaluate(() => new Promise(done => {
    const [play, pause] = document.querySelectorAll('.ultimate-buttons button');
    const slow = () => {
      if (window.weaponUltimate.stats().quality !== 'desktop') { pause.click(); return done(); }
      for (const from = performance.now(); performance.now() - from < 45;);
      requestAnimationFrame(slow);
    };
    play.click();
    slow();
  }));
  assert.deepEqual(await page.evaluate(() => { const { state, quality } = window.weaponUltimate.stats(); return [state, quality, window.weaponUltimate.ready]; }),
    ['paused', 'mobile', false]);
  await isReady();
  assert.equal(await linksLater(), 0, 'the tier it dropped to is ready too');
  assert.deepEqual(errors, []);
});

test('a run paused around a hit-stop goes on from the same moment, whether the effects were ready or not', { timeout: 240_000 }, async t => {
  const browser = await openBrowser();
  t.after(() => browser.close());
  const { page, errors } = await browser.page(entry, { viewport: { width: 390, height: 844 }, reducedMotion: 'reduce' });
  await page.evaluate(() => {
    const d = window.weaponUltimate, [play, pause] = document.querySelectorAll('.ultimate-buttons button');
    d.renderer.setPixelRatio(.4);
    let voices = 0, clock = 0;
    const start = AudioBufferSourceNode.prototype.start;
    AudioBufferSourceNode.prototype.start = function (...args) { voices++; return start.apply(this, args); };
    // Play, exactly 80 ms, Pause.
    window.part = () => {
      clock = Math.max(performance.now(), clock) + 5;
      performance.now = () => clock;
      try {
        voices = 0;
        play.click();
        clock += 80;
        pause.click();
      } finally { delete performance.now; }
      return { ...window.now(), voices };
    };
    window.now = () => ({ state: d.stats().state, position: d.stats().position });
  });
  await page.getByRole('button', { name: 'Enable sound' }).click();
  await page.getByRole('button', { name: 'Sound enabled' }).waitFor({ timeout: 60_000 });
  const isReady = () => page.waitForFunction(() => window.weaponUltimate.ready, null, { timeout: 100_000 });
  for (const [preset, hit, hold, inside] of [['soul-reaper', 1.76, .12, 1.76], ['thunder-judgment', 1.5, .07, 1.46]]) {
    const expected = (from, played) => {
      const host = from + (from > hit ? hold : 0) + played;
      return host < hit ? host : Math.max(hit, host - hold);
    };
    for (const [where, from] of [['before the hit', hit - .12], ['inside the hold', inside], ['just after it', hit + .01]]) {
      const runs = {};
      for (const kind of ['prepared', 'interrupted']) {
        await page.evaluate(preset => window.weaponUltimate.setPreset(preset), preset);
        if (kind === 'prepared') await isReady();
        const first = await page.evaluate(async from => {
          await new Promise(done => setTimeout(done, 20)); // the sound of a new skill is unlocked in between
          const { ready } = window.weaponUltimate;
          window.weaponUltimate.seek(from);
          return { ready, ...window.part() };
        }, from);
        assert.equal(first.ready, kind === 'prepared', `${preset} ${where}: ${kind}`);
        await isReady();
        const paused = await page.evaluate(() => window.now()), second = await page.evaluate(() => window.part());
        assert.deepEqual(paused, { state: first.state, position: first.position }, `${preset} ${where}: ${kind}, still paused`);
        for (const [{ state, position }, played] of [[first, .08], [second, .16]]) {
          assert.equal(state, 'paused');
          assert.ok(Math.abs(position - expected(from, played)) < 1e-6,
            `${preset} paused ${where}, ${kind}: ${position} s after ${played} s, not ${expected(from, played)}`);
        }
        runs[kind] = [first.voices, second.voices];
      }
      assert.deepEqual(runs.interrupted, runs.prepared, `${preset} ${where}: the same sounds start`);
    }
  }
  assert.deepEqual(errors, []);
});

test('a lost WebGL context ends readiness, and its return starts one preparation from the first cue', { timeout: 240_000 }, async t => {
  const browser = await openBrowser();
  t.after(() => browser.close());
  const { page, errors } = await browser.page(entry, { viewport: { width: 390, height: 844 }, reducedMotion: 'reduce' });
  const cues = await page.evaluate(async () => {
    const { PRESETS } = await import('/runtime/vfx/presets.mjs');
    const d = window.weaponUltimate, gl = d.renderer.getContext(), render = d.renderer.render.bind(d.renderer), link = gl.linkProgram.bind(gl);
    d.renderer.setPixelRatio(.4);
    window.hidden = window.links = 0; // background draws, one pixel each, and programs built
    d.renderer.render = (scene, camera) => { render(scene, camera); if (d.renderer.getScissorTest()) window.hidden++; };
    gl.linkProgram = program => { window.links++; link(program); };
    const extension = gl.getExtension('WEBGL_lose_context');
    const change = (event, command) => new Promise(done => {
      d.renderer.domElement.addEventListener(event, () => { window.hidden = 0; setTimeout(done); }, { once: true }); // the browser takes no command inside its own event
      extension[command]();
    });
    window.lose = () => change('webglcontextlost', 'loseContext');
    window.restore = () => change('webglcontextrestored', 'restoreContext');
    window.now = () => { const { state, position } = d.stats(); return { ready: d.ready, state, position, hidden: window.hidden }; };
    d.setPreset('gale-dance');
    d.seek(.38);
    return PRESETS['gale-dance'].cues.length;
  });
  const line = page.locator('.ultimate-ready');
  const drawn = count => page.waitForFunction(count => window.hidden >= count, count, { timeout: 60_000 });
  const lost = async () => {
    await page.evaluate(() => window.lose());
    await page.waitForTimeout(600); // longer than any pause between two steps
    assert.deepEqual(await page.evaluate(() => window.now()), { ready: false, state: 'paused', position: .38, hidden: 0 });
    assert.match(await line.textContent(), /^The browser stopped the graphics/);
  };
  const restored = async () => {
    const { ready, state, position } = await page.evaluate(() => window.restore().then(() => window.now()));
    assert.deepEqual([ready, state, position], [false, 'paused', .38]);
    assert.match(await line.textContent(), /^Preparing effects/);
  };
  const complete = async () => {
    await page.waitForFunction(() => window.weaponUltimate.ready, null, { timeout: 100_000 });
    assert.equal(await line.textContent(), 'Effects ready');
    await page.waitForTimeout(600); // a second run would still draw
    const { hidden, ...rest } = await page.evaluate(() => window.now());
    assert.deepEqual(rest, { ready: true, state: 'paused', position: .38 });
    assert.equal(hidden, cues, 'every cue is drawn once after the return');
  };
  // Lost in the middle of a run, and again in the middle of the next one.
  await drawn(3);
  await lost();
  await restored();
  await drawn(2);
  await lost();
  await restored();
  await complete();
  assert.equal(await page.evaluate(() => {
    window.links = 0;
    for (const time of [.38, 1.26, 2.05, 3.1, 3.35]) window.weaponUltimate.seek(time);
    window.weaponUltimate.seek(.38);
    return window.links;
  }), 0, 'ready means that nothing is left to build');
  // Lost while ready, with a command before it returns.
  await lost();
  await page.evaluate(() => { window.weaponUltimate.setPreset('gale-dance'); window.weaponUltimate.seek(.38); });
  assert.match(await line.textContent(), /^The browser stopped the graphics/);
  await restored();
  await complete();
  // Lost and back while a run waits for the player to rest: it must not wake up and go on beside the new one.
  await page.evaluate(() => { window.weaponUltimate.setPreset('gale-dance'); window.weaponUltimate.seek(.38); window.hidden = 0; });
  await drawn(2);
  await page.evaluate(async () => {
    window.weaponUltimate.seek(.38);
    await new Promise(done => setTimeout(done, 40));
    await window.lose();
    await window.restore();
  });
  await complete();
  assert.deepEqual(errors, []);
});
