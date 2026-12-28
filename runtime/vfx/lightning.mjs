import { activeUses, createRandom, qualityOf } from './core.mjs';

export const META = {
  id: 'lightning',
  params: {
    duration: { type: 'number', min: 0.1, max: 5, default: 1.1 },
    mode: { type: 'enum', values: ['strike', 'crawl', 'converge'], default: 'strike' },
    height: { type: 'number', min: 0.1, max: 40, default: 5.8 },
    reach: { type: 'number', min: 0.1, max: 20, default: 3.5 },
    width: { type: 'number', min: 0.003, max: 0.5, default: 0.063 },
    jitter: { type: 'number', min: 0, max: 1.5, default: 0.85 },
    intensity: { type: 'number', min: 0.1, max: 3, default: 1 },
    color: { type: 'color', default: '#579dff' },
  },
};

// [segments per branch, total branches, slots, independently lit slots]
const tiers = { mobile: [8, 7, 2, 1], desktop: [16, 12, 3, 2], cinematic: [32, 18, 4, 3] };
const vertex = `
  attribute vec3 tangent;
  attribute vec3 ribbon;
  varying vec2 beam;
  void main() {
    vec4 p = modelViewMatrix * vec4(position, 1.);
    vec3 tangentV = mat3(modelViewMatrix) * tangent;
    vec3 toEye = isOrthographic ? vec3(0.,0.,1.) : -normalize(p.xyz);
    vec3 across = cross(tangentV, toEye);
    if (dot(across,across) < 1e-10) across = vec3(1.,0.,0.);
    p.xyz += normalize(across) * length(modelViewMatrix[0].xyz) * ribbon.x * ribbon.y;
    beam = vec2(ribbon.x, ribbon.z);
    gl_Position = projectionMatrix * p;
  }`;
const fragment = `
  varying vec2 beam;
  uniform vec3 tint;
  void main() {
    float x = abs(beam.x);
    float core = 1. - smoothstep(.065, .23, x);
    float body = exp(-x*x*10.);
    float halo = pow(max(0.,1.-x),1.75);
    vec3 color = mix(tint, vec3(.95,.985,1.), core);
    gl_FragColor = vec4(color, clamp(beam.y * (.08*halo + .35*body + .77*core),0.,1.));
    #include <colorspace_fragment>
  }`;

