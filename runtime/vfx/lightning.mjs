import { activeUses, createRandom, qualityOf, restLight, worldScale } from './core.mjs';

export const META = {
  id: 'lightning',
  params: {
    duration: { type: 'number', min: 0.1, max: 5, default: 1.1 },
    mode: { type: 'enum', values: ['strike', 'crawl', 'converge'], default: 'strike' },
    leadIn: { type: 'boolean', default: true },
    height: { type: 'number', min: 0.1, max: 40, default: 5.8 },
    reach: { type: 'number', min: 0.1, max: 20, default: 3.5 },
    width: { type: 'number', min: 0.003, max: 0.5, default: 0.063 },
    jitter: { type: 'number', min: 0, max: 1.5, default: 0.85 },
    intensity: { type: 'number', min: 0.1, max: 3, default: 1 },
    mass: { type: 'number', min: 0, max: 1, default: 0 },
    color: { type: 'color', default: '#579dff' },
  },
};

// [segments per long path, long paths, segments per twig, ordinary paths, ultimate paths, slots, lit slots]
const tiers = { mobile: [36, 7, 16, 7, 19, 2, 1], desktop: [64, 11, 40, 11, 34, 3, 2], cinematic: [88, 12, 56, 15, 48, 4, 3] };
// Bounds on lateral offset per unit travelled. A slope step never exceeds MAX_KINK, so no turn does either (radians).
const MAX_SLOPE = .72, MAX_KINK = .80;
const vertex = `
  attribute vec3 tangent;
  attribute vec4 ribbon;
  varying vec4 beam;
  void main() {
    vec4 p = modelViewMatrix * vec4(position, 1.);
    vec3 tangentV = mat3(modelViewMatrix) * tangent;
    vec3 toEye = isOrthographic ? vec3(0.,0.,1.) : -normalize(p.xyz);
    vec3 across = cross(tangentV, toEye);
    if (dot(across,across) < 1e-10) across = vec3(1.,0.,0.);
    p.xyz += normalize(across) * length(modelViewMatrix[0].xyz) * ribbon.x * abs(ribbon.y);
    beam = vec4(ribbon.x, ribbon.z, step(ribbon.y,0.), ribbon.w);
    gl_Position = projectionMatrix * p;
  }`;
const fragment = `
  varying vec4 beam;
  uniform vec3 tint;
  uniform float decay;
  float hash(float n) { return fract(sin(n*127.1)*43758.5453); }
  float noise(float x) { float i=floor(x), f=fract(x); return mix(hash(i),hash(i+1.),f*f*(3.-2.*f)); }
  void main() {
    // Cooling opens gaps along the channel and pinches the pieces that remain.
    float ion = .62*noise(beam.w*3.1) + .38*noise(beam.w*8.7+19.);
    float live = 1. - smoothstep(ion-.16, ion+.10, decay*.92-.10);
    float x = abs(beam.x) / (mix(.22, 1., live*(1.-.45*decay)) * mix(.5, 1., smoothstep(.10,.85,beam.y)));
    float core = 1. - smoothstep(.030, .125, x);
    float corona = exp(-x*x*36.);
    float halo = pow(max(0.,1.-x*x),3.5) * exp(-x*x*4.);
    vec3 haloTint=mix(tint,vec3(.91,.24,.058),.87*beam.z);
    vec3 hot=mix(vec3(.95,.985,1.),vec3(1.,.80,.49),beam.z);
    // Weak channels take the halo color instead of a translucent white, which reads as grey.
    hot=mix(hot,haloTint,.78*max(decay,1.-smoothstep(.12,.72,beam.y)));
    vec3 color = mix(haloTint,hot,.74*core+.19*corona);
    gl_FragColor = vec4(color, clamp(live * beam.y * (.14*halo + .25*corona + .83*core),0.,1.));
    #include <colorspace_fragment>
  }`;

