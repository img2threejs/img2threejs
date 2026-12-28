import { activeUses, createRandom, qualityOf } from './core.mjs';

export const META = { id: 'destruction', params: {
  duration: { type: 'number', min: 0.25, max: 10, default: 4.4 },
  radius: { type: 'number', min: 0.25, max: 16, default: 4.4 },
  lift: { type: 'number', min: 0, max: 2, default: 0.36 },
  pieces: { type: 'int', min: 0, max: 140, default: 70 },
  force: { type: 'number', min: 0, max: 2, default: 1 },
  bounce: { type: 'number', min: 0, max: 0.55, default: 0.28 },
  color: { type: 'color', default: '#465269' },
  crackColor: { type: 'color', default: '#82b7ff' },
} };

const TAU = 2 * Math.PI;
const up = `normalize(vec3(-.55,.86,-.25))`;
const output = `
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
`;

function groundGeometry(THREE, random, rays, rings) {
  const xyz = [], surface = [], pivots = [], fixed = [0,0,0,0];
  const push = (p, kind, param, l, shade, pivot = fixed) => {
    xyz.push(...p); surface.push(kind, param, l, shade); pivots.push(...pivot);
  };
  const ring = Array.from({ length: rays }, (_, i) => {
    const angle = TAU * (i + (random() - .5) * .65) / rays;
    return [Math.cos(angle), Math.sin(angle), .85 + random() * .25];
  });
  const point = ([x, z, k], r, y) => [x*k*r, y, z*k*r];
  // Dark basin decal atop an intact floor; the surrounding solid rim supplies depth cues.
  for (let i = 0; i < rays; i++) {
    const a = point(ring[i], .49, .004), b = point(ring[(i + 1) % rays], .49, .004);
    push([0,.006,0], 0, 0, 0, 0);
    push(b, 0, 1, 0, 0);
    push(a, 0, 1, 0, 0);
  }
  for (let row = 0; row < rings; row++) {
    for (let i = 0; i < rays; i++) {
      if (row === 1 && random() < .35) continue;
      const a = ring[i], b = ring[(i + 1) % rays];
      const k = .20 + row * .19, width = .18 + (random() - .55) * .10, bevel = .008 + random() * .026;
      const corners = [point(a, k + random()*.036, .005), point(a, k + width, .010),
        point(b, k + width + random()*.05, .010), point(b, k + random()*.034, .005)];
      const cx = corners.reduce((x, p) => x+p[0], 0)/4, cz = corners.reduce((z, p) => z+p[2], 0)/4;
      const tip = [cx, .01 + bevel, cz], pivot = [cx, cz, .40 + random()*.60, row];
      const shade = random();
      for (const p of corners) { p[0] = cx + (p[0]-cx)*.88; p[2] = cz + (p[2]-cz)*.88; }
      for (let j = 0; j < 4; j++) {
        const u = corners[j], v = corners[(j+1)%4];
        push(tip, 1, k, .8, shade, pivot); push(v, 1, k, 0, shade, pivot); push(u, 1, k, 0, shade, pivot);
        const floorU = [u[0], -.022, u[2]], floorV = [v[0], -.022, v[2]];
        for (const p of [u, v, floorU, v, floorV, floorU]) push(p, 1, k, p[1] < 0 ? -.65 : -.28, shade, pivot);
      }
    }
  }
  function crack(x, z, start, angle, remain, width, segments, fork) {
    let l = start, left, right;
    for (let i = 0; i < segments; i++) {
      const taper = 1 - i / segments;
      const len = (remain / segments) * (.70 + random()*.60);
      angle += (random() - .49) * (fork ? 1.02 : .78);
      const dx = Math.cos(angle), dz = Math.sin(angle);
      const xx = x + dx * len, zz = z + dz * len;
      const w = width * taper * (.73 + random()*.53);
      const end = w * (i === segments - 1 ? .08 : .83);
      const u = left ?? [x - dz*w,.010,z + dx*w], v = right ?? [x + dz*w,.010,z - dx*w];
      left = [xx - dz*end,.010,zz + dx*end];
      right = [xx + dz*end,.010,zz - dx*end];
      const shade = random();
      for (const [p, d, side] of [[u,l,-1],[v,l,1],[left,l+len,-1],[left,l+len,-1],[v,l,1],[right,l+len,1]]) push(p, 2, d, side, shade);
      if (fork && (i === 2 || (segments > 5 && i === 4))) crack(xx, zz, l+len, angle + (random() > .5 ? .83 : -.83), remain * (.21 + random() * .27), width*.47, 3, false);
      l += len; x = xx; z = zz;
    }
  }
  for (const [x,z,k] of ring) crack(0,0,0,Math.atan2(z,x), k*(.75+random()*.36), .016 + random()*.015, rays < 10 ? 5 : 7, true);
  const geo = new THREE.BufferGeometry();
  geo.setAttribute('position', new THREE.Float32BufferAttribute(xyz, 3));
  geo.setAttribute('aSurface', new THREE.Float32BufferAttribute(surface, 4));
  geo.setAttribute('aPivot', new THREE.Float32BufferAttribute(pivots, 4));
  return geo;
}

