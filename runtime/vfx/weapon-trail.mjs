import { activeUses, createRandom, qualityOf } from './core.mjs';

export const META = {
  id: 'weapon-trail',
  params: {
    duration: { type: 'number', min: 0.06, max: 3, default: 0.55 },
    history: { type: 'number', min: 0.025, max: 1, default: 0.23 },
    width: { type: 'number', min: 0.05, max: 2, default: 1 },
    referenceSpeed: { type: 'number', min: 0.1, max: 100, default: 8 },
    tear: { type: 'number', min: 0, max: 1, default: 0.68 },
    opacity: { type: 'number', min: 0, max: 1, default: 0.95 },
    color: { type: 'color', default: '#6fc8ff' },
  },
};

const SAMPLES = { mobile: 20, desktop: 42, cinematic: 72 };
const vertexShader = `varying vec2 vRibbon;
void main() {
  vRibbon = uv;
  gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
}`;
const fragmentShader = `varying vec2 vRibbon;
uniform vec3 tint;
uniform float opacity, tear, variation, tail, stepAge;
void main() {
  float u = vRibbon.x, age = vRibbon.y;
  float grain = sin(u * (29.0 + variation * 31.0) + age * 15.0 + variation * 31.0);
  float fibers = sin(u * (65.0 + variation * 41.0) - age * 9.0 + grain * 1.8);
  float ragged = tear * (0.04 + age * 0.27) * max(0.0, 0.42 * grain + 0.58 * fibers);
  float envelope = pow(max(0.0, 1.0 - age - ragged), 1.4);
  float tailFade = smoothstep(0.0, min(tail * 0.40, stepAge * 2.4), max(0.0, tail - age));
  float edge = smoothstep(0.0, 0.20, u) * (1.0 - smoothstep(0.965, 1.0, u));
  float foil = exp(-age / min(0.12, stepAge * 3.5));
  float rim = exp(-abs(u - 0.93) * 24.0);
  float filament = 0.72 + 0.28 * (0.46 * grain + 0.54 * fibers);
  vec3 cool = tint * vec3(0.61, 0.76, 1.0);
  vec3 hot = mix(tint, vec3(1.0, 0.87, 0.76), foil * 0.70 + rim * 0.15);
  gl_FragColor = vec4(mix(cool, hot, max(foil, 0.72 * rim)) * (0.71 + 1.7 * foil + 0.94 * rim),
    opacity * tailFade * envelope * edge * mix(filament * 0.78, 1.0, max(foil, rim)));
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
    geometry.setAttribute('position', positions);
    geometry.setAttribute('uv', ribbon);
    // Each geometry gets its own attribute lifetime; the immutable CPU index data is shared.
    geometry.setIndex(new THREE.BufferAttribute(indices, 1));
    geometry.setDrawRange(0, 0);
    const material = new THREE.ShaderMaterial({
      vertexShader, fragmentShader, transparent: true, depthWrite: false, side: THREE.DoubleSide,
      forceSinglePass: true, blending: THREE.AdditiveBlending,
      uniforms: { tint: { value: new THREE.Color() }, opacity: { value: 0 }, tear: { value: 0 },
        variation: { value: 0 }, tail: { value: 1 }, stepAge: { value: 0 } },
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
    const window = Math.min(age, p.history);
    if (typeof cue.sampleBlade !== 'function' || window <= 0 || opacity <= 0) return 0;
    const step = window / (samples - 1);
    const { position: vertices, uv } = mesh.geometry.attributes;
    let rows = 0, lastAge = 0;
    function row(t, center, span, speed) {
      const lookback = (position - t) / p.history;
      const factor = Math.min(1, speed / p.referenceSpeed);
      const width = p.width * (0.29 + 0.71 * Math.sqrt(factor)) * (1 - 0.43 * lookback);
      // Keep the cutting edge on the raw swept tip; speed varies the inward width only.
      left.copy(center).addScaledVector(span, 0.5 - width).applyMatrix4(local);
      right.copy(center).addScaledVector(span, 0.5).applyMatrix4(local);
      vertices.setXYZ(rows*2, left.x, left.y, left.z);
      vertices.setXYZ(rows*2+1, right.x, right.y, right.z);
      uv.setXY(rows*2, 0, lookback);
      uv.setXY(rows*2+1, 1, lookback);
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
      if (travel < 1e-5) {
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
    let headSpeed = 0, previous = history[bestStart];
    for (let i = bestStart + 1; i <= bestEnd; i++) {
      const h = history[i];
      const travel = Math.max(h.base.distanceTo(previous.base), h.tip.distanceTo(previous.tip));
      if (travel < 1e-5) continue;
      const speed = travel / (previous.t - h.t);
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
    vertices.needsUpdate = uv.needsUpdate = true;
    const uniforms = mesh.material.uniforms;
    uniforms.tint.value.set(p.color);
    uniforms.opacity.value = opacity;
    uniforms.tear.value = p.tear;
    uniforms.variation.value = createRandom(seed ^ Math.imul(index + 1, 0x9e3779b1))();
    uniforms.tail.value = lastAge;
    uniforms.stepAge.value = step / p.history;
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
