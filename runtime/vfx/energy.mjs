import { activeUses, createRandom, qualityOf } from './core.mjs';

export const META = {
  id: 'energy',
  params: {
    duration: { type: 'number', min: 0.1, max: 10, default: 1.55 },
    radius: { type: 'number', min: 0.05, max: 20, default: 1.42 },
    intensity: { type: 'number', min: 0.1, max: 3, default: 1 },
    flow: { type: 'number', min: 0, max: 6, default: 1.25 },
    color: { type: 'color', default: '#8466ff' },
  },
};

// [longitude, latitude, slots, shader detail]
const tiers = { mobile: [24, 14, 2, 0], desktop: [48, 28, 3, 1], cinematic: [64, 40, 4, 1] };
const vertex = `
  uniform float phase, key;
  varying vec3 localP, normalV, viewV;
  void main() {
    localP = position;
    float warp = sin(9.*position.y + 5.*position.z + phase*11. + key)
      * sin(6.*position.x - phase*15. + .37*key);
    vec4 p = modelViewMatrix * vec4(position * (1. + .039*warp),1.);
    normalV = normalMatrix * normal;
    viewV = isOrthographic ? vec3(0.,0.,1.) : -p.xyz;
    gl_Position = projectionMatrix * p;
  }`;
const fragment = `
  uniform vec3 tint;
  uniform float phase, key, power, flow;
  varying vec3 localP, normalV, viewV;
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
  float mark(float v) { return 1. - smoothstep(.025,.095,abs(v)); }
  void main() {
    vec3 p=normalize(localP);
    float r = pow(1.-clamp(dot(normalize(normalV),normalize(viewV)),0.,1.),2.6);
    float time=phase*flow;
    vec3 q = p*7. + vec3(key,.48*key-time*4.,time*2.);
    float n=noise(q);
    #if DETAIL == 1
    n=.72*n+.28*noise(q*2.78+4.);
    #endif
    // Spherical engraving bands; only the current runs, not the object or screen coordinates.
    float a = asin(clamp(p.y,-1.,1.));
    float b = atan(p.z, p.x);
    float groove = min(abs(a - .19*sin(3.*b + .33)), abs(a + .55 + .20*cos(2.*b)));
    float cuts = smoothstep(-.28,.65,cos(29.*b + 1.1*cos(5.*b)));
    float current = .25 + .75*pow(.5+.5*sin(6.*b-19.*time+key),3.);
    float border = mark(groove-.034) + .55*mark(groove-.10);
    float glyph = mark(abs(a-.34-.08*sin(4.*b))-.045) * cuts;
    float vein = mark(n-.49) * smoothstep(.19,.81,noise(q*.38+3.));
    float etch = (.85*border + .72*glyph + .29*vein) * current * (1.-smoothstep(.8,1.,abs(p.y)));
    float threshold = .11 + .83*smoothstep(.77,1.,phase);
    float body = smoothstep(threshold, threshold+.13,n);
    float burn = (1.-smoothstep(.02,.09,abs(n-threshold-.07))) * smoothstep(.70,.86,phase);
    float flare = exp(-pow((phase-.743)/.028,2.));
    vec3 hue = mix(tint, vec3(.92,.96,1.),clamp(.66*etch+.42*burn+.32*flare,0.,1.));
    float gain = power * (body*(.029+.41*r+.79*etch) + burn*(.11+.16*r) + .10*flare);
    gl_FragColor = vec4(hue,clamp(gain,0.,.94));
    #include <colorspace_fragment>
  }`;
const smooth = (a, b, x) => {
  const t = Math.max(0, Math.min(1, (x-a)/(b-a)));
  return t*t*(3-2*t);
};

export function createEnergy(THREE, parent, { quality = 'desktop', seed = 1, maxActive } = {}) {
  qualityOf(quality);
  const [width, height, capacity, detail] = tiers[quality];
  if (maxActive !== undefined && (!Number.isInteger(maxActive) || maxActive < 1)) throw new RangeError('maxActive must be a positive integer');
  const count = Math.min(maxActive ?? 1, capacity);
  const geometry = new THREE.SphereGeometry(1, width, height);
  const pool = Array.from({ length: count }, () => {
    const uniforms = { phase: { value: 0 }, key: { value: 0 }, power: { value: 0 }, flow: { value: 0 }, tint: { value: new THREE.Color() } };
    const material = new THREE.ShaderMaterial({ uniforms, vertexShader: vertex, fragmentShader: fragment,
      defines: { DETAIL: detail }, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false });
    const mesh = new THREE.Mesh(geometry, material);
    mesh.frustumCulled = false;
    mesh.visible = false; parent.add(mesh);
    return mesh;
  });
  let active = 0, disposed = false;
  function hideFrom(i) {
    for (let j = i; j < active; j++) pool[j].visible = false;
    active = i;
  }
  return {
    draw(cues, position) {
      if (disposed) return;
      const uses = activeUses(META, cues, position, count);
      let visible = 0;
      for (const { age, cue, index, params: p } of uses) {
        if (age <= 0) continue;
        const t = age / p.duration;
        const key = 41 * createRandom(seed ^ Math.imul(index+1,0x9e3779b1))();
        const surge = 0.79 + 0.13*Math.sin(t*37+key) + 0.08*Math.sin(t*61+key*1.7);
        const build = 0.18 + 0.82*smooth(0.01,0.59,t);
        const collapse = 1 - 0.86*smooth(0.59,0.71,t);
        const release = 1.12*smooth(0.72,0.87,t);
        const mesh = pool[visible++];
        parent.worldToLocal(cue.anchor.getWorldPosition(mesh.position));
        mesh.scale.setScalar(p.radius * (build*collapse*(0.93+0.12*surge) + release));
        const u = mesh.material.uniforms;
        u.phase.value = t; u.key.value = key; u.flow.value = p.flow; u.tint.value.set(p.color);
        u.power.value = p.intensity * smooth(0,0.16,t) * (0.53 + 0.64*build*surge)
          * (1 + 0.52*Math.exp(-((t-0.735)**2)/0.00055)) * (1 - smooth(0.83,1,t));
        mesh.visible = true;
      }
      hideFrom(visible);
    },
    clear() { hideFrom(0); },
    dispose() {
      if (disposed) return;
      hideFrom(0); disposed = true;
      for (const mesh of pool) { mesh.removeFromParent(); mesh.material.dispose(); }
      geometry.dispose();
    },
    stats() { return { drawCalls: active, triangles: active * geometry.index.count / 3, particles: 0, lights: 0 }; },
  };
}
