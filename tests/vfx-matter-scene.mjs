import * as THREE from '/three/three.module.js';
import { createActionClock } from '../runtime/scripts/action-fx.mjs';
import { createSmoke, META as smoke } from '../runtime/vfx/smoke.mjs';
import { createParticles, META as particles } from '../runtime/vfx/particles.mjs';
import { createAtmosphere, META as atmosphere } from '../runtime/vfx/atmosphere.mjs';
import { createDestruction, META as destruction } from '../runtime/vfx/destruction.mjs';

const modules = { smoke: [createSmoke, smoke], particles: [createParticles, particles],
  atmosphere: [createAtmosphere, atmosphere], destruction: [createDestruction, destruction] };
const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1);
renderer.toneMapping = THREE.ACESFilmicToneMapping;
const scene = new THREE.Scene();
scene.background = new THREE.Color('#131824');
const camera = new THREE.PerspectiveCamera(40, 1, 0.1, 280);
const anchor = new THREE.Object3D();
const effects = new THREE.Group();
scene.add(anchor, effects);
scene.add(new THREE.HemisphereLight('#9bb5e6', '#302019', 2.0));
function light(color, intensity, x, y, z) {
  const key = new THREE.DirectionalLight(color, intensity);
  key.position.set(x, y, z);
  scene.add(key);
}
light('#b6ddff', 2.7, -5, 7, -6);
light('#e8b890', 1.75, 5, 4, 3);

const ground = new THREE.Mesh(new THREE.PlaneGeometry(500, 500), new THREE.ShaderMaterial({
  uniforms: { haze: { value: scene.background } },
  vertexShader: `varying vec2 p;varying float d;void main(){p=position.xy;vec4 c=modelViewMatrix*vec4(position,1.);d=-c.z;gl_Position=projectionMatrix*c;}`,
  fragmentShader: `uniform vec3 haze;varying vec2 p;varying float d;
  float hash(vec2 a){return fract(sin(dot(a,vec2(31.87,159.17)))*23457.875);}
  float grain(vec2 x){vec2 f=fract(x), i=floor(x);f=f*f*(3.-2.*f);
    return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);}
  void main(){float stone=.45*grain(p*.53)+.36*grain(p*3.2)+.19*grain(p*36.);
    float vignette=.63+.46*exp(-dot(p,p)*.026);
    vec3 c=(vec3(.018,.020,.025)+stone*vec3(.019,.022,.026))*vignette;
    gl_FragColor=vec4(c,1.);
    #include <tonemapping_fragment>
    gl_FragColor.rgb = mix(gl_FragColor.rgb,haze,1.-exp(-d*d*.0016));
    #include <colorspace_fragment>
  }`,
}));
ground.rotation.x = -Math.PI / 2;
scene.add(ground);

