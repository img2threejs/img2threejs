// What the polished presets must show on screen, on desktop and at 390 px.
import assert from 'node:assert/strict';
import { after, before, test } from 'node:test';
import { openBrowser, releases } from './vfx-page.mjs';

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

// The Void preset's own lens, seen straight on, with one green mark behind it or in front of it.
async function lensBench(source, positionFirst = false) {
  const opened = await host.page('/', { viewport: { width: 300, height: 300 } });
  await opened.page.evaluate(async ({ source, positionFirst }) => {
    const three = await import(source), vfx = await import('/runtime/vfx/index.mjs');
    const T = positionFirst ? { ...three, REVISION: '164' } : three, N = 256;
    window.look = ({ target = false, depth = false, front = false, effects } = {}) => {
      const renderer = new T.WebGLRenderer({ preserveDrawingBuffer: true }), gl = renderer.getContext();
      renderer.setSize(N, N);
      if (positionFirst) {
        const copy = renderer.copyFramebufferToTexture.bind(renderer);
        renderer.copyFramebufferToTexture = (position, texture, level = 0) => copy(texture, position, level + 0*texture.image.width);
      }
      const scene = new T.Scene(), layer = new T.Group(), ground = new T.Object3D();
      scene.add(layer, ground);
      const screen = target ? new T.WebGLRenderTarget(N, N) : null;
      const prepass = depth ? new T.WebGLRenderTarget(N, N, { depthTexture: new T.DepthTexture(N, N) }) : null;
      const skill = vfx.createWeaponSkill(T, { parent: layer, weapon: ground, anchors: { ground }, preset: 'void-collapse',
        quality: 'mobile', effects, depthTexture: prepass?.depthTexture });
      skill.seek(.7, 0);
      const lens = layer.getObjectByName('Event horizon');
      layer.traverse(o => { if (o !== lens && (o.isMesh || o.isPoints)) o.visible = false; });
      scene.updateMatrixWorld(true);
      // The picture is 2.5 lens radii wide, with the lens in the middle.
      const centre = lens.getWorldPosition(new T.Vector3()), R = lens.getWorldScale(new T.Vector3()).x, half = 1.25*R;
      const camera = new T.OrthographicCamera(-half, half, half, -half, .1, 40);
      camera.position.copy(centre); camera.position.z += 20;
      const mark = new T.Mesh(front ? new T.PlaneGeometry(.12*R, 3*R) : new T.PlaneGeometry(3*R, .06*R), new T.MeshBasicMaterial({ color: 0x00ff00 }));
      mark.position.copy(centre).add(front ? new T.Vector3(.55*R, 0, 5) : new T.Vector3(0, -.5*R, -5));
      scene.add(mark);
      const read = (showMark, showLens) => {
        mark.visible = showMark; lens.visible = false;
        if (prepass) { renderer.setRenderTarget(prepass); renderer.render(scene, camera); }
        lens.visible = showLens;
        renderer.setRenderTarget(screen); renderer.render(scene, camera);
        const px = new Uint8Array(N*N*4);
        if (screen) renderer.readRenderTargetPixels(screen, 0, 0, N, N, px); else gl.readPixels(0, 0, N, N, gl.RGBA, gl.UNSIGNED_BYTE, px);
        return px;
      };
      const own = read(true, false), bare = read(false, true), both = read(true, true);
      // Straight down from the centre, where the hole has no light of its own: how far out is the mark, in lens radii?
      let sum = 0, weight = 0, copies = 0, size = 0;
      for (let y = 0; y < N/2; y++) {
        const i = (y*N + N/2)*4 + 1, green = Math.max(0, both[i]-bare[i]);
        sum += green*2.5*(N/2 - y - .5)/N; weight += green;
      }
      for (let i = 1; i < N*N*4; i += 4) { size += own[i] > 24; copies += both[i]-bare[i] > 24 && own[i] <= 24; }
      const out = { at: sum/weight, weight, copies, size, refraction: lens.material.uniforms.refraction.value, error: gl.getError() };
      skill.dispose(); screen?.dispose(); prepass?.dispose(); renderer.dispose(); renderer.forceContextLoss();
      return out;
    };
  }, { source, positionFirst });
  return opened;
}
const pinned = '/node_modules/three/build/three.module.js';
const pushed = ({ at }) => at > .58 && at < .75, straight = ({ at }) => Math.abs(at - .5) < .03;

test('the void hole pushes the picture behind it outward, unless the host turns bending off', { timeout: 60_000 }, async () => {
  const { page, errors } = await lensBench(pinned);
  const seen = await page.evaluate(() => ({ canvas: look(), depth: look({ depth: true }), target: look({ target: true }),
    off: look({ effects: { energy: { bend: false } } }) }));
  const text = JSON.stringify(seen);
  for (const { weight, error } of Object.values(seen)) assert.ok(weight > 200 && error === 0, text);
  assert.ok(pushed(seen.canvas), `the line at half the radius must move outward: ${text}`);
  assert.ok(pushed(seen.depth), `a depth texture must not stop the bending: ${text}`);
  assert.ok(straight(seen.target) && straight(seen.off), text);
  assert.deepEqual(errors, []);
  await page.close();
});

