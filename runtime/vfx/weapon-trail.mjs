import { activeUses, createRandom, qualityOf, worldScale } from './core.mjs';

export const META = {
  id: 'weapon-trail',
  params: {
    duration: { type: 'number', min: 0.06, max: 3, default: 0.55 },
    history: { type: 'number', min: 0.025, max: 1, default: 0.23 },
    width: { type: 'number', min: 0.05, max: 2, default: 1 },
    referenceSpeed: { type: 'number', min: 0.1, max: 100, default: 8 },
    tear: { type: 'number', min: 0, max: 1, default: 0.68 },
    opacity: { type: 'number', min: 0, max: 1, default: 0.95 },
    glow: { type: 'number', min: 0.1, max: 4, default: 1 },
    taper: { type: 'number', min: 0, max: 1, default: 0 },
    color: { type: 'color', default: '#6fc8ff' },
    style: { type: 'enum', values: ['slash', 'heavy'], default: 'slash' },
  },
};

const SAMPLES = { mobile: 20, desktop: 42, cinematic: 72 };
const vertexShader = `attribute vec2 heat;
varying vec4 vRibbon;
void main() {
  // Rows of unequal width need projective coordinates, or each quad kinks along its diagonal.
  vRibbon = vec4(uv, heat.x, 1.0) * heat.y;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}`;
const fragmentShader = `varying vec4 vRibbon;
uniform vec3 tint;
uniform float opacity, glow, tear, variation, tail, time, heavy;
float hash(vec2 p) {
  vec3 q = fract(vec3(p.xyx) * vec3(0.1031, 0.1173, 0.1379));
  q += dot(q, q.yzx + 19.19);
  return fract((q.x + q.y) * q.z);
}
float trailNoise(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  f = f*f*(3.0 - 2.0*f);
  return mix(mix(hash(i), hash(i + vec2(1,0)), f.x),
             mix(hash(i + vec2(0,1)), hash(i + vec2(1,1)), f.x), f.y);
}
void main() {
  float u = vRibbon.x / vRibbon.w, age = vRibbon.y / vRibbon.w, heat = vRibbon.z / vRibbon.w;
  vec2 flow = vec2(u * mix(7.4, 4.4, heavy) + variation * 43.0, age * 8.2 - time * 8.0);
  float warp = trailNoise(flow * 0.52);
  float cloud = trailNoise(flow + vec2(2.1 * warp, 0.7 * u));
  float breaks = trailNoise(flow * vec2(2.2, 1.35) + vec2(4.6 * warp, 11.3));
  float tailFade = smoothstep(0.0, min(0.17, tail * 0.48), tail - age);
  float life = pow(max(0.0, 1.0 - age), 0.83);
  float erode = tear * (0.06 + 0.63 * age) * (1.0 - cloud);
  float inside = smoothstep(erode - 0.055, erode + 0.16, u) * (1.0 - smoothstep(0.96, 1.018, u));
  float cell = 0.52 * cloud + 0.48 * breaks;
  float holes = mix(1.0, smoothstep(0.24 + age * 0.31, 0.56 + age * 0.19, cell),
    min(1.0, tear * mix(0.50, 1.25, smoothstep(0.07, 0.63, age))));
  float edgeX = 0.988 + 0.024 * tear * (warp - 0.5);
  float edge = abs(u - edgeX);
  float aa = clamp(fwidth(u) * 0.7, 0.003, 0.024);
  float rim = 1.0 - smoothstep(0.009, 0.011 + aa, edge);
  float bleed = exp(-edge * mix(29.0, 17.0, heavy));
  float resolve = smoothstep(0.18, 0.60, cloud + 0.24 * breaks);
  float core = rim * (0.25 + 0.75 * resolve) * exp(-age * 4.15);
  float wake = inside * holes * (0.14 + 0.97 * cell * cell + 0.54 * smoothstep(0.44, 0.79, cell))
    * mix(0.78, 1.23, heavy);
  // Three tapered streaks peel away from the ribbon. No extra draw or particle pool.
  float sheds = 0.0;
  for (int i = 0; i < 3; i++) {
    float key = hash(vec2(18.9 * variation, float(i) + 2.3));
    float birth = 0.10 + 0.16 * float(i) + 0.12 * key;
    float h = (age - birth) / (0.20 + 0.13 * key);
    float q = clamp(h, 0.0, 1.0);
    float distance = abs(u - (1.024 + q*q * (0.075 + 0.075*key) + 0.018*sin(time*17.0 + 19.0*key)));
    float strip = 1.0 - smoothstep(0.004, 0.008 + aa, distance);
    sheds += strip * smoothstep(0.0, 0.28, q) * (1.0 - smoothstep(0.53, 1.0, q)) * (0.6 + key);
  }
  vec3 energy = tint * (wake + bleed * 0.39) + mix(tint, vec3(1.0, 0.94, 0.79), 0.42) * sheds * tear * 1.48;
  energy += mix(tint, vec3(0.96, 1.0, 1.0), 0.88) * core * (2.2 + 2.8 * heat);
  float alpha = opacity * tailFade * life * mix(0.43, 1.0, heat);
  // Spend the gain on coverage first: tone mapping would bleach and cap a brighter colour.
  float gain = alpha * glow, shown = min(1.0, max(alpha, gain));
  gl_FragColor = vec4(energy * (gain / max(shown, 1e-4)), shown);
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
}`;