const hammer = new THREE.Group();
const metal = new THREE.MeshStandardMaterial({ color: '#4d5d79', metalness: 0.53, roughness: 0.39 });
const rim = new THREE.MeshStandardMaterial({ color: '#938678', metalness: 0.50, roughness: 0.40 });
const leather = new THREE.MeshStandardMaterial({ color: '#30212b', roughness: 0.83 });
const crystal = new THREE.MeshStandardMaterial({ color: '#79dcff', emissive: '#1a96df', emissiveIntensity: 1.35, roughness: 0.25 });
function part(geometry, material, x, y, z) {
  const m = new THREE.Mesh(geometry, material);
  m.position.set(x, y, z);
  hammer.add(m);
  return m;
}
const head = part(new THREE.CylinderGeometry(0.62, 0.71, 2, 8, 1), metal, 0, 0, 0);
head.rotation.z = Math.PI / 2;
for (const x of [-1, 1]) {
  part(new THREE.CylinderGeometry(0.67, 0.67, 0.2, 8), rim, x, 0, 0).rotation.z = Math.PI / 2;
  part(new THREE.OctahedronGeometry(0.44), crystal, x * 1.13, 0, 0).scale.set(0.45, 1, 1);
}
part(new THREE.BoxGeometry(0.62, 0.50, 0.3), rim, 0, 0.02, 0.56);
part(new THREE.OctahedronGeometry(0.30), crystal, 0, 0.02, 0.74).scale.z = 0.48;
part(new THREE.CylinderGeometry(0.11, 0.16, 2.55, 9), leather, 0, 1.70, 0);
for (let i = 0; i < 10; i++) part(new THREE.CylinderGeometry(0.155, 0.158, 0.06, 8), rim, 0, 1.11 + i * 0.164, 0);
part(new THREE.OctahedronGeometry(0.27), metal, 0, 3.0, 0);
hammer.rotation.set(-0.3, 0.24, -0.63);
const tip = new THREE.Vector3(), vertex = new THREE.Vector3();
tip.y = Infinity;
for (const piece of hammer.children) {
  piece.updateMatrix();
  const positions = piece.geometry.attributes.position;
  for (let i = 0; i < positions.count; i++) {
    vertex.fromBufferAttribute(positions, i).applyMatrix4(piece.matrix).applyQuaternion(hammer.quaternion);
    if (vertex.y < tip.y) tip.copy(vertex);
  }
}
const strikePose = tip.negate();
hammer.position.copy(strikePose);
scene.add(hammer);

const canvas = renderer.domElement;
const depthTarget = new THREE.WebGLRenderTarget(1, 1, { depthTexture: new THREE.DepthTexture(1, 1) });
const read = width => new Uint8Array(width * canvas.height * 4);
function sample() {
  renderer.render(scene, camera);
  const gl = renderer.getContext(), pixels = read(canvas.width);
  gl.readPixels(0, 0, canvas.width, canvas.height, gl.RGBA, gl.UNSIGNED_BYTE, pixels);
  return pixels;
}
function diff(a, b) {
  let sum = 0;
  for (let i = 0; i < a.length; i += 4) if (a[i] !== b[i] || a[i + 1] !== b[i + 1] || a[i + 2] !== b[i + 2]) sum++;
  return sum;
}
function setup(w, h, orbit = 0) {
  renderer.setSize(w, h);
  camera.aspect = w / h;
  camera.position.set(6.8 + orbit, 5.3 + orbit * 0.1, 9.4 - orbit * 1.5);
  camera.lookAt(0, 1.3, 0);
  camera.updateProjectionMatrix();
}
const stats = () => [renderer.info.memory.geometries, renderer.info.memory.textures, renderer.info.programs.length].join(':');
function make(ids, quality, seed, depthTexture) {
  return ids.map(id => [id, modules[id][0](THREE, effects, { quality, seed, depthTexture })]);
}
function timeline(ids) {
  return [{ at: .25, anchor, vfx: Object.fromEntries(ids.map(id => [id, {}])) }];
}

const strikeTime = .4;
function layeredTimeline(ids) {
  const params = {
    smoke: { radius: 6.5, height: 5.16, density: .81, ...(smoke.params.heading ? { heading: -132 } : {}),
      color: '#8c7e78', lightColor: '#ffc383', light: 2.5 },
    particles: { speed: 11.5, color: '#ffa752' },
    destruction: { radius: 6.55, force: 1.42, lift: .67, color: '#625751', crackColor: '#ff9147' },
    atmosphere: { flashAt: .22, flash: 2.1, lightColor: '#a3bcf6' },
  };
  const cues = [{ at: strikeTime, anchor, vfx: Object.fromEntries(ids.filter(id => id !== 'atmosphere').map(id => [id, params[id]])) }];
  if (ids.includes('atmosphere')) cues.unshift({ at: strikeTime-.22, anchor, vfx: { atmosphere: params.atmosphere } });
  return cues;
}

