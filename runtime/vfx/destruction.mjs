import { activeUses, createRandom, qualityOf, readParams } from './core.mjs';

export const META = { id: 'destruction', params: {
  duration: { type: 'number', min: 0.25, max: 10, default: 4.4 },
  radius: { type: 'number', min: 0.25, max: 16, default: 5.6 },
  lift: { type: 'number', min: 0, max: 2, default: 0.52 },
  pieces: { type: 'int', min: 0, max: 140, default: 70 },
  force: { type: 'number', min: 0, max: 2, default: 1 },
  bounce: { type: 'number', min: 0, max: 0.55, default: 0.28 },
  color: { type: 'color', default: '#465269' },
  crackColor: { type: 'color', default: '#82b7ff' },
  lastingDamage: { type: 'boolean', default: false },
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
  const azimuth = Array.from({ length: rays }, (_, i) => TAU*(i+(random()-.5)*.66)/rays);
  const contours = [.18, .40, .59].map((radius, row) => azimuth.map(a => {
    const r = radius*(.68+random()*.58), bend = a + (random()-.5)*.53/Math.sqrt(row+1);
    return [Math.cos(bend)*r, 0, Math.sin(bend)*r];
  }));
  // A dark floor under the raised rim. The caller's floor remains intact.
  for (let i = 0; i < rays; i++) {
    const a = contours[2][i], b = contours[2][(i+1)%rays];
    push([0,.0011,0], 0, 0, 0, 0);
    push([b[0],.0011,b[2]], 0, 1, 0, 0);
    push([a[0],.0011,a[2]], 0, 1, 0, 0);
  }
  for (let row = 0; row < rings; row++) {
    for (let i = 0; i < rays; i++) {
      if (rings === 1 ? i%4 === 3 : row === 1 && i%2 === 0) continue;
      const j = (i+1)%rays, inside = contours[row], outside = contours[row+1];
      const rim = [inside[i], outside[i], outside[j], inside[j]];
      const cx = rim.reduce((sum,p) => sum+p[0], 0)*.25, cz = rim.reduce((sum,p) => sum+p[2], 0)*.25;
      const trim = .66+random()*.30, thickness = .011+random()*.057;
      const pivot = [cx, cz, .33+random()*.83, (random()-.46)*(row ? 1.1 : 1.8)];
      const distance = Math.hypot(cx,cz), shade = random();
      const top = rim.map(([x,,z]) => [cx+(x-cx)*trim, .005+random()*.021, cz+(z-cz)*trim]);
      // Break two edges at dissimilar positions, not a bevel around a rectangular outline.
      for (const k of [3, 1]) {
        const a = top[k], b = top[(k+1)%4], f = .22+random()*.54;
        const x = a[0]+(b[0]-a[0])*f, z = a[2]+(b[2]-a[2])*f;
        const nick = k === 1 ? -.64+random()*.44 : (random()-.40)*.91;
        top.splice(k+1, 0, [x+(x-cx)*nick, .004+random()*.041, z+(z-cz)*nick]);
      }
      const bottom = top.map(([x,,z]) => [cx+(x-cx)*(.52+random()*.47), -.005-thickness*(.32+random()*.68),
        cz+(z-cz)*(.53+random()*.43)]);
      const crest = [cx+(top[1][0]-cx)*.31, .020+random()*.039, cz+(top[1][2]-cz)*.34];
      for (let k = 0; k < top.length; k++) {
        const n = (k+1)%top.length;
        const put = (p, face) => push(p, 1, distance, face, shade, pivot);
        put(crest,1); put(top[n],.73); put(top[k],.73);
        put(top[k],.26); put(top[n],.36); put(bottom[k],-.85);
        put(top[n],.36); put(bottom[n],-.60); put(bottom[k],-.85);
      }
    }
  }
  function crack(x, z, start, angle, reach, width, segments, trench, forks) {
    let l = start, section;
    for (let i = 0; i < segments; i++) {
      const len = (reach/segments)*(.45+random()*1.05);
      angle += (random()-.51)*(i%2 === 0 ? 1.37 : .89);
      const dx = Math.cos(angle), dz = Math.sin(angle);
      const xx = x + dx*len, zz = z + dz*len;
      const taper = (1-(i+1)/segments)**.76;
      const w = width*(.74+random()*.55);
      // Pairs of sloping rock lips meet at the narrow, dark floor of the seam.
      const edge = (px, pz, half) => [[px-dz*half,.0028+half*.12,pz+dx*half], [px,.0015,pz],
        [px+dz*half,.0028+half*.16,pz-dx*half]];
      const a = section ?? edge(x,z,w);
      const b = edge(xx,zz,w*(.027+taper));
      const slag = random();
      if (i < trench) {
        for (let side = 0; side < 2; side++) {
          const j = side+1, s = side-1;
          push(a[side],2,l,s,slag); push(a[j],2,l,s+1,slag); push(b[side],2,l+len,s,slag);
          push(a[j],2,l,s+1,slag); push(b[j],2,l+len,s+1,slag); push(b[side],2,l+len,s,slag);
        }
      } else {
        const end = l+len;
        push(a[0],2,l,-1,slag); push(a[2],2,l,1,slag); push(b[0],2,end,-1,slag);
        push(a[2],2,l,1,slag); push(b[2],2,end,1,slag); push(b[0],2,end,-1,slag);
      }
      if (forks && (i === 1 || (forks > 1 && i === 4))) {
        const turn = (random() < .5 ? -1 : 1)*(.53+random()*1.03);
        crack(xx,zz,l+len,angle+turn,reach*(.16+random()*.32),width*(.19+taper*.36), 2, 0, 0);
      }
      section = b; l += len; x = xx; z = zz;
    }
  }
  for (let i = 0; i < rays; i++) {
    const a = azimuth[i], reach = (.66+random()*.53)*(i%4 === 0 ? 1.12 : .91);
    crack(Math.cos(a)*.038, Math.sin(a)*.038, .02, a, reach, .008+random()*.014,
      rings === 1 ? 5 : 7, rings === 1 ? 1 : 2, i%2 === 0 ? rings : 0);
  }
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
    if (aSurface.x > .5 && aSurface.x < 1.5) {
      float t = max(0., clock-aSurface.y*.21);
      float kick = (1.-exp(-t*44.)) * (.74 + .43*exp(-t*7.4));
      vec2 d = aPivot.xy, axis = normalize(d+vec2(.00001));
      vec2 offset = p.xz-d;
      float inward = -dot(offset,axis)*3.55;
      float shear = dot(offset,vec2(axis.y,-axis.x))*aPivot.w*4.2;
      p.y = .0017+p.y*kick + (aPivot.z*.72+inward*.92+shear)*kick*lift/radius;
      p.xz += axis * kick * lift/radius * (aPivot.z-.18)*.39;
    }
    vPos = (modelMatrix * vec4(p, 1.)).xyz;
    vSurface = aSurface;
    vGrain = position.xz;
    gl_Position = projectionMatrix * viewMatrix * vec4(vPos,1.);
  }
`;
const groundFragment = `
  uniform float clock, fade, heat, force;
  uniform vec3 stone, glow;
  varying vec4 vSurface;
  varying vec3 vPos;
  varying vec2 vGrain;
  float grain(vec2 p) {
    vec2 q = fract(p*vec2(.1031,.1379));
    q += dot(q,q.yx+19.19);
    return fract(q.x*q.y*43.4);
  }
  void main() {
    float kind = vSurface.x, r = vSurface.y, alpha;
    vec3 c;
    if (kind < .5) {
      alpha = (1.-smoothstep(.54,1.,r)) * smoothstep(0.,.05,clock) * .95;
      float scar = grain(floor(vGrain*164.)), strata = grain(floor(vGrain*37.));
      c = stone*(.018 + scar*.032 + strata*.048 + .24*r*r) + glow*heat*exp(-r*r*18.)*.15;
    } else if (kind < 1.5) {
      float age = clock-vSurface.y*.21;
      if (age < 0.) discard;
      vec3 n = normalize(cross(dFdx(vPos),dFdy(vPos)));
      float ridge = smoothstep(-.60,.86,vSurface.z);
      float chip = grain(floor(vec2(vGrain.x+vPos.y*.07,vGrain.y)*232.));
      vec2 bands = vec2(vGrain.x*.83+vGrain.y*.61,vGrain.y*.90-vGrain.x*.17);
      float strata = grain(floor(bands*vec2(24.,99.)+vPos.y*vec2(4.9,6.2)));
      float light = max(0.,dot(n,${up}));
      float pit = .57+.43*smoothstep(.08,.36,length(vGrain));
      c = stone*(.12+light*.73)*(.53+.48*ridge+.42*chip+.29*strata+.28*vSurface.w)
        * (.66+.34*ridge)*pit;
      c += glow*heat*(1.-ridge)*(.09+.17*force)*exp(-length(vGrain)*3.);
      alpha = smoothstep(0.,.044,age);
    } else {
      float front = clock - r*.18;
      if (front < 0.) discard;
      float chipped = grain(floor(vGrain*196.));
      float side = abs(vSurface.z + .12*(chipped-.5)), vein = exp(-side*side*38.);
      float grit = grain(floor(vGrain*435.));
      float ember = (.22+.68*vSurface.w*vSurface.w+.22*grit) * exp(-front*3.7) * (1.-smoothstep(.62,1.16,r));
      c = stone*(.052+.12*side+.12*grit*side) + glow*(.35+force*.62)*heat*vein*ember;
      alpha = (1.-smoothstep(.68,1.,side)) * (1.-smoothstep(.90,1.42,r)) * smoothstep(0.,.019,front);
    }
    alpha *= fade;
    if (alpha < .004) discard;
    gl_FragColor = vec4(c, alpha);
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
      const x = Math.cos(a)*r*(variant === 1 ? .78 : 1.03), z = Math.sin(a)*r*(variant === 2 ? 1.29 : .85);
      const y = (band-1)*(.35+variant*.19) + (random()-.5)*.32;
      row.push([x + y*(variant-.6)*.32, y, z]);
    }
    rows.push(row);
  }
  const vertex = [], centers = [[-.14*variant, -.53-variant*.18, .19], [.28-.08*variant, .52+variant*.18, -.19]];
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
  uniform float debrisFade, heat;
  varying vec3 worldNormal;
  varying vec3 vLocal;
  void main() {
    vec3 n = normalize(worldNormal);
    float facet = max(0.,dot(n,${up}));
    vec3 voxel = fract(floor(vLocal*vec3(23.,31.,27.))*vec3(.1031,.11369,.13787));
    voxel += dot(voxel,voxel.yzx+19.19);
    float grit = fract((voxel.x+voxel.y)*voxel.z);
    float fracture = smoothstep(.64,.94,fract(vLocal.y*4.1 + vLocal.x*2.3 - vLocal.z*.4 + grit*.15));
    vec3 c = stone * (.18 + facet*.89 + grit*.20) * (1.-fracture*.20);
    c += glow * (max(0.,-n.y)*.29+pow(max(0.,dot(n,vec3(.73,.25,-.63))),4.)*.20) * (.25 + heat*.75);
    gl_FragColor = vec4(c,debrisFade);
    ${output}
  }
