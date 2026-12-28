import { activeUses, createRandom, qualityOf } from './core.mjs';

export const META = { id: 'particles', params: {
  duration: { type: 'number', min: 0.15, max: 5, default: 2.8 },
  count: { type: 'int', min: 1, max: 1200, default: 640 },
  speed: { type: 'number', min: 0.2, max: 24, default: 9.5 },
  spread: { type: 'number', min: 0, max: 1, default: 0.67 },
  gravity: { type: 'number', min: 0, max: 40, default: 11 },
  drag: { type: 'number', min: 0, max: 10, default: 1.65 },
  size: { type: 'number', min: 0.003, max: 0.25, default: 0.038 },
  color: { type: 'color', default: '#ffab58' },
  dustColor: { type: 'color', default: '#9f9bac' },
} };

const vertexShader = `
  attribute vec4 centerSize, velocityLife, kindSpin;
  varying vec2 q;
  varying vec4 look;
  void main() {
    vec4 center = modelViewMatrix * vec4(centerSize.xyz, 1.);
    vec2 dir = (modelViewMatrix * vec4(velocityLife.xyz, 0.)).xy;
    float speed = length(dir);
    float spark = 1. - step(.5, kindSpin.x);
    vec2 axis = speed > .001 && spark > .5 ? dir/speed : vec2(cos(kindSpin.y), sin(kindSpin.y));
    float lengthen = spark * min(centerSize.w*17., speed*.059);
    q = position.xy;
    look = vec4(kindSpin.x, velocityLife.w, kindSpin.zw);
    center.xy += axis * (q.x * (centerSize.w + lengthen) - lengthen * .79)
               + vec2(-axis.y, axis.x) * q.y * centerSize.w;
    gl_Position = projectionMatrix * center;
  }
`;
const fragmentShader = `
  uniform vec3 hotColor, ashColor;
  varying vec2 q;
  varying vec4 look;
  void main() {
    float kind = look.x, fade = look.y;
    vec3 rgb;
    float a;
    if (kind < .5) {
      float halfWidth = mix(.36, .87, smoothstep(-1., .75, q.x));
      float width = abs(q.y) / halfWidth;
      float longFade = smoothstep(-1., .60, q.x) * (1. - smoothstep(.79, 1., q.x));
      a = (1. - smoothstep(.38, 1., width)) * longFade * fade;
      float core = exp(-9.*width*width) * smoothstep(-.22,.88,q.x);
      rgb = mix(hotColor*.94, mix(hotColor, vec3(1.,.87,.70), .56)*2.25, core) * (1. + look.z*.54);
    } else if (kind < 1.5) {
      float d = dot(q,q);
      a = (1. - smoothstep(.18, 1., d)) * fade;
      rgb = mix(hotColor*.42, hotColor * 2.35, exp(-4.*d)*(.45 + .55*look.z));
    } else if (kind < 2.5) {
      float d = length(q) + .10 * sin(q.x*9. + q.y*7. + look.w*41.) + .08 * cos(q.x*15. - q.y*13.);
      a = (1. - smoothstep(.36, .94, d)) * fade * .38;
      rgb = ashColor * (.38 + .60*look.z);
    } else {
      float d = max(abs(q.x + q.y*.42)*.95, abs(q.y - q.x*(look.w-.34)));
      a = (1. - smoothstep(.63, .88, d)) * fade;
      float facet = step(q.y, q.x * .37-.17) * .34 + step(-.13, q.x) * .36;
      rgb = ashColor * (.30 + facet + look.z * .36) + hotColor * .20 * (1.-facet);
    }
    if (a < .004) discard;
    gl_FragColor = vec4(rgb, a);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
  }
`;

