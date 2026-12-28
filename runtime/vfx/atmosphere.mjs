import { activeUses, createRandom, qualityOf } from './core.mjs';

export const META = { id: 'atmosphere', params: {
  duration: { type: 'number', min: 0.25, max: 14, default: 4.8 },
  radius: { type: 'number', min: 0.5, max: 40, default: 8 },
  height: { type: 'number', min: 0.25, max: 30, default: 6 },
  haze: { type: 'number', min: 0, max: 1, default: 0.65 },
  mist: { type: 'number', min: 0, max: 1, default: 0.64 },
  shafts: { type: 'number', min: 0, max: 1, default: 0.60 },
  drift: { type: 'number', min: -8, max: 8, default: 0.48 },
  flashAt: { type: 'number', min: 0, max: 14, default: 0.06 },
  flash: { type: 'number', min: 0, max: 3, default: 1.55 },
  color: { type: 'color', default: '#62799d' },
  lightColor: { type: 'color', default: '#8cb5f4' },
} };

const vertexShader = `
  attribute vec4 randomA, randomB;
  uniform float radius, climb, clock, drift, angle, impulse;
  varying vec2 q;
  varying vec4 field;
  varying float illumination;
  void main() {
    q = position.xy;
    float a = randomA.x * 6.2831853 + angle, kind = randomA.w;
    vec2 dir = vec2(cos(a), sin(a));
    float low = 1. - step(.5, kind), beam = step(1.5, kind);
    float r = radius * (low > .5 ? .12 + randomA.y*.91 : .25 + randomA.y*.74);
    float y = climb * (low > .5 ? .014 + .055*randomB.x : .18 + .62*randomA.z);
    float wind = drift * clock * (low > .5 ? 1. : .53);
    vec3 p = vec3(dir.x*r + wind, y, dir.y*r + sin(clock*.41+a) * radius*.08);
    p.xz += dir * impulse * radius * (low > .5 ? .20 : .08);
    float sx = radius * (.18 + randomB.y*.30);
    float sy = climb * (low > .5 ? .07 + .065*randomB.z : .19 + .28*randomB.z);
    if (beam > .5) {
      p = vec3(dir.x*r*.43 + wind*.42, climb*(.47 + randomB.y*.46), dir.y*r*.72);
    }
    vec4 center = modelViewMatrix * vec4(p, 1.);
    if (beam > .5) {
      vec3 vector = vec3((-.31 + dir.x*.44)*radius, climb*(.72+randomB.x*.39), dir.y*radius*.37);
      vec2 line = (modelViewMatrix * vec4(vector, 0.)).xy;
      float len = max(length(line), .001);
      vec2 axis = line / len;
      center.xy += line*q.y*.53 + vec2(axis.y,-axis.x) * q.x * radius*(.035+randomB.z*.075)*(1.2-q.y*.50);
    } else {
      center.xy += q * vec2(sx,sy);
    }
    field = vec4(kind, randomB.w, randomA.z, randomB.x);
    illumination = exp(-length(p.xz)/(radius*.62));
    gl_Position = projectionMatrix * center;
  }
`;
const fragmentShader = `
  uniform vec3 baseColor, glowColor, strength;
  uniform float envelope, light, clock, angle;
  varying vec2 q;
  varying vec4 field;
  varying float illumination;
  float hash(vec2 p) {
    p = fract(p * vec2(123.34,456.21));
    p += dot(p,p+45.32);
    return fract(p.x*p.y);
  }
  float grain(vec2 p) {
    vec2 i = floor(p), f = fract(p); f = f*f*(3.-2.*f);
    return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);
  }
  void main() {
    float t = clock, beam = step(1.5,field.x);
    vec2 cell = vec2(field.y*41.1 + angle*7.6, field.w*73.2);
    float a;
    vec3 c;
    if (beam > .5) {
      float side = abs(q.x + .06*sin(q.y*7.+field.y*53.));
      float stripes = grain(vec2(q.x*8.-t*.48, q.y*1.25)+cell);
      float broken = .18 + .82 * smoothstep(.25,.75,stripes);
      a = strength.z * (.21 + light*illumination*.48) * broken * exp(-side*side*6.)
        * smoothstep(-1.,-.62,q.y) * (1.-smoothstep(.48,1.,q.y)) * (1.-smoothstep(.66,1.,side));
      c = glowColor*(.72+.5*light);
    } else {
      float r = length(q);
      if (r > 1.) discard;
      vec2 p = q*vec2(2.9,1.9) + cell + vec2(-t*.50,t*.14);
      float low = grain(p*.72);
      p += vec2(low-.5, grain(p*.79+14.)-.5)*.82;
      float cloud = grain(p)*.72 + grain(p*2.06)*.28;
      #ifndef ATM_MOBILE
        cloud = mix(cloud, grain(p*4.3+.7), .13);
      #endif
      float crest = smoothstep(.27,.75,cloud + .24*(1.-r));
      float lit = clamp((cloud-grain(p+vec2(-.24,.33)))*2.4 + .35,0.,1.);
      float ground = 1. - step(.5,field.x);
      a = mix(strength.x,strength.y,ground) * (.21+.30*field.z) * crest * (1.-smoothstep(.34,1.,r));
      c = baseColor*(.33+.65*lit) + glowColor*light*illumination*(.11+lit*.49);
    }
    a = min(.62,a*envelope);
    if (a < .003) discard;
    gl_FragColor = vec4(c,a);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
  }
`;

