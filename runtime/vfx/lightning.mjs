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
    mass: { type: 'number', min: 0, max: 1, default: 0 },
    color: { type: 'color', default: '#579dff' },
  },
};

// [samples per path, ordinary paths, ultimate paths, slots, lit slots]
const tiers = { mobile: [24, 7, 19, 2, 1], desktop: [48, 11, 34, 3, 2], cinematic: [64, 15, 48, 4, 3] };
const vertex = `
  attribute vec3 tangent;
  attribute vec3 ribbon;
  varying vec3 beam;
  void main() {
    vec4 p = modelViewMatrix * vec4(position, 1.);
    vec3 tangentV = mat3(modelViewMatrix) * tangent;
    vec3 toEye = isOrthographic ? vec3(0.,0.,1.) : -normalize(p.xyz);
    vec3 across = cross(tangentV, toEye);
    if (dot(across,across) < 1e-10) across = vec3(1.,0.,0.);
    p.xyz += normalize(across) * length(modelViewMatrix[0].xyz) * ribbon.x * abs(ribbon.y);
    beam = vec3(ribbon.x, ribbon.z, step(ribbon.y,0.));
    gl_Position = projectionMatrix * p;
  }`;
const fragment = `
  varying vec3 beam;
  uniform vec3 tint;
  void main() {
    float x = abs(beam.x);
    float core = 1. - smoothstep(.030, .125, x);
    float corona = exp(-x*x*36.);
    float halo = pow(max(0.,1.-x*x),3.5) * exp(-x*x*4.);
    vec3 haloTint=mix(tint,vec3(.91,.24,.058),.87*beam.z);
    vec3 hot=mix(vec3(.95,.985,1.),vec3(1.,.80,.49),beam.z);
    vec3 color = mix(haloTint,hot,.74*core+.19*corona);
    gl_FragColor = vec4(color, clamp(beam.y * (.14*halo + .25*corona + .83*core),0.,1.));
    #include <colorspace_fragment>
  }`;

