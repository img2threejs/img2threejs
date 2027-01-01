import { activeUses, createRandom, qualityOf, worldScale } from './core.mjs';

export const META = { id: 'smoke', params: {
  duration: { type: 'number', min: 0.15, max: 8, default: 3.6 },
  radius: { type: 'number', min: 0.25, max: 12, default: 4.6 },
  height: { type: 'number', min: 0.2, max: 12, default: 5.2 },
  density: { type: 'number', min: 0, max: 1, default: 0.76 },
  color: { type: 'color', default: '#7f7783' },
  lightColor: { type: 'color', default: '#9fcbff' },
  light: { type: 'number', min: 0, max: 3, default: 1.35 },
  afterlight: { type: 'number', min: 0, max: 1, default: 0 },
  softness: { type: 'number', min: 0.01, max: 2, default: 0.36 },
  heading: { type: 'number', min: -180, max: 180, default: 0 },
} };

const vertexShader = `
  attribute vec4 centerWidth, puff, flow;
  uniform float groundY;
  uniform vec3 source, groundNormal;
  varying vec2 q;
  varying vec4 shape;
  varying vec3 toLight;
  varying float height, eyeZ, range, streak;
  void main() {
    q = position.xy;
    shape = puff;
    vec4 center = modelViewMatrix * vec4(centerWidth.xyz, 1.);
    vec2 along = (modelViewMatrix * vec4(flow.xyz, 0.)).xy;
    along = length(along) > .001 ? normalize(along) : vec2(0.,1.);
    vec2 up = mix(vec2(0.,1.), along, .75);
    up = length(up) > .001 ? normalize(up) : vec2(0.,1.);
    streak = flow.w;
    float unit = length(modelViewMatrix[0].xyz); // the caller may scale the parent
    vec2 offset = unit * (vec2(up.y,-up.x) * q.x * centerWidth.w + up * q.y * puff.w);
    vec2 vertical = mat3(viewMatrix)[0].xy * groundNormal.x
      + mat3(viewMatrix)[1].xy * groundNormal.y + mat3(viewMatrix)[2].xy * groundNormal.z;
    height = centerWidth.y - groundY + dot(vertical, offset);
    vec3 lamp = (viewMatrix * vec4(source, 1.)).xyz - center.xyz;
    range = length(lamp);
    toLight = lamp / max(range, .001*unit);
    range /= unit;
    center.xy += offset;
    eyeZ = -center.z / unit;
    gl_Position = projectionMatrix * center;
  }
`;
const fragmentShader = `
  uniform vec3 dustColor, rimColor;
  uniform float flash, clock, softRange, worldUnit;
  #ifdef SOFT_DEPTH
    uniform sampler2D opaqueDepth;
    uniform vec4 viewport;
    uniform mat4 inverseProjection;
  #endif
  varying vec2 q;
  varying vec4 shape;
  varying vec3 toLight;
  varying float height, eyeZ, range, streak;
  float hash(vec3 p) {
    p = fract(p * .3183099 + vec3(.13, .71, .43));
    p *= 17.;
    return fract(p.x * p.y * p.z * (p.x + p.y + p.z));
  }
  float noise3(vec3 p) {
    vec3 i = floor(p), f = fract(p); f = f*f*(3.-2.*f);
    return mix(mix(mix(hash(i), hash(i+vec3(1,0,0)), f.x), mix(hash(i+vec3(0,1,0)), hash(i+vec3(1,1,0)), f.x), f.y),
      mix(mix(hash(i+vec3(0,0,1)), hash(i+vec3(1,0,1)), f.x), mix(hash(i+vec3(0,1,1)), hash(i+vec3(1,1,1)), f.x), f.y), f.z);
  }
  void main() {
    float r2 = dot(q,q);
    if (r2 >= 1. || height <= -.04) discard;
    float thickness = sqrt(1. - r2);
    vec2 stretched = q * vec2(1.+streak*.55, 1.-streak*.58);
    vec3 n = vec3(stretched * (3.6 - shape.z*.94), shape.y*53. + clock*.73);
    float coarse = noise3(n);
    n.xy += vec2(coarse-.5, noise3(n+3.73)-.5)*.88;
    float fine = noise3(n * 2.73);
    #ifndef LIGHT_MOBILE
      float closeDetail = 1.-smoothstep(5.,19.,eyeZ);
      fine = mix(fine, noise3(n * 6.8 - 1.3), closeDetail*.40);
    #endif
    float eroded = thickness + (coarse-.55)*1.52 + (fine-.55)*.78;
    float body = smoothstep(.23, .94, eroded);
    float alpha = (1.-exp(-body * thickness * shape.x * 1.66)) * smoothstep(-.04,.27,height);
    #ifdef SOFT_DEPTH
      vec2 uv = (gl_FragCoord.xy - viewport.xy) / viewport.zw;
      float d = texture2D(opaqueDepth, uv).r;
      vec4 sceneView = inverseProjection * vec4(uv*2.-1., d*2.-1., 1.);
      alpha *= smoothstep(0., softRange, -sceneView.z / sceneView.w / worldUnit - eyeZ);
    #endif
    if (alpha < .004) discard;
    vec3 normal = normalize(vec3(q + (vec2(coarse, fine)-.5)*.86, thickness));
    float diffuse = clamp(dot(normal, toLight)*.92 + .37, 0.,1.);
    float occlusion = exp(-max(0., noise3(n + toLight*.94)-.12) * (1.3 + 2.9*thickness));
    float sky = max(0.,dot(normal, vec3(-.63,.75,.18)));
    float rim = pow(1.-thickness, 1.9)*smoothstep(.24,.85,coarse);
    vec3 col = dustColor * (.088 + .67*sky*sky + .19*fine) * (.42 + .58*occlusion);
    col += rimColor * (rim*.41 + flash * exp(-range*.31) * (diffuse*diffuse*occlusion + rim*.84));
    gl_FragColor = vec4(col, alpha);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
  }
`;

