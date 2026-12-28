import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { createServer } from 'node:http';
import { mkdir, readFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';
import { after, before, test } from 'node:test';
import { pathToFileURL } from 'node:url';

const ids = ['smoke', 'particles', 'atmosphere', 'destruction'];
const shots = process.env.IMG2_MATTER_EVIDENCE;
const beforeRevision = shots && process.env.IMG2_MATTER_BEFORE;
const beforeSources = new Map();
const build = dirname(createRequire(import.meta.url).resolve('three'));
const paths = new Map([
  ['/three/three.module.js', join(build, 'three.module.js')],
  ['/three/three.core.js', join(build, 'three.core.js')],
  ...['tests/vfx-matter-scene.mjs', 'runtime/scripts/action-fx.mjs', ...['core', ...ids].map(id => `runtime/vfx/${id}.mjs`)]
    .map(path => [`/${path}`, new URL(`../${path}`, import.meta.url)]),
]);
const html = (prefix = '') => `<!doctype html><meta charset="utf-8"><title>Matter VFX</title>
<style>body{margin:0;background:#101523} canvas{display:block} #sheet{display:flex;flex-wrap:wrap} figure{margin:0} figcaption{background:#101523;color:#dce8fe;padding:5px 8px;font:12px monospace} img{display:block}</style>
<script type="module" src="${prefix}/tests/vfx-matter-scene.mjs"></script>`;
let server, url, browser;

before(async () => {
  if (beforeRevision) for (const id of ids) {
    const path = `runtime/vfx/${id}.mjs`;
    beforeSources.set(`/${path}`, execFileSync('git', ['show', `${beforeRevision}:${path}`], { cwd: new URL('..', import.meta.url) }));
  }
  server = createServer(async (req, res) => {
    if (req.url === '/') return res.writeHead(200, { 'Content-Type': 'text/html' }).end(html());
    if (beforeRevision && req.url === '/before/') return res.writeHead(200, { 'Content-Type': 'text/html' }).end(html('/before'));
    const legacy = beforeRevision && req.url.startsWith('/before/');
    const key = legacy ? req.url.slice(7) : req.url;
    const path = paths.get(key);
    if (!path) return res.writeHead(404).end();
    try {
      const body = (legacy && beforeSources.get(key)) || await readFile(path);
      res.writeHead(200, { 'Content-Type': 'text/javascript' }).end(body);
    } catch { res.writeHead(404).end(); }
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
  if (shots) await mkdir(shots, { recursive: true });
});

after(async () => {
  await browser?.close();
  if (server) await new Promise(resolve => server.close(resolve));
});

async function open(t, viewport, path = '/') {
  const page = await browser.newPage({ viewport });
  t.after(() => page.close());
  const failures = [];
  page.on('pageerror', error => failures.push(error.message));
  page.on('console', message => { if (message.type() === 'error' && !message.text().includes('404')) failures.push(message.text()); });
  t.after(() => assert.deepEqual(failures, []));
  await page.goto(new URL(path, url).href);
  await page.waitForFunction(() => window.matter, undefined, { timeout: 5000 });
  return page;
}

for (const quality of ['mobile', 'desktop', 'cinematic']) {
  test(`matter VFX ${quality}: real framebuffer exact seek, seed variation, depth fade and GPU resource release`, { timeout: 30_000 }, async t => {
    const page = await open(t, { width: 480, height: 300 });
    const report = await page.evaluate(({ ids, quality }) => Object.fromEntries(ids.map(id => [id, matter.verify(id, quality)])), { ids, quality });
    for (const [id, r] of Object.entries(report)) {
      assert.ok(r.direct && r.exact && r.seed && r.clear && r.expiry && r.released && r.borrowed && r.draws && r.finite, JSON.stringify({ id, quality, ...r }));
      if (id === 'smoke') assert.ok(r.depthFade, JSON.stringify(r));
    }
    console.log(JSON.stringify({ quality, ...report }));
  });
}

test('matter VFX: residue round-trip and flash-gated shafts in the framebuffer', { timeout: 15_000 }, async t => {
  const page = await open(t, { width: 480, height: 300 });
  for (const quality of ['mobile', 'desktop', 'cinematic']) {
    const { damage, shafts } = await page.evaluate(q => ({ damage: matter.damage(q), shafts: matter.shafts(q) }), quality);
    assert.ok(damage.changed > 0 && damage.seek && damage.clear && damage.redraw && damage.dispose, JSON.stringify({ quality, damage }));
    assert.equal(shafts.anticipation, 0, JSON.stringify({ quality, shafts }));
    assert.ok(shafts.shade > 0, JSON.stringify({ quality, shafts }));
    assert.ok(shafts.flash > 0 && shafts.cool === 0, JSON.stringify({ quality, shafts }));
  }
});

test('matter VFX: ground mist has no straight seam where its cards meet the floor', { timeout: 20_000 }, async t => {
  const page = await open(t, { width: 900, height: 570 });
  for (const quality of ['mobile', 'desktop', 'cinematic']) for (const age of [-.1, 0]) {
    const { longest, strength } = await page.evaluate(([q, age]) => matter.mistSeam(q, age), [quality, age]);
    assert.ok(strength > 20, `${quality} at ${age}: the mist is gone (${strength})`);
    assert.ok(longest < 60, `${quality} at ${age}: ${longest} px straight seam`);
  }
});

test('matter VFX: five visual beats per module, 390px mobile, and layered hammer contact', { timeout: 60_000 }, async t => {
  const page = await open(t, { width: 1600, height: 255 });
  for (const id of ids) {
    const evidence = await page.evaluate(id => matter.sheet(id), id);
    assert.ok(evidence.at(0) !== evidence.at(1), `${id} is invisible at contact`);
    assert.ok(evidence.at(1) !== evidence.at(2), `${id} does not expand`);
    assert.ok(evidence.at(2) !== evidence.at(3), `${id} does not decay`);
    assert.equal(evidence.at(0), evidence.at(4), `${id} still visible at end`);
    if (shots) await page.locator('#sheet').screenshot({ path: join(shots, `${id}-desktop.png`) });
  }
  await page.setViewportSize({ width: 390, height: 300 });
  for (const id of ids) {
    const evidence = await page.evaluate(id => matter.frame([id], 'mobile', 0.28, 390, 300), id);
    assert.ok(evidence.pixels > 0, `${id} is invisible on mobile`);
    if (shots) await page.locator('canvas').screenshot({ path: join(shots, `${id}-mobile.png`) });
  }
  await page.setViewportSize({ width: 900, height: 570 });
  const evidence = await page.evaluate(ids => matter.frame(ids, 'desktop', 0.19, 900, 570), ids);
  assert.ok(evidence.pixels > 1000 && evidence.visible === ids.length, JSON.stringify(evidence));
  for (const [quality, w, h] of [['desktop', 900, 570], ['mobile', 390, 300]]) {
    const { hit, expansion } = await page.evaluate(({ quality, w, h }) => ({
      hit: matter.frame(['particles'], quality, 0, w, h, 0, true),
      expansion: matter.frame(['smoke', 'particles', 'destruction'], quality, .4, w, h),
    }), { quality, w, h });
    assert.ok(hit.hot / (w*h) > .00015, JSON.stringify({ quality, hit }));
    console.log(JSON.stringify({ quality, contactHotPixels: hit.hot, matterExpansionFootprint: expansion.footprint }));
  }
  if (shots) {
    await page.evaluate(ids => matter.frame(ids, 'desktop', 0.19, 900, 570), ids);
    await page.locator('canvas').screenshot({ path: join(shots, 'hammer-layered-desktop.png') });
    await page.evaluate(() => matter.frame([], 'desktop', 0.19, 900, 570));
    await page.locator('canvas').screenshot({ path: join(shots, 'hammer-baseline-desktop.png') });
    await page.evaluate(ids => matter.frame(ids, 'desktop', 0.19, 900, 570, 5.4), ids);
    await page.locator('canvas').screenshot({ path: join(shots, 'hammer-layered-orbit.png') });
    const prior = beforeRevision ? await open(t, { width: 900, height: 570 }, '/before/') : null;
    const moments = [-.1, 0, .05, .15, .4, 1];
    for (const [quality, w, h] of [['desktop', 900, 570], ['mobile', 390, 300]]) {
      await page.setViewportSize({ width: w, height: h });
      for (const age of [.15, .4]) {
        const suffix = `${quality}-${Math.round(age*1000)}ms`;
        const args = { ids, quality, age, w, h };
        await page.evaluate(({ ids, quality, age, w, h }) => matter.frame(ids, quality, age, w, h), args);
        await page.locator('canvas').screenshot({ path: join(shots, `hammer-after-${suffix}.png`) });
        await page.evaluate(({ quality, age, w, h }) => matter.frame([], quality, age, w, h), args);
        await page.locator('canvas').screenshot({ path: join(shots, `hammer-clean-${suffix}.png`) });
        if (prior) {
          await prior.setViewportSize({ width: w, height: h });
          await prior.evaluate(({ ids, quality, age, w, h }) => matter.frame(ids, quality, age, w, h), args);
          await prior.locator('canvas').screenshot({ path: join(shots, `hammer-before-${suffix}.png`) });
        }
      }
      await page.setViewportSize({ width: quality === 'desktop' ? w*3 : w, height: h });
      await page.evaluate(({ ids, quality, moments, w, h }) => matter.sequence(ids, quality, moments, w, h),
        { ids, quality, moments, w, h });
      await page.locator('#sheet').screenshot({ path: join(shots, `hammer-sequence-${quality}.png`) });
      const contrast = await page.evaluate(({ ids, quality, w, h }) => matter.silhouettes(ids, quality, w, h), { ids, quality, w, h });
      console.log(JSON.stringify({ quality, weaponContrastRetained: contrast }));
      const masks = page.locator('#sheet img');
      await masks.nth(0).screenshot({ path: join(shots, `weapon-mask-clean-${quality}.png`) });
      await masks.nth(1).screenshot({ path: join(shots, `weapon-mask-layered-${quality}.png`) });
      assert.ok(contrast.fraction > .85, JSON.stringify({ quality, contrast }));
    }
  }
});