const groundVertex = `
  attribute vec4 aSurface, aPivot;
  uniform float clock, radius, lift;
  varying vec4 vSurface;
  varying vec3 vPos;
  varying vec2 vGrain;
  void main() {
    vec3 p = position;
    if (aSurface.x > .5 && aSurface.x < 1.5 && aSurface.z > -.5) {
      float t = max(0., clock - aSurface.y*.25);
      float kick = (1.-exp(-t*38.)) * (.56 + .44*exp(-t*5.4));
      vec2 d = aPivot.xy, outAxis = normalize(d);
      float hinge = clamp(dot(p.xz-d,outAxis)*4.,-.48,.48);
      p.y = .004 + p.y*kick + (aPivot.z*.74 + hinge*(.93 - aPivot.w*.32))*kick*lift/radius;
    }
    vPos = (modelMatrix * vec4(p, 1.)).xyz;
    vSurface = aSurface;
    vGrain = position.xz;
    gl_Position = projectionMatrix * viewMatrix * vec4(vPos,1.);
  }
`;
const groundFragment = `
  uniform float clock, fade, force;
  uniform vec3 stone, glow;
  varying vec4 vSurface;
  varying vec3 vPos;
  varying vec2 vGrain;
  float grain(vec2 p) { return fract(sin(dot(p,vec2(27.13,108.23)))*34731.84); }
  void main() {
    float kind = vSurface.x, r = vSurface.y, alpha;
    vec3 c;
    if (kind < .5) {
      alpha = (1.-smoothstep(.49,1.,r)) * smoothstep(0.,.08,clock) * .95;
      float scar = grain(floor(vGrain*98.));
      c = stone*(.09+scar*.12) + glow*exp(-r*r*18.-clock*4.)*.28;
    } else if (kind < 1.5) {
      float age = clock-vSurface.y*.25;
      if (age < 0.) discard;
      vec3 n = normalize(cross(dFdx(vPos),dFdy(vPos)));
      n.y = abs(n.y);
      float ridge = smoothstep(-.30,.47,vSurface.z), mat = grain(floor(vGrain*189.));
      c = stone * ((.45 + .63*max(0.,dot(n,${up}))) * (.58 + .45*ridge + .38*mat + .45*vSurface.w));
      c += glow * exp(-clock*7.) * (1.-ridge) * (.42 + .25*force);
      alpha = smoothstep(0.,.045,age);
    } else {
      float front = clock - r*.29;
      if (front < 0.) discard;
      float crossW = abs(vSurface.z), vein = exp(-crossW*crossW*5.5);
      float ember = (.78 + vSurface.w*.47) * exp(-front*4.8) * (1.-smoothstep(.77,1.27,r));
      vec3 cooled = stone * .17;
      c = mix(cooled, glow * (1.1 + force*.92) * ember, vein*exp(-front*.7));
      alpha = (1.-smoothstep(.72,1.,crossW)) * (1.-smoothstep(1.02,1.28,r));
    }
    gl_FragColor = vec4(c, alpha*fade);
    ${output}
  }
`;

function rockGeometry(THREE, random, sides, variant) {
  const rows = [];
  for (let band = 0; band < 3; band++) {
    const row = [];
    for (let i = 0; i < sides; i++) {
      const a = TAU * (i + (random()-.5)*.45 + band*.13) / sides;
      const r = (.64+random()*.36) * (band === 1 ? 1 : .55 + random()*.28);
      row.push([Math.cos(a)*r, (band-1)*(.50+variant*.16) + (random()-.5)*.28, Math.sin(a)*r*(.65+variant*.23)]);
    }
    rows.push(row);
  }
  const vertex = [], centers = [[0, -.67-variant*.16, 0], [0, .68+variant*.16, 0]];
  for (let i = 0; i < sides; i++) {
    const j = (i+1)%sides;
    vertex.push(...centers[0],...rows[0][i],...rows[0][j], ...centers[1],...rows[2][j],...rows[2][i]);
    for (let b = 0; b < 2; b++) vertex.push(...rows[b][i],...rows[b+1][i],...rows[b][j], ...rows[b][j],...rows[b+1][i],...rows[b+1][j]);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(vertex, 3));
  g.computeVertexNormals();
  return { geometry: g, points: [...rows.flat(), ...centers] };
}

