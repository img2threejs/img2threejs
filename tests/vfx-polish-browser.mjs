// What the polished presets must show on screen, on desktop and at 390 px.
import assert from 'node:assert/strict';
import { after, before, test } from 'node:test';
import { openBrowser } from './vfx-page.mjs';

let host;
before(async () => { host = await openBrowser(); });
after(() => host?.close());

const views = { desktop: { width: 640, height: 560 }, '390px': { width: 390, height: 844 } };
async function demo(view) {
  const opened = await host.page('/docs/examples/weapon-ultimate.html', { viewport: views[view], reducedMotion: 'no-preference' });
  const { page } = opened;
  await page.waitForFunction(() => window.weaponUltimate);
  await page.getByLabel('Quality').selectOption('mobile');
  await page.evaluate(() => {
    const d = weaponUltimate, gl = d.renderer.getContext();
    // Colours on screen now, as [pixels, width, height].
    window.shot = () => {
      d.renderer.render(d.scene, d.camera);
      const w = gl.drawingBufferWidth, h = gl.drawingBufferHeight, px = new Uint8Array(w*h*4);
      gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px);
      return [px, w, h];
    };
    window.without = (objects, draw) => {
      const seen = objects.map(o => o.visible);
      for (const o of objects) o.visible = false;
      const result = draw();
      objects.forEach((o, i) => { o.visible = seen[i]; });
      return result;
    };
    // Where showing `objects` changes the picture, and by how much.
    window.adds = (objects, floor = 10) => {
      const [now, w, h] = shot(), [bare] = without(objects, shot);
      let sum = 0, count = 0, edge = 0, peak = 0;
      const box = [1, 1, 0, 0], mask = new Uint8Array(w*h);
      for (let i = 0; i < w*h; i++) {
        const j = i*4, light = Math.max(0, now[j]-bare[j]) + Math.max(0, now[j+1]-bare[j+1]) + Math.max(0, now[j+2]-bare[j+2]);
        const change = Math.max(Math.abs(now[j]-bare[j]), Math.abs(now[j+1]-bare[j+1]), Math.abs(now[j+2]-bare[j+2]));
        if (change <= floor) continue;
        const x = i % w, y = Math.floor(i/w);
        mask[i] = 1; sum += light; count++; peak = Math.max(peak, light);
        if (x < 2 || y < 2 || x > w-3 || y > h-3) edge = Math.max(edge, light);
        box[0] = Math.min(box[0], x/w); box[1] = Math.min(box[1], y/h); box[2] = Math.max(box[2], x/w); box[3] = Math.max(box[3], y/h);
      }
      return { sum: sum/(w*h), share: count/(w*h), edge, peak, box, mask };
    };
    window.shaded = word => { const found = []; d.effects.traverse(o => { if (o.material?.fragmentShader?.includes(word)) found.push(o); }); return found; };
  });
  return opened;
}

test('drifting dust has no repeating dot pattern', { timeout: 60_000 }, async () => {
  const { page } = await host.page('/', { viewport: { width: 300, height: 300 } });
  const rebound = await page.evaluate(async () => {
    const T = await import('/node_modules/three/build/three.module.js');
    const { createDestruction } = await import('/runtime/vfx/destruction.mjs');
    const scene = new T.Scene(), fx = createDestruction(T, scene, { quality: 'mobile' });
    let puff; scene.traverse(o => { if (o.geometry?.attributes.dust) puff ??= o; });
    const N = 96, renderer = new T.WebGLRenderer(), camera = new T.OrthographicCamera(-1, 1, .68, -.68, -50, 50), target = new T.WebGLRenderTarget(N, N, { type: T.FloatType });
    const card = new T.Mesh(puff.geometry.clone(), puff.material.clone());
    card.frustumCulled = false; card.geometry.instanceCount = 1;
    card.material.toneMapped = false; card.material.blending = T.NoBlending;
    card.material.uniforms.stone.value.set(1, 1, 1); card.material.uniforms.heat.value = 0; card.material.uniforms.debrisFade.value = 1;
    const stage = new T.Scene(); stage.add(card);
    const px = new Float32Array(N*N*4), steps = 26, puffs = 16, curves = Array.from({ length: 12 }, () => new Float64Array(steps));
    for (let k = 0; k < puffs; k++) {
      const dust = card.geometry.attributes.dust, size = .92;
      dust.setXYZW(0, 0, 0, k*.77 + .13, 1); dust.needsUpdate = true;
      camera.left = -size; camera.right = size; camera.top = size*.68; camera.bottom = -size*.68; camera.updateProjectionMatrix();
      renderer.setRenderTarget(target); renderer.render(stage, camera);
      renderer.readRenderTargetPixels(target, 0, 0, N, N, px);
      // Tone inside the puff, away from its soft edge; correlate it with itself, shifted.
      const inside = (x, y) => (x-N/2)**2 + (y-N/2)**2 < (.36*N)**2;
      let mean = 0, n = 0;
      for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) if (inside(x, y)) { mean += px[(y*N+x)*4]; n++; }
      mean /= n;
      const at = (x, y) => px[(y*N+x)*4] - mean;
      curves.forEach((curve, a) => {
        for (let s = 0; s < steps; s++) {
          const dx = Math.round(s*Math.cos(a*Math.PI/12)), dy = Math.round(s*Math.sin(a*Math.PI/12));
          let both = 0, one = 0, two = 0;
          for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) if (inside(x, y) && inside(x+dx, y+dy)) {
            const p = at(x, y), q = at(x+dx, y+dy); both += p*q; one += p*p; two += q*q;
          }
          curve[s] += both / Math.sqrt(one*two) / puffs;
        }
      });
    }
    fx.dispose();
    // A lattice comes back into step with itself; cloud does not.
    return Math.max(...curves.map(curve => { let low = 1, back = 0; for (const c of curve) { low = Math.min(low, c); back = Math.max(back, c-low); } return back; }));
  });
  assert.ok(rebound < .35, `the dust repeats: correlation climbs back by ${rebound.toFixed(2)}`);
  await page.close();
});

