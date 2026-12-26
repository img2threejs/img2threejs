// Render the real procedural factory in Chromium without permitting remote URLs.
import { createRequire } from 'node:module';
import { readFile } from 'node:fs/promises';
import path from 'node:path';

const [modules, executablePath, assets] = process.argv.slice(2);
const require = createRequire(path.join(path.dirname(modules), 'package.json'));
const { chromium } = require('playwright-core');
const { build } = require('esbuild');
const program = await build({
  stdin: { resolveDir: process.cwd(), contents: `
    import * as THREE from 'three';
    import * as factory from './model.ts';
    const create = Object.entries(factory).find(([name, value]) => /^create.*Model$/.test(name) && typeof value === 'function')?.[1];
    if (!create) throw new Error('factory did not export a model constructor');
    const scene = new THREE.Scene();
    scene.background = new THREE.Color(0xecf1f4);
    const renderer = new THREE.WebGLRenderer({antialias: true, preserveDrawingBuffer: true});
    renderer.setSize(512, 512);
    document.body.style.margin = '0';
    document.body.appendChild(renderer.domElement);
    let pending = false;
    THREE.DefaultLoadingManager.onStart = () => pending = true;
    THREE.DefaultLoadingManager.onLoad = () => pending = false;
    const model = create();
    const lights = Object.entries(factory).find(([name]) => /^create.*LookDevLights$/.test(name))?.[1];
    scene.add(model, lights ? lights() : new THREE.HemisphereLight(0xffffff, 0x777777, 3));
    const {center, radius} = new THREE.Box3().setFromObject(model).getBoundingSphere(new THREE.Sphere());
    if (!(radius > 0)) throw new Error('empty model');
    const span = radius * 1.35;
    const camera = new THREE.OrthographicCamera(-span, span, span, -span, 0.01, radius * 20);
    window.paint = (degrees, stripped = false) => {
      const angle = (degrees + 45) * Math.PI / 180;
      camera.position.copy(center).addScaledVector(new THREE.Vector3(Math.sin(angle), .5, Math.cos(angle)), radius * 4);
      camera.lookAt(center);
      scene.overrideMaterial = stripped ? new THREE.MeshBasicMaterial({color: 0x777777}) : null;
      renderer.render(scene, camera);
      return {pending, triangles: renderer.info.render.triangles};
    };
  ` }, bundle: true, write: false, nodePaths: [modules],
});
const browser = await chromium.launch({executablePath, timeout: 15000, args: [
  '--disable-background-networking', '--disable-sync', '--use-gl=angle', '--use-angle=swiftshader',
  '--enable-unsafe-swiftshader', '--password-store=basic', '--use-mock-keychain',
]});
try {
  const page = await browser.newPage({viewport: {width: 512, height: 512}});
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('requestfailed', request => errors.push(request.url()));
  await page.route('**/*', async route => {
    const url = new URL(route.request().url());
    if (url.origin !== 'http://fixture.invalid') return route.abort();
    if (url.pathname === '/') return route.fulfill({contentType: 'text/html', body: '<body></body>'});
    const asset = path.basename(url.pathname);
    if (!/^[\w.-]+\.png$/.test(asset)) return route.abort();
    return route.fulfill({contentType: 'image/png', body: await readFile(path.join(assets, asset))});
  });
  await page.goto('http://fixture.invalid/');
  await page.addScriptTag({content: program.outputFiles[0].text});
  await page.waitForFunction(() => window.paint && !window.paint(0).pending, null, {timeout: 15000});
  for (const [angle, name] of [[0, 'view-0'], [90, 'view-90'], [180, 'view-180'], [270, 'view-270'], [0, 'stripped']]) {
    const info = await page.evaluate(([degrees, stripped]) => window.paint(degrees, stripped), [angle, name === 'stripped']);
    if (!info.triangles || info.pending || errors.length) throw new Error(`${name}: ${JSON.stringify({info, errors})}`);
    await page.locator('canvas').screenshot({path: `${name}.png`});
    console.log(`${name}: ${info.triangles} triangles`);
  }
} finally {
  await browser.close();
}
