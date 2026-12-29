import { activeUses, createRandom, qualityOf, worldScale } from './core.mjs';

export const META = {
  id: 'spirit',
  params: {
    duration: { type: 'number', min: 0.15, max: 12, default: 1.85 },
    assembly: { type: 'number', min: 0.08, max: 0.45, default: 0.24 },
    release: { type: 'number', min: 0.1, max: 0.45, default: 0.38 },
    spread: { type: 'number', min: 0.05, max: 12, default: 1.45 },
    particleSize: { type: 'number', min: 0.005, max: 0.35, default: 0.075 },
    smokeSize: { type: 'number', min: 0.025, max: 2, default: 0.48 },
    opacity: { type: 'number', min: 0, max: 1, default: 0.82 },
    color: { type: 'color', default: '#85beff' },
    flame: { type: 'boolean', default: false },
  },
};

const COUNTS = { mobile: [320, 24], desktop: [1000, 64], cinematic: [2400, 144] };
const vertexShader = `attribute vec3 center;
attribute vec4 shape;
attribute vec2 textureKey;
attribute vec4 streak; // velocity, burnt fraction of a released piece
uniform float flame;
varying vec2 vLocal;
varying vec4 vStyle;
varying float vBurn;
void main() {
  vec4 mv = modelViewMatrix * vec4(center, 1.0);
  float unit = length(modelViewMatrix[0].xyz); // the caller may scale the parent
  vLocal = position.xy;
  vStyle = vec4(shape.z, shape.w, textureKey);
  vBurn = streak.w;
  if (flame > 0.5) {
    // Embers and tongues lie along their own motion; loose feathers tumble.
    vec2 heading = (modelViewMatrix * vec4(streak.xyz, 0.0)).xy / unit;
    float speed = length(heading), loose = textureKey.x * step(0.001, streak.w);
    vec2 axis = loose < 0.5 && speed > 0.001 ? heading / speed : vec2(cos(shape.y), sin(shape.y));
    float stretch = loose > 0.5 ? 1.0 : textureKey.x > 0.5 ? 1.25 : 1.0 + min(9.0, speed * 1.5);
    float girth = loose > 0.5 ? 0.30 + 0.10 * sin(shape.y * 1.7) : textureKey.x > 0.5 ? 0.42 : 0.46;
    mv.xy += unit * shape.x * (axis * (position.x * stretch - (stretch - 1.0) * 0.7) + vec2(-axis.y, axis.x) * position.y * girth);
    gl_Position = projectionMatrix * mv;
    return;
  }
  float c = cos(shape.y), s = sin(shape.y);
  vec2 ellipse = position.xy * vec2(mix(0.53, 1.0, textureKey.x), mix(1.35, 1.0, textureKey.x));
  mv.xy += mat2(c, s, -s, c) * ellipse * shape.x * unit;
  gl_Position = projectionMatrix * mv;
}`;
const heatRamp = `vec3 burning(float heat) {
  vec3 c = mix(vec3(0.045, 0.003, 0.0), vec3(0.72, 0.030, 0.001), smoothstep(0.04, 0.38, heat));
  c = mix(c, vec3(1.30, 0.235, 0.006), smoothstep(0.34, 0.66, heat));
  c = mix(c, vec3(1.75, 0.72, 0.060), smoothstep(0.64, 0.90, heat));
  return mix(c, vec3(2.3, 1.22, 0.20), smoothstep(0.90, 1.12, heat));
}`;
const fragmentShader = `uniform vec3 tint;
uniform float clock, flame;
varying vec2 vLocal;
varying vec4 vStyle;
varying float vBurn;
${heatRamp}
float flameHash(vec2 p) {
  vec3 q = fract(vec3(p.xyx) * 0.1031);
  q += dot(q, q.yzx + 33.33);
  return fract((q.x + q.y) * q.z);
}
float flameNoise(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  f = f*f*(3.0 - 2.0*f);
  return mix(mix(flameHash(i), flameHash(i + vec2(1,0)), f.x),
    mix(flameHash(i + vec2(0,1)), flameHash(i + vec2(1,1)), f.x), f.y);
}
vec4 fireColor() {
  float x = vLocal.x, y = abs(vLocal.y), key = vStyle.w * 41.0;
  if (vStyle.z < 0.5) {
    // Ember: hot round head, thin cooling tail.
    float width = mix(0.16, 0.92, smoothstep(-1.0, 0.72, x)) * (1.0 - smoothstep(0.74, 1.0, x));
    float across = y / max(0.001, width), along = smoothstep(-1.0, 0.65, x);
    float a = (1.0 - smoothstep(0.25, 1.0, across)) * along;
    return vec4(burning(vStyle.y * (0.55 + 0.55 * along) * (1.12 - 0.45 * across)), vStyle.x * a);
  }
  if (vBurn > 0.0) {
    // Feather: curved vane split by its barbs, eaten from the edge by a glowing front.
    float bend = vLocal.y - 0.30 * (x*x - 0.4), side = abs(bend);
    float vane = 0.62 * pow(max(0.0, 1.0 - x*x), 0.55) * (0.72 + 0.28 * x);
    float barbs = 0.5 + 0.5 * sin(x * 34.0 - side * 21.0 + key);
    float torn = flameNoise(vec2(x * 3.6 + key, vLocal.y * 5.0));
    float inside = vane * (0.80 + 0.20 * barbs) - side;
    float front = inside - vBurn * 0.55 + (torn - 0.5) * 0.36;
    float body = smoothstep(0.0, 0.05, inside) * smoothstep(-0.02, 0.05, front);
    float glow = exp(-abs(front) * 15.0), quill = exp(-side * 42.0);
    float heat = (0.20 + 0.62 * glow + 0.22 * quill + 0.18 * barbs * torn) * (1.0 - 0.45 * vBurn);
    return vec4(burning(heat + 0.10 * vStyle.y), vStyle.x * body);
  }
  // Tongue: broad at the plumage, torn and pointed where it leaves it.
  float lick = flameNoise(vec2(x * 2.4 - clock * 5.5 + key, vLocal.y * 2.6 + key));
  float fine = flameNoise(vec2(x * 5.3 - clock * 9.0, vLocal.y * 5.2 - key));
  float width = (0.88 - 0.62 * smoothstep(-0.7, 1.0, x)) * smoothstep(-1.0, -0.45, x);
  float body = width - abs(vLocal.y + (lick - 0.5) * 0.7 * smoothstep(-0.6, 0.8, x));
  float field = body + (lick - 0.5) * 0.75 + (fine - 0.5) * 0.34;
  float a = smoothstep(0.02, 0.55, field) * (1.0 - smoothstep(0.62, 1.0, x)) * (1.0 - smoothstep(0.72, 1.0, y));
  return vec4(burning(0.26 + 0.62 * field - 0.24 * smoothstep(-0.2, 1.0, x)), vStyle.x * a);
}
void main() {
  if (flame > 0.5) {
    gl_FragColor = fireColor();
    if (gl_FragColor.a < 0.003) discard;
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
    return;
  }
  float r2 = dot(vLocal, vLocal), puff = vStyle.z;
  float a = sin(vStyle.w * 6.2831), c = cos(vStyle.w * 6.2831);
  vec2 p = mat2(c, a, -a, c) * vLocal;
  float lobes = exp(-5.0 * dot(p, p)) * 0.60
    + exp(-8.0 * dot(p - vec2(0.34, 0.19), p - vec2(0.34, 0.19))) * 0.53
    + exp(-7.0 * dot(p + vec2(0.37, 0.22), p + vec2(0.37, 0.22))) * 0.42;
  float falloff = 1.0 - smoothstep(0.48, 0.99, r2);
  float curl = sin(5.5*p.y + vStyle.w*16.0 - clock*6.1);
  float wisp = lobes * (0.57 + 0.43*sin(8.0*p.x + 4.1*p.y + 1.7*curl + vStyle.w*19.0 + clock*3.2));
  float core = exp(-r2 * 9.2);
  float feather = mix(0.29 * exp(-r2 * 2.7) + 0.71 * core, 1.28 * wisp, puff);
  float alpha = vStyle.x * feather * falloff;
  if (alpha < 0.001) discard;
  vec3 halo = mix(vec3(.72,.82,.95), tint, .84);
  vec3 glow = mix(halo, tint * 2.55 + vec3(.31), core * vStyle.y);
  vec3 smoke = mix(tint * .64, tint * 1.34 + vec3(.17), .34 * vStyle.y * lobes);
  gl_FragColor = vec4(mix(glow, smoke, puff), alpha);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

const shellVaryings = `varying vec3 vSpiritPoint, vSpiritView;`;
const shellVertex = `${shellVaryings}
varying vec2 vSpiritUv;
uniform mat4 spiritFrame;
uniform vec3 spiritField;
uniform float spiritFlame;`;
const shellFragment = `${shellVaryings}
varying vec2 vSpiritUv;
uniform vec3 spiritTint;
uniform vec3 spiritField;
uniform float spiritFlame;
float spiritHash(vec3 p) {
  p = fract(p * vec3(0.1031, 0.11369, 0.13787));
  p += dot(p, p.yxz + 19.19);
  return fract((p.x + p.y) * p.z);
}
float spiritNoise(vec3 p) {
  vec3 i = floor(p), f = fract(p);
  f = f*f*(3.0 - 2.0*f);
  vec2 low = mix(vec2(spiritHash(i), spiritHash(i + vec3(0,0,1))),
    vec2(spiritHash(i + vec3(1,0,0)), spiritHash(i + vec3(1,0,1))), f.x);
  vec2 high = mix(vec2(spiritHash(i + vec3(0,1,0)), spiritHash(i + vec3(0,1,1))),
    vec2(spiritHash(i + vec3(1,1,0)), spiritHash(i + vec3(1,1,1))), f.x);
  vec2 z = mix(low, high, f.y);
  return mix(z.x, z.y, f.z);
}
${heatRamp}`;
const shellSurface = `
  vec3 n = normalize(cross(dFdx(vSpiritView), dFdy(vSpiritView)));
  float facing = abs(dot(n, normalize(vSpiritView)));
  float rim = pow(1.0 - facing, 1.22);
  vec3 p = vSpiritPoint * vec3(5.0, 4.3, 6.0) - vec3(0.0, spiritField.x * 4.6, 0.0);
  float smoke = spiritNoise(p);
  float field = 0.63 * smoke + 0.37 * spiritNoise(p * 2.13 + 2.4 * smoke);
  float rise = smoothstep(-0.15, 0.12, spiritField.y - vSpiritPoint.y + 0.36 * (field - 0.5));
  float threshold = 0.22 + 0.20 * rim + spiritField.z * 0.43;
  float skin = smoothstep(threshold - 0.09, threshold + 0.14, field);
  float hotCut = (1.0 - smoothstep(0.02, 0.19, abs(field - threshold))) * skin;
  float current = smoothstep(0.35, 0.78, field) * smoothstep(0.66, 0.98, sin(p.y * 3.2 + smoke * 8.6));
  float front = exp(-7.0 * abs(spiritField.y - vSpiritPoint.y + 0.19 * (field - 0.5)));
  float charge = rim * (0.49 + 2.2 * smoke) + hotCut * 0.84 + current * 1.05 + front * 0.92;
  diffuseColor.a *= rise * skin * (0.37 + 0.63 * field);
  outgoingLight = outgoingLight * (0.19 + field * 0.32) +
    spiritTint * (0.09 + charge * 1.97 + .68 * rim * skin);
  if (spiritFlame > .5) {
    // Each part burns from its root to its far end (UV y): gold quill, orange vane, torn red tongues at the tip.
    float along = vSpiritUv.y, time = spiritField.x;
    vec3 q = vec3(vSpiritPoint.x*11.0, vSpiritPoint.y*8.0, vSpiritPoint.z*11.0);
    float broad = spiritNoise(q - vec3(sign(vSpiritPoint.x)*time*1.6, time*2.1, 0.0));
    float fine = spiritNoise(q*2.7 + vec3(broad*2.2) - vec3(0.0, time*5.2, time));
    float fire = 0.60*broad + 0.40*fine;
    float tip = smoothstep(0.30, 1.0, along);
    float tongue = smoothstep(0.0, 0.26, fire*1.55 + 0.20 - 0.95*tip);
    float quill = exp(-abs(facing - 0.72)*7.0);
    float heat = 0.66 - 0.34*along + 1.15*(fire - 0.46) + 0.20*quill + 0.18*(1.0 - smoothstep(0.05, 0.22, abs(vSpiritPoint.x)));
    // Release: the glowing front eats the plumage from the tips back to the body.
    float left = 0.10 + 0.55*fire + 0.45*(1.0 - along) + 0.35*(1.0 - smoothstep(0.0, 0.5, abs(vSpiritPoint.x))) - spiritField.z*1.55;
    float keep = smoothstep(0.0, 0.09, left), scorch = exp(-abs(left)*7.0)*smoothstep(0.02, 0.2, spiritField.z);
    outgoingLight = burning(clamp(heat + 0.40*scorch, 0.0, 1.04)) * (0.50 + 0.50*facing);
    diffuseColor.a = opacity*rise*tongue*keep*mix(0.94, 0.72, tip);
  }
  #include <opaque_fragment>`;