export function createLightning(THREE, parent, { quality = 'desktop', seed = 1, maxActive, maxLights } = {}) {
  const limit = qualityOf(quality);
  const [long, longPaths, short, ordinary, branches, capacity, lightCapacity] = tiers[quality];
  if (maxActive !== undefined && (!Number.isInteger(maxActive) || maxActive < 1)) throw new RangeError('maxActive must be a positive integer');
  const count = Math.min(maxActive ?? 1, capacity);
  const lamps = Math.min(count, lightCapacity, maxLights ?? limit.lights);
  const first = new Uint16Array(branches + 1);
  for (let b = 0; b < branches; b++) first[b+1] = first[b] + (b < longPaths ? long : short) + 1;
  const n = first[branches];
  const indices = new Uint16Array((n-branches) * 6);
  for (let b = 0, j = 0; b < branches; b++) {
    for (let i = first[b]; i < first[b+1]-1; i++, j += 6) {
      const p = 2*i;
      indices.set([p, p+1, p+2, p+2, p+1, p+3], j);
    }
  }
  const points = Array.from({ length: n }, () => new THREE.Vector3());
  // Scratch for one path: travelled fraction and the two lateral slopes of each segment.
  const along = new Float64Array(long+1), side = new Float64Array(long), rise = new Float64Array(long);
  const axis = new THREE.Vector3(), across = new THREE.Vector3(), over = new THREE.Vector3();
  const depth = new Uint8Array(branches);
  const span = new Float32Array(branches), birth = new Float32Array(branches);
  const groundPath = new Uint8Array(branches);
  const skew = new THREE.Vector3();
  const white = new THREE.Color(0xffffff);
  const pool = Array.from({ length: count }, (_, i) => {
    const root = new THREE.Group();
    const geometry = new THREE.BufferGeometry();
    for (const [attribute, size] of [['position', 3], ['tangent', 3], ['ribbon', 4]]) {
      geometry.setAttribute(attribute, new THREE.BufferAttribute(new Float32Array(n * 2 * size), size).setUsage(THREE.DynamicDrawUsage));
    }
    geometry.setIndex(new THREE.BufferAttribute(indices, 1));
    const material = new THREE.ShaderMaterial({ vertexShader: vertex, fragmentShader: fragment,
      uniforms: { tint: { value: new THREE.Color() }, decay: { value: 0 } }, transparent: true, depthWrite: false,
      side: THREE.DoubleSide, forceSinglePass: true, blending: THREE.AdditiveBlending, toneMapped: false });
    const mesh = new THREE.Mesh(geometry, material);
    mesh.frustumCulled = false;
    root.add(mesh);
    // Highest-priority cue uses the first slot. At most one or a few local, unshadowed lights.
    const light = i < lamps ? new THREE.PointLight(0xffffff, 0, 0, 2) : null;
    if (light) parent.add(light);
    root.visible = false;
    parent.add(root);
    return { root, mesh, light };
  });
  let active = 0, lights = 0, triangles = 0, disposed = false;

  // Midpoint displacement written as slopes: a midpoint pushed sideways tilts its left half one way
  // and its right half the other. Nothing moves along the axis, so a path cannot fold back.
  function kink(lo, hi, octave, length, amplitude, finest, random, flat) {
    if (hi - lo < 2) return;
    const mid = Math.min(hi-1, Math.max(lo+1, Math.round(lo + (hi-lo)*(.34+.32*random()))));
    const part = (along[mid]-along[lo]) / (along[hi]-along[lo]);
    // Detail smaller than the visible core would only read as scribble.
    const size = (along[hi]-along[lo])*length;
    const push = amplitude * (octave === 0 ? .62 : 1) * (.45+.55*random()) * Math.min(1, size/finest);
    const turn = random()*Math.PI*2;
    const a = flat ? (turn < Math.PI ? push : -push) : Math.cos(turn)*push;
    const b = flat ? Math.sin(turn)*push*.1 : Math.sin(turn)*push;
    for (let i = lo; i < hi; i++) {
      const weight = i < mid ? .5/part : -.5/(1-part);
      side[i] += a*weight; rise[i] += b*weight;
    }
    kink(lo, mid, octave+1, length, amplitude*.84, finest, random, flat);
    kink(mid, hi, octave+1, length, amplitude*.84, finest, random, flat);
  }

  function displace(start, end, amplitude, finest, random, flat) {
    const count = end-start, from = points[start], to = points[end];
    const length = axis.subVectors(to, from).length();
    axis.divideScalar(length);
    across.set(-axis.z, 0, axis.x);
    if (across.lengthSq() < 1e-6) across.set(1, 0, 0);
    over.crossVectors(across.normalize(), axis);
    let total = 0;
    along[0] = 0;
    for (let i = 0; i < count; i++) { total += .55+.9*random(); along[i+1] = total; side[i] = rise[i] = 0; }
    for (let i = 1; i <= count; i++) along[i] /= total;
    kink(0, count, 0, length, amplitude, finest, random, flat);
    let meanSide = 0, meanRise = 0;
    for (let i = 0; i < count; i++) {
      const steep = Math.hypot(side[i], rise[i]);
      if (steep > 0) {
        const soft = MAX_SLOPE*Math.tanh(steep/MAX_SLOPE)/steep;
        side[i] *= soft; rise[i] *= soft;
      }
      if (i > 0) {
        const a = side[i]-side[i-1], b = rise[i]-rise[i-1], step = Math.hypot(a, b);
        if (step > MAX_KINK) {
          side[i] = side[i-1]+a*MAX_KINK/step; rise[i] = rise[i-1]+b*MAX_KINK/step;
        }
      }
      meanSide += side[i]*(along[i+1]-along[i]); meanRise += rise[i]*(along[i+1]-along[i]);
    }
    // Removing the mean slope lands the path on its target and leaves every turn bound intact.
    let x = 0, y = 0, settle = 1;
    for (let i = 0; i < count; i++) {
      const step = (along[i+1]-along[i])*length;
      side[i] -= meanSide; rise[i] -= meanRise;
      y += rise[i]*step;
      const height = from.y+axis.y*along[i+1]*length, drop = over.y*y;
      if (height+drop < .03) settle = Math.min(settle, Math.max(0, (height-.03)/-drop));
    }
    y = 0;
    for (let i = 1; i < count; i++) {
      const step = (along[i]-along[i-1])*length;
      x += side[i-1]*step; y += rise[i-1]*step*settle;
      points[start+i].copy(from).addScaledVector(axis, along[i]*length).addScaledVector(across, x).addScaledVector(over, y);
    }
  }

  function paint(slot, use) {
    const { cue, age, params: p, index } = use;
    const progress = age / p.duration;
    const normalized = p.leadIn ? progress : .22 + .78 * progress;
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
    const charged = p.mode === 'strike' && !p.leadIn ? p.mass * .39 * Math.exp(-Math.max(0, t-.22)*2.75) : 0;
    const envelope = (afterglow + charged) * Math.min(1, (1-t) * 5) * p.intensity;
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
      const start = first[b], end = first[b+1]-1, segments = end-start;
      const from = points[start], to = points[end];
      if (b < roots) {
        groundPath[b] = Number(b >= aerial);
        depth[b] = birth[b] = 0;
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
        const lo = first[source], steps = first[source+1]-1-lo;
        groundPath[b] = groundPath[source];
        depth[b] = depth[source]+1;
        const u = near && !groundPath[b] ? .42 + paths()*.48 : .14+paths()*.66;
        const k = Math.max(1, Math.min(steps-1, Math.round(u*steps)));
        from.copy(points[lo+k]);
        birth[b] = birth[source] + (1-birth[source])*k/steps;
        let len = span[source] * (near ? .16+paths()*.24 : .24+paths()*.30);
        // Leave inside a cone around the parent's heading, never back along it.
        axis.subVectors(points[lo+steps], points[lo]).normalize();
        across.set(-axis.z, 0, axis.x);
        if (across.lengthSq() < 1e-6) across.set(1, 0, 0);
        over.crossVectors(across.normalize(), axis);
        const open = .38+.50*paths();
        const roll = groundPath[b] ? (i % 2)*Math.PI : orientation + i*2.39996 + (paths()-.5)*1.4;
        skew.copy(axis).multiplyScalar(Math.cos(open))
          .addScaledVector(across, Math.sin(open)*Math.cos(roll)).addScaledVector(over, Math.sin(open)*Math.sin(roll));
        // A branch that would pass through the floor stops on it.
        if (from.y+skew.y*len < .045) len = Math.max(.12, (from.y-.045)/-skew.y);
        to.copy(from).addScaledVector(skew, len);
        to.y = Math.max(.035, to.y);
      }
      const ground = groundPath[b] !== 0, child = depth[b] > 0, main = b === 0;
      span[b] = from.distanceTo(to);
      const thin = (main ? 1 : ground ? .57 : child ? .74 : .46) * .63**depth[b];
      const base = p.width * (main ? 5.1 : 4.3) * thin;
      displace(start, end, p.jitter*(ground ? .36 : child ? .42 : .40), base*1.3, paths, ground);
      const dim = (main ? 1 : ground ? .69 : child ? .95 : .84) * .72**depth[b];
      const head = ground && !crawl ? .42 + (t-.22)*9.5 : 1;
      const flicker = .7 + .3*paths();
      // Smooth the ribbon direction over about its own width so neighbouring quads do not cross.
      const reach = Math.max(1, Math.min(4, Math.round(base*segments/span[b]*.5)));
      let arc = b*7.31 + event*3.7;
      for (let i = 0; i <= segments; i++) {
        const j = start+i, q = points[j], u = i/segments;
        if (i > 0) arc += q.distanceTo(points[j-1]);
        skew.subVectors(points[Math.min(end,j+reach)], points[Math.max(start,j-reach)]);
        const endFade = child || ground ? Math.min(1,(1-u)*6) : Math.min(1,u*6);
        const taper = child || ground ? (1-u)**.8 : main ? .55+.45*u : .30+.70*Math.sin(Math.PI*Math.min(1,.16+.62*u));
        const width = base * taper * (.3+.7*endFade)
          * (.86+.14*paths()+.16*Math.sin(u*29+orientation)) * (ground ? -1 : 1);
        const branchAge = birth[b] + (1-birth[b])*u; // the front reaches a twig through its parent
        const advance = !ground && t >= .22 ? 1
          : Math.min(1, Math.max(0, ((ground ? head : leader)-branchAge)*15+.17));
        const stroke = t < .22 ? .56 : .78+.22*Math.min(1,Math.max(0,(returned+u-.91)*16));
        const gain = envelope * (main ? 1.36 : 1) * dim * advance * stroke * endFade * flicker
          * (.78+.30*paths()+.14*Math.sin(u*41+t*51));
        position.setXYZ(j*2, q.x, q.y, q.z); position.setXYZ(j*2+1, q.x, q.y, q.z);
        tangent.setXYZ(j*2, skew.x, skew.y, skew.z); tangent.setXYZ(j*2+1, skew.x, skew.y, skew.z);
        ribbon.setXYZW(j*2, -1, width, gain, arc); ribbon.setXYZW(j*2+1, 1, width, gain, arc);
      }
    }
    const drawn = first[pathCount];
    slot.mesh.geometry.setDrawRange(0, (drawn-pathCount)*6);
    triangles += (drawn-pathCount)*2;
    for (const attribute of [position,tangent,ribbon]) {
      attribute.clearUpdateRanges();
      attribute.addUpdateRange(0,drawn*2*attribute.itemSize);
      attribute.needsUpdate = true;
    }
    parent.worldToLocal(cue.anchor.getWorldPosition(slot.root.position));
    slot.mesh.material.uniforms.tint.value.set(p.color);
    slot.mesh.material.uniforms.decay.value = t < .22 ? .18 : Math.min(1-.64*mass, Math.max(0, (t-last-.02)/.13));
    if (slot.light) {
      const flash = t < .22 ? 0 : Math.exp(-(t-last)*31)*(event === 0 ? 1 : .24);
      const power = Math.min(225, (23+76*mass)*flash*p.intensity + (t >= .22 ? 7*envelope + 96*charged : 0));
      if (power > .16) {
        const unit = worldScale(parent);
        slot.light.intensity = power*unit*unit;
        slot.light.position.set(.18-.73*mass, crawl ? .45 : 1.02-.26*mass, .32+.34*mass).add(slot.root.position);
        slot.light.distance = unit*Math.min(20, Math.max(2.5, p.reach*(1.55+.62*mass)));
        slot.light.color.set(p.color).lerp(white, .44);
        lights++;
      } else restLight(slot.light);
    }
    slot.root.visible = true;
  }

  function hideFrom(i) {
    for (let j = i; j < active; j++) {
      pool[j].root.visible = false;
      if (pool[j].light) restLight(pool[j].light);
    }
    active = i;
  }
  function clear() { hideFrom(0); triangles = lights = 0; }
  return {
    lamps, // lights in the scene from creation to disposal, dark or not
    draw(cues, position) {
      if (disposed) return;
      const uses = activeUses(META, cues, position, count);
      triangles = lights = 0;
      let visible = 0;
      for (let i = uses.length-1; i >= 0; i--) {
        if (uses[i].age > 0 || !uses[i].params.leadIn) paint(pool[visible++], uses[i]);
      }
      hideFrom(visible);
    },
    clear,
    dispose() {
      if (disposed) return;
      clear(); disposed = true;
      for (const { root, mesh, light } of pool) {
        root.removeFromParent(); light?.removeFromParent(); mesh.geometry.dispose(); mesh.material.dispose(); light?.dispose();
      }
    },
    stats() { return { drawCalls: active, triangles, particles: 0, lights }; },
  };
}
