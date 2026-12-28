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
    flame: { type: 'boolean', default: false },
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
uniform float clock, flame;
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
  float curl = sin(5.5*p.y + vStyle.w*16.0 - clock*6.1);
  float wisp = lobes * (0.57 + 0.43*sin(8.0*p.x + 4.1*p.y + 1.7*curl + vStyle.w*19.0 + clock*3.2));
  float core = exp(-r2 * 9.2);
  float feather = mix(0.29 * exp(-r2 * 2.7) + 0.71 * core, 1.28 * wisp, puff);
  float alpha = vStyle.x * feather * falloff;
  if (alpha < 0.001) discard;
  vec3 halo = mix(vec3(.72,.82,.95), tint, .84);
  vec3 glow = mix(halo, tint * 2.55 + vec3(.31), core * vStyle.y);
  vec3 smoke = mix(tint * .64, tint * 1.34 + vec3(.17), .34 * vStyle.y * lobes);
  vec3 fire = mix(vec3(.32,.022,.002), vec3(1.85,.68,.14), smoothstep(.12,.65,feather));
  gl_FragColor = vec4(mix(mix(glow, smoke, puff), fire, flame), alpha*mix(1.,1.24,flame));
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

const shellVaryings = `varying vec3 vSpiritPoint, vSpiritView;`;
const shellVertex = `${shellVaryings}
uniform mat4 spiritFrame;`;
const shellFragment = `${shellVaryings}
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
}`;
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
    float licks=spiritNoise(p*vec3(1.8,1.1,2.5)+vec3(spiritField.x*9.1,0.,5.));
    float seed=sin(10.2*vSpiritPoint.x + 7.4*vSpiritPoint.y + licks*4.2 - spiritField.x*5.5);
    float flame=smoothstep(.25,.82,field*.68 + .34*licks + .21*seed - .24*rim);
    float covert=smoothstep(.27,.91,facing);
    vec3 ember=mix(vec3(.20,.007,.001),vec3(1.85,.20,.012),flame);
    vec3 heart=mix(vec3(1.42,.16,.009),vec3(2.22,.94,.15),flame);
    outgoingLight=mix(ember,heart,covert*flame)+vec3(1.0,.30,.025)*front;
    diffuseColor.a=opacity*rise*mix(.66,1.,smoothstep(.20,.68,field));
  }
  #include <opaque_fragment>`;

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
        `#include <project_vertex>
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
  const center = attribute('center', 3), shape = attribute('shape', 4), textureKey = attribute('textureKey', 2, false);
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
  const origin = new THREE.Vector3(), modelOrigin = new THREE.Vector3();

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
      const { cue, params: p, index, age } = use;
      const t = age / p.duration;
      const opacity = p.opacity * ease(t / 0.044) * ease((1-t) / 0.18);
      if (opacity <= 0) { clear(); return; }
      if (!installed) {
        priorVisibility = model.visible;
        for (const { object, original, shell } of originals) if (object.material === original) object.material = shell;
        model.visible = true;
        installed = true;
      }
      const assemble = t / p.assembly;
      const release = ease((t - 1 + p.release) / p.release);
      const solid = ease((assemble - 0.14) / 0.38) * (1 - release);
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
        const breakaway = ease(((t - 1 + p.release) / p.release - s.delay*0.39) / 0.61);
        const phase = age * (5.1 + s.key * 3.4) + s.phase + cuePhase;
        const drift = Math.sin(phase);
        const distance = p.spread * s.distance * (gather * (cue.anchor ? 0.20 : 1) + 0.96 * breakaway +
          (fog ? 0.27 + 0.17*drift : 0.044 + 0.035*drift));
        s.object.getVertexPosition(s.ia, a);
        s.object.getVertexPosition(s.ib, b);
        s.object.getVertexPosition(s.ic, c);
        a.multiplyScalar(s.u).addScaledVector(b, s.v).addScaledVector(c, s.w).applyMatrix4(s.object.matrixWorld);
        if (cue.anchor && gather > 0) {
          a.lerp(origin, gather);
          const curl = p.spread * travel * gather * (0.36 + 0.77 * s.distance);
          a.x += curl * Math.cos(phase + travel * 7);
          a.z += curl * Math.sin(phase + travel * 7);
          a.y += curl * 0.65;
        }
        if (p.flame) {
          // Surface samples lengthen into fire streams from the wing extremities and tail.
          const wing = Math.min(1, Math.abs(a.x-modelOrigin.x)*.48);
          const wake = s.distance**2 * (.22 + 1.13*wing) * (1-gather);
          a.x += (a.x < modelOrigin.x ? -1 : 1)*wake*.38;
          a.y -= wake*(.39+.56*drift*drift);
          a.z -= wake*.42;
        }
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