const BURST = 0.30; // part of the release in which a flame spirit comes apart
const clamp = x => Math.max(0, Math.min(1, x));
const ease = x => { const t = clamp(x); return t*t*(3 - 2*t); };

// Area-weighted bind-pose triangles; dynamic vertex positions come from the caller's current pose.
function surfaceOf(model, THREE) {
  const faces = [];
  let area = 0;
  const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
  const meshes = [];
  model?.traverse(object => {
    if (!(object.isMesh && !object.isBatchedMesh && !object.isInstancedMesh)) return;
    const { geometry, material } = object;
    const positions = geometry?.attributes.position;
    if (!positions || !material) return;
    const index = geometry.index;
    const { start, count } = geometry.drawRange;
    const length = Math.min(index?.count ?? positions.count, start + count);
    const ranges = Array.isArray(material) ? geometry.groups.filter(g => material[g.materialIndex]?.visible)
      : material.visible ? [{ start: 0, count: length }] : [];
    const first = faces.length;
    for (const range of ranges) for (let i = Math.max(start, range.start); i + 2 < Math.min(length, range.start + range.count); i += 3) {
      const ia = index ? index.getX(i) : i, ib = index ? index.getX(i+1) : i+1, ic = index ? index.getX(i+2) : i+2;
      a.fromBufferAttribute(positions, ia).applyMatrix4(object.matrixWorld);
      b.fromBufferAttribute(positions, ib).applyMatrix4(object.matrixWorld).sub(a);
      c.fromBufferAttribute(positions, ic).applyMatrix4(object.matrixWorld).sub(a);
      const weight = b.cross(c).length() * 0.5;
      if (!(weight > 0)) continue;
      area += weight;
      faces.push({ object, ia, ib, ic, area });
    }
    if (faces.length > first) meshes.push(object);
  });
  return { faces, area, meshes };
}

