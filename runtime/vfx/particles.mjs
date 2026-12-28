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
    float unit = length(modelViewMatrix[0].xyz); // the caller may scale the parent
    vec2 dir = (modelViewMatrix * vec4(velocityLife.xyz, 0.)).xy / unit;
    float speed = length(dir);
    float spark = 1. - step(.5, kindSpin.x);
    vec2 axis = speed > .001 && spark > .5 ? dir/speed : vec2(cos(kindSpin.y), sin(kindSpin.y));
    float lengthen = spark * min(centerSize.w*21., speed*.048) * (.57+.43*kindSpin.z);
    q = position.xy;
    look = vec4(kindSpin.x, velocityLife.w, kindSpin.zw);
    center.xy += unit * (axis * (q.x * (centerSize.w + lengthen) - lengthen * .79)
               + vec2(-axis.y, axis.x) * q.y * centerSize.w);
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
      rgb = mix(hotColor * (.32 + 1.08*look.z), mix(hotColor, vec3(1.,.87,.70), .67)*2.65, core*look.z);
    } else if (kind < 1.5) {
      float d = dot(q,q);
      a = (1. - smoothstep(.18, 1., d)) * fade;
      rgb = mix(hotColor*.42, hotColor * 2.35, exp(-4.*d)*(.45 + .55*look.z));
    } else if (kind < 2.5) {
      float d = length(q) + .10 * sin(q.x*9. + q.y*7. + look.w*41.) + .08 * cos(q.x*15. - q.y*13.);
      a = (1. - smoothstep(.36, .94, d)) * fade * .38;
      rgb = ashColor * (.38 + .60*look.z);
    } else if (kind < 3.5) {
      float d = max(abs(q.x + q.y*.42)*.95, abs(q.y - q.x*(look.w-.34)));
      a = (1. - smoothstep(.63, .88, d)) * fade;
      float facet = step(q.y, q.x * .37-.17) * .34 + step(-.13, q.x) * .36;
      rgb = ashColor * (.30 + facet + look.z * .36) + hotColor * .20 * (1.-facet);
    } else {
      float d = length(q);
      a = exp(-6.8*d*d) * (1.-smoothstep(.72,1.,d)) * fade * .82;
      rgb = mix(hotColor*1.5, vec3(3.2,2.65,1.7), exp(-15.*d*d));
    }
    if (a < .004) discard;
    gl_FragColor = vec4(rgb, a);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
  }
`;

const dragIntegral = (k, t) => k > .0001 ? -Math.expm1(-k*t)/k : t;
const ballistic = (h, v, g, k, t, integral) => h + v*integral - g*(k > .0001 ? (t-integral)/k : .5*t*t);

// Only called with a bracket straddling the touchdown.
function landAt(h, v, g, k, hi) {
  if (k <= .0001) return (v + Math.sqrt(v*v + 2*g*h)) / g;
  let lo = 0;
  for (let step = 0; step < 13; step++) {
    const mid = (lo + hi) * .5;
    if (ballistic(h, v, g, k, mid, dragIntegral(k, mid)) > 0) lo = mid;
    else hi = mid;
  }
  return (lo + hi) * .5;
}

export function createParticles(THREE, parent, { quality = 'desktop', seed = 1, maxActive = 4 } = {}) {
  const limit = qualityOf(quality);
  if (!Number.isInteger(maxActive) || maxActive < 1 || maxActive > 8) throw new RangeError('maxActive must be in [1, 8]');
  const capacity = Math.min({ mobile: 300, desktop: 980, cinematic: 1200 }[quality], Math.floor(limit.particles / maxActive));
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
            data[i] = random();
            data[i + 1] = random();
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
          const j = i * 8, band = i % 20;
          if (i === 0 && total >= 16) {
            const flash = Math.min(.12, duration*.3);
            if (age < flash) {
              center.setXYZW(visible, origin.x, origin.y + size*3, origin.z, size*(34 + age*72));
              velocity.setXYZW(visible, 0, 0, 0, (1-age/flash)**2.8);
              shape.setXYZW(visible++, 4, 0, 1, 0);
            }
            continue;
          }
          const kind = band < 12 ? 0 : band < 15 ? 1 : band < 18 ? 2 : 3;
          const big = i % 49 === 0 || i % 53 === 12;
          const birth = kind === 0 || kind === 1 ? 0 : data[j+2] ** 2 * Math.min(.13, duration*.24);
          const t = age - birth;
          const life = duration * (kind === 0 ? .40 + .55 * data[j+3] : .43 + .57 * data[j+3]) - birth;
          if (t < 0 || t >= life) continue;
          const u = t / life;
          const k = drag * (kind === 2 ? 1.46 : kind === 3 ? .61 : 1);
          const e = Math.exp(-k*t), integral = dragIntegral(k, t);
          const g = gravity * (kind === 1 ? .28 : kind === 2 ? .14 : 1);
          const focused = kind === 0 && band < 8;
          const angle = Math.PI*2 * (focused
            ? (band % 4)*.25 + data[0] + (data[j]-.5)*(.06+spread*.17)
            : data[j]);
          const x = Math.cos(angle), z = Math.sin(angle);
          const v = speed * (kind === 0 ? 1.57 : kind === 2 ? .65 : kind === 1 ? .44 : .94)
            * (.28 + (focused ? data[j+4] : data[j+4]**1.6) * 1.17);
          const fall = kind === 2 ? .14 : kind === 3 ? .58 : focused ? .64 : .41;
          const vy = v * (.09 + (1-spread)*.62 + data[j+5]**1.4*fall);
          const radial = v * (.18 + spread*(focused ? 1.15 : .94)) * (.58 + data[j+6]*.42);
          const w = size*(.35 + data[j+7]**1.8*.96)*(big ? 2.15 : 1)
            * (kind === 2 ? 1.22+u*1.53 : kind === 0 ? .72 : 1);
          const start = size*(1.5 + data[j+5]*4.2);
          let height = ballistic(start, vy, g, k, t, integral), dy = vy*e - g*integral;
          let travel = radial*integral, dv = radial*e, cooling = 1;
          if (height <= 0 && kind === 0) {
            const land = landAt(start, vy, g, k, t), landedIntegral = dragIntegral(k, land);
            const bounceV = (g*landedIntegral - vy*Math.exp(-k*land)) * (.27 + data[j+1]*.24);
            const s = t-land, int = dragIntegral(k, s);
            height = Math.max(0, ballistic(0, bounceV, g, k, s, int));
            dy = height > 0 ? bounceV*Math.exp(-k*s) - g*int : 0;
            travel = radial * (landedIntegral + .62 * Math.exp(-k*land)*dragIntegral(k+6, s));
            dv *= .62*Math.exp(-6*s);
            cooling = .52*Math.exp(-s*7);
          } else if (height <= 0 && kind !== 2) continue;
          const r = size * (.45 + data[j+6]**2 * (kind === 0 ? 15.5 : 4.8)) + travel;
          const alpha = (kind === 0 ? .98 : Math.min(1, (t+.015)*45)) * (1-u)**1.75 * (kind === 0 ? .35+.65*cooling : 1);
          center.setXYZW(visible, origin.x+x*r, origin.y+w*.65+Math.max(0, height), origin.z+z*r, w);
          velocity.setXYZW(visible, x*dv, dy, z*dv, alpha);
          shape.setXYZW(visible++, kind, data[j+4]*6.28 + t*(3+data[j+5]*13),
            kind === 0 ? cooling*(.20+.80*Math.exp(-t*2.3)) : data[j+5], data[j+6]);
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
