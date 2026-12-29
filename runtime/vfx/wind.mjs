import { cachedParams, qualityOf, randomAt } from './core.mjs';

export const META = { id: 'wind', params: {
  look: { type: 'enum', values: ['blade', 'whirl', 'gust'], default: 'blade' },
  carried: { type: 'enum', values: ['petals', 'leaves'], default: 'petals' },
  duration: { type: 'number', min: .15, max: 5, default: 1.05 },
  radius: { type: 'number', min: .2, max: 6, default: 1.35 },
  height: { type: 'number', min: .12, max: 7, default: 2.65 },
  speed: { type: 'number', min: .2, max: 22, default: 6.8 },
  heading: { type: 'number', min: -360, max: 360, default: 0 },
  roll: { type: 'number', min: -180, max: 180, default: 0 },
  floor: { type: 'number', min: -20, max: 20, default: 0 },
  density: { type: 'number', min: 0, max: 1, default: .76 },
  size: { type: 'number', min: .2, max: 3, default: 1 },
  opacity: { type: 'number', min: 0, max: 1, default: .84 },
  color: { type: 'color', default: '#a9f4ed' },
  carriedColor: { type: 'color', default: '#f5c1ae' },
} };

// Per cue: streaks, segments per streak, dust and carried pieces.
const TIERS = { mobile: [16, 14, 36, 38], desktop: [30, 22, 92, 84], cinematic: [46, 30, 174, 150] };
const TAU = 2 * Math.PI, DEG = Math.PI / 180;
const clamp = x => Math.min(1, Math.max(0, x));
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t*t*(3 - 2*t); };

const ribbonVertex = `
  attribute vec3 tangent, ink;
  varying vec2 brush;
  void main() {
    vec4 p = modelViewMatrix * vec4(position, 1.);
    vec3 eye = isOrthographic ? vec3(0., 0., 1.) : -normalize(p.xyz);
    vec3 side = cross(mat3(modelViewMatrix) * tangent, eye);
    if (dot(side, side) < 1e-10) side = vec3(1., 0., 0.);
    p.xyz += normalize(side) * length(modelViewMatrix[0].xyz) * ink.x * ink.y;
    brush = vec2(ink.x, ink.z);
    gl_Position = projectionMatrix * p;
  }
`;
const ribbonFragment = `
  uniform vec3 tint;
  uniform float edge;
  varying vec2 brush;
  void main() {
    float x = abs(brush.x);
    float soft = 1. - smoothstep(.06, 1., x);
    float core = 1. - smoothstep(.03, mix(.54, .27, edge), x);
    vec3 rgb = mix(tint * .72, mix(tint, vec3(.91, 1., .98), .42) * 1.17, core);
    float alpha = brush.y * (.34 * soft + .66 * core);
    if (alpha < .004) discard;
    gl_FragColor = vec4(rgb, alpha);
    #include <colorspace_fragment>
  }
`;
const piecesVertex = `
  attribute vec4 centerSize, pieceShape, spin;
  varying vec2 uvPiece;
  varying vec4 look;
  void main() {
    uvPiece = position.xy;
    float kind = pieceShape.x;
    vec4 center = modelViewMatrix * vec4(centerSize.xyz, 1.);
    if (kind < .5) {
      center.xy += position.xy * centerSize.w * length(modelViewMatrix[0].xyz);
      look = vec4(kind, pieceShape.y, 0., pieceShape.z);
    } else {
      vec3 s = sin(spin.xyz), c = cos(spin.xyz);
      vec3 across = vec3(c.y * c.z, s.x * s.y * c.z + c.x * s.z, -c.x * s.y * c.z + s.x * s.z);
      vec3 along = vec3(-c.y * s.z, -s.x * s.y * s.z + c.x * c.z, c.x * s.y * s.z + s.x * c.z);
      vec3 normal = cross(across, along);
      vec3 worldNormal = normalize(mat3(modelMatrix) * normal);
      float shine = dot(worldNormal, normalize(vec3(-.48, .87, .31)));
      vec3 fold = normal * (.26 * position.x * position.x + spin.w * position.y);
      vec3 local = across * position.x * (kind > 1.5 ? .53 : .76) + along * position.y + fold;
      center += modelViewMatrix * vec4(local * centerSize.w, 0.);
      look = vec4(kind, pieceShape.y, shine, pieceShape.z);
    }
    gl_Position = projectionMatrix * center;
  }
`;
const piecesFragment = `
  uniform vec3 tint, pigment;
  varying vec2 uvPiece;
  varying vec4 look;
  void main() {
    vec2 q = uvPiece;
    float alpha;
    vec3 rgb;
    if (look.x < .5) {
      float r = length(q) + .065 * sin(q.x * 10. + q.y * 13. + look.w * 9.);
      alpha = look.y * (1. - smoothstep(.16, .98, r)) * .54;
      rgb = tint * (.31 + .27 * look.w);
    } else {
      float leaf = step(1.5, look.x);
      float u = clamp((q.y + 1.) * .5, 0., 1.);
      float bow = .19 * sin(u * 3.14) * (1. - leaf);
      float width = pow(max(0., sin(3.14159 * u)), mix(.69, .94, leaf)) * mix(.55 + .29 * u, .90, leaf);
      float d = abs(q.x - bow);
      float notch = (1. - leaf) * (1. - smoothstep(0., .17, d)) * smoothstep(.84, 1., u) * .13;
      alpha = look.y * (1. - smoothstep(max(0., width - .11), width + .025, d)) * step(u + notch, .999);
      float diffuse = .49 + .58 * abs(look.z);
      float face = gl_FrontFacing ? 1. : .78;
      float vein = (1. - smoothstep(.0, .12, d)) * mix(.12, .35, leaf);
      rgb = mix(pigment * (.57 + .48 * u + .15 * look.w), vec3(1., .92, .78), .17 * u + vein) * diffuse * face;
    }
    if (alpha < .009) discard;
    gl_FragColor = vec4(rgb, alpha);
    #include <colorspace_fragment>
  }
`;

