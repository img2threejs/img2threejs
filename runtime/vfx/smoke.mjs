import { activeUses, createRandom, qualityOf } from './core.mjs';

export const META = { id: 'smoke', params: {
  duration: { type: 'number', min: 0.15, max: 8, default: 3.6 },
  radius: { type: 'number', min: 0.25, max: 12, default: 3.3 },
  height: { type: 'number', min: 0.2, max: 12, default: 3.8 },
  density: { type: 'number', min: 0, max: 1, default: 0.76 },
  color: { type: 'color', default: '#7f7783' },
  lightColor: { type: 'color', default: '#9fcbff' },
  light: { type: 'number', min: 0, max: 3, default: 1.35 },
  softness: { type: 'number', min: 0.01, max: 2, default: 0.36 },
} };

const vertexShader = `
  attribute vec4 centerWidth, puff;
  uniform float groundY;
  uniform vec3 source, groundNormal;
  varying vec2 q;
  varying vec4 shape;
  varying vec3 toLight;
  varying float height, eyeZ, range;
  void main() {
    q = position.xy;
    shape = puff;
    vec4 center = modelViewMatrix * vec4(centerWidth.xyz, 1.);
    vec2 offset = q * vec2(centerWidth.w, puff.w);
    vec2 vertical = mat3(viewMatrix)[0].xy * groundNormal.x
      + mat3(viewMatrix)[1].xy * groundNormal.y + mat3(viewMatrix)[2].xy * groundNormal.z;
    height = centerWidth.y - groundY + dot(vertical, offset);
    vec3 lamp = (viewMatrix * vec4(source, 1.)).xyz - center.xyz;
    range = length(lamp);
    toLight = lamp / max(range, .001);
    center.xy += offset;
    eyeZ = -center.z;
    gl_Position = projectionMatrix * center;
  }
`;
const fragmentShader = `
  uniform vec3 dustColor, rimColor;
  uniform float flash, clock, softRange;
  #ifdef SOFT_DEPTH
    uniform sampler2D opaqueDepth;
    uniform vec4 viewport;
    uniform mat4 inverseProjection;
  #endif
  varying vec2 q;
  varying vec4 shape;
  varying vec3 toLight;
  varying float height, eyeZ, range;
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
    float angle = shape.y * 6.283 + clock * (shape.y - .5) * .8;
    vec3 n = vec3(mat2(cos(angle), -sin(angle), sin(angle), cos(angle)) * q * (2.8 - shape.z*.94),
      shape.y*23. + clock*.58);
    float coarse = noise3(n);
    float fine = noise3(n * 2.17 + coarse * .72);
    #ifndef LIGHT_MOBILE
      fine = mix(fine, noise3(n * 4.3 - 1.3), .26);
    #endif
    float body = smoothstep(.20, .73, thickness + (coarse-.50)*1.02 + (fine-.50)*.54);
    float alpha = (1.-exp(-body * thickness * shape.x * 2.6)) * smoothstep(-.04,.23,height);
    #ifdef SOFT_DEPTH
      vec2 uv = (gl_FragCoord.xy - viewport.xy) / viewport.zw;
      float d = texture2D(opaqueDepth, uv).r;
      vec4 sceneView = inverseProjection * vec4(uv*2.-1., d*2.-1., 1.);
      alpha *= smoothstep(0., softRange, -sceneView.z / sceneView.w - eyeZ);
    #endif
    if (alpha < .004) discard;
    vec3 normal = normalize(vec3(q * 1.04 + (vec2(coarse, fine)-.5)*.58, thickness));
    float diffuse = max(0., dot(normal, toLight) * .75 + .30);
    float occlusion = exp(-max(0., noise3(n + toLight * .72)-.20) * (1.4 + 1.7*thickness));
    float rim = pow(1. - thickness, 1.7) * (.35 + .65*coarse);
    vec3 col = dustColor * (.20 + .52*max(0., normal.y) + .15*fine) * (.56 + .44*occlusion);
    col += rimColor * (rim*.16 + flash * exp(-range*.42) * (diffuse*diffuse*occlusion + rim*.64));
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
    geometry.setAttribute('centerWidth', center);
    geometry.setAttribute('puff', shape);
    geometry.instanceCount = 0;
    const uniforms = { dustColor: { value: new THREE.Color() }, rimColor: { value: new THREE.Color() },
      flash: { value: 0 }, source: { value: new THREE.Vector3() }, groundNormal: { value: new THREE.Vector3() },
      groundY: { value: 0 }, clock: { value: 0 }, softRange: { value: 1 } };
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
    return { mesh, geometry, uniforms, center, shape, data: new Float32Array(capacity * 7), cueIndex: -1 };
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
        const slot = slots[used], { mesh, geometry, uniforms, center, shape, data } = slot;
        const { radius, height, density, duration, light, color, lightColor, softness } = params;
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
        uniforms.flash.value = light * (.8 * Math.exp(-age * 7.5) + .2 * Math.exp(-age * 1.6));
        uniforms.dustColor.value.set(color);
        uniforms.rimColor.value.set(lightColor);
        uniforms.softRange.value = softness;
        let count = 0;
        for (let i = 0; i < capacity; i++) {
          const j = i * 7, column = i % 5 === 0;
          const born = (i === 0 ? 0 : data[j + 1] ** 2 * (column ? .16 : .23)) * Math.min(1, duration);
          const t = age - born;
          const life = (0.61 + data[j + 5] * .39) * duration - born;
          if (t < 0 || t >= life) continue;
          const u = t / life, angle = data[j] * 2 * Math.PI + (column ? 1 : .54) * Math.log1p(t * 2.1) * (data[j + 3] - .32);
          const impulse = 1 - Math.exp(-t * (column ? 1.20 : 4.5));
          const r = radius * (column ? .044 + impulse * .24 * data[j + 2]
            : .05 + impulse * (.23 + .74 * data[j + 2] ** .79));
          const curl = Math.sin(t * (2.4 + data[j + 3]) + data[j] * 6.283) * u;
          const x = origin.x + Math.cos(angle) * r + radius * curl * .13;
          const z = origin.z + Math.sin(angle) * r + radius * u * (.06 + data[j + 3] * .14);
          const y = origin.y + height * (column ? .11 + (1 - Math.exp(-t * 1.44)) * (.34 + .72 * data[j + 2])
            : .025 + data[j + 2] * .105 * impulse + .09 * u);
          const w = radius * (.12 + .19 * data[j + 3]) * (.48 + .73 * (1 - Math.exp(-t * 4)));
          const h = w * (column ? 1.16 + .43 * data[j + 2] : .46 + .42 * data[j + 2]);
          const birth = Math.min(1, (t + .013) * 25);
          const opacity = density * (.64 + data[j + 4] * .36) * birth * (1 - u) ** 1.6 * (column ? .68 : .91);
          center.setXYZW(count, x, y, z, w);
          shape.setXYZW(count++, opacity, data[j + 6], u, h);
        }
        if (!count) continue;
        geometry.instanceCount = count;
        for (const attr of [center, shape]) {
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