for (const view of Object.keys(views)) {
  test(`three soul cuts read as three, each stronger, the last whole in the frame (${view})`, { timeout: 90_000 }, async () => {
    const { page, errors } = await demo(view);
    const cuts = await page.evaluate(() => {
      const d = weaponUltimate;
      d.setPreset('soul-reaper');
      return [[.74, .80, .86], [1.08, 1.15, 1.22], [1.66, 1.71, 1.76]].map(times => {
        const seen = times.map(t => { d.seek(t); const { mask, ...rest } = adds(shaded('sheds')); return rest; });
        return { sum: Math.max(...seen.map(s => s.sum)), share: Math.max(...seen.map(s => s.share)),
          edge: Math.max(...seen.map(s => s.edge)), peak: Math.max(...seen.map(s => s.peak)) };
      });
    });
    const text = JSON.stringify(cuts);
    assert.ok(cuts[0].share > .008 && cuts[0].peak > 200, `the first cut is hard to see: ${text}`);
    assert.ok(cuts[1].sum > 1.15*cuts[0].sum, text);
    assert.ok(cuts[2].sum > 1.8*cuts[1].sum, text);
    assert.ok(cuts[2].edge < .2*cuts[2].peak, `the last cut leaves the frame: ${text}`);
    assert.deepEqual(errors, []);
    await page.close();
  });

  test(`the phoenix shows its whole wingspan above the hammer until it bursts (${view})`, { timeout: 90_000 }, async () => {
    const { page, errors } = await demo(view);
    const seen = await page.evaluate(() => {
      const d = weaponUltimate;
      d.setPreset('phoenix-rebirth');
      return [1.7, 2, 2.3, 2.6, 2.9].map(t => {
        d.seek(t);
        const bird = d.scene.getObjectByName('Ultimate spirit');
        const shown = adds([bird]), open = without([d.hammer], () => adds([bird]));
        let both = 0, all = 0;
        for (let i = 0; i < open.mask.length; i++) if (open.mask[i]) { all++; both += shown.mask[i]; }
        return { t, box: shown.box, share: shown.share, clear: both/all };
      });
    });
    for (const { t, box, share, clear } of seen) {
      const text = `${t} s: box ${box.map(x => x.toFixed(3))}, share ${share.toFixed(4)}, clear ${clear.toFixed(3)}`;
      assert.ok(share > .01, text);
      assert.ok(box[0] > .01 && box[1] > .01 && box[2] < .99 && box[3] < .99, `the bird is cropped at ${text}`);
      assert.ok(clear > .93, `the hammer covers the bird at ${text}`);
    }
    assert.deepEqual(errors, []);
    await page.close();
  });

  test(`the void hole is whole, round and beside the hammer (${view})`, { timeout: 90_000 }, async () => {
    const { page, errors } = await demo(view);
    const holes = await page.evaluate(() => {
      const d = weaponUltimate;
      d.setPreset('void-collapse');
      return [.6, .8, 1].map(t => {
        d.seek(t);
        const lens = d.effects.getObjectByName('Event horizon');
        const [px, w, h] = without([d.hammer], shot);
        const centre = lens.getWorldPosition(d.camera.position.clone()).project(d.camera);
        const cx = (centre.x*.5+.5)*w, cy = (centre.y*.5+.5)*h, radii = [];
        const dark = (x, y) => { const i = (Math.round(y)*w + Math.round(x))*4; return x >= 0 && y >= 0 && x < w && y < h && px[i]+px[i+1]+px[i+2] < 60; };
        // Up and sideways only: the bright disc crosses the lower half.
        for (let a = 0; a <= 24; a++) { const u = Math.PI*(.2 + .6*a/24); let r = 0; while (r < w && dark(cx + r*Math.cos(u), cy + r*Math.sin(u))) r += .5; radii.push(r); }
        const mean = radii.reduce((a, b) => a + b)/radii.length;
        return { t, mean: mean/h, wobble: (Math.max(...radii) - Math.min(...radii))/mean, left: (cx - mean*1.25)/w, right: (cx + mean*1.25)/w };
      });
    });
    for (const hole of holes) {
      const text = JSON.stringify(hole);
      assert.ok(hole.mean > .05, text);
      assert.ok(hole.wobble < .12, `the outline is lumpy: ${text}`);
      assert.ok(hole.left > .005 && hole.right < 1, `the hole is cropped: ${text}`);
    }
    assert.deepEqual(errors, []);
    await page.close();
  });
}