// One displacement field for the brush and its load. Cross is signed lateral position (or azimuth for the whirl).
// Lane extent bends the brush through the field; carried pieces sample individual points on the same paths.
function flow(out, look, p, t, cross, layer, lift, lag, sinRoll, cosRoll) {
  const u = clamp(t / p.duration);
  const travel = p.speed * t / (1 + 1.6 * u);
  if (look === 'whirl') {
    const y = clamp(lift);
    const inward = smooth(.0, .43, u);
    const unwind = smooth(.61, 1, u);
    const r = p.radius * (.19 + .8 * y**.86) * (.43 + .67 * layer) * (.74 + .37 * inward + .23 * unwind);
    // Tight inner lanes make more revolutions; the integral approaches rest during release.
    const spin = p.speed * t * (1 - .48 * u) * (1.68 - .87 * layer);
    const turn = cross + spin + y * 1.48;
    return out.set(Math.cos(turn) * r + y*y*p.radius*.31, .018 + p.height*y, Math.sin(turn) * r - y*y*p.radius*(.15+.24*inward));
  }
  if (look === 'gust') {
    const x = cross * p.radius * (.50 + .67 * smooth(0, .57, u));
    const y = .027 + Math.max(0, lift) * p.height * (.27 + .73*Math.sin(Math.PI*u));
    return out.set(x, y, travel * (.83 + .26*layer) + .24*p.radius * (1 - cross*cross) - lag);
  }
  const spread = 1 + .40 * smooth(0, .65, u);
  const x = cross * p.radius * spread;
  const y = p.radius * (.24 * (1 - cross*cross) + lift * .22);
  return out.set(x*cosRoll - y*sinRoll, y*cosRoll + x*sinRoll,
    travel - p.radius * cross*cross * (.40 + .06*u) - lag);
}