export function createSmoke(THREE, parent, { quality = 'desktop', seed = 1, maxActive = 4, depthTexture = null } = {}) {
  const limit = qualityOf(quality);
  if (!Number.isInteger(maxActive) || maxActive < 1 || maxActive > 8) throw new RangeError('maxActive must be in [1, 8]');
  const capacity = Math.min({ mobile: 38, desktop: 96, cinematic: 168 }[quality], Math.floor(limit.particles / maxActive));
  const inverse = new THREE.Matrix4(), origin = new THREE.Vector3(), lamp = new THREE.Vector3();
  const slots = Array.from({ length: maxActive }, () => {
    const geometry = new THREE.InstancedBufferGeometry();
    geometry.setAttribute('position', new THREE.Float32BufferAttribute([-1,-1,0, 1,-1,0, -1,1,0, 1,1,0], 3));
    geometry.setIndex([0, 1, 2, 2, 1, 3]);
    const center = new THREE.InstancedBufferAttribute(new Float32Array(capacity * 4), 4).setUsage(THREE.DynamicDrawUsage);
    const shape = new THREE.InstancedBufferAttribute(new Float32Array(capacity * 4), 4).setUsage(THREE.DynamicDrawUsage);
    const flow = new THREE.InstancedBufferAttribute(new Float32Array(capacity * 4), 4).setUsage(THREE.DynamicDrawUsage);
    geometry.setAttribute('centerWidth', center);
    geometry.setAttribute('puff', shape);
    geometry.setAttribute('flow', flow);
    geometry.instanceCount = 0;
    const uniforms = { dustColor: { value: new THREE.Color() }, rimColor: { value: new THREE.Color() },
      flash: { value: 0 }, source: { value: new THREE.Vector3() }, groundNormal: { value: new THREE.Vector3() },
      groundY: { value: 0 }, clock: { value: 0 }, softRange: { value: 1 }, worldUnit: { value: 1 } };
    const defines = quality === 'mobile' ? { LIGHT_MOBILE: 1 } : {};
    if (depthTexture) {
      defines.SOFT_DEPTH = 1;
      uniforms.opaqueDepth = { value: depthTexture };
      uniforms.viewport = { value: new THREE.Vector4() };
      uniforms.inverseProjection = { value: new THREE.Matrix4() };
    }
    const material = new THREE.ShaderMaterial({ defines, uniforms, vertexShader, fragmentShader, depthWrite: false, transparent: true });
    const mesh = new THREE.Mesh(geometry, material);
    mesh.frustumCulled = false;
    mesh.visible = false;
    mesh.renderOrder = 3;
    if (depthTexture) mesh.onBeforeRender = (renderer, _scene, camera) => {
      renderer.getCurrentViewport(uniforms.viewport.value);
      uniforms.inverseProjection.value.copy(camera.projectionMatrixInverse);
    };
    parent.add(mesh);
    return { mesh, geometry, uniforms, center, shape, flow, data: new Float32Array(capacity * 7), cueIndex: -1 };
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
        if (!cue.anchor?.isObject3D || !params.density || position >= cue.at + params.duration) continue;
        const slot = slots[used], { mesh, geometry, uniforms, center, shape, flow, data } = slot;
        const { radius, height, density, duration, light, color, lightColor, softness, heading, afterlight } = params;
        const bearing = heading*Math.PI/180;
        const leanX = Math.cos(bearing), leanZ = Math.sin(bearing);
        if (slot.cueIndex !== index) {
          const random = createRandom(seed ^ Math.imul(index + 1, 0xa511e9b3));
          for (let i = 0; i < data.length; i++) data[i] = random();
          slot.cueIndex = index;
        }
        cue.anchor.getWorldPosition(origin).applyMatrix4(inverse);
        uniforms.groundY.value = origin.y;
        const e = inverse.elements;
        uniforms.groundNormal.value.set(e[1], e[5], e[9]);
        lamp.copy(origin).y += height * .27;
        uniforms.source.value.copy(lamp.applyMatrix4(parent.matrixWorld));
        uniforms.clock.value = age;
        uniforms.flash.value = light * (.87 * Math.exp(-age * 8.9) + (.13 + afterlight*.55) * Math.exp(-age * 1.9)
          + afterlight * (.24*Math.exp(-(((age-.38)/.12)**2)) + .12*Math.exp(-(((age-.72)/.16)**2))));
        uniforms.dustColor.value.set(color);
        uniforms.rimColor.value.set(lightColor);
        uniforms.softRange.value = softness;
        uniforms.worldUnit.value = worldScale(parent);
        let count = 0;
        for (let i = 0; i < capacity; i++) {
          const j = i*7, band = i%12, column = band < 4, jet = band >= 4 && band < 8, wake = band >= 8;
          const born = (i < 8 ? 0 : data[j + 1]**2 * (column ? .11 : jet ? .075 : .18)) * Math.min(1, duration);
          const t = age - born;
          const life = (.59 + data[j+5]*.41) * duration - born;
          if (t < 0 || t >= life) continue;
          const u = t / life;
          const phase = bearing + band*2.4 + data[0]*2;
          const angle = (jet ? phase + (data[j]-.5)*.49 : data[j]*6.283) + Math.log1p(t*3)*(data[j+3]-.46)*.63;
          const dx = Math.cos(angle), dz = Math.sin(angle);
          const alignment = dx*leanX + dz*leanZ;
          const near = Math.max(0, -alignment), flank = 1-Math.abs(alignment);
          const impulse = -Math.expm1(-t*(column ? 4.6 : jet ? 8.4 : 4.8));
          const reach = column ? .06+.21*data[j+2] : jet ? .55+data[j+2]*.68 : .40+data[j+2]*.60;
          const radial = radius * (.022 + impulse*reach*(column ? 1 : 1+flank*.14));
          const skew = column ? impulse*(.28+.57*data[j+5]) : 0;
          const curl = Math.sin(t*(2.4+data[j+3]) + data[j]*6.283)*u;
          const x = origin.x + dx*radial + radius*(curl*.17 + skew*leanX + skew*.23*Math.cos(phase));
          const z = origin.z + dz*radial + radius*(skew*leanZ + skew*.32*Math.sin(phase));
          const y = origin.y + height * (column ? .029 + impulse*(.24+.82*data[j+2]) - .08*u
            : .024 + (impulse*(jet ? .045+.130*data[j+4]**2 : .019+.072*data[j+4]) + .07*u)*(1-.34*near));
          const streak = Math.exp(-t*(column ? 9 : 13));
          const growth = .58 + .77 * -Math.expm1(-t*4.6);
          const w = radius * (column ? .109+.13*data[j+3] : wake ? .20+.18*data[j+3] : .16+.15*data[j+3])
            * growth * (1-.30*streak) * (column ? 1 : 1+flank*.32);
          const h = w * (column ? 1.18+.42*data[j+2]+1.32*streak
            : (jet ? .85+1.82*streak : .79+.72*streak)*(1-.32*near*(1-streak)));
          const birth = Math.min(1, (t+.014)*25);
          const clarity = column ? .83*Math.exp(-t*.57) : .82+.15*Math.max(0, alignment)-.53*near*near;
          const opacity = density * (.51+.49*data[j+4]) * birth * (1-u)**1.83 * clarity;
          center.setXYZW(count, x, y, z, w);
          shape.setXYZW(count, opacity, data[j+6], u, h);
          flow.setXYZW(count++, column ? leanX + dx*.55 : dx, column ? 1.7+data[j+5] : jet ? .09 : .19,
            column ? leanZ + dz*.55 : dz, streak);
        }
        if (!count) continue;
        geometry.instanceCount = count;
        for (const attr of [center, shape, flow]) {
          attr.clearUpdateRanges();
          attr.addUpdateRange(0, count * 4);
          attr.needsUpdate = true;
        }
        mesh.visible = true;
        used++;
        particles += count;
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
    stats() { return { drawCalls: active, triangles: 2 * particles, particles, lights: 0 }; },
  };
}
