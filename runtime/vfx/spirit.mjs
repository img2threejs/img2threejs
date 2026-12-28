import { activeUses, createRandom, qualityOf } from './core.mjs';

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
  },
};

const COUNTS = { mobile: [320, 24], desktop: [1000, 64], cinematic: [2400, 144] };
const vertexShader = `attribute vec3 center;
attribute vec4 shape;
attribute vec2 textureKey;
varying vec2 vLocal;
varying vec4 vStyle;
void main() {
  vec4 mv = modelViewMatrix * vec4(center, 1.0);
  float c = cos(shape.y), s = sin(shape.y);
  vec2 ellipse = position.xy * vec2(mix(0.53, 1.0, textureKey.x), mix(1.35, 1.0, textureKey.x));
  mv.xy += mat2(c, s, -s, c) * ellipse * shape.x;
  gl_Position = projectionMatrix * mv;
  vLocal = position.xy;
  vStyle = vec4(shape.z, shape.w, textureKey);
}`;
const fragmentShader = `uniform vec3 tint;
varying vec2 vLocal;
varying vec4 vStyle;
void main() {
  float r2 = dot(vLocal, vLocal), puff = vStyle.z;
  float a = sin(vStyle.w * 6.2831), c = cos(vStyle.w * 6.2831);
  vec2 p = mat2(c, a, -a, c) * vLocal;
  float lobes = exp(-5.0 * dot(p, p)) * 0.60
    + exp(-8.0 * dot(p - vec2(0.34, 0.19), p - vec2(0.34, 0.19))) * 0.53
    + exp(-7.0 * dot(p + vec2(0.37, 0.22), p + vec2(0.37, 0.22))) * 0.42;
  float falloff = 1.0 - smoothstep(0.48, 0.99, r2);
  float wisp = max(0.0, lobes * (0.89 + 0.11 * sin(13.0*p.x + p.y*9.0 + 19.0*vStyle.w)));
  float core = exp(-r2 * 9.2);
  float feather = mix(0.27 * exp(-r2 * 2.7) + 0.73 * core, wisp, puff);
  float alpha = vStyle.x * feather * falloff;
  if (alpha < 0.001) discard;
  vec3 halo = mix(vec3(0.66, 0.88, 1.0), tint, 0.74);
  vec3 glow = mix(halo, vec3(2.3, 2.55, 2.8), core * vStyle.y);
  vec3 smoke = tint * (0.31 + 0.97 * vStyle.y * lobes);
  gl_FragColor = vec4(mix(glow, smoke, puff), alpha);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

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
  const cloneMap = new Map();
  const clone = source => {
    if (cloneMap.has(source)) return cloneMap.get(source);
    const shell = source.clone();
    shell.transparent = true;
    shell.depthWrite = false;
    shell.forceSinglePass = true;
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
  const center = attribute('center', 3), shape = attribute('shape', 4), textureKey = attribute('textureKey', 2, false);
  geometry.instanceCount = 0;
  const material = new THREE.ShaderMaterial({ vertexShader, fragmentShader, transparent: true, depthWrite: false,
    uniforms: { tint: { value: new THREE.Color() } } });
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

  return {
    draw(cues, position) {
      if (disposed) return;
      const use = activeUses(META, cues, position, 1)[0];
      if (!use || use.params.opacity === 0) { clear(); return; }
      const { params: p, index, age } = use;
      const t = age / p.duration;
      const opacity = p.opacity * ease(t / 0.044) * ease((1-t) / 0.18);
      if (opacity <= 0) { clear(); return; }
      if (!installed) {
        priorVisibility = model.visible;
        for (const { object, original, shell } of originals) if (object.material === original) object.material = shell;
        model.visible = true;
        installed = true;
      }
      const solid = ease((t - p.assembly*0.18) / (p.assembly*0.82)) * (1 - ease((t - 1 + p.release) / (p.release*0.65)));
      for (const [source, shell] of cloneMap) shell.opacity = source.opacity * opacity * solid;
      model.updateWorldMatrix(true, false);
      model.updateMatrixWorld(true);
      for (const object of meshes) if (object.isSkinnedMesh) {
        for (const bone of object.skeleton.bones) bone.updateWorldMatrix(true, false);
      }
      parent.updateWorldMatrix(true, false);
      toLocal.copy(parent.matrixWorld).invert();
      material.uniforms.tint.value.set(p.color);
      const cuePhase = createRandom(seed ^ Math.imul(index + 1, 0xc2b2ae35))() * Math.PI * 2;
      for (let i = 0; i < total; i++) {
        const s = seeds[i], fog = i < smoke;
        const gather = (1 - ease((t/p.assembly - s.delay*0.34) / 0.66)) ** 1.25;
        const breakaway = ease(((t - 1 + p.release) / p.release - s.delay*0.39) / 0.61);
        const drift = Math.sin(age*(1.8 + s.key*2) + s.phase + cuePhase);
        const distance = p.spread * s.distance * (gather + 0.90 * breakaway + (fog ? 0.22 : 0.028));
        s.object.getVertexPosition(s.ia, a);
        s.object.getVertexPosition(s.ib, b);
        s.object.getVertexPosition(s.ic, c);
        a.multiplyScalar(s.u).addScaledVector(b, s.v).addScaledVector(c, s.w).applyMatrix4(s.object.matrixWorld);
        a.x += distance * (s.x + 0.24*drift);
        a.y += distance * (s.y + 0.74*breakaway - 0.32*gather);
        a.z += distance * (s.z + 0.15*drift);
        a.applyMatrix4(toLocal);
        center.setXYZ(i, a.x, a.y, a.z);
        const size = s.size * (fog ? p.smokeSize * (0.55 + gather*0.94 + breakaway*0.85)
          : p.particleSize * (0.55 + 0.55*gather + 0.65*breakaway));
        const alpha = fog ? (0.18 + 0.28*gather + 0.22*breakaway) * (0.72 + s.key*0.28)
          : (0.32 + 0.55*Math.max(gather, breakaway) + 0.17*drift) * (0.63 + 0.37*s.key);
        shape.setXYZW(i, size, s.phase + 0.45*drift, opacity*alpha, (0.57 + 0.40*s.key) * (1 - 0.57*breakaway));
      }
      center.needsUpdate = shape.needsUpdate = true;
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
