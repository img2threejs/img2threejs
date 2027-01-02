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
  impulse: { type: 'number', min: 0, max: .10, default: 0 },
  heatLife: { type: 'number', min: .08, max: 2, default: 1/5.2 },
  motion: { type: 'enum', values: ['shatter', 'implode', 'freeze'], default: 'shatter' },
} };

const TAU = 2 * Math.PI;
const up = `normalize(vec3(-.55,.86,-.25))`;
const output = `
  #include <tonemapping_fragment>
  #include <colorspace_fragment>
`;

// Convex Voronoi cell of site `index`; neighbouring cells meet on exactly the same fracture line.
function fractureCell(sites, index) {
  const [sx, sz] = sites[index];
  let cell = [[-1,-1], [1,-1], [1,1], [-1,1]];
  for (let other = 0; other < sites.length; other++) {
    if (other === index) continue;
    const nx = sites[other][0]-sx, nz = sites[other][1]-sz;
    const limit = (sites[other][0]**2+sites[other][1]**2-sx*sx-sz*sz)/2;
    const next = [];
    for (let k = 0; k < cell.length; k++) {
      const a = cell[k], b = cell[(k+1)%cell.length];
      const da = a[0]*nx+a[1]*nz-limit, db = b[0]*nx+b[1]*nz-limit;
      if (da <= 0) next.push(a);
      if (da*db < 0) next.push([a[0]+(b[0]-a[0])*da/(da-db), a[1]+(b[1]-a[1])*da/(da-db)]);
    }
    cell = next;
  }
  return cell;
}
function areaOf(outline) {
  return outline.reduce((sum, a, k) => {
    const b = outline[(k+1)%outline.length];
    return sum + (a[0]*b[1]-b[0]*a[1])/2;
  }, 0);
}

// One disc broken by jittered rings of sites: cells widen away from the pit and share every edge.
function fractureDisc(random, { rings, pit, rim, merge, edges: edgeBudget }) {
  const sites = [], ringOf = [];
  for (const [row, [count, radius, keep]] of [[5, pit*.5, 0], ...rings, [rings.at(-1)[0]+7, rim, 0]].entries()) {
    const phase = random();
    let skipped = true;
    for (let i = 0; i < count; i++) {
      const a = TAU*(i+phase+(random()-.5)*.52)/count, r = radius+(random()-.5)*(keep ? Math.min(.17*radius,.05) : .07*radius);
      sites.push([Math.cos(a)*r, Math.sin(a)*r]);
      const emit = keep > 0 && (skipped || random() < keep);
      skipped = keep > 0 && !emit;
      ringOf.push(emit ? row : 0);
    }
  }
  // Weld near-coincident junctions once for all cells, so slivers vanish without opening the seams.
  const joints = [];
  const weld = p => {
    let id = joints.findIndex(q => Math.hypot(p[0]-q[0],p[1]-q[1]) < merge);
    if (id < 0) id = joints.push(p)-1;
    return id;
  };
  const cells = [];
  for (let i = 0; i < sites.length; i++) {
    if (!ringOf[i]) continue;
    const ids = fractureCell(sites, i).map(weld).filter((id, k, all) => id !== all[(k+1)%all.length]);
    if (ids.length > 2) cells.push({ ids, row: ringOf[i] });
  }
  let used = cells.reduce((sum, { ids }) => sum+ids.length, 0);
  const keyOf = (a, b) => `${Math.min(a,b)}:${Math.max(a,b)}`;
  const seamKeys = ids => ids.map((id, k) => keyOf(id, ids[(k+1)%ids.length]));
  // Over budget, the most isolated slab goes first: the rest still visibly belong to one broken disc.
  while (used > edgeBudget) {
    const uses = new Map();
    for (const { ids } of cells) for (const key of seamKeys(ids)) uses.set(key, (uses.get(key) ?? 0)+1);
    const contact = cells.map(({ ids }) => seamKeys(ids).filter(key => uses.get(key) > 1).length/ids.length);
    used -= cells.splice(contact.indexOf(Math.min(...contact)), 1)[0].ids.length;
  }
  // A shallow break in a shared edge bulges one slab and chips its neighbour by the same amount.
  const seams = new Map();
  for (const { ids } of cells) ids.forEach((id, k) => {
    const to = ids[(k+1)%ids.length], key = keyOf(id,to);
    const seam = seams.get(key) ?? { a: joints[Math.min(id,to)], b: joints[Math.max(id,to)], cost: 0 };
    seam.cost++;
    seams.set(key, seam);
  });
  const length = ({ a, b }) => Math.hypot(b[0]-a[0], b[1]-a[1]);
  for (const seam of [...seams.values()].sort((a, b) => b.cost-a.cost || length(b)-length(a))) {
    const f = .3+random()*.4, bend = (random() < .5 ? -1 : 1)*(.035+random()*.036);
    if (used+seam.cost > edgeBudget || length(seam) < .045) continue;
    const { a, b } = seam, dx = b[0]-a[0], dz = b[1]-a[1];
    seam.kink = [a[0]+dx*f-dz*bend, a[1]+dz*f+dx*bend];
    used += seam.cost;
  }
  return cells.map(({ ids, row }) => {
    const line = ids.flatMap((id, k) => {
      const { kink } = seams.get(keyOf(id, ids[(k+1)%ids.length]));
      return kink ? [joints[id], kink] : [joints[id]];
    });
    // Constant-width kerf: both sides of each seam retreat by the same distance.
    const outline = line.map((p, k) => {
      const a = line[(k+line.length-1)%line.length], b = line[(k+1)%line.length];
      const la = Math.hypot(p[0]-a[0],p[1]-a[1]), lb = Math.hypot(b[0]-p[0],b[1]-p[1]);
      const nx = -(p[1]-a[1])/la, nz = (p[0]-a[0])/la, mx = -(b[1]-p[1])/lb, mz = (b[0]-p[0])/lb;
      const miter = .0021/Math.max(.35, 1+nx*mx+nz*mz);
      return [p[0]+(nx+mx)*miter, p[1]+(nz+mz)*miter];
    });
    return { outline, row };
  });
}