export function createParticles(THREE, parent, { quality = 'desktop', seed = 1, maxActive = 4 } = {}) {
  const limit = qualityOf(quality);
  if (!Number.isInteger(maxActive) || maxActive < 1 || maxActive > 8) throw new RangeError('maxActive must be in [1, 8]');
  const capacity = Math.min({ mobile: 176, desktop: 560, cinematic: 1200 }[quality], Math.floor(limit.particles / maxActive));
  const inverse = new THREE.Matrix4(), origin = new THREE.Vector3();
  const slots = Array.from({ length: maxActive }, () => {
    const geometry = new THREE.InstancedBufferGeometry();
    geometry.setAttribute('position', new THREE.Float32BufferAttribute([-1,-1,0, 1,-1,0, -1,1,0, 1,1,0], 3));
    geometry.setIndex([0, 1, 2, 2, 1, 3]);
    const attr = () => new THREE.InstancedBufferAttribute(new Float32Array(capacity * 4), 4).setUsage(THREE.DynamicDrawUsage);
    const center = attr(), velocity = attr(), shape = attr();
    geometry.setAttribute('centerSize', center);
    geometry.setAttribute('velocityLife', velocity);
    geometry.setAttribute('kindSpin', shape);
    geometry.instanceCount = 0;
    const uniforms = { hotColor: { value: new THREE.Color() }, ashColor: { value: new THREE.Color() } };
    const material = new THREE.ShaderMaterial({ vertexShader, fragmentShader, uniforms, depthWrite: false, transparent: true });
    const mesh = new THREE.Mesh(geometry, material);
    mesh.frustumCulled = false;
    mesh.renderOrder = 5;
    mesh.visible = false;
    parent.add(mesh);
    return { mesh, geometry, buffers: [center, velocity, shape], uniforms, data: new Float32Array(capacity * 8), cueIndex: -1 };
  });
  let active = 0, particles = 0, disposed = false;
  function hideFrom(count) {
    for (let i = count; i < active; i++) slots[i].mesh.visible = false;
    active = count;
  }
  function clear() { hideFrom(0); particles = 0; }
  return {
    draw(cues, position) {
      if (disposed) return;
      const live = activeUses(META, cues, position, maxActive);
      let used = 0;
      particles = 0;
      if (live.length) {
        parent.updateWorldMatrix(true, false);
        inverse.copy(parent.matrixWorld).invert();
      }
      for (const { cue, params, age, index } of live) {
        if (!cue.anchor?.isObject3D || position >= cue.at + params.duration) continue;
        const slot = slots[used], { mesh, geometry, buffers, uniforms, data } = slot;
        const [center, velocity, shape] = buffers;
        const { count, duration, speed, size, drag, gravity, spread, color, dustColor } = params;
        if (slot.cueIndex !== index) {
          const random = createRandom(seed ^ Math.imul(index + 1, 0x63d83595));
          for (let i = 0; i < data.length; i += 8) {
            const angle = random() * 6.283185307;
            data[i] = Math.cos(angle);
            data[i + 1] = Math.sin(angle);
            for (let j = 2; j < 8; j++) data[i + j] = random();
          }
          slot.cueIndex = index;
        }
        cue.anchor.getWorldPosition(origin).applyMatrix4(inverse);
        uniforms.hotColor.value.set(color);
        uniforms.ashColor.value.set(dustColor);
        let visible = 0;
        const total = Math.min(count, capacity);
        for (let i = 0; i < total; i++) {
          const j = i * 8, band = i % 16;
          const kind = band < 7 ? 0 : band < 10 ? 1 : band < 13 ? 2 : 3;
          const big = i % 49 === 0 || i % 53 === 12 || (kind === 3 && i % 81 === 13);
          const birth = i === 0 ? 0 : data[j+2] ** 2 * Math.min(.22, duration*.24) * (kind === 0 ? .30 : 1);
          const t = age - birth;
          const life = duration * (kind === 0 ? .24 + .36 * data[j+3] : .43 + .57 * data[j+3]) - birth;
          if (t < 0 || t >= life) continue;
          const u = t / life;
          const k = drag * (kind === 2 ? 1.46 : kind === 3 ? .61 : 1);
          const e = Math.exp(-k * t);
          const integral = k > .0001 ? -Math.expm1(-k * t) / k : t;
          const g = gravity * (kind === 1 ? .13 : kind === 2 ? .14 : 1);
          const drop = k > .0001 ? (t - integral) * g / k : .5*g*t*t;
          const v = speed * (kind === 0 ? 1.28 : kind === 2 ? .68 : .90) * (.29 + data[j+4] ** 1.7 * 1.13);
          const fall = kind === 2 ? .11 : kind === 3 ? .58 : .32;
          const vy = v * (.12 + (1 - spread) * .63 + data[j+5] ** 1.38 * fall);
          const radial = v * (.14 + spread * .98) * (.53 + data[j+6] * .48);
          const start = size * (1.25 + data[j+5] * 3.3);
          const eject = kind === 0 ? spread * .53 * data[j+6] ** 1.5 : 0;
          const h = start + vy * integral - drop;
          if (h <= 0 && kind !== 2) continue;
          const r = start + eject + radial*integral;
          const w = size * (.34 + data[j+7] ** 2.1 * .90) * (big ? 2.5 : 1) * (kind === 2 ? (1.18+u*1.95) : kind === 0 ? .72 : 1);
          const alpha = Math.min(1, (t + .014) * 45) * (1 - u) ** (kind === 0 ? 1.4 : 1.15);
          center.setXYZW(visible, origin.x + data[j]*r, origin.y + Math.max(w*.65, h), origin.z + data[j+1]*r, w);
          velocity.setXYZW(visible, data[j]*radial*e, vy*e - g*integral, data[j+1]*radial*e, alpha);
          shape.setXYZW(visible++, kind, data[j+4]*6.28 + t*(3+data[j+5]*13), data[j+5], data[j+6]);
        }
        if (!visible) continue;
        geometry.instanceCount = visible;
        for (const attr of buffers) {
          attr.clearUpdateRanges();
          attr.addUpdateRange(0, visible * 4);
          attr.needsUpdate = true;
        }
        mesh.visible = true;
        used++;
        particles += visible;
      }
      hideFrom(used);
    },
    clear,
    dispose() {
      if (disposed) return;
      disposed = true;
      clear();
      for (const { mesh, geometry } of slots) {
        mesh.removeFromParent();
        mesh.material.dispose();
        geometry.dispose();
      }
      slots.length = 0;
    },
    stats() { return { drawCalls: active, triangles: particles * 2, particles, lights: 0 }; },
  };
}
