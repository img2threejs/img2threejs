import { activeUses, createRandom, qualityOf } from './core.mjs';

export const META = {
  id: 'fire',
  params: {
    duration: { type: 'number', min: 0.15, max: 12, default: 2 },
    height: { type: 'number', min: 0.1, max: 24, default: 3.2 },
    radius: { type: 'number', min: 0.05, max: 12, default: 1.04 },
    intensity: { type: 'number', min: 0.1, max: 3, default: 1 },
    turbulence: { type: 'number', min: 0, max: 2.5, default: 1 },
    embers: { type: 'boolean', default: true },
  },
};

// [depth slices, embers per slot, slots, additional noise octave]
const tiers = { mobile: [4, 34, 2, 0], desktop: [7, 96, 3, 1], cinematic: [11, 210, 4, 1] };
const vertex = `
  varying vec3 sampleP;
  void main() {
    sampleP = position;
    vec4 origin = modelViewMatrix * vec4(0.,0.,0.,1.);
    vec3 y = modelViewMatrix[1].xyz;
    vec3 view = isOrthographic ? vec3(0.,0.,1.) : -normalize(origin.xyz);
    vec3 right = cross(normalize(y),view);
    if (dot(right,right)<1e-8) right = vec3(1.,0.,0.);
    right = normalize(right);
    vec3 depth = normalize(cross(right,y));
    float scale = length(modelViewMatrix[0].xyz);
    origin.xyz += right * position.x * scale + y * position.y + depth * position.z * scale;
    gl_Position = projectionMatrix * origin;
  }`;
const fragment = `
  uniform float elapsed, phase, key, gain, turbulence;
  varying vec3 sampleP;
  float hash(vec3 p) {
    p = fract(p*.1031);
    p += dot(p,p.yzx+33.33);
    return fract((p.x+p.y)*p.z);
  }
  float noise(vec3 p) {
    vec3 i=floor(p), f=fract(p); f=f*f*(3.-2.*f);
    return mix(mix(mix(hash(i),hash(i+vec3(1,0,0)),f.x),mix(hash(i+vec3(0,1,0)),hash(i+vec3(1,1,0)),f.x),f.y),
      mix(mix(hash(i+vec3(0,0,1)),hash(i+vec3(1,0,1)),f.x),mix(hash(i+vec3(0,1,1)),hash(i+vec3(1,1,1)),f.x),f.y),f.z);
  }
  // Artist-fit black-body ramp in linear light, from dull red to near-white.
  vec3 thermal(float heat) {
    vec3 color=mix(vec3(.037,.0016,.00045),vec3(.96,.043,.003),smoothstep(.09,.54,heat));
    color=mix(color,vec3(1.,.37,.041),smoothstep(.49,.82,heat));
    return mix(color,vec3(1.,.93,.70),smoothstep(.78,1.03,heat));
  }
  void main() {
    vec3 p=sampleP;
    float y=p.y;
    float up=1.3*elapsed;
    float drift=sin(y*7.4-up*3. + key)*(.08+.16*y)*turbulence;
    vec3 q=vec3((p.x-drift)*3.9,y*4.3-up*2.8,p.z*3.8)+vec3(key,.31*key,.4*key);
    float fold=noise(q*.53);
    float n=.64*noise(q+vec3(2.6,0.,-2.1)*fold*turbulence)+.36*noise(q*2.1+4.);
    #if DETAIL == 1
    n=.86*n+.14*noise(q*4.07-7.);
    #endif
    vec2 center=vec2(p.x-drift,p.z*.91);
    float reach=.31+.59*min(1.,y*4.)-.58*y;
    float plume = 1.-length(center)/max(.16,reach);
    float filaments = noise(vec3(q.x*2.9+.56*fold,q.y*.67,q.z*1.9));
    float field=plume+(n-.39)*turbulence*1.58+(filaments-.5)*turbulence*(.12+.42*y);
    float top=1.-smoothstep(mix(.32,.78,smoothstep(.0,.19,phase)),.985,y+(fold-.5)*.53);
    float base=smoothstep(.0,.08,y);
    float density=smoothstep(.075,.60,field)*top*base;
    float heat=clamp((.23 + .62*density + .28*n + .15*max(0.,plume) - .52*y)
      * (1.-.40*smoothstep(.46,1.,phase)),0.,1.09);
    vec3 color=mix(vec3(.044,.017,.017),thermal(heat),smoothstep(.10,.55,heat));
    gl_FragColor=vec4(color,clamp(gain*density*(.56+.63*heat),0.,.96));
    #include <colorspace_fragment>
  }`;
const emberVertex = `
  attribute float heat;
  varying float ember;
  void main() {
    vec4 p=modelViewMatrix*vec4(position,1.);
    ember=heat;
    gl_PointSize=clamp((18. + heat*42.) / max(1.,-p.z),1.15,11.);
    gl_Position=projectionMatrix*p;
  }`;
const emberFragment = `
  varying float ember;
  void main() {
    vec2 q=(gl_PointCoord-.5)*vec2(2.55,2.);
    float d=dot(q,q);
    float edge=1.-smoothstep(.09,1.,d);
    vec3 c=mix(vec3(.89,.05,.005),vec3(1.,.89,.49),clamp(ember*(1.35-d*.36),0.,1.));
    gl_FragColor=vec4(c,min(1.,1.23*ember)*edge);
    #include <colorspace_fragment>
  }`;
const smooth = (a, b, x) => {
  const t = Math.max(0, Math.min(1, (x-a)/(b-a)));
  return t*t*(3-2*t);
};