const slabTop = .0042;
function groundGeometry(THREE, random, { cracks, segments, forks, floor, slabs, limit }) {
  const xyz = [], surface = [], pivots = [], fixed = [0,0,0,0];
  const push = (p, kind, param, l, shade, pivot = fixed) => {
    xyz.push(...p); surface.push(kind, param, l, shade); pivots.push(...pivot);
  };
  // The shader sinks a parallax-correct pit and a gravel bed into this flat disc.
  for (let i = 0; i < floor; i++) {
    const a = TAU*i/floor, b = TAU*(i+1)/floor;
    push([0,.0011,0], 0, 0, 0, 0);
    push([Math.cos(b)*.66,.0011,Math.sin(b)*.66], 0, 0, 0, 0);
    push([Math.cos(a)*.66,.0011,Math.sin(a)*.66], 0, 0, 0, 0);
  }
  const crackCost = cracks*(4+(segments-1)*2)+forks*4;
  const field = fractureDisc(random, { ...slabs, edges: Math.floor((limit-floor-crackCost)/3) });
  for (const { outline, row } of field) {
    const n = outline.length, rank = row/slabs.rings.length, shade = random();
    const cx = outline.reduce((sum,p) => sum+p[0], 0)/n, cz = outline.reduce((sum,p) => sum+p[1], 0)/n;
    // Lip slabs stay low around the pit, the next ring forms the raised rim, the outside settles unevenly.
    const [low, high] = row === 1 ? [.16,.42] : rank < 1 ? [.40,.92] : [.12,.74];
    const pivot = [cx, cz, low+random()*(high-low), row === 1 ? .12+random()*.32 : .14+random()**1.3*.62];
    const thickness = .034+Math.sqrt(areaOf(outline))*(.13+random()*.16);
    const top = outline.map(([x,z]) => [x, slabTop, z]);
    const bottom = outline.map(([x,z]) => {
      const inset = .80+random()*.17;
      return [cx+(x-cx)*inset, slabTop-thickness*(1+random()*.32), cz+(z-cz)*inset];
    });
    for (let k = 0; k < n; k++) {
      const j = (k+1)%n, a = top[k], b = top[j];
      const apothem = Math.abs((b[0]-a[0])*(cz-a[2])-(b[2]-a[2])*(cx-a[0]))/Math.hypot(b[0]-a[0],b[2]-a[2]);
      // Signed distance to one line through the slab: a single hairline that never closes into a ring.
      const put = (p, kind, param) => push(p, kind, param, (p[0]-cx)*Math.cos(shade*19)+(p[2]-cz)*Math.sin(shade*19)+(shade-.5)*.05, shade, pivot);
      put([cx,slabTop,cz],1,apothem); put(b,1,0); put(a,1,0);
      put(a,2,0); put(b,2,0); put(bottom[k],2,1);
      put(b,2,0); put(bottom[j],2,1); put(bottom[k],2,1);
    }
  }
  function crack(x, z, start, angle, reach, width, segments, trench, fork) {
    let l = start, section;
    for (let i = 0; i < segments; i++) {
      const len = (reach/segments)*(.45+random()*1.05);
      angle += (random()-.51)*(i%2 === 0 ? 1.1 : .89);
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
          push(a[side],3,l,s,slag); push(a[j],3,l,s+1,slag); push(b[side],3,l+len,s,slag);
          push(a[j],3,l,s+1,slag); push(b[j],3,l+len,s+1,slag); push(b[side],3,l+len,s,slag);
        }
      } else {
        const end = l+len;
        push(a[0],3,l,-1,slag); push(a[2],3,l,1,slag); push(b[0],3,end,-1,slag);
        push(a[2],3,l,1,slag); push(b[2],3,end,1,slag); push(b[0],3,end,-1,slag);
      }
      if (fork && i === 1) {
        const turn = (random() < .5 ? -1 : 1)*(.53+random()*1.03);
        crack(xx,zz,l+len,angle+turn,reach*(.20+random()*.32),width*(.19+taper*.36), 2, 0, false);
      }
      section = b; l += len; x = xx; z = zz;
    }
  }
  // Long cracks continue the slab seams from the outer corners of the broken field.
  const corners = field.flatMap(({ outline }) => outline);
  for (let i = 0; i < cracks; i++) {
    const a = TAU*(i+(random()-.5)*.6)/cracks, reachAlong = p => p[0]*Math.cos(a)+p[1]*Math.sin(a);
    const from = corners.reduce((best, p) => reachAlong(p) > reachAlong(best) ? p : best);
    const r = Math.hypot(...from), heading = Math.atan2(from[1], from[0]);
    crack(from[0]*.93, from[1]*.93, r*.93, heading, (.36+random()*.34)*(i%3 === 0 ? 1.25 : 1), (floor < 8 ? .013 : .010)+random()*.012,
      segments, 1, i < forks);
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
  varying vec3 vPos, vRest, vRay;
  void main() {
    vec3 p = position;
    if (aSurface.x > .5 && aSurface.x < 2.5) {
      float t = max(0., clock-length(aPivot.xy)*.21);
      float kick = (1.-exp(-t*44.)) * (.74 + .43*exp(-t*7.4));
      float power = lift/radius;
      vec2 axis = normalize(aPivot.xy+vec2(.00001)), side = vec2(-axis.y,axis.x);
      // Rigid tilt about the slab's own center, then an unequal roll. The inner edge rises.
      float tilt = aPivot.w*kick*min(1.25,power*8.), roll = (aSurface.w-.5)*(.12+tilt)*kick*1.2;
      vec3 q = p-vec3(aPivot.x,${slabTop},aPivot.y);
      float u = dot(q.xz,axis), w = dot(q.xz,side), h = q.y;
      float y = h*cos(tilt)-u*sin(tilt);
      u = u*cos(tilt)+h*sin(tilt);
      p.xz = aPivot.xy+axis*u+side*(w*cos(roll)-y*sin(roll));
      p.y = ${slabTop}+y*cos(roll)+w*sin(roll)+aPivot.z*kick*power;
      p.xz += axis*kick*power*(.16+.38*aPivot.z);
      // Whole slabs break loose as the front reaches them, so its edge is jagged rather than a circle.
      if (clock < length(aPivot.xy)*.21) p = vec3(aPivot.x,0.,aPivot.y);
    }
    vPos = (modelMatrix * vec4(p, 1.)).xyz;
    vSurface = aSurface;
    vRest = position;
    mat4 toModel = inverse(modelMatrix);
    vRay = isOrthographic ? -(toModel*vec4(viewMatrix[0].z,viewMatrix[1].z,viewMatrix[2].z,0.)).xyz
      : position-(toModel*vec4(cameraPosition,1.)).xyz;
    gl_Position = projectionMatrix * viewMatrix * vec4(vPos,1.);
  }
`;
const groundFragment = `
  uniform float clock, fade, heat, force, pit, rim;
  uniform vec3 stone, glow;
  varying vec4 vSurface;
  varying vec3 vPos, vRest, vRay;
  float grain(vec2 p) {
    vec2 q = fract(p*vec2(.1031,.1379));
    q += dot(q,q.yx+19.19);
    return fract(q.x*q.y*43.4);
  }
  float mottle(vec2 p) {
    vec2 i = floor(p), f = fract(p); f = f*f*(3.-2.*f);
    return mix(mix(grain(i),grain(i+vec2(1,0)),f.x),mix(grain(i+vec2(0,1)),grain(i+vec2(1,1)),f.x),f.y);
  }
  // Broken stones: offset to the nearest center, gap to the next stone, stone id.
  vec4 rubble(vec2 p) {
    vec2 cell = floor(p), f = fract(p), near = vec2(0.);
    float first = 9., second = 9., id = 0.;
    for (int y = -1; y <= 1; y++) for (int x = -1; x <= 1; x++) {
      vec2 o = vec2(float(x),float(y)), k = cell+o;
      vec2 d = o+.12+.76*vec2(grain(k+3.7),grain(k*1.3+41.9))-f;
      float m = dot(d,d);
      if (m < first) { second = first; first = m; near = d; id = grain(k*1.7+11.3); }
      else second = min(second,m);
    }
    return vec4(near,sqrt(second)-sqrt(first),id);
  }
  void main() {
    float kind = vSurface.x, r = vSurface.y, alpha;
    vec2 p = vRest.xz;
    vec3 c;
    if (kind < .5) {
      r = length(p);
      vec3 ray = normalize(vRay), n = vec3(0.,1.,0.);
      float deep = 0.;
      if (r < pit) {
        // Follow the eye ray through the ground plane to a paraboloid floor below it.
        float bend = .60/pit;
        float A = bend*dot(ray.xz,ray.xz), B = 2.*bend*dot(p,ray.xz)-ray.y, C = bend*(r*r-pit*pit);
        p += ray.xz*(-2.*C/(B+sqrt(B*B-4.*A*C)));
        deep = clamp(1.-dot(p,p)/(pit*pit),0.,1.);
        n = normalize(vec3(-2.*bend*p.x,1.,-2.*bend*p.y));
      }
      float dirt = mottle(p*64.)*.6+mottle(p*190.)*.4, body = 0., tone = 0.;
      // Bent cells: gravel with crooked sides instead of tiles.
      vec2 warp = p+(vec2(mottle(p*83.+3.),mottle(p*83.+57.))-.5)*.019;
      vec3 bed = n;
      #ifdef FINE_GRAVEL
        vec4 fines = rubble(warp*66.+31.7);
        body = smoothstep(.06,.30,fines.z)*step(.42,fines.w);
        tone = body*(.08+.75*fract(fines.w*9.1));
        n = normalize(mix(n,n+vec3(-fines.x,0.,-fines.y)*1.3,body));
      #endif
      // Sparse larger stones lie over the fines, and collect on the pit floor.
      vec4 rock = rubble(warp*(r < pit ? 23. : 27.)+7.3);
      float large = smoothstep(.08,.24,rock.z)*step(mix(.66,.22,smoothstep(.45,.8,deep)),rock.w);
      vec2 facet = rock.xy*1.4+(vec2(fract(rock.w*13.1),fract(rock.w*7.7))-.5)*1.3;
      n = normalize(mix(n,bed+vec3(-facet.x,0.,-facet.y),large));
      tone = mix(tone,.38+.85*fract(rock.w*5.3),large);
      body = max(body,large);
      float light = max(0.,dot(n,${up}));
      // The upper pit wall is torn rock with ledges, not loose stones.
      float wall = smoothstep(0.,.06,deep)*(1.-smoothstep(.5,.74,deep));
      float ledge = mottle(p*38.+deep*vec2(9.,14.))*.5+mottle(p*120.+deep*31.)*.5;
      tone = mix(tone,ledge*1.25,wall);
      c = stone*(.08+.86*light)*(.10+tone)*(.55+.75*dirt);
      c *= mix(.86,.21,smoothstep(0.,.62,deep));
      c += glow*heat*(1.-body)*(.08+.26*force)*exp(-dot(p,p)*16.)*dirt;
      // Outside the broken field only separate stones remain; the ground between them stays the caller's.
      float scatter = smoothstep(rim-.24,rim-.10,r);
      body *= mix(1.,smoothstep(.42,.60,mottle(p*11.+5.)),scatter);
      alpha = (1.-smoothstep(rim-.14,rim+.06,r+(rock.w-.5)*.20))*mix(1.,body,scatter);
      alpha *= smoothstep(0.,.05,clock-r*.12);
    } else if (kind < 2.5) {
      vec3 dx = dFdx(vPos), dy = dFdy(vPos), n = normalize(cross(dx,dy));
      float soft = mottle(p*31.+vSurface.w*17.), grit = grain(floor(p*410.)), fine = mottle(p*115.)*.6+mottle(p*270.)*.4;
      if (kind < 1.5) {
        // Worn original surface with irregular chipped arrises; r is the exact distance to the edge.
        float chip = 1.-smoothstep(.35,1.,r/(.004+.036*soft*fine));
        vec3 gx = cross(dy,n), gy = cross(n,dx);
        vec3 away = -(gx*dFdx(r)+gy*dFdy(r))*sign(dot(dx,gx));
        n = normalize(n+normalize(away+vec3(.00001))*chip*1.2+(vec3(fine,.5,mottle(p*150.+5.))-.5)*.5);
        float light = max(0.,dot(n,${up}));
        float hairline = 1.-smoothstep(.0004,.0022,abs(vSurface.z+(mottle(p*27.)-.5)*.034+(fine-.5)*.006));
        c = stone*(.15+.80*light)*(.36+.40*vSurface.w+.30*soft+.62*fine+.18*grit);
        c *= (1.-.55*hairline*smoothstep(.3,.6,mottle(p*13.+vSurface.w*50.)))*(1.+chip*.24);
      } else {
        // Fresh fracture: layered, darker toward the underside, still glowing where it left the bed.
        vec3 face = cross(dFdx(vRest),dFdy(vRest));
        float along = dot(p,normalize(vec2(-face.z,face.x)+vec2(.0000001)));
        float strata = mottle(vec2(along*41.,vRest.y*230.+vSurface.w*31.));
        float bite = mottle(vec2(along*150.,vRest.y*140.))*.6+mottle(vec2(along*390.,vRest.y*360.))*.4;
        n = normalize(n+(vec3(strata,bite,mottle(vec2(along*88.,vRest.y*71.)+9.))-.5)*1.1);
        float light = max(0.,dot(n,${up}));
        c = stone*(.22+.72*light)*(.24+.40*strata+.78*bite+.16*grit)*(1.-.50*smoothstep(.2,1.,r));
        c += glow*heat*smoothstep(.1,1.,r)*(.10+.20*force)*exp(-length(p)*2.6)*(.4+bite);
      }
      if (!gl_FrontFacing) c = stone*.018;
      alpha = 1.;
    } else {
      float front = clock - r*.18;
      if (front < 0.) discard;
      float chipped = grain(floor(p*196.));
      float side = abs(vSurface.z + .12*(chipped-.5)), vein = exp(-side*side*38.);
      float grit = grain(floor(p*435.));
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

// Tapered, slightly crooked prisms with a point. Same triangle count as a rock; roots at y = 0, tip near y = 1.
function crystalGeometry(THREE, random, sides) {
  const rows = [[0, .92], [.36, 1], [.70+random()*.10, .66]].map(([y, reach], row) => Array.from({ length: sides }, (_, i) => {
    const a = TAU*(i+(random()-.5)*.34)/sides, r = reach*(.86+random()*.14);
    return [Math.cos(a)*r, y+(row === 2 ? (random()-.5)*.17 : 0), Math.sin(a)*r];
  }));
  const tip = [(random()-.5)*.30, 1, (random()-.5)*.30], root = [0, 0, 0], vertex = [], facet = [];
  const put = (p, a, b) => { vertex.push(...p); facet.push(a, b); };
  for (let i = 0; i < sides; i++) {
    const j = (i+1)%sides;
    for (let b = 0; b < 2; b++) {
      const lo = rows[b], hi = rows[b+1];
      put(lo[i],0,1); put(hi[i],0,1); put(lo[j],1,0);
      put(lo[j],1,0); put(hi[i],0,1); put(hi[j],1,0);
    }
    put(rows[2][i],0,1); put(tip,0,0); put(rows[2][j],1,0);
    put(root,.5,.5); put(rows[0][i],.5,.5); put(rows[0][j],.5,.5);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(vertex, 3));
  g.setAttribute('facet', new THREE.Float32BufferAttribute(facet, 2));
  g.computeVertexNormals();
  return g;
}

const rockVertex = `
  attribute vec2 facet;
  varying vec3 worldNormal;
  varying vec3 vLocal, vEye;
  varying vec3 vFacet;
  void main() {
    mat3 basis = mat3(instanceMatrix);
    vec3 invScaleSq = 1./vec3(dot(basis[0],basis[0]), dot(basis[1],basis[1]), dot(basis[2],basis[2]));
    worldNormal = normalize(mat3(modelMatrix) * basis * (normal*invScaleSq));
    vLocal = position;
    vec4 world = modelMatrix * instanceMatrix * vec4(position,1.);
    vEye = isOrthographic ? vec3(viewMatrix[0].z,viewMatrix[1].z,viewMatrix[2].z) : cameraPosition-world.xyz;
    vFacet = vec3(facet, fract(instanceMatrix[3].x*3.71+instanceMatrix[3].z*2.13));
    gl_Position = projectionMatrix * modelViewMatrix * instanceMatrix * vec4(position,1.);
  }
`;
const rockFragment = `
  uniform vec3 stone, glow;
  uniform float debrisFade, heat, crystal, worn;
  varying vec3 worldNormal;
  varying vec3 vLocal, vEye, vFacet;
  float hash(vec3 p) {
    p = fract(p*.1031); p += dot(p,p.yzx+33.33);
    return fract((p.x+p.y)*p.z);
  }
  float noise(vec3 p) {
    vec3 i = floor(p), f = fract(p); f = f*f*(3.-2.*f);
    return mix(mix(mix(hash(i),hash(i+vec3(1,0,0)),f.x),mix(hash(i+vec3(0,1,0)),hash(i+vec3(1,1,0)),f.x),f.y),
      mix(mix(hash(i+vec3(0,0,1)),hash(i+vec3(1,0,1)),f.x),mix(hash(i+vec3(0,1,1)),hash(i+vec3(1,1,1)),f.x),f.y),f.z);
  }
  // Clear ice: dark, see-through middle, light carried up to the point and out to the edges, cracks at two depths, rime at the root.
  vec4 iceColor(vec3 n) {
    vec3 eye = normalize(vEye);
    float facing = abs(dot(n,eye)), fresnel = pow(1.-facing,2.6);
    float light = max(0.,dot(n,${up})), y = vLocal.y;
    float nearEdge = min(vFacet.x,vFacet.y), aa = max(fwidth(nearEdge),.004);
    // Small, distant crystals keep their body: the bright edge dims as it approaches pixel width.
    float edge = (1.-smoothstep(.006,.022+aa*1.3,nearEdge))*clamp(.055/aa,.12,1.), bevel = exp(-nearEdge*9.);
    vec3 cell = vec3(1.7,6.5,1.7), inside = vec3(eye.x,eye.y*.22,eye.z);
    float cracks = 0., cloud = 0.;
    for (int layer = 0; layer < 2; layer++) {
      float depth = .30+.52*float(layer);
      vec3 p = (vLocal-inside*depth)*cell+vFacet.z*37.+float(layer)*9.;
      float a = noise(p), b = noise(p*vec3(2.1,1.3,2.1)+4.);
      cracks += (1.-smoothstep(0.,.045,abs(a-.52+.22*(b-.5))))*(1.-.42*float(layer))*smoothstep(.30,.62,b);
      cloud += .5*smoothstep(.46,.86,a*.6+b*.4);
    }
    float carried = .12+.88*smoothstep(0.,1.,y);
    float glint = pow(max(0.,dot(reflect(-eye,n),normalize(vec3(-.35,.72,.45)))),22.);
    vec3 c = stone*(.055+.16*light)+glow*(.035+.13*carried*carried+.10*cloud);
    c += glow*(fresnel*.62+bevel*.34*carried)+vec3(.78,.97,1.)*(edge*(.10+.55*carried)+glint*.9+cracks*.30);
    float grain = noise(vLocal*vec3(9.,21.,9.)+vFacet.z*19.), fine = noise(vLocal*vec3(27.,61.,27.));
    float rime = 1.-smoothstep(.04,.40,y+(grain-.5)*.34);
    c = mix(c,vec3(.50,.68,.76)*(.20+.52*light+.34*fine),rime*.90);
    float a = .40+.42*fresnel+.40*edge+.20*bevel+.26*cracks+.16*cloud+glint;
    return vec4(c,clamp(mix(a,.97,rime),0.,.98));
  }
  void main() {
    vec3 n = normalize(worldNormal);
    if (crystal > .5) {
      gl_FragColor = iceColor(n);
      ${output}
      return;
    }
    float facet = max(0.,dot(n,${up}));
    vec3 voxel = fract(floor(vLocal*vec3(23.,31.,27.))*vec3(.1031,.11369,.13787));
    voxel += dot(voxel,voxel.yzx+19.19);
    float grit = fract((voxel.x+voxel.y)*voxel.z);
    // Slowly drifting stones are seen close and long enough to show the cells above.
    if (worn > .5) grit = .6*noise(vLocal*9.)+.4*noise(vLocal*23.);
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
    p.xy += q * vec2(1.,.68) * (.24 + dust.w*.68) * length(modelViewMatrix[0].xyz);
    gl_Position = projectionMatrix * p;
  }
`;
const trailFragment = `
  uniform vec3 stone, glow;
  uniform float heat, debrisFade;
  varying vec2 q;
  varying float alpha, variation;
  float hash(vec2 p) {
    vec3 k = fract(vec3(p.xyx)*.1031);
    k += dot(k,k.yzx+33.33);
    return fract((k.x+k.y)*k.z);
  }
  float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p); f = f*f*(3.-2.*f);
    return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);
  }
  void main() {
    float r = dot(q,q);
    // Crossed sine waves here once drew the same dot lattice on every puff. Each puff now turns its own noise.
    float turn = variation*1.7;
    vec2 p = mat2(cos(turn),sin(turn),-sin(turn),cos(turn))*q*1.8 + vec2(variation*3.1,7.-variation*2.3);
    float roll = noise(p);
    float eddies = 1.5*(.64*roll+.36*noise(p.yx*2.3+roll*1.6+11.)-.5);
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

// Slab rings are [sites, radius, chance of keeping a site]; radii are fractions of the effect radius.
const tiers = {
  mobile: { cap: 24, sides: 4, damage: { limit: 232, floor: 6, cracks: 5, segments: 4, forks: 2,
    slabs: { pit: .15, rim: .48, merge: .030, rings: [[8,.205,.80], [10,.340,.76]] } } },
  desktop: { cap: 70, sides: 5, damage: { limit: 612, floor: 8, cracks: 10, segments: 5, forks: 5,
    slabs: { pit: .16, rim: .55, merge: .020, rings: [[11,.212,.80], [12,.312,.82], [13,.435,.70]] } } },
  cinematic: { cap: 140, sides: 6, damage: { limit: 867, floor: 10, cracks: 14, segments: 5, forks: 7,
    slabs: { pit: .16, rim: .58, merge: .016, rings: [[12,.208,.84], [14,.292,.86], [15,.388,.82], [16,.495,.68]] } } },
};

export function createDestruction(THREE, parent, { quality = 'desktop', seed = 1, maxActive = 4 } = {}) {
  const limit = qualityOf(quality);
  if (!Number.isInteger(maxActive) || maxActive < 1 || maxActive > 8) throw new RangeError('maxActive must be in [1, 8]');
  const { cap, sides, damage } = tiers[quality];
  const random = createRandom(seed ^ 0x4fdc913b);
  const ground = groundGeometry(THREE, random, damage);
  const variants = Array.from({ length: 3 }, (_, i) => rockGeometry(THREE, random, sides, i));
  const crystalRandom = createRandom(seed ^ 0x2f1b6e55);
  const crystals = variants.map(() => crystalGeometry(THREE, crystalRandom, sides));
  const trailCap = { mobile: 20, desktop: 62, cinematic: 118 }[quality];
  const trailQuad = new THREE.Float32BufferAttribute([-1,-1,0, 1,-1,0, -1,1,0, 1,1,0], 3);
  const slots = Array.from({ length: maxActive }, () => {
    const root = new THREE.Group();
    const uniforms = { stone: { value: new THREE.Color() }, glow: { value: new THREE.Color() },
      fade: { value: 0 }, debrisFade: { value: 0 }, heat: { value: 0 }, clock: { value: 0 },
      force: { value: 1 }, radius: { value: 1 }, lift: { value: 0 }, crystal: { value: 0 }, worn: { value: 0 },
      pit: { value: damage.slabs.pit }, rim: { value: damage.slabs.rim } };
    const plateMat = new THREE.ShaderMaterial({ uniforms, defines: quality === 'mobile' ? {} : { FINE_GRAVEL: 1 }, vertexShader: groundVertex, fragmentShader: groundFragment,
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
  let active = 0, plateDraws = 0, pieces = 0, driftPuffs = 0, calls = 0, disposed = false;
  function hideFrom(count) {
    for (let i = count; i < active; i++) slots[i].root.visible = false;
    active = count;
  }
  function clear() { hideFrom(0); plateDraws = pieces = driftPuffs = calls = 0; }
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
      plateDraws = pieces = driftPuffs = calls = 0;
      if (live.length) {
        parent.updateWorldMatrix(true, false);
        toLocal.copy(parent.matrixWorld).invert();
      }
      const debrisLimit = liveCount ? Math.min(cap, Math.floor(limit.debris / liveCount)) : 0;
      for (const { cue, params, age, index, residue } of live) {
        const { duration, radius, lift, force, pieces: wanted, bounce, color, crackColor, lastingDamage, impulse, heatLife, motion } = params;
        const shatter = motion === 'shatter', freeze = motion === 'freeze';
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
        plates.visible = shatter;
        plates.scale.setScalar(radius);
        plates.rotation.y = ((Math.imul(index+1, 0x7feb352d) ^ seed) >>> 0) / 4294967296 * TAU;
        uniforms.radius.value = radius;
        const progress = Math.min(1, age/duration), fade = retreat(progress);
        const flightAge = age + impulse * Math.exp(-age * 9);
        uniforms.clock.value = flightAge * Math.max(1, .64/duration);
        uniforms.fade.value = lastingDamage ? .80 + fade*.20 : fade;
        uniforms.debrisFade.value = shatter ? fade : 1;
        uniforms.crystal.value = Number(freeze);
        uniforms.worn.value = Number(motion === 'implode');
        slot.rockMat.depthWrite = !freeze;
        uniforms.heat.value = shatter ? fade * Math.exp(-age/heatLife) : .72;
        uniforms.lift.value = lift * force;
        uniforms.force.value = force;
        uniforms.stone.value.set(color);
        uniforms.glow.value.set(crackColor);
        for (const [k, mesh] of rocks.entries()) { mesh.count = 0; mesh.geometry = freeze ? crystals[k] : variants[k].geometry; }
        const total = residue || !fade ? 0 : Math.min(wanted, debrisLimit);
        const energy = Math.sqrt(force);
        let puffs = 0;
        plateDraws += Number(shatter);
        for (let i = 0; i < total && force > 0; i++) {
          const j = i*9, hero = i < 15 && i%7 === 0, medium = i%9 < 4;
          const born = i === 0 ? 0 : data[j+2]**2 * Math.min(hero ? .026 : .12, duration*.18);
          const t = flightAge-born;
          if (t < 0) continue;
          if (freeze) {
            // Clusters of three: one leader, two shorter crystals leaning away from its root.
            const lead = i-i%3, l = lead*9, member = i%3;
            const start = data[l+2]*.40+member*.07, grow = 1-(1-Math.min(1, Math.max(0, (progress-start)/(1-start))*2.5))**3;
            if (grow <= 0) continue;
            const bearing = lead/3*2.39996+data[l]*.61, side = data[j]*TAU;
            const tall = radius*(.19+.36*data[l+6]**1.4)*(member ? .40+.30*data[j+6] : 1);
            const wide = tall*(.105+.055*data[j+1])+radius*.009;
            const spread = member ? radius*.034+wide*1.5 : 0, r = radius*(.33+.60*data[l+3]);
            const lean = member ? .34+.30*data[j+7] : .10+.26*data[j+7], toward = member ? side : bearing;
            axis.set(Math.sin(toward), 0, -Math.cos(toward));
            rotation.setFromAxisAngle(axis, -lean);
            scale.set(wide*(.35+.65*grow), tall*grow, wide*(.35+.65*grow));
            offset.set(Math.cos(bearing)*r+Math.cos(side)*spread, -.045-wide*Math.sin(lean), Math.sin(bearing)*r+Math.sin(side)*spread);
            const mesh = rocks[i%variants.length];
            mesh.setMatrixAt(mesh.count++, transform.compose(offset, rotation, scale));
            if (puffs < trailCap && member === 0) {
              dust.setXYZW(puffs++, offset.x+wide*Math.cos(side)*1.5, .07, offset.z+wide*Math.sin(side)*1.5, .17*grow*(1-.45*progress));
            }
            continue;
          }
          if (!shatter) {
            const start = data[j+2]*.53, live = Math.max(0, (progress-start)/(1-start));
            const grow = Math.min(1, live*3.2);
            if (grow <= 0) continue;
            const angle = i*2.39996 + data[j]*.61 - 3.05*live**1.7;
            const r = radius*(.24+.87*data[j+3])*(1-.95*live)**2;
            // Swallowed: stones and their dust dwindle as they reach the centre instead of piling up in front of it.
            const s = Math.min(1, Math.max(0, (live-.38)/.40)), swallowed = 1-s*s*(3-2*s);
            if (swallowed < .02) continue;
            const width = radius*(.012+.057*data[j+1]**2)*(.25+.75*swallowed);
            const height = width*(.85+.53*data[j+5])*(1-.82*live**4);
            axis.set(Math.sin(angle), 0, -Math.cos(angle));
            rotation.setFromAxisAngle(axis, 2.5*live+data[j+7]*TAU);
            scale.set(width*grow,height,width*grow);
            const mesh = rocks[i%variants.length];
            offset.set(Math.cos(angle)*r, .035+width*.58+lift*live*(.21+data[j+5]*1.21), Math.sin(angle)*r);
            mesh.setMatrixAt(mesh.count++,transform.compose(offset,rotation,scale));
            if (puffs < trailCap && i%2 === 0) {
              const trailAngle=angle+.24, trailRadius=r+radius*.065;
              dust.setXYZW(puffs++, Math.cos(trailAngle)*trailRadius, offset.y*.79, Math.sin(trailAngle)*trailRadius, (.15+.24*grow)*swallowed);
            }
            continue;
          }
          const trapped = !hero && i%7 === 5;
          const size = radius * (hero ? .056+.038*data[j+3] : medium ? .018+.032*data[j+3]**1.5 : .005+.015*data[j+3]**2);
          const mass = (size/radius*18)**3;
          const velocity = energy*Math.sqrt(radius/5.6) * (hero ? 10.8+data[j+4]*3.5 : trapped ? 2.1+2.4*data[j+4]
            : (3.7+data[j+4]*8.3)/(1+.72*mass));
          const stop = 2*velocity/gravity*(1+bounce+bounce*bounce);
          const angle = hero ? 2.12+i/7*TAU/3 + (data[j]-.5)*.47 : TAU*data[j];
          const dx = Math.cos(angle), dz = Math.sin(angle);
          const flight = flightAt(t,velocity,bounce);
          const roll = Math.min(t,stop), drag = hero ? 1.85 : 2.63+data[j+1];
          const start = radius*(trapped ? .16+.16*data[j+5] : .025+.31*data[j+5]**1.6);
          const thrown = radius*(trapped ? .068+.19*data[j+8] : .45+data[j+8]*(hero ? .83 : 1.07))*energy;
          // Anything big enough to hide the contact point comes to rest far enough out to be seen past.
          const clearance = hero || medium ? .2*radius+5*size : 0;
          const reach = Math.max(thrown, (clearance-start)/-Math.expm1(-stop*drag));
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
      for (const geometry of crystals) geometry.dispose();
      slots.length = 0;
    },
    stats() { return { drawCalls: plateDraws + calls, triangles: plateDraws*plateTriangles + pieces*rockTriangles + driftPuffs*2,
      particles: pieces + driftPuffs, debris: pieces, lights: 0 }; },
  };
}
