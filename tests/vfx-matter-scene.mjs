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
scene.background = new THREE.Color('#141d2f');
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
light('#e8a16e', 1.0, 5, 4, 3);

const ground = new THREE.Mesh(new THREE.PlaneGeometry(500, 500), new THREE.ShaderMaterial({
  uniforms: { haze: { value: scene.background } },
  vertexShader: `varying vec2 p;varying float d;void main(){p=position.xy;vec4 c=modelViewMatrix*vec4(position,1.);d=-c.z;gl_Position=projectionMatrix*c;}`,
  fragmentShader: `uniform vec3 haze;varying vec2 p;varying float d;
  float hash(vec2 a){return fract(sin(dot(a,vec2(31.87,159.17)))*23457.875);}
  void main(){vec2 x=p*1.22, f=fract(x);vec2 k=floor(x);float grout=smoothstep(0.008,0.034,min(min(f.x,f.y),min(1.-f.x,1.-f.y)));
    float stone=hash(k)*.065+hash(floor(p*72.))*.025;vec3 c=vec3(.025,.032,.046)+stone*vec3(.70,.76,1.);
    c*=mix(.61,1.,grout)*(.55+.55*exp(-dot(p,p)*.026));gl_FragColor=vec4(c,1.);
    #include <tonemapping_fragment>
    gl_FragColor.rgb = mix(gl_FragColor.rgb,haze,1.-exp(-d*d*.0016));
    #include <colorspace_fragment>
  }`,
}));
ground.rotation.x = -Math.PI / 2;
scene.add(ground);

const hammer = new THREE.Group();
const metal = new THREE.MeshStandardMaterial({ color: '#405375', metalness: 0.62, roughness: 0.37 });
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
hammer.position.set(0, 0.68, 0);
hammer.rotation.set(-0.3, 0.24, -0.63);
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
  const start = 0.25;
  return [{ at: start, anchor, vfx: Object.fromEntries(ids.map(id => [id, {}])) }];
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
      const image = new Image();
      image.src = src;
      const label = document.createElement('figcaption');
      label.textContent = `${id.toUpperCase()} / ${['PRE', 'CONTACT', 'EXPANSION', 'DECAY', 'END'][i]} / ${age.toFixed(2)}s`;
      const figure = document.createElement('figure');
      figure.append(image, label);
      sheet.append(figure);
    }
    document.body.replaceChildren(sheet);
    layer.dispose();
    return keys.map((src, i) => keys.indexOf(src, 0) === i ? i : keys.indexOf(src));
  },
  frame(ids, quality, age, w, h, orbit) {
    setup(w, h, orbit);
    document.body.replaceChildren(canvas);
    const baseline = sample();
    const layers = make(ids, quality, 923);
    const cues = timeline(ids);
    if (ids.length > 1) {
      Object.assign(cues[0].vfx.smoke, { lightColor: '#ffe0ad', light: 2 });
      Object.assign(cues[0].vfx.destruction, { crackColor: '#ffc882' });
    }
    for (const [, effect] of layers) effect.draw(cues, cues[0].at + age);
    const result = { pixels: diff(baseline, sample()), visible: layers.filter(([, effect]) => effect.stats().triangles > 0).length };
    for (const [, effect] of layers) effect.dispose();
    return result;
  },
};
