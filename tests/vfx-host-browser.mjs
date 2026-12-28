// Pixel and program checks for a skill living in someone else's scene.
import assert from 'node:assert/strict';
import { after, before, test } from 'node:test';
import { openBrowser } from './vfx-page.mjs';

let host;
before(async () => { host = await openBrowser(); });
after(() => host?.close());

// A scene at any unit scale: the parent carries the scale and the camera moves with it, so every picture should match.
async function bench() {
  const opened = await host.page('/', { viewport: { width: 420, height: 320 } });
  await opened.page.evaluate(async () => {
    const T = await import('/node_modules/three/build/three.module.js'), vfx = await import('/runtime/vfx/index.mjs');
    window.T = T; window.vfx = vfx;
    window.bench = ({ scale = 1, dpr = 1, width = 240, height = 160 } = {}) => {
      const renderer = new T.WebGLRenderer({ preserveDrawingBuffer: true });
      renderer.setPixelRatio(dpr); renderer.setSize(width, height);
      const scene = new T.Scene(), root = new T.Group(), weapon = new T.Group(), ground = new T.Object3D(), layer = new T.Group();
      scene.background = new T.Color(0x20262e);
      root.scale.setScalar(scale); scene.add(root);
      const floor = new T.Mesh(new T.PlaneGeometry(40, 40), new T.MeshStandardMaterial({ color: 0x555a60, roughness: .9 }));
      floor.rotation.x = -Math.PI/2; floor.position.y = -.01;
      const box = new T.Mesh(new T.BoxGeometry(1.6, .8, .8), new T.MeshStandardMaterial({ color: 0x8899aa, metalness: .6, roughness: .4 }));
      weapon.add(box); weapon.position.set(-.5, 1.4, .3);
      const model = new T.Mesh(new T.IcosahedronGeometry(1, 2), new T.MeshStandardMaterial({ color: 0x884422 }));
      model.position.set(0, 3.2, 0); model.visible = false;
      root.add(new T.HemisphereLight(0xffffff, 0x445566, 1.6), floor, weapon, ground, model, layer);
      const camera = new T.PerspectiveCamera(42, width/height, .1*scale, 120*scale);
      camera.position.set(0, 3.2*scale, 13*scale); camera.lookAt(0, 1.8*scale, 0);
      scene.updateMatrixWorld(true);
      const world = (p, x, y, z) => p.set(x, y, z).applyMatrix4(root.matrixWorld);
      const anchors = { ground, spirit: ground, samplePose() {}, sampleBlade(t, a, b) {
        const u = t*7; world(a, Math.cos(u), 2+Math.sin(u), .2); world(b, 2.6*Math.cos(u), 2+2.6*Math.sin(u), .2); } };
      const read = () => {
        renderer.render(scene, camera);
        const gl = renderer.getContext(), w = gl.drawingBufferWidth, h = gl.drawingBufferHeight, px = new Uint8Array(w*h*4);
        gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px);
        return px;
      };
      return { renderer, scene, layer, weapon, ground, model, camera, anchors, read,
        end() { renderer.dispose(); renderer.forceContextLoss(); } };
    };
    window.differ = (a, b, threshold = 24) => {
      let n = 0;
      for (let i = 0; i < a.length; i += 4) n += Number(Math.max(Math.abs(a[i]-b[i]), Math.abs(a[i+1]-b[i+1]), Math.abs(a[i+2]-b[i+2])) > threshold);
      return 100*n / (a.length/4);
    };
  });
  return opened;
}

test('every effect draws the same picture under a parent scaled to a tenth or tenfold', { timeout: 120_000 }, async () => {
  const { page, errors } = await bench();
  const rows = await page.evaluate(() => {
    const cases = { lightning: { mode: 'strike' }, fire: { light: 40 }, smoke: {}, 'weapon-trail': {}, shockwave: { intensity: 2, dust: 1 }, destruction: {},
      energy: {}, vortex: { shape: 'vortex' }, particles: {}, atmosphere: { flash: 1 }, spirit: {}, flame: { flame: true } };
    const shots = {}, blank = {};
    for (const scale of [1, .1, 10]) {
      const m = bench({ scale });
      blank[scale] = m.read();
      for (const [name, params] of Object.entries(cases)) {
        const id = { vortex: 'energy', flame: 'spirit' }[name] ?? name;
        const fx = vfx.WEAPON_VFX_MODULES[id](T, m.layer, { seed: 5, model: m.model });
        const at = vfx.META[id].params.duration.default * ({ flame: .8, shockwave: .15 }[name] ?? .3);
        fx.draw([{ at: 0, anchor: m.ground, sampleBlade: m.anchors.sampleBlade, vfx: { [id]: params } }], at);
        (shots[name] ??= {})[scale] = m.read();
        fx.dispose();
      }
      m.end();
    }
    // Mist is meant to be faint.
    const by = name => name === 'atmosphere' ? 2 : 24;
    return Object.entries(shots).map(([name, s]) => ({ name, covers: differ(s[1], blank[1], by(name)),
      small: differ(s[1], s[.1], by(name)), large: differ(s[1], s[10], by(name)) }));
  });
  for (const { name, covers, small, large } of rows) {
    assert.ok(covers > .2, `${name} must be visible: ${covers}%`);
    assert.ok(small < 1 && large < 1, `${name}: ${small.toFixed(2)}% differs at 0.1, ${large.toFixed(2)}% at 10`);
  }
  assert.deepEqual(errors, []);
  await page.close();
});