export function createWeaponTrail(THREE, parent, { quality = 'desktop', seed = 1, maxActive = 2 } = {}) {
  qualityOf(quality);
  if (!Number.isInteger(maxActive) || maxActive < 1 || maxActive > 8) throw new RangeError('weapon-trail maxActive must be in [1, 8]');
  const samples = SAMPLES[quality];
  const indices = new Uint16Array((samples - 1) * 6);
  for (let i = 0; i < samples - 1; i++) {
    const v = i * 2;
    indices.set([v, v + 1, v + 2, v + 1, v + 3, v + 2], i * 6);
  }
  const pool = Array.from({ length: maxActive }, () => {
    const geometry = new THREE.BufferGeometry();
    const positions = new THREE.BufferAttribute(new Float32Array(samples * 6), 3).setUsage(THREE.DynamicDrawUsage);
    const ribbon = new THREE.BufferAttribute(new Float32Array(samples * 4), 2).setUsage(THREE.DynamicDrawUsage);
    const heat = new THREE.BufferAttribute(new Float32Array(samples * 4), 2).setUsage(THREE.DynamicDrawUsage);
    geometry.setAttribute('position', positions);
    geometry.setAttribute('uv', ribbon);
    geometry.setAttribute('heat', heat);
    // Each geometry gets its own attribute lifetime; the immutable CPU index data is shared.
    geometry.setIndex(new THREE.BufferAttribute(indices, 1));
    geometry.setDrawRange(0, 0);
    const material = new THREE.ShaderMaterial({
      vertexShader, fragmentShader, transparent: true, depthWrite: false, side: THREE.DoubleSide,
      forceSinglePass: true, blending: THREE.AdditiveBlending,
      uniforms: { tint: { value: new THREE.Color() }, opacity: { value: 0 }, glow: { value: 1 }, tear: { value: 0 },
        variation: { value: 0 }, tail: { value: 1 }, time: { value: 0 }, heavy: { value: 0 } },
    });
    const mesh = new THREE.Mesh(geometry, material);
    mesh.visible = false;
    mesh.frustumCulled = false;
    parent.add(mesh);
    return mesh;
  });
  const local = new THREE.Matrix4();
  const history = Array.from({ length: samples }, () => ({
    base: new THREE.Vector3(), tip: new THREE.Vector3(), t: 0,
  }));
  const center = new THREE.Vector3(), direction = new THREE.Vector3();
  const a = new THREE.Vector3(), b = new THREE.Vector3(), span = new THREE.Vector3(), previousSpan = new THREE.Vector3();
  const sweep = new THREE.Vector3(), edgeA = new THREE.Vector3(), edgeB = new THREE.Vector3();
  const left = new THREE.Vector3(), right = new THREE.Vector3();
  let disposed = false, draws = 0, triangles = 0;

  function update(mesh, { cue, params: p, age, index }, position) {
    const opacity = p.opacity * (1 - (age / p.duration) ** 3.2);
    const heavy = p.style === 'heavy';
    const reach = heavy ? Math.min(1, p.history * 1.65) : p.history;
    const window = Math.min(age, reach);
    if (typeof cue.sampleBlade !== 'function' || window <= 0 || opacity <= 0) return 0;
    const step = window / (samples - 1), unit = worldScale(parent), still = 1e-5*unit; // sockets are sampled in world space
    const { position: vertices, uv, heat } = mesh.geometry.attributes;
    let rows = 0, lastAge = 0, newest = 0, span01 = 1;
    function row(t, center, span, speed) {
      const lookback = (position - t) / reach;
      const factor = Math.min(1, speed / p.referenceSpeed);
      const width = p.width * (0.32 + 0.68 * Math.sqrt(factor)) * (1 - 0.36 * lookback) * (heavy ? 1 : 0.66);
      const outer = 1.07 + 0.15 * p.tear;
      // A crescent closes onto the sampled tip at both ends; the fullest part sits just behind the leading end.
      const along = Math.min(1, Math.max(0, (lookback - newest) / span01));
      const crescent = 1 - p.taper * (1 - Math.max(0, Math.sin(Math.PI * along ** 0.55)) ** 0.8);
      // UV 1 is the sampled tip; the narrow margin allows sparks to separate from the edge.
      left.copy(center).addScaledVector(span, 0.5 - 1.1 * width * crescent).applyMatrix4(local);
      right.copy(center).addScaledVector(span, 0.5 + (outer - 1) * width * crescent).applyMatrix4(local);
      vertices.setXYZ(rows*2, left.x, left.y, left.z);
      vertices.setXYZ(rows*2+1, right.x, right.y, right.z);
      const weight = p.taper ? Math.max(1e-3, width * crescent) : 1;
      heat.setXY(rows*2, factor, weight);
      heat.setXY(rows*2+1, factor, weight);
      uv.setXY(rows*2, -0.10, lookback);
      uv.setXY(rows*2+1, outer, lookback);
      lastAge = lookback;
      rows++;
    }
    for (let i = 0; i < samples; i++) {
      const h = history[i];
      h.t = Math.max(cue.at, position - i * step);
      cue.sampleBlade(h.t, h.base, h.tip);
    }
    // Keep one connected run. A tiny recoil cannot erase the previous slash or join back across it.
    let first = 0, last = 0, distance = 0, bestStart = 0, bestEnd = 0, best = 0;
    const fullRun = history[0].base.distanceTo(history[0].tip) * 0.095;
    function remember() {
      if (distance > best && best < fullRun) {
        best = distance;
        bestStart = first;
        bestEnd = last;
      }
    }
    for (let i = 1; i < samples; i++) {
      const h = history[i], prev = history[last];
      a.subVectors(h.base, prev.base);
      b.subVectors(h.tip, prev.tip);
      const travel = Math.max(a.length(), b.length());
      if (travel < still) {
        if (!distance) first = last = i;
        continue;
      }
      span.subVectors(h.tip, h.base);
      previousSpan.subVectors(prev.tip, prev.base);
      const spanSq = previousSpan.lengthSq();
      edgeA.crossVectors(previousSpan, a);
      edgeB.crossVectors(span, b);
      sweep.copy(edgeA).add(edgeB);
      // Opposite endpoint sweeps fold the quad; movement along the blade has no ribbon surface.
      const folded = !(span.dot(previousSpan) > 0.5 * Math.sqrt(spanSq * span.lengthSq())) ||
        edgeA.dot(edgeB) < 0 || sweep.lengthSq() <= spanSq * travel * travel * 0.005;
      sweep.normalize();
      if (folded || (distance > 0 && sweep.dot(direction) < 0.22)) {
        remember();
        if (best >= fullRun && bestEnd > bestStart) break;
        distance = 0;
        first = folded ? i : last;
        if (folded) { last = i; continue; }
      }
      direction.copy(sweep);
      distance += travel;
      last = i;
    }
    remember();
    if (bestEnd <= bestStart) return 0;
    newest = (position - history[bestStart].t) / reach;
    span01 = Math.max(1e-6, (position - history[bestEnd].t) / reach - newest);
    let headSpeed = 0, previous = history[bestStart];
    for (let i = bestStart + 1; i <= bestEnd; i++) {
      const h = history[i];
      const travel = Math.max(h.base.distanceTo(previous.base), h.tip.distanceTo(previous.tip));
      if (travel < still) continue;
      const speed = travel / (previous.t - h.t) / unit;
      if (!rows) {
        headSpeed = speed;
        row(previous.t, center.addVectors(previous.base, previous.tip).multiplyScalar(0.5),
          span.subVectors(previous.tip, previous.base), speed);
      }
      headSpeed += (speed - headSpeed) * 0.65;
      row(h.t, center.addVectors(h.base, h.tip).multiplyScalar(0.5), span.subVectors(h.tip, h.base), headSpeed);
      previous = h;
    }
    if (rows < 2) return 0;
    vertices.needsUpdate = uv.needsUpdate = heat.needsUpdate = true;
    const uniforms = mesh.material.uniforms;
    uniforms.tint.value.set(p.color);
    uniforms.opacity.value = opacity;
    uniforms.glow.value = p.glow;
    uniforms.tear.value = p.tear;
    uniforms.variation.value = createRandom(seed ^ Math.imul(index + 1, 0x9e3779b1))();
    uniforms.tail.value = lastAge;
    uniforms.time.value = age;
    uniforms.heavy.value = Number(heavy);
    return (rows - 1) * 2;
  }

  function hide(mesh) { mesh.visible = false; mesh.geometry.setDrawRange(0, 0); }
  function clear() { for (const mesh of pool) hide(mesh); draws = triangles = 0; }
  return {
    draw(cues, position) {
      if (disposed) return;
      const uses = activeUses(META, cues, position, maxActive);
      if (!uses.length) { clear(); return; }
      parent.updateWorldMatrix(true, false);
      local.copy(parent.matrixWorld).invert();
      draws = triangles = 0;
      for (const use of uses) {
        const mesh = pool[draws];
        const count = update(mesh, use, position);
        if (!count) continue;
        mesh.geometry.setDrawRange(0, count * 3);
        mesh.visible = true;
        triangles += count;
        draws++;
      }
      for (let i = draws; i < pool.length; i++) hide(pool[i]);
    },
    clear,
    dispose() {
      if (disposed) return;
      disposed = true;
      clear();
      for (const mesh of pool) {
        mesh.removeFromParent();
        mesh.geometry.dispose();
        mesh.material.dispose();
      }
      pool.length = 0;
    },
    stats() { return { drawCalls: draws, triangles, particles: 0, lights: 0 }; },
  };
}