export function createLightning(THREE, parent, { quality = 'desktop', seed = 1, maxActive } = {}) {
  const limit = qualityOf(quality);
  const [segments, ordinary, branches, capacity, lightCapacity] = tiers[quality];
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
  const groundPath = new Uint8Array(branches);
  const skew = new THREE.Vector3();
  const white = new THREE.Color(0xffffff);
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
  let active = 0, lights = 0, triangles = 0, disposed = false;

  function displace(start, end, amplitude, random, crawl) {
    if (end - start < 2) return;
    const a = points[start], b = points[end], j = (start + end) >> 1;
    const kick = a.distanceTo(b) * amplitude * (end-start > segments*.36 ? .64 : 1);
    const mid = points[j].addVectors(a, b).multiplyScalar(0.5);
    mid.x += (random() - 0.5) * kick;
    mid.z += (random() - 0.5) * kick;
    mid.y += (random() - 0.5) * kick * (crawl ? 0.08 : 0.36);
    if (crawl) mid.y = Math.max(0.025, mid.y);
    displace(start, j, amplitude * 1.045, random, crawl);
    displace(j, end, amplitude * 1.045, random, crawl);
  }

  function paint(slot, use) {
    const { cue, age, params: p, index } = use;
    const normalized = age / p.duration;
    const t = Math.abs(normalized-.22) < 1e-9 ? .22 : normalized;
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
    else afterglow = (event === 0 ? 1.34 : .84-.13*event) * Math.exp(-(t-last) * (event === 0 ? 15 : 13));
    const envelope = afterglow * Math.min(1, (1-t) * 5) * p.intensity;
    const leader = Math.min(1, t / .22);
    const returned = Math.min(1, Math.max(0, (t-last) / .018));
    const crawl = p.mode === 'crawl', mass = p.mode === 'strike' ? p.mass : 0;
    const aerial = crawl ? 0 : p.mode === 'converge' ? 3 : 1 + Math.ceil(mass * (quality === 'mobile' ? 2 : 3));
    const runners = crawl ? 3 : t >= .22 ? Math.ceil(mass * (quality === 'mobile' ? 4 : 7)) : 0;
    const roots = aerial + runners;
    const pathCount = ordinary + Math.round((branches-ordinary) * mass * (t < .22 ? .26 : 1));
    const orientation = createRandom(key ^ 0x840f16)() * Math.PI * 2;
    const { position, tangent, ribbon } = slot.mesh.geometry.attributes;
    for (let b = 0; b < pathCount; b++) {
      // Keep trunk position and detail unchanged when paths are added or removed.
      const paths = createRandom(key ^ Math.imul(b+1, 0x286531) ^ Math.imul(event, 0x563a01));
      const start = b * pointsPerBranch, end = start + segments;
      const from = points[start], to = points[end];
      if (b < roots) {
        groundPath[b] = Number(b >= aerial);
        depth[b] = 0;
        const angle = orientation + b * 2.39996 + (paths()-.5)*.55;
        const reach = p.reach * (.59 + paths()*.5);
        const x = Math.cos(angle)*reach, z = Math.sin(angle)*reach;
        if (groundPath[b]) {
          from.set(x*.04,.04,z*.04);
          to.set(x,.065 + paths()*.06,z);
        } else if (b === 0 && p.mode === 'strike') {
          from.set(.48*x, p.height, .48*z);
          to.set(0,.045,0);
        } else {
          from.set(x*(.94+.32*mass), p.height*(.76+.28*paths()), z*(.94+.32*mass));
          to.set(x*.52*mass,.045,z*.52*mass);
        }
      } else {
        const i = b-roots, near = mass > 0 && i % 3 !== 0;
        const source = near ? i % roots : Math.floor(i/2);
        const lo = source * pointsPerBranch;
        groundPath[b] = groundPath[source];
        depth[b] = depth[source]+1;
        const u = near && !groundPath[b] ? .64 + paths()*.31 : .17+paths()*.66;
        const k = 1 + Math.floor(u*(segments-1));
        from.copy(points[lo+k]);
        const len = span[source] * (near ? .15+paths()*.24 : .23+paths()*.28);
        const angle = orientation + i*2.39996 + (paths()-.5)*1.4;
        skew.subVectors(points[lo+k+1], points[lo+k-1]).normalize();
        skew.set(skew.x*.42+Math.cos(angle), groundPath[b] ? 0 : skew.y*.4+(paths()-.53)*.94,
          skew.z*.42+Math.sin(angle));
        to.copy(from).addScaledVector(skew.normalize(), len);
        to.y = groundPath[b] ? .045+paths()*.13 : Math.max(.035,to.y);
      }
      const ground = groundPath[b] !== 0, child = depth[b] > 0, main = b === 0;
      span[b] = from.distanceTo(to);
      displace(start, end, p.jitter*(ground ? .98 : child ? .95 : .72), paths, ground);
      const thin = (main ? 1 : ground ? .57 : child ? .74 : .54) * .63**depth[b];
      const dim = (main ? 1 : ground ? .69 : child ? .81 : .61) * .72**depth[b];
      const head = ground && !crawl ? .42 + (t-.22)*9.5 : 1;
      const flicker = .7 + .3*paths();
      for (let i = 0; i <= segments; i++) {
        const u = i / segments, j = start+i, q = points[j];
        skew.subVectors(points[Math.min(end,j+1)], points[Math.max(start,j-1)]);
        const endFade = child || ground ? Math.min(1,(1-u)*6) : Math.min(1,u*6);
        const taper = child || ground ? 1-u*.85 : .49+.51*u;
        const width = p.width * (main ? 5.1 : 4.3) * thin * taper * (.3+.7*endFade)
          * (.78+.32*paths()+.16*Math.sin(u*29+orientation)) * (ground ? -1 : 1);
        const branchAge = child ? .31 + .67*u : u;
        const advance = !ground && t >= .22 ? 1
          : Math.min(1, Math.max(0, ((ground ? head : leader)-branchAge)*15+.17));
        const stroke = t < .22 ? .56 : .78+.22*Math.min(1,Math.max(0,(returned+u-.91)*16));
        const gain = envelope * (main ? 1.36 : 1) * dim * advance * stroke * endFade * flicker
          * (.78+.30*paths()+.14*Math.sin(u*41+t*51));
        position.setXYZ(j*2, q.x, q.y, q.z); position.setXYZ(j*2+1, q.x, q.y, q.z);
        tangent.setXYZ(j*2, skew.x, skew.y, skew.z); tangent.setXYZ(j*2+1, skew.x, skew.y, skew.z);
        ribbon.setXYZ(j*2, -1, width, gain); ribbon.setXYZ(j*2+1, 1, width, gain);
      }
    }
    slot.mesh.geometry.setDrawRange(0, pathCount*segments*6);
    triangles += pathCount*segments*2;
    for (const attribute of [position,tangent,ribbon]) {
      attribute.clearUpdateRanges();
      attribute.addUpdateRange(0,pathCount*pointsPerBranch*6);
      attribute.needsUpdate = true;
    }
    parent.worldToLocal(cue.anchor.getWorldPosition(slot.root.position));
    slot.mesh.material.uniforms.tint.value.set(p.color);
    if (slot.light) {
      const flash = t < .22 ? 0 : Math.exp(-(t-last)*31)*(event === 0 ? 1 : .24);
      slot.light.intensity = Math.min(290, (23+114*mass)*flash*p.intensity + (t >= .22 ? 7*envelope : 0));
      slot.light.visible = slot.light.intensity > .16;
      slot.light.position.set(.18, crawl ? .45 : 1.02 + .42*mass, .32);
      slot.light.distance = Math.min(20, Math.max(2.5, p.reach*(1.55+.62*mass)));
      slot.light.color.set(p.color).lerp(white, .44);
      if (slot.light.visible) lights++;
    }
    slot.root.visible = true;
  }

  function hideFrom(i) {
    for (let j = i; j < active; j++) pool[j].root.visible = false;
    active = i;
  }
  function clear() { hideFrom(0); triangles = lights = 0; }
  return {
    draw(cues, position) {
      if (disposed) return;
      const uses = activeUses(META, cues, position, count);
      triangles = lights = 0;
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
    stats() { return { drawCalls: active, triangles, particles: 0, lights }; },
  };
}