test('the first play adds no version of the host materials', { timeout: 60_000 }, async () => {
  const { page } = await bench();
  const counts = await page.evaluate(() => {
    const m = bench(), out = {};
    for (const preset of ['thunder-judgment', 'solar-eruption']) {
      const skill = vfx.createWeaponSkill(T, { parent: m.layer, weapon: m.weapon, anchors: m.anchors, preset, quality: 'mobile' });
      m.read();
      const lit = () => m.renderer.info.programs.filter(p => /Standard/.test(p.type ?? p.name)).length;
      const start = lit();
      let peak = 0, lights = 0;
      for (let t = 0; t < skill.duration; t += 1/15) { lights = Math.max(lights, skill.seek(t, 0) ?? skill.stats().lights); m.read(); peak = Math.max(peak, lit()); }
      out[preset] = { start, peak, lights };
      skill.dispose();
    }
    return out;
  });
  for (const [preset, { start, peak, lights }] of Object.entries(counts)) {
    assert.ok(start > 0 && lights > 0, preset);
    assert.equal(peak, start, `${preset} rebuilt host materials`);
  }
  await page.close();
});

test('embers and motes keep their size on dense screens', { timeout: 60_000 }, async () => {
  const { page } = await bench();
  const share = await page.evaluate(() => Object.fromEntries([['fire', 'fire'], ['energy', 'energy']].map(([name, id]) => [name, [1, 3].map(dpr => {
    const m = bench({ dpr }), blank = m.read(), fx = vfx.WEAPON_VFX_MODULES[id](T, m.layer, { seed: 5 });
    fx.draw([{ at: 0, anchor: m.ground, vfx: { [id]: {} } }], vfx.META[id].params.duration.default*.4);
    m.layer.traverse(o => { if (o.isMesh) o.visible = false; });
    const covered = differ(m.read(), blank);
    fx.dispose(); m.end();
    return covered;
  })])));
  for (const [name, [one, three]] of Object.entries(share)) assert.ok(one > 0 && three > .6*one && three < 1.6*one, `${name}: ${one}% at 1, ${three}% at 3`);
  await page.close();
});

test('the paused demo redraws after a lost context and follows an interrupted sound context', { timeout: 60_000 }, async () => {
  const { page } = await host.page('/docs/examples/weapon-ultimate.html', { viewport: { width: 420, height: 720 } });
  await page.waitForFunction(() => window.weaponUltimate);
  await page.getByLabel('Quality').selectOption('mobile');
  const draws = await page.evaluate(async () => {
    const { renderer } = weaponUltimate, canvas = renderer.domElement, gl = renderer.getContext();
    const loss = gl.getExtension('WEBGL_lose_context');
    const tick = () => new Promise(resolve => setTimeout(resolve, 60));
    loss.loseContext(); await tick();
    const restored = new Promise(resolve => canvas.addEventListener('webglcontextrestored', resolve, { once: true }));
    loss.restoreContext(); await restored;
    // Three.js starts a new counter with the new context.
    for (let i = 0; i < 100 && !renderer.info.render.frame; i++) await tick();
    return renderer.info.render.frame;
  });
  assert.ok(draws > 0, 'the restored canvas stays blank');
  await page.evaluate(() => { const Real = AudioContext; window.AudioContext = class extends Real { constructor(...a) { super(...a); window.heard = this; } }; });
  await page.getByRole('button', { name: 'Enable sound' }).click();
  await page.getByRole('button', { name: 'Sound enabled' }).waitFor();
  await page.evaluate(() => heard.suspend());
  await page.getByRole('button', { name: 'Enable sound' }).waitFor();
  await page.evaluate(() => heard.resume());
  await page.getByRole('button', { name: 'Sound enabled' }).waitFor({ timeout: 5000 });
  assert.equal(await page.getByRole('button', { name: 'Mute', exact: true }).isEnabled(), true);
  await page.close();
});