function hammerPose(age) {
  const windup = Math.min(1, Math.max(0, -age/.18));
  const recoil = age > 0 ? .13*age*18*Math.exp(1-age*18) : 0;
  hammer.position.y = strikePose.y + windup**1.7*1.48 + recoil;
  hammer.rotation.z = -.63 - windup*.53 + recoil*.39;
}

function addFrame(sheet, text, src) {
  const image = new Image();
  image.src = src;
  const label = document.createElement('figcaption');
  label.textContent = text;
  const figure = document.createElement('figure');
  figure.append(image, label);
  sheet.append(figure);
}

window.matter = {
  verify(id, quality = 'desktop') {
    setup(240, 160);
    if (id === 'smoke') {
      depthTarget.setSize(canvas.width, canvas.height);
      renderer.setRenderTarget(depthTarget);
      renderer.render(scene, camera);
      renderer.setRenderTarget(null);
    }
    const baseline = sample(), resourceBaseline = stats(), baseDraws = renderer.info.render.calls;
    const baseTriangles = renderer.info.render.triangles;
    const warm = make([id], quality, 923)[0][1];
    const cues = timeline([id]);
    warm.draw(cues, 0.50);
    const direct = sample();
    const drawnResources = stats();
    const { drawCalls, triangles } = warm.stats();
    const draws = renderer.info.render.calls - baseDraws === drawCalls
      && renderer.info.render.triangles - baseTriangles === triangles;
    warm.clear();
    const clear = diff(baseline, sample()) === 0 && stats() === drawnResources;
    warm.draw(cues, cues[0].at + modules[id][1].params.duration.default + 0.001);
    const expiry = diff(baseline, sample()) === 0;
    warm.dispose();
    sample();
    let released = stats() === resourceBaseline;
    const same = make([id], quality, 923)[0][1];
    const clock = createActionClock({ duration: 8, cues }, { visual: same });
    clock.play(0);
    for (let i = 1; i <= 8; i++) { clock.advance(i / 16); renderer.render(scene, camera); }
    const exact = diff(direct, sample()) === 0;
    clock.dispose();
    const other = make([id], quality, 927)[0][1];
    other.draw(cues, 0.50);
    const seed = diff(direct, sample()) > 0;
    other.dispose();
    sample();
    released &&= stats() === resourceBaseline;
    let depthFade, borrowed = effects.children.length === 0;
    if (id === 'smoke') {
      let textureDisposed = false;
      const disposed = () => { textureDisposed = true; };
      depthTarget.depthTexture.addEventListener('dispose', disposed);
      const withDepth = make([id], quality, 923, depthTarget.depthTexture)[0][1];
      withDepth.draw(cues, 0.5);
      const softened = sample();
      depthFade = diff(direct, softened) > 0 && diff(baseline, softened) > 0;
      withDepth.dispose();
      depthTarget.depthTexture.removeEventListener('dispose', disposed);
      sample();
      borrowed &&= !textureDisposed && stats() === resourceBaseline;
    }
    return { direct: diff(direct, baseline) > 0, exact, seed, clear, expiry, released, borrowed, draws,
      finite: renderer.getContext().getError() === renderer.getContext().NO_ERROR, ...(id === 'smoke' ? { depthFade } : {}),
      resources: `${resourceBaseline} → ${drawnResources} → ${stats()}` };
  },
  damage(quality) {
    setup(240, 160);
    const baseline = sample(), baselineResources = stats();
    const [[, rubble]] = make(['destruction'], quality, 923);
    const cues = [{ at: .25, anchor, vfx: { destruction: { duration: .55, lastingDamage: true } } }];
    rubble.draw(cues, 2);
    const settled = sample();
    rubble.draw(cues, .34);
    sample();
    rubble.draw(cues, 2);
    const seek = diff(settled, sample()) === 0;
    rubble.clear();
    const clear = diff(baseline, sample()) === 0;
    rubble.draw(cues, 2);
    const redraw = diff(settled, sample()) === 0;
    rubble.dispose();
    const dispose = diff(baseline, sample()) === 0 && baselineResources === stats();
    return { changed: diff(baseline, settled), seek, clear, redraw, dispose };
  },
  shafts(quality) {
    setup(240, 160);
    const baseline = sample();
    const [[, air]] = make(['atmosphere'], quality, 923);
    const cues = [{ at: .1, anchor, vfx: { atmosphere: { haze: 0, mist: 0, shafts: 1, flashAt: .2 } } }];
    air.draw(cues, .24);
    const anticipation = diff(baseline, sample());
    air.draw(cues, .33);
    const flash = diff(baseline, sample());
    air.draw(cues, 1.6);
    const cool = diff(baseline, sample());
    const banks = [{ at: .1, anchor, vfx: { atmosphere: { flashAt: .2 } } }];
    air.draw(banks, .24);
    const withBanks = sample();
    let shade = 0;
    for (let i = 0; i < withBanks.length; i += 4) {
      shade += (baseline[i]+baseline[i+1]*2+baseline[i+2]) - (withBanks[i]+withBanks[i+1]*2+withBanks[i+2]);
    }
    air.dispose();
    return { anticipation, flash, cool, shade };
  },
  sheet(id) {
    setup(320, 226);
    const layer = make([id], 'desktop', 923)[0][1];
    const cues = timeline([id]);
    const duration = modules[id][1].params.duration.default;
    const moments = [-0.01, 0.07, 0.31, duration * 0.72, duration + 0.01];
    const sheet = document.createElement('div');
    sheet.id = 'sheet';
    const keys = [];
    for (const [i, age] of moments.entries()) {
      layer.draw(cues, cues[0].at + age);
      renderer.render(scene, camera);
      const src = canvas.toDataURL();
      keys.push(src);
      addFrame(sheet, `${id.toUpperCase()} / ${['PRE', 'CONTACT', 'EXPANSION', 'DECAY', 'END'][i]} / ${age.toFixed(2)}s`, src);
    }
    document.body.replaceChildren(sheet);
    layer.dispose();
    return keys.map((src, i) => keys.indexOf(src, 0) === i ? i : keys.indexOf(src));
  },
  // Longest horizontal run whose brightness steps between two rows: a card cut by the floor, not a soft cloud.
  mistSeam(quality, age, seed = 923) {
    setup(900, 570);
    hammer.visible = false;
    const baseline = sample(), cues = layeredTimeline(['atmosphere']);
    const [[, air]] = make(['atmosphere'], quality, seed);
    air.draw(cues, strikeTime+age);
    const applied = sample(), w = canvas.width;
    air.dispose();
    hammer.visible = true;
    const veil = i => applied[i]+applied[i+1]+applied[i+2]-baseline[i]-baseline[i+1]-baseline[i+2];
    let longest = 0, strength = 0;
    for (let y = 1; y < canvas.height; y++) {
      let run = 0, sign = 0;
      for (let x = 0; x < w; x++) {
        const at = (y*w+x)*4, step = veil(at)-veil(at-w*4);
        strength = Math.max(strength, Math.abs(veil(at)));
        run = Math.abs(step) >= 5 && Math.sign(step) === sign ? run+1 : Math.abs(step) >= 5 ? 1 : 0;
        sign = Math.sign(step);
        longest = Math.max(longest, run);
      }
    }
    return { longest, strength };
  },
  closeup(quality, age, w, h, seed = 923) {
    setup(w, h);
    camera.position.set(4.5, 4.3, 6.2);
    camera.lookAt(0, .15, 0);
    hammer.visible = false;
    const layers = make(['destruction'], quality, seed), cues = layeredTimeline(['destruction']);
    for (const [, effect] of layers) effect.draw(cues, strikeTime+age);
    document.body.replaceChildren(canvas);
    renderer.render(scene, camera);
    for (const [, effect] of layers) effect.dispose();
    hammer.visible = true;
  },
  frame(ids, quality, age, w, h, orbit, layered = ids.length !== 1, seed = 923) {
    setup(w, h, orbit);
    document.body.replaceChildren(canvas);
    if (layered) hammerPose(age);
    const baseline = sample();
    const layers = make(ids, quality, seed);
    const cues = layered ? layeredTimeline(ids) : timeline(ids);
    for (const [, effect] of layers) effect.draw(cues, (layered ? strikeTime : cues[0].at) + age);
    const applied = sample();
    let footprint = 0, hot = 0;
    for (let i = 0; i < applied.length; i += 4) {
      const r = applied[i]-baseline[i], g = applied[i+1]-baseline[i+1], b = applied[i+2]-baseline[i+2];
      if (Math.max(Math.abs(r),Math.abs(g),Math.abs(b)) >= 15) footprint++;
      if (applied[i] >= 190 && r >= 75 && g >= 40) hot++;
    }
    const result = { pixels: diff(baseline, applied), footprint: footprint/(w*h), hot,
      visible: layers.filter(([, effect]) => effect.stats().triangles > 0).length };
    for (const [, effect] of layers) effect.dispose();
    return result;
  },
  silhouettes(ids, quality, w, h) {
    setup(w, h);
    hammerPose(.4);
    const layers = make(ids, quality, 923), cues = layeredTimeline(ids);
    const cropW = Math.floor(w*.56), cropH = Math.floor(h*.74);
    const left = Math.floor((w-cropW)*.5), top = Math.floor(h*.09);
    const mask = document.createElement('canvas');
    mask.width = cropW;
    mask.height = cropH;
    const ctx = mask.getContext('2d');
    const image = ctx.createImageData(cropW,cropH);
    const sheet = document.createElement('div');
    sheet.id = 'sheet';
    const masks = [];
    for (const label of ['CLEAN', 'LAYERED']) {
      const withWeapon = sample();
      hammer.visible = false;
      const withoutWeapon = sample();
      hammer.visible = true;
      const changed = new Uint8Array(cropW*cropH);
      for (let y = 0; y < cropH; y++) for (let x = 0; x < cropW; x++) {
        const bytes = ((h-1-y-top)*w + x+left)*4;
        const delta = Math.max(Math.abs(withWeapon[bytes]-withoutWeapon[bytes]),
          Math.abs(withWeapon[bytes+1]-withoutWeapon[bytes+1]), Math.abs(withWeapon[bytes+2]-withoutWeapon[bytes+2]));
        const i = y*cropW+x;
        changed[i] = delta >= 14 ? 1 : 0;
        const channel = i*4, ink = changed[i]*255;
        image.data[channel] = image.data[channel+1] = image.data[channel+2] = ink;
        image.data[channel+3] = 255;
      }
      ctx.putImageData(image,0,0);
      addFrame(sheet, `${quality.toUpperCase()} / WEAPON CONTRAST / ${label}`, mask.toDataURL());
      masks.push(changed);
      if (label === 'CLEAN') for (const [, effect] of layers) effect.draw(cues, strikeTime+.4);
    }
    let clean = 0, remains = 0;
    for (let i = 0; i < masks[0].length; i++) {
      clean += masks[0][i];
      remains += masks[0][i] & masks[1][i];
    }
    document.body.replaceChildren(sheet);
    for (const [, effect] of layers) effect.dispose();
    return { clean, remains, fraction: remains/clean };
  },
  sequence(ids, quality, moments, w, h) {
    setup(w, h);
    const layers = make(ids, quality, 923), cues = layeredTimeline(ids);
    const sheet = document.createElement('div');
    sheet.id = 'sheet';
    for (const age of moments) {
      hammerPose(age);
      for (const [, effect] of layers) effect.draw(cues, strikeTime+age);
      renderer.render(scene, camera);
      addFrame(sheet, `${quality.toUpperCase()} / CONTACT ${age >= 0 ? '+' : ''}${age.toFixed(2)}s`, canvas.toDataURL());
    }
    document.body.replaceChildren(sheet);
    for (const [, effect] of layers) effect.dispose();
  },
};