export function createLightning(THREE, parent, { quality = 'desktop', seed = 1, maxActive } = {}) {
  const limit = qualityOf(quality);
  const [segments, branches, capacity, lightCapacity] = tiers[quality];
  if (maxActive !== undefined && (!Number.isInteger(maxActive) || maxActive < 1)) throw new RangeError('maxActive must be a positive integer');
  const count = Math.min(maxActive ?? 1, capacity);
  const pointsPerBranch = segments + 1, n = branches * pointsPerBranch;
  const indices = new Uint16Array(branches * segments * 6);
  for (let b = 0, j = 0; b < branches; b++) {
    for (let i = 0; i < segments; i++) {
      const p = 2 * (b * pointsPerBranch + i);
      indices.set([p, p+1, p+2, p+2, p+1, p+3], j); j += 6;
    }
  }
  const points = Array.from({ length: n }, () => new THREE.Vector3());
  const depth = new Uint8Array(branches);
  const span = new Float32Array(branches);
  const skew = new THREE.Vector3();
  const pool = Array.from({ length: count }, (_, i) => {
    const root = new THREE.Group();
    const geometry = new THREE.BufferGeometry();
    for (const attribute of ['position', 'tangent', 'ribbon']) {
      geometry.setAttribute(attribute, new THREE.BufferAttribute(new Float32Array(n * 6), 3).setUsage(THREE.DynamicDrawUsage));
    }
    geometry.setIndex(new THREE.BufferAttribute(indices, 1));
    const material = new THREE.ShaderMaterial({ vertexShader: vertex, fragmentShader: fragment,
      uniforms: { tint: { value: new THREE.Color() } }, transparent: true, depthWrite: false,
      side: THREE.DoubleSide, forceSinglePass: true, blending: THREE.AdditiveBlending, toneMapped: false });
    const mesh = new THREE.Mesh(geometry, material);
    mesh.frustumCulled = false;
    root.add(mesh);
    // Highest-priority cue uses the first slot. At most one or a few local, unshadowed lights.
    const light = i < Math.min(limit.lights, lightCapacity) ? new THREE.PointLight(0xffffff, 0, 0, 2) : null;
    if (light) root.add(light);
    root.visible = false;
    parent.add(root);
    return { root, mesh, light };
  });
  let active = 0, lights = 0, disposed = false;

  function displace(start, end, amplitude, random, crawl) {
    if (end - start < 2) return;
    const a = points[start], b = points[end], j = (start + end) >> 1;
    const kick = a.distanceTo(b) * amplitude;
    const mid = points[j].addVectors(a, b).multiplyScalar(0.5);
    mid.x += (random() - 0.5) * kick;
    mid.z += (random() - 0.5) * kick;
    mid.y += (random() - 0.5) * kick * (crawl ? 0.08 : 0.36);
    if (crawl) mid.y = Math.max(0.025, mid.y);
    displace(start, j, amplitude * 0.86, random, crawl);
    displace(j, end, amplitude * 0.86, random, crawl);
  }

  function paint(slot, use) {
    const { cue, age, params: p, index } = use;
    const t = age / p.duration;
    const key = seed ^ Math.imul(index + 1, 0x9e3779b1);
    const timing = createRandom(key ^ 0x722e4c);
    // A dim leader reaches ground at 22%; the return propagates in the opposite direction.
    let strike = 0.22, last = strike, afterglow = 0, event = 0;
    for (let pulse = 1; pulse <= 3; pulse++) {
      strike += 0.14 + timing() * 0.09;
      if (t < strike) continue;
      last = strike; event = pulse;
    }
    if (t < 0.22) afterglow = Math.sin(Math.PI * t / 0.44) * 0.42;
    else afterglow = (1.34 - 0.20 * event) * Math.exp(-(t-last) * (event === 0 ? 15 : 12));
    const envelope = afterglow * Math.min(1, (1-t) * 5) * p.intensity;
    const leader = t < 0.22 ? t / 0.22 : 1;
    const returned = Math.min(1, Math.max(0, (t-last) / 0.022));
    const crawl = p.mode === 'crawl';
    const primary = p.mode === 'strike' ? 1 : 3;
    const paths = createRandom(key ^ Math.imul(event, 0x286531));
    const orientation = paths() * Math.PI * 2;
    const { position, tangent, ribbon } = slot.mesh.geometry.attributes;
    for (let b = 0; b < branches; b++) {
      const start = b * pointsPerBranch, end = start + segments;
      const from = points[start], to = points[end];
      if (b < primary) {
        depth[b] = 0;
        const angle = orientation + b * 2.08 + (paths() - 0.5) * 0.7;
        const radius = p.reach * (0.72 + paths() * 0.44) * (primary === 1 ? 0.47 : 1);
        const x = Math.cos(angle) * radius, z = Math.sin(angle) * radius;
        if (crawl) { from.set(0, 0.055, 0); to.set(x, 0.09, z); }
        else { from.set(x, p.height * (0.84 + paths() * 0.18), z); to.set(0, 0.04, 0); }
      } else {
        const source = (b - primary) >> 1;
        const lo = source * pointsPerBranch;
        const sibling = (b - primary) & 1;
        const k = Math.min(segments-1, 1 + Math.floor((0.16 + sibling*0.34 + paths()*0.25) * segments));
        from.copy(points[lo + k]);
        depth[b] = depth[source] + 1;
        const len = span[source] * (0.43 + paths() * 0.24);
        const angle = orientation + source*2.39996 + sibling*2.7 + (paths()-0.5)*1.72;
        skew.subVectors(points[lo + k + 1], points[lo + k - 1]).normalize();
        skew.x = skew.x * 0.35 + Math.cos(angle);
        skew.z = skew.z * 0.35 + Math.sin(angle);
        skew.y = crawl ? 0 : skew.y * 0.3 + (paths() - 0.34) * 0.95;
        to.copy(from).addScaledVector(skew.normalize(), len);
        if (crawl) to.y = 0.045 + paths() * 0.12;
        else to.y = Math.max(0.035, to.y);
      }
      span[b] = from.distanceTo(to);
      displace(start, end, p.jitter * (b < primary ? 0.82 : 1), paths, crawl);
      const thin = 0.49 ** depth[b];
      const dim = 0.56 ** depth[b];
      for (let i = 0; i <= segments; i++) {
        const u = i / segments;
        const j = start + i, q = points[j];
        skew.subVectors(points[Math.min(end,j+1)], points[Math.max(start,j-1)]);
        const rootFade = depth[b] || crawl ? 1 : Math.min(1,0.15+u*14);
        const width = p.width * 4.8 * thin * rootFade * (1 - u * (depth[b] ? 0.78 : 0.36)) * (0.87 + 0.26 * paths());
        const branchAge = depth[b] ? Math.min(1, u * 0.55 + 0.43) : u;
        const transmission = Math.min(1, Math.max(0, (leader - branchAge) * 12 + 0.06));
        const returnStroke = t < 0.22 ? 0.52 : 0.57 + 0.43 * Math.min(1, Math.max(0, (returned + u - 0.93) * 16));
        const gain = envelope * dim * transmission * returnStroke * (1 - u * 0.48 * Number(b >= primary));
        position.setXYZ(j*2, q.x, q.y, q.z); position.setXYZ(j*2+1, q.x, q.y, q.z);
        tangent.setXYZ(j*2, skew.x, skew.y, skew.z); tangent.setXYZ(j*2+1, skew.x, skew.y, skew.z);
        ribbon.setXYZ(j*2, -1, width, gain); ribbon.setXYZ(j*2+1, 1, width, gain);
      }
    }
    position.needsUpdate = tangent.needsUpdate = ribbon.needsUpdate = true;
    parent.worldToLocal(cue.anchor.getWorldPosition(slot.root.position));
    slot.mesh.material.uniforms.tint.value.set(p.color);
    if (slot.light) {
      slot.light.intensity = t < 0.22 ? 0 : Math.min(34, envelope * 19);
      slot.light.visible = slot.light.intensity > 0.15;
      slot.light.position.set(0, crawl ? 0.25 : 0.55, 0);
      slot.light.distance = Math.min(8, Math.max(1, p.reach * 1.3));
      slot.light.color.set(p.color);
      if (slot.light.visible) lights++;
    }
    slot.root.visible = true;
  }

  function hideFrom(i) {
    for (let j = i; j < active; j++) pool[j].root.visible = false;
    active = i;
  }
  function clear() { hideFrom(0); lights = 0; }
  return {
    draw(cues, position) {
      if (disposed) return;
      const uses = activeUses(META, cues, position, count);
      lights = 0;
      let visible = 0;
      for (let i = uses.length-1; i >= 0; i--) {
        if (uses[i].age > 0) paint(pool[visible++], uses[i]);
      }
      hideFrom(visible);
    },
    clear,
    dispose() {
      if (disposed) return;
      clear(); disposed = true;
      for (const { root, mesh, light } of pool) {
        root.removeFromParent(); mesh.geometry.dispose(); mesh.material.dispose(); light?.dispose();
      }
    },
    stats() { return { drawCalls: active, triangles: active * branches * segments * 2, particles: 0, lights }; },
  };
}