const rockVertex = `
  varying vec3 worldNormal;
  varying vec3 vLocal;
  void main() {
    worldNormal = normalize(mat3(modelMatrix) * mat3(instanceMatrix) * normal);
    vLocal = position;
    gl_Position = projectionMatrix * modelViewMatrix * instanceMatrix * vec4(position,1.);
  }
`;
const rockFragment = `
  uniform vec3 stone, glow;
  uniform float fade, clock;
  varying vec3 worldNormal;
  varying vec3 vLocal;
  void main() {
    vec3 n = normalize(worldNormal);
    float facet = max(0.,dot(n,${up}));
    float grit = fract(sin(dot(floor(vLocal*36.),vec3(17.7,125.3,81.6)))*27153.24);
    vec3 c = stone * (.19 + facet*.86 + grit*.22);
    c += glow * (max(0.,-n.y)*.34 + facet*.045) * exp(-clock*5.2);
    gl_FragColor = vec4(c,fade);
    ${output}
  }
`;

export function createDestruction(THREE, parent, { quality = 'desktop', seed = 1, maxActive = 4 } = {}) {
  const limit = qualityOf(quality);
  if (!Number.isInteger(maxActive) || maxActive < 1 || maxActive > 8) throw new RangeError('maxActive must be in [1, 8]');
  const { cap, rays, rings, sides } = {
    mobile: { cap: 24, rays: 8, rings: 1, sides: 4 },
    desktop: { cap: 70, rays: 12, rings: 2, sides: 5 },
    cinematic: { cap: 140, rays: 17, rings: 2, sides: 6 },
  }[quality];
  const random = createRandom(seed ^ 0x4fdc913b);
  const ground = groundGeometry(THREE, random, rays, rings);
  const variants = Array.from({ length: 3 }, (_, i) => rockGeometry(THREE, random, sides, i));
  const slots = Array.from({ length: maxActive }, () => {
    const root = new THREE.Group();
    const uniforms = { stone: { value: new THREE.Color() }, glow: { value: new THREE.Color() },
      fade: { value: 0 }, clock: { value: 0 }, force: { value: 1 }, radius: { value: 1 }, lift: { value: 0 } };
    const plateMat = new THREE.ShaderMaterial({ uniforms, vertexShader: groundVertex, fragmentShader: groundFragment,
      transparent: true, depthWrite: true, side: THREE.DoubleSide, forceSinglePass: true });
    const plates = new THREE.Mesh(ground, plateMat);
    plates.frustumCulled = false;
    plates.renderOrder = 0;
    root.add(plates);
    const rockMat = new THREE.ShaderMaterial({ uniforms, vertexShader: rockVertex, fragmentShader: rockFragment, transparent: true });
    const rocks = variants.map(({ geometry }) => {
      const mesh = new THREE.InstancedMesh(geometry, rockMat, Math.ceil(cap / variants.length));
      mesh.count = 0;
      mesh.frustumCulled = false;
      mesh.renderOrder = 1;
      mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage);
      root.add(mesh);
      return mesh;
    });
    root.visible = false;
    parent.add(root);
    return { root, plates, uniforms, rocks, rockMat, data: new Float32Array(cap * 9), cueIndex: -1 };
  });
  const toLocal = new THREE.Matrix4(), transform = new THREE.Matrix4();
  const offset = new THREE.Vector3(), scale = new THREE.Vector3(), axis = new THREE.Vector3(), point = new THREE.Vector3();
  const rotation = new THREE.Quaternion();
  const rockTriangles = sides * 6, plateTriangles = ground.attributes.position.count / 3;
  let active = 0, pieces = 0, calls = 0, disposed = false;
  function hideFrom(count) {
    for (let i = count; i < active; i++) slots[i].root.visible = false;
    active = count;
  }
  function clear() { hideFrom(0); pieces = calls = 0; }
  return {
    draw(cues, position) {
      if (disposed) return;
      const live = activeUses(META, cues, position, maxActive);
      let used = 0;
      pieces = calls = 0;
      if (live.length) {
        parent.updateWorldMatrix(true, false);
        toLocal.copy(parent.matrixWorld).invert();
      }
      const debrisLimit = live.length ? Math.min(cap, Math.floor(limit.debris / live.length)) : 0;
      for (const { cue, params, age, index } of live) {
        const { duration, radius, lift, force, pieces: wanted, bounce, color, crackColor } = params;
        if (!cue.anchor?.isObject3D || position >= cue.at + duration) continue;
        const slot = slots[used++], { root, plates, uniforms, rocks, data } = slot;
        if (slot.cueIndex !== index) {
          const rng = createRandom(seed ^ Math.imul(index + 1, 0x5bd1e995));
          for (let i = 0; i < data.length; i += 9) {
            const a = rng()*TAU;
            data[i] = Math.cos(a);
            data[i+1] = Math.sin(a);
            for (let j = 2; j < 9; j++) data[i+j] = rng();
          }
          slot.cueIndex = index;
        }
        cue.anchor.getWorldPosition(root.position).applyMatrix4(toLocal);
        plates.scale.setScalar(radius);
        plates.rotation.y = ((Math.imul(index+1, 0x7feb352d) ^ seed) >>> 0) / 4294967296 * TAU;
        uniforms.radius.value = radius;
        uniforms.clock.value = age;
        uniforms.fade.value = Math.min(1, (1 - age/duration)*4);
        uniforms.lift.value = lift * force;
        uniforms.force.value = force;
        uniforms.stone.value.set(color);
        uniforms.glow.value.set(crackColor);
        for (const mesh of rocks) mesh.count = 0;
        const total = Math.min(wanted, debrisLimit);
        const g = 20;
        for (let i = 0; i < total && force > 0; i++) {
          const j = i*9, t = age - (i === 0 ? 0 : data[j+2]**2 * Math.min(.14, duration*.18));
          if (t < 0) continue;
          const size = radius * ((i % 13 === 0 ? .061 : .012) + data[j+3]**2*(i % 13 === 0 ? .042 : .036));
          const mass = (size / radius * 25) ** 3;
          const velocity = Math.sqrt(force) * (4.1 + data[j+4]*6.1) / (1 + .43*mass);
          const stop = 2*velocity/g * (1 + bounce + bounce*bounce);
          let segment = t, speed = velocity;
          for (let b = 0; b < 2; b++) {
            const land = 2 * speed / g;
            if (segment <= land) break;
            segment -= land;
            speed *= bounce;
          }
          const flight = segment > 0 ? Math.max(0, speed * segment - .5*g*segment*segment) : 0;
          const roll = Math.min(t, stop), drift = 1-Math.exp(-roll*(2.4 + mass*.20));
          const travel = radius * (.11 + .50*data[j+5] + (.48 + data[j+4]*1.25) * drift * Math.sqrt(force)/(1+mass*.28));
          axis.set(data[j+6]-.5,.24+data[j+7],data[j+8]-.5).normalize();
          rotation.setFromAxisAngle(axis, data[j+7]*TAU + roll*(4+data[j+6]*17)/(1+.65*mass)*(1-.35*roll/Math.max(stop,.001)));
          const k = i % variants.length;
          let bottom = Infinity;
          // Exact support for this pose, not an enclosing sphere (which leaves small rocks hovering).
          for (const p of variants[k].points) bottom = Math.min(bottom, point.set(p[0],p[1],p[2]).applyQuaternion(rotation).y);
          offset.set(travel*data[j], flight-bottom*size, travel*data[j+1]);
          scale.setScalar(size);
          const mesh = rocks[k];
          mesh.setMatrixAt(mesh.count++, transform.compose(offset, rotation, scale));
        }
        for (const mesh of rocks) {
          mesh.visible = mesh.count > 0;
          if (!mesh.visible) continue;
          mesh.instanceMatrix.clearUpdateRanges();
          mesh.instanceMatrix.addUpdateRange(0, mesh.count*16);
          mesh.instanceMatrix.needsUpdate = true;
          pieces += mesh.count;
          calls++;
        }
        root.visible = true;
      }
      hideFrom(used);
    },
    clear,
    dispose() {
      if (disposed) return;
      disposed = true;
      clear();
      for (const { root, plates, rocks, rockMat } of slots) {
        root.removeFromParent();
        plates.material.dispose();
        for (const rock of rocks) rock.dispose();
        rockMat.dispose();
      }
      ground.dispose();
      for (const { geometry } of variants) geometry.dispose();
      slots.length = 0;
    },
    stats() { return { drawCalls: active + calls, triangles: active*plateTriangles + pieces*rockTriangles, particles: pieces, lights: 0 }; },
  };
}