export function createSpirit(THREE, parent, { model, quality = 'desktop', seed = 1, maxActive = 1 } = {}) {
  const limits = qualityOf(quality);
  if (!Number.isInteger(maxActive) || maxActive < 1) throw new RangeError('spirit maxActive must be positive');
  let draws = 0, triangles = 0, particles = 0, disposed = false, installed = false, priorVisibility;
  const noEffect = () => {};
  function stats() { return { drawCalls: draws, triangles, particles, lights: 0 }; }
  model?.updateWorldMatrix(true, true);
  const { faces, area, meshes } = surfaceOf(model, THREE);
  if (!faces.length) return { draw: noEffect, clear: noEffect, dispose: noEffect, stats };

  const [dots, smoke] = COUNTS[quality];
  const total = Math.min(limits.particles, dots + smoke);
  const random = createRandom(seed);
  // Normalize the rising reveal against the model, not individual pieces of a grouped mesh.
  const frame = new THREE.Matrix4(), frameScale = new THREE.Matrix4(), rootInverse = new THREE.Matrix4();
  rootInverse.copy(model.matrixWorld).invert();
  const bounds = new THREE.Box3(), vertex = new THREE.Vector3();
  for (const { object, ia, ib, ic } of faces) {
    const positions = object.geometry.attributes.position;
    bounds.expandByPoint(vertex.fromBufferAttribute(positions, ia).applyMatrix4(object.matrixWorld).applyMatrix4(rootInverse));
    bounds.expandByPoint(vertex.fromBufferAttribute(positions, ib).applyMatrix4(object.matrixWorld).applyMatrix4(rootInverse));
    bounds.expandByPoint(vertex.fromBufferAttribute(positions, ic).applyMatrix4(object.matrixWorld).applyMatrix4(rootInverse));
  }
  bounds.getSize(vertex);
  const scale = 1 / Math.max(1e-5, vertex.x, vertex.y, vertex.z);
  const height = 1 / Math.max(vertex.y, 0.05 / scale);
  frameScale.makeScale(scale, height, scale);
  frameScale.setPosition(-scale * (bounds.min.x + bounds.max.x) * 0.5, -height * bounds.min.y,
    -scale * (bounds.min.z + bounds.max.z) * 0.5);
  const shellUniforms = {
    spiritFrame: { value: frame }, spiritTint: { value: new THREE.Color() }, spiritField: { value: new THREE.Vector3() },
    spiritFlame: { value: 0 },
  };
  const cloneMap = new Map();
  const clone = source => {
    if (cloneMap.has(source)) return cloneMap.get(source);
    const shell = source.clone();
    shell.transparent = true;
    shell.depthWrite = false;
    shell.forceSinglePass = true;
    shell.onBeforeCompile = function (shader, renderer) {
      source.onBeforeCompile.call(this, shader, renderer);
      if (!shader.vertexShader.includes('#include <project_vertex>') ||
          !shader.fragmentShader.includes('#include <opaque_fragment>')) return;
      Object.assign(shader.uniforms, shellUniforms);
      shader.vertexShader = `${shellVertex}\n${shader.vertexShader}`.replace('#include <project_vertex>',
        `if (spiritFlame > .5) {
           float whip = uv.y*uv.y*.085;
           transformed += whip*vec3(.35, 1., .8)*sin(uv.y*7. - spiritField.x*11. + position.x*2.6 + vec3(0., .7, 2.1));
         }
         #include <project_vertex>
         vSpiritUv = uv;
         vSpiritView = mvPosition.xyz;
         vSpiritPoint = (spiritFrame * modelMatrix * vec4(transformed, 1.0)).xyz;`);
      shader.fragmentShader = `${shellFragment}\n${shader.fragmentShader}`.replace('#include <opaque_fragment>', shellSurface);
    };
    shell.customProgramCacheKey = () => `${source.customProgramCacheKey()}|spirit-shell`;
    cloneMap.set(source, shell);
    return shell;
  };
  const originals = meshes.map(object => {
    const original = object.material;
    return { object, original, shell: Array.isArray(original) ? original.map(clone) : clone(original) };
  });
  const geometry = new THREE.InstancedBufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 1, -1, 0, -1, 1, 0, 1, 1, 0], 3));
  geometry.setIndex([0, 1, 2, 1, 3, 2]);
  function attribute(name, width, dynamic = true) {
    const a = new THREE.InstancedBufferAttribute(new Float32Array(total * width), width);
    if (dynamic) a.setUsage(THREE.DynamicDrawUsage);
    geometry.setAttribute(name, a);
    return a;
  }
  const center = attribute('center', 3), shape = attribute('shape', 4), textureKey = attribute('textureKey', 2, false), streak = attribute('streak', 4);
  geometry.instanceCount = 0;
  const material = new THREE.ShaderMaterial({ vertexShader, fragmentShader, transparent: true, depthWrite: false,
    uniforms: { tint: shellUniforms.spiritTint, clock: { value: 0 }, flame: shellUniforms.spiritFlame } });
  const cloud = new THREE.Mesh(geometry, material);
  cloud.frustumCulled = false;
  cloud.renderOrder = 1;
  cloud.visible = false;
  parent.add(cloud);
  const seeds = Array.from({ length: total }, (_, i) => {
    const pick = random() * area;
    let lo = 0, hi = faces.length - 1;
    while (lo < hi) {
      const mid = (lo + hi) >>> 1;
      if (faces[mid].area < pick) lo = mid + 1; else hi = mid;
    }
    const { object, ia, ib, ic } = faces[lo];
    const k = Math.sqrt(random()), l = random();
    const z = 2*random() - 1, angle = random() * Math.PI * 2, ring = Math.sqrt(1 - z*z);
    const key = random();
    textureKey.setXY(i, Number(i < smoke), key);
    return { object, ia, ib, ic, u: 1-k, v: k*(1-l), w: k*l, x: ring*Math.cos(angle), y: z, z: ring*Math.sin(angle),
      phase: angle, delay: random(), distance: 0.24 + 0.77*random() ** 0.7, size: 0.35 + 0.97*random() ** 2, key };
  });
  const toLocal = new THREE.Matrix4(), a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3();
  const origin = new THREE.Vector3(), modelOrigin = new THREE.Vector3(), velocity = new THREE.Vector3();

  let unit = 1; // world size of one authored unit

  function restoreModel() {
    if (!installed) return;
    for (const { object, original, shell } of originals) if (object.material === shell) object.material = original;
    if (model.visible === true) model.visible = priorVisibility;
    installed = false;
  }
  function clear() {
    restoreModel();
    cloud.visible = false;
    geometry.instanceCount = 0;
    draws = triangles = particles = 0;
  }
  function countShell(object) {
    if (!object.isMesh || object.isBatchedMesh || object.isInstancedMesh) return;
    const g = object.geometry, m = object.material;
    if (!g.attributes.position) return;
    const lo = g.drawRange.start;
    const hi = Math.min(g.index?.count ?? g.attributes.position.count, lo + g.drawRange.count);
    if (!Array.isArray(m)) {
      if (m.visible && !m.wireframe && hi - lo >= 3) { draws++; triangles += Math.floor((hi-lo)/3); }
      return;
    }
    for (const group of g.groups) {
      const len = Math.min(hi, group.start + group.count) - Math.max(lo, group.start);
      const entry = m[group.materialIndex];
      if (entry?.visible && !entry.wireframe && len >= 3) { draws++; triangles += Math.floor(len/3); }
    }
  }

  // Flame spirits: tongues and sparks stream off the plumage, then the release throws embers and burning feathers.
  function burn(i, s, a, p, age, gather, travel, released, opacity) {
    const feather = i < smoke;
    const side = a.x < modelOrigin.x ? -1 : 1, wing = Math.min(1, Math.abs(a.x - modelOrigin.x) / unit * 0.42);
    const start = p.duration * (1 - p.release * (1 - BURST * s.delay)), loose = released ? Math.max(0, age - start) : 0;
    const flicker = Math.sin(Math.min(age, start) * (5.1 + s.key*3.4) + s.phase);
    let vx = side * (0.35 + 0.9*wing), vy = feather ? 0.55 - 0.9*wing : 0.4 - 0.5*wing, vz = -0.75, burnt = 0;
    let size = s.size * (feather ? p.smokeSize * (0.62 + 0.45*gather) : p.particleSize * 0.52);
    let alpha = feather ? 0.60 + 0.18*flicker : 0.42 + 0.50*gather + 0.28*flicker;
    let heat = 0.46 + 0.42*s.key, angle = s.phase;
    // Sparks ride a short way down the slipstream while the form holds.
    const slip = feather ? 0.05 : (0.05 + 0.75 * ((age*(0.8 + s.key) + s.delay) % 1)) * (1 - gather);
    const slide = unit*slip*p.spread*0.5;
    a.x += vx*slide; a.y += vy*slide; a.z += vz*slide;
    if (loose > 0) {
      const drag = feather ? 2.3 : 1.7, fall = feather ? -1.15 : s.key < 0.30 ? -1.45 : -2.1;
      const power = p.spread * (feather ? 1.7 + 2.4*s.distance : 1.6 + 5.2*s.distance**1.6);
      const reach = -Math.expm1(-drag*loose) / drag, slow = Math.exp(-drag*loose);
      const dx = s.x*0.8 + side*wing*0.75, dy = 0.10 + s.y*0.72, dz = s.z*0.8;
      const sway = feather ? 0.16*Math.sin(loose*3.1 + s.phase) * Math.min(1, loose*2) : 0;
      a.x += unit*(dx*power*reach + sway);
      a.y += unit*(dy*power*reach + 0.5*fall*loose*loose);
      a.z += unit*dz*power*reach;
      vx = dx*power*slow; vy = dy*power*slow + fall*loose; vz = dz*power*slow;
      // Some sparks sink slowly around the weapon and are the last to go out.
      const life = feather ? 0.95 + 0.60*s.key : s.key < 0.30 ? 2.1 + 1.6*s.key : 0.50 + 1.15*s.key;
      burnt = Math.min(1, loose / life);
      size = (feather ? 0.45 + 0.55*s.size : s.size) * (feather ? p.smokeSize*0.74 : p.particleSize*0.60) * (1 - 0.35*burnt);
      alpha = feather ? Math.min(1, (1 - burnt)*3) : (1 - burnt)**0.8;
      heat = (0.95 + 0.15*s.key)*(1 - 0.72*burnt);
      angle += loose*(1.1 + 2.3*s.key)*(s.x < 0 ? -1 : 1);
    } else if (gather > 0) {
      // Flight up from the anchor: aim the streaks along the rising stream.
      vy += 5.5*gather*travel; vx *= 1 - gather;
    }
    a.applyMatrix4(toLocal);
    center.setXYZ(i, a.x, a.y, a.z);
    shape.setXYZW(i, size, angle, opacity * Math.max(0, alpha), heat);
    velocity.set(vx, vy, vz).transformDirection(toLocal).multiplyScalar(Math.hypot(vx, vy, vz));
    streak.setXYZW(i, velocity.x, velocity.y, velocity.z, loose > 0 ? Math.max(0.001, burnt) : 0);
  }

  return {
    draw(cues, position) {
      if (disposed) return;
      const use = activeUses(META, cues, position, 1)[0];
      if (!use || use.params.opacity === 0) { clear(); return; }
      const { cue, params: p, index, age } = use;
      const t = age / p.duration;
      const opacity = p.opacity * ease(t / 0.044) * ease((1-t) / (p.flame ? 0.018 : 0.18));
      if (opacity <= 0) { clear(); return; }
      if (!installed) {
        priorVisibility = model.visible;
        for (const { object, original, shell } of originals) if (object.material === original) object.material = shell;
        model.visible = true;
        installed = true;
      }
      const assemble = t / p.assembly;
      // Fire bursts at the start of its release; the rest of the window belongs to the embers.
      const release = ease((t - 1 + p.release) / p.release * (p.flame ? 2.6 : 1));
      const solid = ease((assemble - 0.14) / 0.38) * (p.flame ? 1 - ease((release - 0.80) / 0.20) : 1 - release);
      for (const [source, shell] of cloneMap) shell.opacity = source.opacity * opacity * solid;
      model.updateWorldMatrix(true, false);
      model.updateMatrixWorld(true);
      if (p.flame) modelOrigin.setFromMatrixPosition(model.matrixWorld);
      frame.multiplyMatrices(frameScale, rootInverse.copy(model.matrixWorld).invert());
      for (const object of meshes) if (object.isSkinnedMesh) {
        for (const bone of object.skeleton.bones) bone.updateWorldMatrix(true, false);
      }
      parent.updateWorldMatrix(true, false);
      toLocal.copy(parent.matrixWorld).invert();
      unit = worldScale(parent);
      const cuePhase = createRandom(seed ^ Math.imul(index + 1, 0xc2b2ae35))() * Math.PI * 2;
      shellUniforms.spiritTint.value.set(p.color);
      shellUniforms.spiritFlame.value = Number(p.flame);
      shellUniforms.spiritField.value.set(age + cuePhase, 1.29 * ease((assemble - 0.20) / 0.79), release);
      material.uniforms.clock.value = age;
      if (cue.anchor) cue.anchor.getWorldPosition(origin);
      for (let i = 0; i < total; i++) {
        const s = seeds[i], fog = i < smoke;
        const travel = clamp((assemble - s.delay * 0.40) / 0.60);
        const gather = 1 - travel ** 1.55;
        const breakaway = ease(((t - 1 + p.release) / p.release - s.delay*(p.flame ? BURST : 0.39)) / 0.61);
        const phase = age * (5.1 + s.key * 3.4) + s.phase + cuePhase;
        const drift = Math.sin(phase);
        const distance = unit * p.spread * s.distance * (gather * (cue.anchor ? 0.20 : 1) + 0.96 * breakaway +
          (fog ? 0.27 + 0.17*drift : 0.044 + 0.035*drift));
        s.object.getVertexPosition(s.ia, a);
        s.object.getVertexPosition(s.ib, b);
        s.object.getVertexPosition(s.ic, c);
        a.multiplyScalar(s.u).addScaledVector(b, s.v).addScaledVector(c, s.w).applyMatrix4(s.object.matrixWorld);
        if (cue.anchor && gather > 0) {
          a.lerp(origin, gather);
          const curl = unit * p.spread * travel * gather * (0.36 + 0.77 * s.distance);
          a.x += curl * Math.cos(phase + travel * 7);
          a.z += curl * Math.sin(phase + travel * 7);
          a.y += curl * 0.65;
        }
        if (p.flame) {
          burn(i, s, a, p, age, gather, travel, breakaway > 0, opacity * (cue.anchor ? ease((assemble - s.delay * 0.40 + 0.03) / 0.13) : 1));
          continue;
        }
        streak.setXYZW(i, 0, 0, 0, 0);
        a.x += distance * (s.x + 0.43*drift);
        a.y += distance * (s.y + 0.74*breakaway + (fog ? 0.36*drift : -0.32*gather));
        a.z += distance * (s.z + 0.39*Math.cos(phase));
        a.applyMatrix4(toLocal);
        center.setXYZ(i, a.x, a.y, a.z);
        const size = s.size * (fog ? p.smokeSize * (0.55 + gather*0.94 + breakaway*0.85)
          : p.particleSize * (0.55 + 0.55*gather + 0.65*breakaway));
        const born = cue.anchor ? ease((assemble - s.delay * 0.40 + 0.03) / 0.13) : 1;
        const alpha = fog ? (0.43 + 0.19*drift + 0.24*breakaway) * (0.65 + s.key*0.35)
          : (0.28 + 0.70*Math.max(gather, breakaway) + 0.28*drift) * (0.63 + 0.37*s.key);
        shape.setXYZW(i, size * (!fog && quality === 'mobile' ? 1.14 : 1), s.phase + 0.74*drift,
          opacity * born * Math.max(0, alpha), (0.49 + 0.49*s.key) * (1 - 0.45*breakaway));
      }
      center.needsUpdate = shape.needsUpdate = streak.needsUpdate = true;
      geometry.instanceCount = total;
      cloud.visible = true;
      draws = 1; particles = total; triangles = 2 * total;
      if (solid > 0) model.traverseVisible(countShell);
    },
    clear,
    dispose() {
      if (disposed) return;
      disposed = true;
      clear();
      cloud.removeFromParent();
      geometry.dispose();
      material.dispose();
      for (const shell of cloneMap.values()) shell.dispose();
      cloneMap.clear();
      originals.length = seeds.length = meshes.length = 0;
    },
    stats,
  };
}