export function createFire(THREE, parent, { quality = 'desktop', seed = 1, maxActive } = {}) {
  const limits = qualityOf(quality);
  const [layers, emberCapacity, capacity, detail] = tiers[quality];
  if (maxActive !== undefined && (!Number.isInteger(maxActive) || maxActive < 1)) throw new RangeError('maxActive must be a positive integer');
  const count = Math.min(maxActive ?? 1, capacity);
  const n = Math.min(emberCapacity, Math.floor(limits.particles / count));
  const geometry = new THREE.BufferGeometry();
  const cards = new Float32Array(layers * 18);
  for (let i = 0; i < layers; i++) {
    const z = -0.76 + 1.52 * (i+0.5) / layers;
    // Far-to-near slices in view space; straight alpha accumulates naturally.
    cards.set([-1.55,0,z, 1.55,0,z, 1.55,1,z, -1.55,0,z, 1.55,1,z, -1.55,1,z], i*18);
  }
  geometry.setAttribute('position', new THREE.BufferAttribute(cards, 3));
  const emberMaterial = new THREE.ShaderMaterial({ vertexShader: emberVertex, fragmentShader: emberFragment,
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false });
  const pool = Array.from({ length: count }, () => {
    const root = new THREE.Group();
    const uniforms = { phase: { value: 0 }, elapsed: { value: 0 }, key: { value: 0 }, gain: { value: 0 }, turbulence: { value: 0 } };
    const flameMaterial = new THREE.ShaderMaterial({ vertexShader: vertex, fragmentShader: fragment,
      defines: { DETAIL: detail }, uniforms, transparent: true, depthWrite: false, toneMapped: false,
      side: THREE.DoubleSide, forceSinglePass: true });
    const flame = new THREE.Mesh(geometry, flameMaterial);
    flame.frustumCulled = false;
    const embers = new THREE.BufferGeometry();
    embers.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 3), 3).setUsage(THREE.DynamicDrawUsage));
    embers.setAttribute('heat', new THREE.BufferAttribute(new Float32Array(n), 1).setUsage(THREE.DynamicDrawUsage));
    embers.setDrawRange(0, 0);
    const sparks = new THREE.Points(embers, emberMaterial);
    sparks.frustumCulled = false; sparks.renderOrder = 1;
    root.add(flame, sparks); parent.add(root);
    root.visible = false;
    return { root, flame, sparks };
  });
  let active = 0, particles = 0, particleDraws = 0, disposed = false;
  function hideFrom(i) {
    for (let j=i; j<active; j++) pool[j].root.visible = false;
    active = i;
  }
  function clear() { hideFrom(0); particles = particleDraws = 0; }
  function paintEmbers(sparks, p, t, random) {
    const g = sparks.geometry;
    const { position, heat } = g.attributes;
    let live = 0;
    if (p.embers) {
      for (let j=0; j<n; j++) {
        const birth = random() ** 2.4 * 0.60;
        const life = 0.10 + random() * 0.50;
        const angle = random() * Math.PI * 2;
        const spread = 0.12 + random() ** 2 * 2.6;
        const lift = 0.38 + random() * 1.50;
        const flicker = random() * 8;
        const u = (t-birth)/life;
        if (u <= 0 || u >= 1) continue;
        const drift = spread * (0.17 + 1.17*u - 0.55*u*u) * p.radius;
        const rise = (0.032 + lift*(u - 0.24*u*u)) * p.height;
        const fade = Math.min(1,u*13) * (1-u)**1.32 * Math.min(1,(1-t)*8);
        position.setXYZ(live, Math.cos(angle)*drift + (Math.sin(u*7+flicker)-Math.sin(flicker))*u*p.radius*.12,
          rise, Math.sin(angle)*drift);
        heat.setX(live++, Math.min(1, fade*(0.49 + (flicker/8)*0.68) * p.intensity));
      }
    }
    if (live < g.drawRange.count) {
      position.array.fill(0,live*3,g.drawRange.count*3); heat.array.fill(0,live,g.drawRange.count);
    }
    if (live > 0) {
      for (const a of [position,heat]) { a.clearUpdateRanges(); a.addUpdateRange(0,live*a.itemSize); a.needsUpdate=true; }
      particles += live; particleDraws++;
    }
    g.setDrawRange(0,live); sparks.visible = live > 0;
  }
  return {
    draw(cues, position) {
      if (disposed) return;
      const uses = activeUses(META,cues,position,count);
      particles = particleDraws = 0;
      let visible = 0;
      for (const { age, cue, index, params: p } of uses) {
        if (age <= 0) continue;
        const { root, flame, sparks } = pool[visible++];
        const t = age / p.duration;
        const random = createRandom(seed ^ Math.imul(index+1,0x9e3779b1));
        const u = flame.material.uniforms;
        u.phase.value=t; u.elapsed.value=age; u.key.value=random()*53; u.turbulence.value=p.turbulence;
        const burn = smooth(0,.17,t) * (1-smooth(.41,1,t));
        const breathe = 0.91 + 0.09*Math.sin(age*16 + u.key.value);
        u.gain.value = Math.min(0.94, (3.7/layers) * p.intensity * burn * breathe);
        flame.scale.set(p.radius*(0.61+0.39*burn), p.height*(0.26+0.74*smooth(0,.27,t))*(1-0.43*smooth(.52,1,t)), p.radius);
        parent.worldToLocal(cue.anchor.getWorldPosition(root.position));
        paintEmbers(sparks,p,t,random);
        root.visible=true;
      }
      hideFrom(visible);
    },
    clear,
    dispose() {
      if (disposed) return;
      clear(); disposed = true;
      for (const { root, flame, sparks } of pool) { root.removeFromParent(); flame.material.dispose(); sparks.geometry.dispose(); }
      geometry.dispose(); emberMaterial.dispose();
    },
    stats() { return { drawCalls: active+particleDraws, triangles: active*2*layers, particles, lights: 0 }; },
  };
}
