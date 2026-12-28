import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { mkdir, readFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';
import { after, before, test } from 'node:test';
import { pathToFileURL } from 'node:url';

const shots = process.env.IMG2_VFX_ENERGY_EVIDENCE;
const baseline = process.env.IMG2_VFX_ENERGY_BASELINE;
const layeredTimes = [['m100',-.1],['contact',0],['p050',.05],['p150',.15],['p400',.4],['p1000',1]];
const ids = ['lightning', 'energy', 'fire', 'shockwave'];
const sheetTimes = {
  lightning: [0.12, 0.245, 0.43, 0.82, 1], energy: [0.26, 0.72, 0.81, 0.93, 1],
  fire: [0.05, 0.18, 0.40, 0.82, 1], shockwave: [0.023, 0.09, 0.25, 0.63, 1],
};
const samples = [0.245, 0.50, 0.30, 0.20];
const build = dirname(createRequire(import.meta.url).resolve('three'));
const routes = new Map([
  ...['three.module.js', 'three.core.js'].map(name => [`/three/${name}`, join(build, name)]),
  ...['runtime/scripts/action-fx.mjs', ...['core', ...ids].map(id => `runtime/vfx/${id}.mjs`)]
    .map(path => [`/${path}`, new URL(`../${path}`, import.meta.url)]),
  ...(baseline ? ['core', ...ids].map(id => [`/baseline/${id}.mjs`,join(baseline,id+'.mjs')]) : []),
]);
const html = `<!doctype html><html lang="en"><meta charset="utf-8"><title>VFX stage</title>
<style>html{background:#070b15}body{margin:0}canvas{display:block}</style>
<script type="module">
import * as T from '/three/three.module.js';
import { createActionClock } from '/runtime/scripts/action-fx.mjs';
const scene = new T.Scene();
const fxLayer = new T.Group(); scene.add(fxLayer);
const camera = new T.PerspectiveCamera(42, innerWidth/innerHeight, 0.1, 100);
const renderer = new T.WebGLRenderer({ antialias:true, preserveDrawingBuffer:true });
renderer.setSize(innerWidth, innerHeight); document.body.append(renderer.domElement);
renderer.toneMapping=T.ACESFilmicToneMapping;
scene.background = new T.Color('#070b15');
scene.fog = new T.FogExp2('#070b15', 0.046);
scene.add(new T.HemisphereLight('#bcd5fc', '#554541', .77));
const lamp = new T.DirectionalLight('#ffdfad', 1.85); lamp.position.set(-2, 6, 4); scene.add(lamp);
const rim = new T.DirectionalLight('#84baff', 1.44); rim.position.set(3, 2, -5); scene.add(rim);
const material = (color, metalness = 0.5, roughness = 0.38) => new T.MeshStandardMaterial({color,metalness,roughness});
const stone = material('#44454a', .05, .98), edge = material('#667b8f', .55), steel = material('#425260', .55);
const brass = material('#9c6f3e', 0.72), wrap = material('#25191f', 0.1), inlay = material('#225366', 0.36);
const tile=document.createElement('canvas'); tile.width=tile.height=256;
const ctx=tile.getContext('2d'), grain=ctx.createImageData(256,256);
function hash(x,y) { let k=Math.imul(x+419,1597334677)^Math.imul(y+1681,3812015801); k=Math.imul(k^(k>>>16),2246822519); return ((k^(k>>>13))>>>0)/4294967296; }
function noise(x,y,n) {
  let i=Math.floor(x),j=Math.floor(y),a=x-i,b=y-j;
  a*=a*(3-2*a); b*=b*(3-2*b);
  const h=(x,y)=>hash(((x%n)+n)%n,((y%n)+n)%n);
  return T.MathUtils.lerp(T.MathUtils.lerp(h(i,j),h(i+1,j),a),T.MathUtils.lerp(h(i,j+1),h(i+1,j+1),a),b);
}
for(let y=0;y<256;y++) for(let x=0;x<256;x++) {
  const p=(y*256+x)*4, clump=noise(x/8,y/8,32), coarse=noise(x/32,y/32,8);
  const shade=85+72*coarse+70*clump+59*(hash(x,y)-.5);
  grain.data.set([shade*1.03,shade,shade*.95,255],p);
}
ctx.putImageData(grain,0,0);
const dirt=new T.CanvasTexture(tile); dirt.colorSpace=T.SRGBColorSpace;
dirt.wrapS=dirt.wrapT=T.RepeatWrapping; dirt.repeat.set(28,28);
stone.map=dirt; stone.bumpMap=dirt; stone.bumpScale=.038;
const ground = new T.Mesh(new T.PlaneGeometry(140,140),stone); ground.rotation.x=-Math.PI/2;
ground.position.y=-.025; scene.add(ground);
const anchor = new T.Object3D(), charge = new T.Object3D();
anchor.position.set(-.69,0,-.17); scene.add(anchor);
const hammer = new T.Group(); scene.add(hammer);
function block(x,y,z,sx,sy,sz,mat) {
  const mesh = new T.Mesh(new T.BoxGeometry(sx,sy,sz),mat);
  mesh.position.set(x,y,z); hammer.add(mesh); return mesh;
}
function cylinder(y,top,bottom,h,mat) {
  const mesh = new T.Mesh(new T.CylinderGeometry(top,bottom,h,10),mat);
  mesh.position.y=y; hammer.add(mesh);
}
block(0,0.48,0,1.9,0.85,0.8,steel);
for(const s of [-1,1]) {
  block(s*0.79,0.48,0,0.28,0.92,0.89,edge);
  block(s*1.0,0.48,0,0.16,0.74,0.77,brass);
  for(const z of [-0.413,0.413]) {
    block(s*0.60,0.49,z,0.065,0.62,0.035,brass);
    block(0,0.49,z,0.36,0.36,0.045,inlay).rotation.z=Math.PI/4;
  }
}
block(0,0.94,0,0.56,0.21,0.52,brass);
cylinder(1.89,0.097,0.145,1.7,steel); cylinder(2.34,0.142,0.143,0.69,wrap);
for(let i=0;i<7;i++) cylinder(2.03+i*0.10,0.146,0.146,0.023,brass);
cylinder(2.77,0.145,0.14,0.17,steel); cylinder(2.88,0.10,0.157,0.099,brass);
hammer.rotation.z = .76; hammer.rotation.y = -.32; hammer.position.set(.1,.57,0);
charge.position.set(0,.48,0); hammer.add(charge);
const fireSocket=new T.Object3D();
fireSocket.position.set(0,.13,0); scene.add(fireSocket);

function setCamera(id) {
  const narrow = innerWidth < 500;
  const framing = id === 'energy' ? [2.9,2.45,6.1,1.13] : id === 'fire' ? [3.5,2.7,6.4,1.3] :
    id === 'shockwave' ? [4.7,4.25,7.4,.76] : id==='layered' ? [3.2,2.92,7,1.44] : [3.6,2.8,7.7,1.95];
  const [x,y,z,aim] = framing;
  camera.position.set(x,y,z).multiplyScalar(narrow ? 1.15 : 1);
  camera.lookAt(-.32,aim,0); camera.updateMatrixWorld();
}
const render = () => renderer.render(scene,camera);
const image = () => renderer.domElement.toDataURL();
const usage = () => ({ geometries: renderer.info.memory.geometries, textures: renderer.info.memory.textures,
  programs: renderer.info.programs.length });
const make = async (id, quality, seed, at = 0, options = {}, target = anchor, base = false) => {
  const module = await import((base ? '/baseline/' : '/runtime/vfx/')+id+'.mjs');
  const fx = module['create'+id[0].toUpperCase()+id.slice(1)](T,fxLayer,{quality,seed});
  const duration = options.duration ?? module.META.params.duration.default;
  return {fx, cue:{at,anchor:target,vfx:{[id]:options}},duration};
};
window.check = async (id,quality,moment) => {
  setCamera(id);
  if (id==='lightning') {
    // The application's StandardMaterials cache one program per light count.
    // Warm that caller-owned variant before measuring the adapter's allocations.
    const warmup = new T.PointLight(0xffffff,1,1);
    scene.add(warmup); render(); scene.remove(warmup); warmup.dispose();
  }
  render(); const baseline=image(), original=usage();
  const base = {...renderer.info.render};
  const a=await make(id,quality,159); render();
  const time=moment*a.duration;
  const clock=createActionClock({duration:a.duration+1,cues:[a.cue]},{visual:a.fx});
  clock.seek(time,0); render(); const direct=image(), stats=a.fx.stats(), used=usage();
  const calls=renderer.info.render.calls-base.calls, tris=renderer.info.render.triangles-base.triangles;
  clock.stop(); render(); const clear=image(), clearing=usage();
  clock.play(0);
  for(let i=1;i<16;i++) clock.advance(time*i/16); clock.advance(time);
  render(); const stepped=image();
  clock.seek(a.duration,1); render(); const end=image();
  clock.dispose(); clock.dispose(); render(); const disposed=usage();
  const b=await make(id,quality,159); b.fx.draw([b.cue],time); render(); const equal=image(); b.fx.dispose();
  const c=await make(id,quality,982); c.fx.draw([c.cue],time); render(); const unequal=image(); c.fx.dispose();
  return {visible:direct!==baseline, stepped:direct===stepped, equal:direct===equal,
    different:direct!==unequal, end:end===baseline, clear:clear===baseline,
    original, used, clearing, disposed, calls, tris, stats};
};
let captured = [];
const contact=1.3;
window.captureClean = () => {
  setCamera('layered');
  fxLayer.visible=false; render(); fxLayer.visible=true;
};
window.capture = async (id,quality,fraction,base=false,seed=159) => {
  setCamera(id);
  for(const entry of captured) entry.fx.dispose();
  if(id==='layered') {
    captured=await Promise.all([
      make('lightning',quality,159,contact-(base ? .269 : .242),{duration:1.1,height:8.8,width:.066,reach:5.75,
        intensity:1.13,...(base?{}:{mass:1})},anchor,base),
      make('energy',quality,418,contact-1.29*.744,{duration:1.29,radius:1.08,color:'#59b7ff',
        ...(base?{}:{shape:'hammer'})},charge,base),
      make('fire',quality,722,contact-(base ? .25 : .052),{height:2.44,radius:1.92,intensity:1.42,duration:1.04,
        ...(base?{}:{mode:'burst',clearance:1.15})},fireSocket,base),
      make('shockwave',quality,880,contact-(base ? .13 : .023),{radius:6.6,height:2.3,color:'#92bcfa',dust:.97,
        intensity:1.38},anchor,base),
    ]);
  } else {
    const exhibit={lightning:{height:8.8,reach:5.1,mass:1}, energy:{radius:1.08,shape:'hammer'},
      fire:{mode:'plume',clearance:1.13,radius:1.36}, shockwave:{radius:5.8,height:2.4,dust:.98}};
    const target=id==='energy'?charge:id==='fire'?fireSocket:anchor;
    captured=[await make(id,quality,seed,0,exhibit[id],target)];
  }
  const time=id==='layered'?contact+fraction:fraction*captured[0].duration;
  for(const entry of captured) entry.fx.draw([entry.cue],time);
  render();
};
</script></html>`;
let server, url, browser;

before(async () => {
  server = createServer(async (req, res) => {
    if (req.url === '/') return res.writeHead(200, { 'Content-Type': 'text/html' }).end(html);
    const path = routes.get(req.url);
    if (!path) return res.writeHead(404).end();
    try {
      const source = await readFile(path);
      res.writeHead(200, { 'Content-Type': 'text/javascript' }).end(source);
    }
    catch { res.writeHead(404).end(); }
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  url = `http://127.0.0.1:${server.address().port}`;
  const args = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader'];
  const cloak = process.env.IMG2_ACTION_CLOAK_MODULE;
  if (cloak) {
    const { launch } = await import(pathToFileURL(cloak));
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

async function openStage(t, width, height) {
  const page = await browser.newPage({ viewport: { width, height } });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  page.on('console', message => { if (message.type() === 'error' && message.text().includes('THREE.')) errors.push(message.text()); });
  t.after(async () => { await page.close(); assert.deepEqual(errors, []); });
  await page.goto(url);
  await page.waitForFunction(() => typeof window.check === 'function');
  return page;
}

for (const [index, id] of ids.entries()) {
  test(`${id}: rendered pixels, renderer budget counts and GPU teardown`, { timeout: 30_000 }, async t => {
    for (const quality of ['mobile', 'desktop', 'cinematic']) {
      const page = await openStage(t, quality === 'mobile' ? 390 : 540, 390);
      const result = await page.evaluate(([id, quality, time]) => window.check(id, quality, time), [id, quality, samples[index]]);
      for (const key of ['visible', 'stepped', 'equal', 'different', 'end', 'clear']) assert.equal(result[key], true, `${quality}: ${key}`);
      assert.ok(result.used.geometries > result.original.geometries, 'GPU geometry was not exercised');
      assert.ok(result.used.programs > result.original.programs, 'effect shader was not exercised');
      assert.deepEqual(result.disposed, result.original);
      assert.deepEqual(result.clearing, result.used, 'clear retains reusable allocations');
      assert.equal(result.calls, result.stats.drawCalls);
      assert.equal(result.tris, result.stats.triangles);
      await page.close();
    }
  });
}

test('renders the five authored phases, each mobile frame, and a stacked hammer impact', { timeout: 60_000 }, async t => {
  const desktop = await openStage(t, 660, 460), mobile = await openStage(t, 390, 460);
  async function capture(page, id, quality, fraction, label, seed) {
    const { hash, width } = await page.evaluate(async ([id, quality, fraction, seed]) => {
      await window.capture(id, quality, fraction, false, seed);
      const canvas = document.querySelector('canvas');
      const png = await new Promise(resolve => canvas.toBlob(resolve));
      const digest = await crypto.subtle.digest('SHA-256', await png.arrayBuffer());
      return { hash: Array.from(new Uint8Array(digest)).join(','), width: canvas.width };
    }, [id, quality, fraction, seed]);
    assert.equal(width, quality === 'mobile' ? 390 : 660);
    if (shots) await page.locator('canvas').screenshot({ path: join(shots, label+'.png') });
    return hash;
  }
  for (const id of ids) {
    const unique = new Set();
    for (const [i, at] of sheetTimes[id].entries()) unique.add(await capture(desktop, id, 'desktop', at, id+'-'+i));
    assert.equal(unique.size, 5, `${id}: duplicate phase frames`);
    await capture(mobile, id, 'mobile', id === 'energy' ? 0.61 : sheetTimes[id][2], id+'-mobile');
  }
  for (const [page, quality] of [[desktop, 'desktop'], [mobile, 'mobile']]) {
    const unique = new Set();
    for (const [label, at] of layeredTimes) {
      unique.add(await capture(page, 'layered', quality, at, `layered-${quality}-${label}`));
    }
    assert.equal(unique.size, layeredTimes.length, `${quality}: duplicate layered frame`);
    if (shots) {
      await page.evaluate(() => window.captureClean());
      await page.locator('canvas').screenshot({ path:join(shots,`layered-${quality}-clean.png`) });
    }
  }
  const bolts = new Set();
  for (const [i, seed] of [3, 17, 42, 159, 512, 982].entries()) {
    bolts.add(await capture(desktop, 'lightning', 'desktop', i % 2 ? .3 : .235, `lightning-seed-${seed}`, seed));
  }
  assert.equal(bolts.size, 6, 'different seeds must draw different bolts');
  await capture(desktop, 'layered', 'desktop', 0, 'layered-impact');
  if (baseline && shots) {
    await desktop.evaluate(() => window.capture('layered','desktop',0,true));
    await desktop.locator('canvas').screenshot({ path:join(shots,'layered-before.png') });
  }
});