export function createAtmosphere(THREE, parent, { quality = 'desktop', seed = 1, maxActive = 4 } = {}) {
  const limit = qualityOf(quality);
  if (!Number.isInteger(maxActive) || maxActive < 1 || maxActive > 8) throw new RangeError('maxActive must be in [1, 8]');
  const count = Math.min({ mobile: 13, desktop: 27, cinematic: 43 }[quality], Math.floor(limit.particles / maxActive));
  const geometry = new THREE.InstancedBufferGeometry();
  geometry.setIndex([0, 1, 2, 2, 1, 3]);
  geometry.setAttribute('position', new THREE.Float32BufferAttribute([-1,-1,0, 1,-1,0, -1,1,0, 1,1,0], 3));
  const random = createRandom(seed ^ 0x1964bdd1);
  const a = new THREE.InstancedBufferAttribute(new Float32Array(count * 4), 4);
  const b = new THREE.InstancedBufferAttribute(new Float32Array(count * 4), 4);
  for (let i = 0; i < count; i++) {
    const kind = i < Math.round(count * .37) ? 1 : i < Math.round(count * .49) ? 2 : 0;
    a.setXYZW(i, random(), random(), random(), kind);
    b.setXYZW(i, random(), random(), random(), random());
  }
  geometry.setAttribute('randomA', a);
  geometry.setAttribute('randomB', b);
  geometry.instanceCount = count;
  const slots = Array.from({ length: maxActive }, () => {
    const uniforms = { radius: { value: 1 }, climb: { value: 1 }, clock: { value: 0 }, drift: { value: 0 }, angle: { value: 0 }, impulse: { value: 0 },
      baseColor: { value: new THREE.Color() }, glowColor: { value: new THREE.Color() }, strength: { value: new THREE.Vector3() },
      envelope: { value: 0 }, light: { value: 0 } };
    const defines = quality === 'mobile' ? { ATM_MOBILE: 1 } : {};
    const material = new THREE.ShaderMaterial({ defines, uniforms, vertexShader, fragmentShader, transparent: true, depthWrite: false });
    const mesh = new THREE.Mesh(geometry, material);
    mesh.visible = false;
    mesh.frustumCulled = false;
    mesh.renderOrder = 2;
    parent.add(mesh);
    return { mesh, uniforms };
  });
  const inverse = new THREE.Matrix4();
  let active = 0, disposed = false;
  function hideFrom(count) {
    for (let i = count; i < active; i++) slots[i].mesh.visible = false;
    active = count;
  }
  return {
    draw(cues, position) {
      if (disposed) return;
      const live = activeUses(META, cues, position, maxActive);
      let used = 0;
      if (live.length) {
        parent.updateWorldMatrix(true, false);
        inverse.copy(parent.matrixWorld).invert();
      }
      for (const { cue, params, age, index } of live) {
        const { duration, radius, height, haze, mist, shafts, drift, flashAt, flash, color, lightColor } = params;
        if (!cue.anchor?.isObject3D || position >= cue.at + duration || !(haze || mist || shafts)) continue;
        const { mesh, uniforms } = slots[used++];
        cue.anchor.getWorldPosition(mesh.position).applyMatrix4(inverse);
        uniforms.radius.value = radius;
        uniforms.climb.value = height;
        uniforms.clock.value = age;
        uniforms.drift.value = drift;
        uniforms.angle.value = ((Math.imul(index + 1, 0x9e3779b9) ^ seed) >>> 0) / 4294967296 * 6.283185307;
        uniforms.baseColor.value.set(color);
        uniforms.glowColor.value.set(lightColor);
        uniforms.strength.value.set(haze, mist, shafts);
        const rise = Math.min(1, (age + .004) / Math.min(.15, duration*.24));
        uniforms.envelope.value = rise * (1 - age / duration) ** 1.37;
        const delta = age - flashAt;
        uniforms.light.value = flash * (delta < 0 ? Math.exp(delta * 63) : .74 * Math.exp(-delta * 9) + .26 * Math.exp(-delta * 2.25));
        uniforms.impulse.value = delta < 0 ? 0 : (1 - Math.exp(-delta * 9)) * Math.exp(-delta * 1.1) * Math.min(1, flash);
        mesh.visible = true;
      }
      hideFrom(used);
    },
    clear() { hideFrom(0); },
    dispose() {
      if (disposed) return;
      disposed = true;
      hideFrom(0);
      for (const { mesh } of slots) {
        mesh.removeFromParent();
        mesh.material.dispose();
      }
      slots.length = 0;
      geometry.dispose();
    },
    stats() { return { drawCalls: active, triangles: active * count * 2, particles: active * count, lights: 0 }; },
  };
}