export function createWind(THREE, parent, { quality = 'desktop', seed = 1, maxActive = 4, cues = [] } = {}) {
  const tier = qualityOf(quality);
  if (!Number.isInteger(maxActive) || maxActive < 1 || maxActive > 8) throw new RangeError('maxActive must be in [1, 8]');
  for (const cue of cues) if (cue.vfx?.wind) cachedParams(META, cue.vfx.wind);
  const [lanes, segments, dust, carried] = TIERS[quality];
  const pieceCount = dust + carried, rows = segments + 1;
  const indices = new Uint16Array(lanes * segments * 6);
  for (let i = 0, j = 0; i < lanes; i++) for (let s = 0; s < segments; s++, j += 6) {
    const k = (i * rows + s) * 2;
    indices.set([k, k+1, k+2, k+2, k+1, k+3], j);
  }
  const scalar = (n, size) => new THREE.BufferAttribute(new Float32Array(n * size), size).setUsage(THREE.DynamicDrawUsage);
  const instance = () => new THREE.InstancedBufferAttribute(new Float32Array(pieceCount * 4), 4).setUsage(THREE.DynamicDrawUsage);
  const material = { depthWrite: false, transparent: true, toneMapped: false, side: THREE.DoubleSide, forceSinglePass: true };
  const pool = Array.from({ length: maxActive }, () => {
    const root = new THREE.Group();
    const ribbon = new THREE.BufferGeometry();
    ribbon.setIndex(new THREE.BufferAttribute(indices, 1));
    const positions = scalar(lanes * rows * 2, 3), tangents = scalar(lanes * rows * 2, 3), ink = scalar(lanes * rows * 2, 3);
    ribbon.setAttribute('position', positions); ribbon.setAttribute('tangent', tangents); ribbon.setAttribute('ink', ink);
    ribbon.setDrawRange(0, 0);
    const tint = { value: new THREE.Color() }, pigment = { value: new THREE.Color() }, edge = { value: 0 };
    const brush = new THREE.Mesh(ribbon, new THREE.ShaderMaterial({ ...material,
      vertexShader: ribbonVertex, fragmentShader: ribbonFragment, uniforms: { tint, edge }, blending: THREE.AdditiveBlending }));
    const sheet = new THREE.InstancedBufferGeometry();
    sheet.setIndex([0, 1, 2, 2, 1, 3]);
    sheet.setAttribute('position', new THREE.Float32BufferAttribute([-1,-1,0, 1,-1,0, -1,1,0, 1,1,0], 3));
    const center = instance(), shape = instance(), spin = instance();
    sheet.setAttribute('centerSize', center); sheet.setAttribute('pieceShape', shape); sheet.setAttribute('spin', spin);
    sheet.instanceCount = 0;
    const cargo = new THREE.Mesh(sheet, new THREE.ShaderMaterial({ ...material,
      vertexShader: piecesVertex, fragmentShader: piecesFragment, uniforms: { tint, pigment } }));
    brush.frustumCulled = cargo.frustumCulled = false;
    brush.renderOrder = 4; cargo.renderOrder = 5;
    root.add(brush, cargo); root.visible = false; parent.add(root);
    return { root, brush, cargo, ribbon, sheet, positions, tangents, ink, tint, pigment, edge, center, shape, spin,
      random: new Float32Array((lanes + pieceCount) * 6), key: -1 };
  });
  const samples = Array.from({ length: rows }, () => new THREE.Vector3());
  const pos = new THREE.Vector3(), tangent = new THREE.Vector3(), inverse = new THREE.Matrix4();
  const liveIndices = new Int32Array(maxActive);
  let active = 0, draws = 0, triangles = 0, particles = 0, debris = 0, disposed = false;

  function paint(slot, p, age, room, bigRoom) {
    const { root, ribbon, sheet, positions, tangents, ink, random, center, shape, spin } = slot;
    const { look, radius, size, density, opacity } = p;
    const u = age / p.duration, blade = look === 'blade', whirl = look === 'whirl';
    const energy = opacity * (blade ? (1 - smooth(.32, .96, u)) : whirl
      ? (.16 + .84*smooth(0, .22, u)) * (1 - smooth(.60, 1, u)) : (1 - smooth(.38, 1, u)));
    const sr = Math.sin(p.roll*DEG), cr = Math.cos(p.roll*DEG);
    const streaks = Math.min(room, Math.round(lanes*density));
    for (let i = 0; i < streaks; i++) {
      const j = 6*i, a = random[j], b = random[j+1], c = random[j+2], d = random[j+3];
      const primary = blade && i === 0, front = look === 'gust' && i < 2;
      for (let s = 0; s < rows; s++) {
        const f = s/segments;
        if (blade) {
          const cross = primary ? 2*f-1 : (a*1.76-.88)*(1-.44*b) + (f-.5)*(.18+.72*b);
          const lag = primary ? 0 : radius*(.025 + c*(.18 + .48*u) + .50*(1-f));
          const lift = primary ? 0 : (d-.5)*(.8+u)*(.8+.2*Math.sin(f*TAU+a*12));
          flow(samples[s], look, p, age, cross, b, lift, lag, sr, cr);
        } else if (whirl) {
          // Distributed heights and radii, short winding fragments, and a real open centre.
          const y = .025 + .78 * ((i*.61803398875) % 1) * (.45 + .55*smooth(0,.43,u));
          flow(samples[s], look, p, age, TAU*a + (.57+2.51*b)*f, .20+.80*c,
            y + (.045+.23*d)*f, 0, sr, cr);
        } else {
          const cross = front ? (2*f-1) * (1.21-.15*i) : (a*2-1)*1.15 + (f-.5)*(.25+.44*d);
          const lift = front ? .10 + .08*Math.sin(f*5+i) : .035 + c*.22 + .027*Math.sin(f*4+a*19);
          const lag = front ? radius*(.055+.41*i + .12*Math.sin(f*6+i)) : radius*(.04+.59*b+(1-f)*(.16+.49*d));
          flow(samples[s], look, p, age, cross, front ? .77-.32*i : b, lift, lag, sr, cr);
        }
      }
      for (let s = 0; s < rows; s++) {
        const f = s/segments, tip = Math.sin(Math.PI * f)**.72;
        const breakup = .31 + .69 * smooth(.20, .77, .5+.5*Math.sin(f*(9+10*b) + a*21 + u*9));
        const lit = energy * tip * (primary ? (1-.36*u + .13*Math.sin(f*5)) * (1-smooth(.44,.91,u)*(1-breakup))
          : (front ? .98-.34*i : whirl ? .54+.32*c : blade ? .30+.48*b : .36+.52*c) * breakup);
        const width = size * (primary ? .115 : front ? .104-.025*i : whirl ? .026+.061*b : .020+.051*b) * (.19+.81*tip) * (1+.26*u);
        const point = samples[s], k = (i*rows + s) * 2;
        tangent.subVectors(samples[Math.min(segments, s+1)], samples[Math.max(0, s-1)]);
        for (let side = 0; side < 2; side++) {
          positions.setXYZ(k+side, point.x, point.y, point.z);
          tangents.setXYZ(k+side, tangent.x, tangent.y, tangent.z);
          ink.setXYZ(k+side, side*2-1, width, lit);
        }
      }
    }
    ribbon.setDrawRange(0, streaks * segments * 6);
    slot.brush.visible = streaks > 0;
    if (streaks) {
      positions.needsUpdate = tangents.needsUpdate = ink.needsUpdate = true;
      draws++; triangles += streaks*segments*2;
    }
    let pieces = 0, large = 0;
    const motes = Math.round(dust*density), loads = Math.round(carried*density);
    for (let i = 0; i < Math.max(motes, loads) && pieces + streaks < room; i++) for (let kind = 0; kind < 2 && pieces + streaks < room; kind++) {
      if (i >= (kind ? loads : motes)) continue;
      const j = (lanes + i + (kind ? dust : 0))*6;
      const a = random[j], b = random[j+1], c = random[j+2], d = random[j+3], e = random[j+4], f = random[j+5];
      const born = b * (whirl ? .21 : .10), life = .50 + .48 * e;
      const progress = (u - born) / life;
      if (progress < 0 || progress >= 1) continue;
      const alpha = opacity * smooth(0, .09, progress) * (1 - smooth(.67, 1, progress)) * (kind ? .96 : .51);
      const half = size * (kind ? (.022 + .052*c) * (i%5 === 0 ? 2.35 : 1) : .026+.068*c);
      const big = kind && half >= .104;
      if (big && large >= bigRoom) continue;
      const release = smooth(whirl ? .62 : .46, .95, progress);
      if (whirl) {
        const rise = (1 - (1 - progress)**2.6) * (.34 + .75*d);
        flow(pos, look, p, age, a*TAU, .19+.81*f, rise*(1-.56*release), 0, sr, cr);
        pos.y *= 1 - release;
        pos.x *= 1 + .64*release; pos.z *= 1 + .64*release;
      } else {
        flow(pos, look, p, age*(.59+.41*d), 2*a-1, b, (c-.23)*.89,
          radius*(.14+.54*f), sr, cr);
        if (!blade) pos.y += .68 * kind * Math.sin(Math.PI*progress) * c;
        pos.y -= release*(blade ? 1.36+root.position.y-p.floor : .43);
      }
      const floor = p.floor - root.position.y + .014;
      const landed = pos.y < floor + half*.34;
      const y = Math.max(floor + half*.34, pos.y);
      center.setXYZW(pieces, pos.x, y, pos.z, half);
      shape.setXYZW(pieces, kind && (p.carried === 'leaves' ? 2 : 1), alpha, d, 0);
      const t = age*(5.2+7.8*f);
      spin.setXYZW(pieces++, landed ? Math.PI*.5 : a*TAU+t, landed ? 0 : d*TAU-t*.68, b*TAU+(landed ? 0 : t*.40), landed ? 0 : .15*Math.sin(e*TAU+t));
      if (big) large++;
    }
    sheet.instanceCount = pieces;
    slot.cargo.visible = pieces > 0;
    if (pieces) {
      center.needsUpdate = shape.needsUpdate = spin.needsUpdate = true;
      draws++; triangles += pieces*2;
    }
    slot.tint.value.set(p.color); slot.pigment.value.set(p.carriedColor); slot.edge.value = Number(blade);
    particles += streaks + pieces; debris += large;
    return streaks + pieces > 0;
  }

  function hideFrom(count) {
    for (let i = count; i < active; i++) pool[i].root.visible = false;
    active = count;
  }
  function clear() { hideFrom(0); draws = triangles = particles = debris = 0; }
  return {
    draw(cues, position, remaining = tier) {
      if (disposed) return;
      draws = triangles = particles = debris = 0;
      let count = 0, used = 0;
      // Same newest-live policy as activeUses, without building per-frame entries or arrays.
      for (let i = 0; i < cues.length; i++) {
        const cue = cues[i];
        if (cue.at > position) break;
        const input = cue.vfx?.wind;
        if (!input) continue;
        const p = cachedParams(META, input);
        if (position < cue.at+p.duration) liveIndices[count++ % maxActive] = i;
      }
      if (count) {
        parent.updateWorldMatrix(true, false);
        inverse.copy(parent.matrixWorld).invert();
      }
      for (let i = Math.max(0, count-maxActive); i < count; i++) {
        const index = liveIndices[i % maxActive], cue = cues[index], p = cachedParams(META, cue.vfx.wind);
        const room = Math.min(tier.particles, remaining.particles) - particles;
        if (room <= 0 || !cue.anchor?.isObject3D || p.density === 0 || p.opacity === 0) continue;
        const slot = pool[used], { root } = slot;
        if (slot.key !== index) {
          const key = seed ^ Math.imul(index+1, 0x5bd1e995);
          for (let n = 0; n < slot.random.length; n++) slot.random[n] = randomAt(key, n+1);
          slot.key = index;
        }
        if (p.look === 'blade' && cue.sampleWind) cue.sampleWind(cue.at, cue.anchor, root.position);
        else cue.anchor.getWorldPosition(root.position);
        root.position.applyMatrix4(inverse);
        root.rotation.y = p.heading * DEG;
        const bigRoom = Math.max(0, Math.min(tier.debris, remaining.debris) - debris);
        if (paint(slot, p, position-cue.at, room, bigRoom)) { root.visible = true; used++; }
      }
      hideFrom(used);
    },
    clear,
    dispose() {
      if (disposed) return;
      disposed = true; clear();
      for (const { root, brush, cargo, ribbon, sheet } of pool) {
        root.removeFromParent(); ribbon.dispose(); sheet.dispose(); brush.material.dispose(); cargo.material.dispose();
      }
      pool.length = 0;
    },
    stats(out = {}) {
      out.drawCalls = draws; out.triangles = triangles; out.particles = particles; out.lights = 0; out.debris = debris;
      return out;
    },
  };
}