`;

const trailVertex = `
  attribute vec4 dust;
  varying vec2 q;
  varying float alpha, variation;
  void main() {
    q = position.xy;
    alpha = dust.w;
    variation = dust.x + dust.z;
    vec4 p = modelViewMatrix * vec4(dust.xyz,1.);
    p.xy += q * vec2(1.,.68) * (.24 + dust.w*.68);
    gl_Position = projectionMatrix * p;
  }
`;
const trailFragment = `
  uniform vec3 stone, glow;
  uniform float heat, debrisFade;
  varying vec2 q;
  varying float alpha, variation;
  void main() {
    float r = dot(q,q);
    float eddies = sin(q.x*14.+q.y*12.+variation*9.) * cos(q.y*17.-q.x*7.+variation);
    float haze = 1.-smoothstep(.1,1., r + .12*eddies);
    if (haze < .007) discard;
    gl_FragColor = vec4(stone*(.68+.29*eddies)+glow * heat*.20, haze * alpha * debrisFade);
    ${output}
  }
`;

const gravity = 24;
function flightAt(t, speed, bounce) {
  for (let arc = 0; arc < 2; arc++) {
    const land = 2*speed/gravity;
    if (t <= land) break;
    t -= land;
    speed *= bounce;
  }
  return Math.max(0, t*(speed-.5*gravity*t));
}
function retreat(progress) {
  const s = Math.min(1, Math.max(0, (progress-.58)/.42));
  return 1-s*s*(3-2*s);
}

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
  const trailCap = { mobile: 20, desktop: 62, cinematic: 118 }[quality];
  const trailQuad = new THREE.Float32BufferAttribute([-1,-1,0, 1,-1,0, -1,1,0, 1,1,0], 3);
  const slots = Array.from({ length: maxActive }, () => {
    const root = new THREE.Group();
    const uniforms = { stone: { value: new THREE.Color() }, glow: { value: new THREE.Color() },
      fade: { value: 0 }, debrisFade: { value: 0 }, heat: { value: 0 }, clock: { value: 0 },
      force: { value: 1 }, radius: { value: 1 }, lift: { value: 0 } };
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
    const trailGeometry = new THREE.InstancedBufferGeometry();
    trailGeometry.setAttribute('position', trailQuad.clone());
    trailGeometry.setIndex([0,1,2,2,1,3]);
    const dust = new THREE.InstancedBufferAttribute(new Float32Array(trailCap*4), 4).setUsage(THREE.DynamicDrawUsage);
    trailGeometry.setAttribute('dust', dust);
    trailGeometry.instanceCount = 0;
    const trailMat = new THREE.ShaderMaterial({ uniforms, vertexShader: trailVertex, fragmentShader: trailFragment,
      transparent: true, depthWrite: false });
    const trails = new THREE.Mesh(trailGeometry, trailMat);
    trails.frustumCulled = false;
    trails.renderOrder = 4;
    trails.visible = false;
    root.add(trails);
    root.visible = false;
    parent.add(root);
    return { root, plates, uniforms, rocks, rockMat, trails, dust, data: new Float32Array(cap * 9), cueIndex: -1 };
  });
  const toLocal = new THREE.Matrix4(), transform = new THREE.Matrix4();
  const offset = new THREE.Vector3(), scale = new THREE.Vector3(), axis = new THREE.Vector3(), point = new THREE.Vector3();
  const rotation = new THREE.Quaternion();
  const rockTriangles = sides * 6, plateTriangles = ground.attributes.position.count / 3;
  const residueParams = new WeakMap();
  let active = 0, pieces = 0, driftPuffs = 0, calls = 0, disposed = false;
  function hideFrom(count) {
    for (let i = count; i < active; i++) slots[i].root.visible = false;
    active = count;
  }
  function clear() { hideFrom(0); pieces = driftPuffs = calls = 0; }
  return {
    draw(cues, position) {
      if (disposed) return;
      const live = activeUses(META, cues, position, maxActive);
      for (let i = live.length-1; i >= 0; i--) {
        const { cue, params } = live[i];
        if (!cue.anchor?.isObject3D || position >= cue.at + params.duration) live.splice(i,1);
      }
      const liveCount = live.length;
      // Current impacts take precedence over settled scars; backfill free slots newest first.
      for (let index = cues.length-1; index >= 0 && live.length < maxActive; index--) {
        const cue = cues[index], input = cue.vfx?.destruction;
        if (cue.at > position || !cue.anchor?.isObject3D || input?.lastingDamage !== true) continue;
        let params = residueParams.get(input);
        if (!params) residueParams.set(input, params = readParams(META, input));
        if (position >= cue.at + params.duration) live.unshift({ cue, params, age: params.duration, index, residue: true });
      }
      let used = 0;
      pieces = driftPuffs = calls = 0;
      if (live.length) {
        parent.updateWorldMatrix(true, false);
        toLocal.copy(parent.matrixWorld).invert();
      }
      const debrisLimit = liveCount ? Math.min(cap, Math.floor(limit.debris / liveCount)) : 0;
      for (const { cue, params, age, index, residue } of live) {
        const { duration, radius, lift, force, pieces: wanted, bounce, color, crackColor, lastingDamage } = params;
        const slot = slots[used++], { root, plates, uniforms, rocks, trails, dust, data } = slot;
        if (!residue && wanted && force && slot.cueIndex !== index) {
          const rng = createRandom(seed ^ Math.imul(index + 1, 0x5bd1e995));
          for (let i = 0; i < data.length; i += 9) {
            data[i] = rng();
            data[i+1] = rng();
            for (let j = 2; j < 9; j++) data[i+j] = rng();
          }
          slot.cueIndex = index;
        }
        cue.anchor.getWorldPosition(root.position).applyMatrix4(toLocal);
        plates.scale.setScalar(radius);
        plates.rotation.y = ((Math.imul(index+1, 0x7feb352d) ^ seed) >>> 0) / 4294967296 * TAU;
        uniforms.radius.value = radius;
        const progress = Math.min(1, age/duration), fade = retreat(progress);
        uniforms.clock.value = age * Math.max(1, .64/duration);
        uniforms.fade.value = lastingDamage ? .80 + fade*.20 : fade;
        uniforms.debrisFade.value = fade;
        uniforms.heat.value = fade * Math.exp(-age*5.2);
        uniforms.lift.value = lift * force;
        uniforms.force.value = force;
        uniforms.stone.value.set(color);
        uniforms.glow.value.set(crackColor);
        for (const mesh of rocks) mesh.count = 0;
        const total = residue || !fade ? 0 : Math.min(wanted, debrisLimit);
        const energy = Math.sqrt(force);
        let puffs = 0;
        for (let i = 0; i < total && force > 0; i++) {
          const j = i*9, hero = i < 15 && i%7 === 0, medium = i%9 < 4;
          const born = i === 0 ? 0 : data[j+2]**2 * Math.min(hero ? .026 : .12, duration*.18);
          const t = age-born;
          if (t < 0) continue;
          const trapped = !hero && i%7 === 5;
          const size = radius * (hero ? .056+.038*data[j+3] : medium ? .018+.032*data[j+3]**1.5 : .005+.015*data[j+3]**2);
          const mass = (size/radius*18)**3;
          const velocity = energy*Math.sqrt(radius/5.6) * (hero ? 10.8+data[j+4]*3.5 : trapped ? 2.1+2.4*data[j+4]
            : (3.7+data[j+4]*8.3)/(1+.72*mass));
          const stop = 2*velocity/gravity*(1+bounce+bounce*bounce);
          const angle = hero ? 1.07+i/7*TAU/3 + (data[j]-.5)*.47 : TAU*data[j];
          const dx = Math.cos(angle), dz = Math.sin(angle);
          const flight = flightAt(t,velocity,bounce);
          const roll = Math.min(t,stop), drag = hero ? 1.85 : 2.63+data[j+1];
          const start = radius*(trapped ? .16+.16*data[j+5] : .025+.31*data[j+5]**1.6);
          const reach = radius*(trapped ? .068+.19*data[j+8] : .45+data[j+8]*(hero ? .83 : 1.07))*energy;
          const travel = start - reach*Math.expm1(-roll*drag);
          axis.set(data[j+6]-.5,.22+data[j+7],data[j+8]-.5).normalize();
          rotation.setFromAxisAngle(axis, data[j+7]*TAU + roll*(4+data[j+6]*20)/(1+.43*mass)*(1-.35*roll/stop));
          const k = i % variants.length;
          let bottom = Infinity;
          // Exact support for this pose, not an enclosing sphere (which leaves small rocks hovering).
          for (const p of variants[k].points) bottom = Math.min(bottom, point.set(p[0],p[1],p[2]).applyQuaternion(rotation).y);
          offset.set(travel*dx, flight-bottom*size, travel*dz);
          scale.setScalar(size);
          const mesh = rocks[k];
          mesh.setMatrixAt(mesh.count++, transform.compose(offset, rotation, scale));
          const count = hero ? 4 : medium ? 2 : 0;
          for (let m = 1; m <= count && puffs < trailCap; m++) {
            const lag = m*(hero ? .047 : .04), ageOfPuff = t-lag;
            if (ageOfPuff <= 0 || ageOfPuff > Math.min(stop,1.2)) continue;
            const r = start - reach*Math.expm1(-ageOfPuff*drag);
            const strength = (hero ? .41 : .23) * Math.exp(-ageOfPuff*3.8-lag*4);
            dust.setXYZW(puffs++, r*dx + (data[j+6]-.5)*lag, flightAt(ageOfPuff,velocity,bounce)+size*.74, r*dz, strength);
          }
        }
        trails.geometry.instanceCount = puffs;
        trails.visible = puffs > 0;
        if (puffs) {
          dust.clearUpdateRanges();
          dust.addUpdateRange(0, puffs*4);
          dust.needsUpdate = true;
          driftPuffs += puffs;
          calls++;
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
      for (const { root, plates, rocks, rockMat, trails } of slots) {
        root.removeFromParent();
        plates.material.dispose();
        for (const rock of rocks) rock.dispose();
        rockMat.dispose();
        trails.geometry.dispose();
        trails.material.dispose();
      }
      ground.dispose();
      for (const { geometry } of variants) geometry.dispose();
      slots.length = 0;
    },
    stats() { return { drawCalls: active + calls, triangles: active*plateTriangles + pieces*rockTriangles + driftPuffs*2,
      particles: pieces + driftPuffs, lights: 0 }; },
  };
}