test('the void hole does not repeat something in front of it once it knows the scene depth', { timeout: 60_000 }, async () => {
  const { page, errors } = await lensBench(pinned);
  const seen = await page.evaluate(() => ({ plain: look({ front: true }), depth: look({ front: true, depth: true }),
    off: look({ front: true, effects: { energy: { bend: false } } }) }));
  const text = JSON.stringify(seen);
  assert.ok(seen.plain.copies > 50, `the copy without depth is the documented limit: ${text}`);
  for (const { size, error } of Object.values(seen)) assert.ok(size > 500 && error === 0, text);
  assert.equal(seen.depth.refraction, 1, text);
  assert.equal(seen.depth.copies, 0, text);
  assert.equal(seen.off.copies, 0, text);
  assert.deepEqual(errors, []);
  await page.close();
});

// On an even background bending changes nothing, so any pixel the strip alters outside itself is a copy, a hole or a rim.
for (const [name, source] of [['the installed release', pinned], ...releases.map((folder, i) => [folder.split('/').at(-1), `/releases/${i}/three.module.js`])]) {
  test(`with scene depth a strip in front of the void hole leaves no trace beside itself with ${name}`, { timeout: 60_000 }, async () => {
    const { page, errors } = await lensBench(source);
    const seen = await page.evaluate(async source => {
      const T = await import(source), vfx = await import('/runtime/vfx/index.mjs'), N = 240, out = [];
      for (const [antialias, depth] of [[false, false], [false, true], [true, true]]) {
        const renderer = new T.WebGLRenderer({ antialias, preserveDrawingBuffer: true }), gl = renderer.getContext();
        renderer.setSize(N, N);
        const scene = new T.Scene(), layer = new T.Group(), ground = new T.Object3D();
        scene.add(layer, ground); scene.background = new T.Color(0x2040a0);
        const prepass = new T.WebGLRenderTarget(N, N, { depthTexture: new T.DepthTexture(N, N) });
        const skill = vfx.createWeaponSkill(T, { parent: layer, weapon: ground, anchors: { ground }, preset: 'void-collapse', quality: 'mobile',
          depthTexture: depth ? prepass.depthTexture : undefined });
        skill.seek(.7, 0);
        const lens = layer.getObjectByName('Event horizon');
        layer.traverse(o => { if (o !== lens && (o.isMesh || o.isPoints)) o.visible = false; });
        scene.updateMatrixWorld(true);
        const centre = lens.getWorldPosition(new T.Vector3()), half = 1.25*lens.getWorldScale(new T.Vector3()).x, pixel = 2*half/N;
        const camera = new T.OrthographicCamera(-half, half, half, -half, .1, 40);
        camera.position.copy(centre); camera.position.z += 20;
        const strip = new T.Mesh(new T.PlaneGeometry(1, 4*half), new T.MeshBasicMaterial({ color: 0xffff00 }));
        scene.add(strip);
        const read = (showStrip, showLens) => {
          strip.visible = showStrip; lens.visible = false;
          renderer.setRenderTarget(prepass); renderer.render(scene, camera);
          lens.visible = showLens;
          renderer.setRenderTarget(null); renderer.render(scene, camera);
          const px = new Uint8Array(N*N*4);
          gl.readPixels(0, 0, N, N, gl.RGBA, gl.UNSIGNED_BYTE, px);
          return px;
        };
        const plain = read(false, false), bare = read(false, true);
        for (const width of [1, 12]) for (const tilt of [0, .35]) for (const offset of [0, .3, .6]) {
          strip.scale.x = width*pixel; strip.rotation.z = tilt;
          strip.position.copy(centre).add(new T.Vector3((52 + width/2 + offset)*pixel, 0, 5));
          const own = read(true, false), both = read(true, true);
          let size = 0, traces = 0, worst = 0;
          for (let i = 0; i < N*N*4; i += 4) {
            const differs = (a, b) => Math.max(Math.abs(a[i]-b[i]), Math.abs(a[i+1]-b[i+1]), Math.abs(a[i+2]-b[i+2]));
            if (differs(own, plain) > 0) { size++; continue; }
            const trace = differs(both, bare);
            traces += trace > 3; worst = Math.max(worst, trace);
          }
          out.push({ antialias, depth, width, tilt, offset, size, traces, worst, bent: lens.material.uniforms.refraction.value, error: gl.getError() });
        }
        skill.dispose(); prepass.dispose(); renderer.dispose(); renderer.forceContextLoss();
      }
      return out;
    }, source);
    for (const { depth, width, size, traces, bent, error, ...rest } of seen) {
      const text = JSON.stringify({ depth, width, size, traces, ...rest });
      assert.ok(size >= 239*width && bent === 1 && error === 0, text);
      if (depth) assert.equal(traces, 0, text); else assert.ok(traces > 50, `the copy without depth is the documented limit: ${text}`);
    }
    assert.deepEqual(errors, []);
    await page.close();
  });
}

// CI installs one Three.js, so the older argument order is imitated there. IMG2_VFX_THREE adds real releases.
for (const [name, source, positionFirst] of [['the installed release', pinned], ['the argument order before r165', pinned, true],
  ...releases.map((folder, i) => [folder.split('/').at(-1), `/releases/${i}/three.module.js`])]) {
  test(`the void hole draws on the canvas and in a target with ${name}`, { timeout: 60_000 }, async () => {
    const { page, errors } = await lensBench(source, positionFirst);
    const seen = await page.evaluate(() => [look({ target: true }), look(), look({ target: true })]);
    const text = JSON.stringify(seen), [before, canvas, after] = seen;
    for (const { weight, error } of seen) assert.ok(weight > 200 && error === 0, text);
    assert.ok(pushed(canvas) && canvas.refraction === 1, text);
    assert.ok([before, after].every(flat => straight(flat) && flat.refraction === 0), text);
    assert.deepEqual(errors, []);
    await page.close();
  });
}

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
