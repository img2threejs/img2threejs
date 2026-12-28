import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { mkdir, readFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';
import { after, before, test } from 'node:test';
import { pathToFileURL } from 'node:url';

const ids = ['smoke', 'particles', 'atmosphere', 'destruction'];
const shots = process.env.IMG2_MATTER_EVIDENCE;
const build = dirname(createRequire(import.meta.url).resolve('three'));
const paths = new Map([
  ['/three/three.module.js', join(build, 'three.module.js')],
  ['/three/three.core.js', join(build, 'three.core.js')],
  ...['tests/vfx-matter-scene.mjs', 'runtime/scripts/action-fx.mjs', ...['core', ...ids].map(id => `runtime/vfx/${id}.mjs`)]
    .map(path => [`/${path}`, new URL(`../${path}`, import.meta.url)]),
]);
const html = `<!doctype html><meta charset="utf-8"><title>Matter VFX</title>
<style>body{margin:0;background:#101523} canvas{display:block} #sheet{display:flex;flex-wrap:wrap} figure{margin:0} figcaption{background:#101523;color:#dce8fe;padding:5px 8px;font:12px monospace} img{display:block}</style>
<script type="module" src="/tests/vfx-matter-scene.mjs"></script>`;
let server, url, browser;

before(async () => {
  server = createServer(async (req, res) => {
    if (req.url === '/') return res.writeHead(200, { 'Content-Type': 'text/html' }).end(html);
    const path = paths.get(req.url);
    if (!path) return res.writeHead(404).end();
    try {
      const body = await readFile(path);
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

async function open(t, viewport) {
  const page = await browser.newPage({ viewport });
  t.after(() => page.close());
  const failures = [];
  page.on('pageerror', error => failures.push(error.message));
  page.on('console', message => { if (message.type() === 'error' && !message.text().includes('404')) failures.push(message.text()); });
  t.after(() => assert.deepEqual(failures, []));
  await page.goto(url);
  await page.waitForFunction(() => window.matter, undefined, { timeout: 5000 });
  return page;
}

test('matter VFX: real framebuffer exact seek, seed variation, depth fade and GPU resource release', { timeout: 30_000 }, async t => {
  const page = await open(t, { width: 480, height: 300 });
  for (const quality of ['mobile', 'desktop', 'cinematic']) {
    const report = await page.evaluate(({ ids, quality }) => Object.fromEntries(ids.map(id => [id, matter.verify(id, quality)])), { ids, quality });
    for (const [id, r] of Object.entries(report)) {
      assert.ok(r.direct && r.exact && r.seed && r.clear && r.expiry && r.released && r.borrowed && r.draws && r.finite, JSON.stringify({ id, quality, ...r }));
      if (id === 'smoke') assert.ok(r.depthFade, JSON.stringify(r));
    }
    console.log(JSON.stringify({ quality, ...report }));
  }
});

test('matter VFX: five visual beats per module, 390px mobile, and layered hammer contact', { timeout: 35_000 }, async t => {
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
  if (shots) {
    await page.locator('canvas').screenshot({ path: join(shots, 'hammer-layered-desktop.png') });
    await page.evaluate(() => matter.frame([], 'desktop', 0.19, 900, 570));
    await page.locator('canvas').screenshot({ path: join(shots, 'hammer-baseline-desktop.png') });
    await page.evaluate(ids => matter.frame(ids, 'desktop', 0.19, 900, 570, 5.4), ids);
    await page.locator('canvas').screenshot({ path: join(shots, 'hammer-layered-orbit.png') });
  }
});
