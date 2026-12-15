import * as THREE from 'three';
import { grip, lathe, plate } from './geometry.mjs';
import parts from './radio-parts.mjs';

const tau = 2 * Math.PI;
const { degToRad } = THREE.MathUtils;

function group(parent, name, x = 0, y = 0, z = 0) {
  const object = new THREE.Group();
  object.name = name;
  object.position.set(x, y, z);
  parent.add(object);
  return object;
}

function mesh(parent, name, geometry, material) {
  const object = new THREE.Mesh(geometry, material);
  object.name = name;
  parent.add(object);
  return object;
}

function texture(width, height, draw, colorSpace = THREE.NoColorSpace) {
  const canvas = document.createElement('canvas');
  canvas.width = width;
  canvas.height = height;
  draw(canvas.getContext('2d'), width, height);
  const map = new THREE.CanvasTexture(canvas);
  map.colorSpace = colorSpace;
  map.anisotropy = 4;
  return map;
}

function finish(kind, repeats) {
  const map = texture(128, 128, (ctx, w, h) => {
    const data = ctx.createImageData(w, h);
    let state = 1981;
    const noise = () => {
      state ^= state << 13;
      state ^= state >>> 17;
      state ^= state << 5;
      return (state >>> 0) / 0xffffffff;
    };
    for (let y = 0, i = 0; y < h; y++) {
      const row = noise();
      for (let x = 0; x < w; x++, i += 4) {
        const warp = (1 + Math.cos(x * tau / 16)) * 0.5;
        const weft = (1 + Math.cos(y * tau / 16)) * 0.5;
        const vertical = ((x >> 4) + (y >> 4)) % 2 === 0;
        const weave = vertical ? 0.75 * warp + 0.23 * weft : 0.75 * weft + 0.23 * warp;
        const v = kind === 'woven' ? 45 + 186 * weave : 119 + 30 * noise() + (kind === 'brush' ? 70 * row : 0);
        data.data[i] = data.data[i + 1] = data.data[i + 2] = v;
        data.data[i + 3] = 255;
      }
    }
    ctx.putImageData(data, 0, 0);
  });
  map.wrapS = map.wrapT = THREE.RepeatWrapping;
  map.repeat.set(...repeats);
  return map;
}

function materials() {
  const pbr = (color, roughness, metalness = 0, extra = {}) =>
    new THREE.MeshStandardMaterial({ color, roughness, metalness, ...extra });
  const brush = finish('brush', [3, 7]);
  const woven = finish('woven', [14, 9]);
  const grain = finish('grain', [1, 1]);
  const enamel = new THREE.MeshPhysicalMaterial({
    color: 0x1b5149, roughness: 0.37, specularIntensity: 0.18,
    clearcoat: 0.12, clearcoatRoughness: 0.27, bumpMap: grain, bumpScale: 0.023,
  });
  return {
    enamel, darkEnamel: pbr(0x132b26, 0.37, 0.05), accent: pbr(0x295951, 0.31, 0.10),
    edge: pbr(0x0c1512, 0.52), liner: pbr(0x101819, 0.79),
    champagne: pbr(0x938366, 0.46, 0.72, { bumpMap: brush, bumpScale: 0.026 }),
    brass: pbr(0x7d673a, 0.37, 0.74), agedBrass: pbr(0x4c3d29, 0.56, 0.62),
    cloth: pbr(0x161c1b, 0.94, 0, { bumpMap: woven, bumpScale: 0.16 }),
    scale: pbr(0x26251a, 0.84), pointer: pbr(0xc4552a, 0.45, 0.19),
    glass: new THREE.MeshPhysicalMaterial({
      color: 0x514330, roughness: 0.22, opacity: 0.15,
      transparent: true, depthWrite: false, clearcoat: 0.38, clearcoatRoughness: 0.23,
    }),
    collar: pbr(0x302e27, 0.37, 0.66), crown: pbr(0x1d372c, 0.41, 0.09),
    flute: pbr(0x244236, 0.44, 0.10), crownFace: pbr(0x20382d, 0.43, 0.10, { bumpMap: grain, bumpScale: 0.035 }),
    rear: pbr(0x244d43, 0.48, 0.10), fastener: pbr(0xa59e8c, 0.37, 0.81),
    rubber: pbr(0x182120, 0.79),
  };
}

// These profile loops are clockwise in XY. Stations run around the solid's
// section from rear to front; contracting into an opening reverses the face.
function section(points, inset) {
  if (!inset) return points;
  const xs = points.map(p => p[0]), ys = points.map(p => p[1]);
  const l = Math.min(...xs), r = Math.max(...xs), b = Math.min(...ys), t = Math.max(...ys);
  return points.map(([x, y]) => [x + inset * (1 - 2 * (x - l) / (r - l)), y + inset * (1 - 2 * (y - b) / (t - b))]);
}

function skin(rings) {
  const size = rings[0][0].length;
  const position = new Float32Array(3 * rings.length * size);
  const uv = new Float32Array(2 * rings.length * size), index = [];
  let v = 0;
  for (let k = 0; k < rings.length; k++) {
    const [points, z] = rings[k];
    for (let i = 0; i < size; i++, v++) {
      position[3 * v] = points[i][0];
      position[3 * v + 1] = points[i][1];
      position[3 * v + 2] = z;
      uv[2 * v] = i / size;
      uv[2 * v + 1] = z / 35;
      if (k === rings.length - 1) continue;
      const j = k * size + (i + 1) % size;
      index.push(v, v + size, j, j, v + size, j + size);
    }
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(position, 3));
  geometry.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  geometry.setIndex(index);
  geometry.computeVertexNormals();
  return geometry;
}

function belt(points, stations) {
  return skin(stations.map(([z, inset]) => [section(points, inset), z]));
}

function face(points, z, holes = [], back = false) {
  const vec = loop => loop.map(([x, y]) => new THREE.Vector2(x, y));
  const shape = new THREE.Shape(vec(points));
  shape.holes = holes.map(loop => new THREE.Path(vec(loop)));
  const geometry = new THREE.ShapeGeometry(shape);
  if (back) {
    const indices = geometry.index.array;
    for (let i = 0; i < indices.length; i += 3) [indices[i + 1], indices[i + 2]] = [indices[i + 2], indices[i + 1]];
    const normals = geometry.attributes.normal;
    for (let i = 0; i < normals.count; i++) normals.setZ(i, -1);
  }
  return geometry.translate(0, 0, z);
}

function closedSkin(parent, name, rings, material) {
  const item = group(parent, name);
  const [back, backZ] = rings[0];
  const [front, frontZ] = rings.at(-1);
  mesh(item, 'Rolled edge', skin(rings), material);
  mesh(item, 'Face', projector(face(front, frontZ), 35, 35), material);
  mesh(item, 'Return', projector(face(back, backZ, [], true), 35, 35), material);
  return item;
}

function solid(parent, name, points, stations, material) {
  return closedSkin(parent, name, stations.map(([z, inset]) => [section(points, inset), z]), material);
}

function projector(geometry, width, height, cx = 0, cy = 0) {
  const p = geometry.attributes.position;
  const uv = new Float32Array(2 * p.count);
  for (let i = 0; i < p.count; i++) {
    uv[2 * i] = (p.getX(i) - cx) / width + 0.5;
    uv[2 * i + 1] = (p.getY(i) - cy) / height + 0.5;
  }
  geometry.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  return geometry;
}

function turned(parent, name, profile, material, x, y, z) {
  const item = mesh(parent, name, lathe(profile), material);
  item.rotation.x = Math.PI / 2;
  item.position.set(x, y, z);
  return item;
}

function ink(parent, name, size, position, resolution, draw) {
  const map = texture(...resolution, draw, THREE.SRGBColorSpace);
  const item = mesh(parent, name, new THREE.PlaneGeometry(...size), new THREE.MeshStandardMaterial({
    map, transparent: true, alphaTest: 0.04, depthWrite: false, roughness: 0.8,
  }));
  item.position.set(...position);
  return item;
}

function lettering(ctx, label, tracking, cx, y) {
  const widths = Array.from(label, char => ctx.measureText(char).width);
  let x = cx - (widths.reduce((sum, width) => sum + width, 0) + (label.length - 1) * tracking) / 2;
  for (let i = 0; i < label.length; i++) {
    ctx.fillText(label[i], x, y);
    x += widths[i] + tracking;
  }
}

function cabinet(root, m) {
  const { shell, returns, liner, brow, foot } = parts.cabinet;
  const [left, right] = returns.lateral;
  const datum = parts.scaleReference.units;
  const bottom = Math.min(...shell.points.map(([, y]) => y));
  const top = Math.max(...shell.points.map(([, y]) => y));
  const flare = (inset, spread, crown = 0) => section(shell.points, inset).map(([x, y]) => [
    x + spread * THREE.MathUtils.lerp(-left, right, 0.5 + x / datum),
    y + crown * ((y - bottom) / (top - bottom)) ** 4,
  ]);
  const aft = -returns.aft;
  // The shell swells behind the nominal mold datum, then rolls down into
  // the face seat. Return the inner stations behind the woven backing.
  const stations = [
    [aft - 13.79, 0.92, 1], [aft - 13.45, 0.43, 1], [aft - 12.55, 0, 1, 0.12],
    [aft - 6.0, 0, 0.97, 0.54], [1.6, 0, 0.86, 1], [8.3, 0, 0.74, 0.71],
    [12.9, 0, 0.55, 0.41], [14.9, 0.26, 0.51, 0.15], [16.0, 0.63, 0.47],
    [17.12, 0.87, 0.44], [17.85, 1.16, 0.38], [18.12, 1.53, 0.30],
    [18.0, 2.3, 0.24], [17.16, 3.8, 0.22],
  ];
  closedSkin(root, 'Enamel cabinet', stations.map(([z, inset, spread, crown = 0]) =>
    [flare(inset, spread, crown * returns.crown), z]), m.enamel);
  const rearOutline = flare(0, 1);
  solid(root, 'Rear gasket seam', rearOutline, [[aft - 14.66, 0.85], [aft - 14.27, 0.79], [aft - 13.75, 0.93]], m.edge);
  const rear = group(root, 'Inferred rear assembly', 0, 0, aft);
  rear.rotation.y = Math.PI;
  const rearZ = shell.depth / 2;
  const backOutline = rearOutline.map(([x, y]) => [-x, y]).reverse();
  solid(rear, 'Rolled rear cover', backOutline,
    [[14.56, 0.72], [15.1, 0.46], [16.72, 0.67], [17.68, 1.54], [rearZ, 2.82], [rearZ + 0.03, 4.35], [16.98, 6.15]],
    m.enamel);
  rearHardware(rear, m);
  for (const x of [-49.5, 49.5]) {
    const shoe = group(root, x < 0 ? 'Left rubber shoe' : 'Right rubber shoe', x, bottom + 0.85, -0.9);
    shoe.rotation.x = Math.PI / 2;
    solid(shoe, 'Molded pad', foot.points, [[0, 0.72], [0.37, 0], [foot.depth - 0.35, 0], [foot.depth, 0.62]], m.rubber);
  }
  const front = group(root, 'Front fascia assembly');
  const lipEnd = 17.25 + liner.depth;
  mesh(front, 'Sea-green edge band', belt(liner.points, [[17.12, 0.04], [17.64, -0.14], [18.11, 0.02], [18.31, 0.43]]),
    m.accent);
  mesh(front, 'Recessed dark grille lip', belt(liner.points,
    [[17.64, 0.29], [18.26, 0.04], [18.73, 0.18], [lipEnd, 0.57], [lipEnd + 0.04, 1.02], [18.73, 1.65], [17.29, 2.09]]),
    m.edge);
  const signZ = 17.39 + brow.depth;
  solid(front, 'Crowned upper fascia', brow.points,
    [[17.04, 0.62], [17.46, 0.14], [18.06, 0.18], [signZ, 0.76]], m.darkEnamel);
  ink(front, 'Seaward enamel inlay', [104, 3.68], [0, 39.16, signZ + 0.014], [1024, 72], (ctx, w, h) => {
    ctx.strokeStyle = '#506b5e';
    ctx.lineWidth = 1.8;
    ctx.beginPath();
    ctx.moveTo(86, h * 0.52); ctx.lineTo(265, h * 0.52);
    ctx.moveTo(w - 265, h * 0.52); ctx.lineTo(w - 86, h * 0.52);
    ctx.stroke();
    ctx.fillStyle = '#929780';
    ctx.font = '600 36px Georgia, serif';
    lettering(ctx, 'SEAWARD', 19, w / 2, 49);
  });
  return front;
}

function screw(parent, m, x, y, z, angle) {
  const head = group(parent, 'Slotted cover screw', x, y, z);
  head.rotation.z = angle;
  const seat = new THREE.CylinderGeometry(1.28, 1.14, 0.21, 24).rotateX(Math.PI / 2);
  mesh(head, 'Machined head', seat, m.agedBrass);
  // Two sectors leave a real recessed screwdriver slot across the head.
  for (const sign of [-1, 1]) {
    const profile = [];
    for (let i = 0; i <= 16; i++) {
      const alpha = 0.16 + (Math.PI - 0.32) * i / 16;
      profile.push([sign * 1.18 * Math.cos(alpha), sign * 1.18 * Math.sin(alpha)]);
    }
    mesh(head, 'Screw crown cheek', plate({ points: profile, holes: [], depth: 0.17 }), m.fastener).position.z = 0.085;
  }
}

function rearHardware(rear, m) {
  const { backDoor, vents, socket } = parts.cabinet;
  const surroundings = group(rear, 'Rear ventilation and service');
  solid(surroundings, 'Recessed vent shelf', vents.points, [[16.94, 0.02], [17.12, 0.21]], m.liner);
  const ventZ = 17.83;
  mesh(surroundings, 'Open rear louvre bank', plate(vents), m.rear).position.z = ventZ - vents.depth;
  mesh(surroundings, 'Rolled vent perimeter', belt(vents.points,
    [[17.09, -0.25], [17.56, -0.22], [17.83, -0.04], [17.91, 0.39], [17.83, 0.64]]), m.rear);
  solid(surroundings, 'Battery door recessed seat', backDoor.points, [[16.95, -0.69], [17.48, -0.61]], m.edge);
  solid(surroundings, 'Removable battery door', backDoor.points,
    [[17.37, 0.77], [17.64, 0.29], [18.04, 0.16], [17.37 + backDoor.depth, 0.73]], m.rear);
  for (const [x, y, a] of [[-46.4, -31.9, 0.83], [46.4, -31.9, -0.54], [-61.4, 32.2, 0.12], [61.4, 32.2, 1.02]]) {
    screw(surroundings, m, x, y, y < 0 ? 18.45 : 17.03, a);
  }
  const latch = group(surroundings, 'Battery door release', 0, -30.7, 18.48);
  mesh(latch, 'Black latch guide', new THREE.BoxGeometry(17, 2.4, 0.44), m.edge);
  mesh(latch, 'Ribbed latch slider', new THREE.BoxGeometry(10.4, 1.8, 0.48), m.darkEnamel).position.set(-1.45, 0, 0.34);
  const ribs = new THREE.InstancedMesh(new THREE.BoxGeometry(0.3, 1.36, 0.24), m.accent, 5);
  ribs.name = 'Five raised latch ridges';
  const matrix = new THREE.Matrix4();
  for (let i = 0; i < ribs.count; i++) ribs.setMatrixAt(i, matrix.makeTranslation(-4.55 + i * 1.55, 0, 0.65));
  latch.add(ribs);
  const jack = group(surroundings, 'Recessed earphone socket', 59.1, -15.4, 17.0);
  mesh(jack, 'Inset socket cup', new THREE.CylinderGeometry(4.45, 4.25, 0.58, 48).rotateX(Math.PI / 2), m.liner);
  turned(jack, 'Turned nickel jack surround', socket, m.fastener, 0, 0, 0.25);
  ink(surroundings, 'Battery door name and instructions', [62, 18], [0, -17.15, 18.49], [728, 212], (ctx, w) => {
    ctx.fillStyle = '#dacdb0';
    ctx.font = '600 43px Georgia, serif';
    lettering(ctx, 'SEAWARD  P-56', 6, w / 2, 74);
    ctx.font = '21px sans-serif';
    lettering(ctx, 'POCKET SIX  /  TRANSISTOR RECEIVER', 1.4, w / 2, 112);
    ctx.fillStyle = '#bcac84';
    ctx.font = '18px sans-serif';
    lettering(ctx, 'SLIDE TO OPEN   →', 2.4, w / 2, 181);
  });
}

// Each staggered tile has a circular mouth, bevel and cylindrical throat.
// The coplanar field needs just one indexed mesh, not a hole triangulation of
// the whole sheet or a mesh per aperture. Half tiles close alternating ends.
const tileLoop = [[1, 1 / 3], [1, 1], [1 / 3, 1], [-1 / 3, 1], [-1, 1], [-1, 1 / 3],
  [-1, -1 / 3], [-1, -1], [-1 / 3, -1], [1 / 3, -1], [1, -1], [1, -1 / 3]];
const boreLoop = tileLoop.map((_, i) => {
  const a = tau * (i + 0.5) / tileLoop.length;
  return [Math.cos(a), Math.sin(a)];
});

function inProfile(points, x, y, margin = 0) {
  return points.every(([ax, ay], i) => {
    const [bx, by] = points[(i + 1) % points.length];
    const dx = bx - ax, dy = by - ay;
    return dx * (y - ay) - dy * (x - ax) <= margin * Math.hypot(dx, dy);
  });
}

function perforations(spec, dial, tuner) {
  const [columns, rows] = spec.counts, [px, py] = spec.pitch;
  const x0 = -columns * px / 2, y0 = spec.bottom;
  const [mouth, throat] = spec.boreRadii;
  const z = spec.faceZ, back = z - spec.edge.depth;
  const subdivisions = columns * 2;
  const dc = dial.center, tc = tuner.center;
  const dialCut = section(dial.bezel.points, 1.1);
  const insideDial = (x, y, margin = 0) => inProfile(dialCut, x - dc[0], y - dc[1], margin);
  const insideTuner = (x, y, margin = 0) => (x - tc[0]) ** 2 + (y - tc[1]) ** 2 <= (tuner.openingRadius + margin) ** 2;
  // Whole tiles are cut wherever they would touch the sunken scale plate or
  // the collar pilot; the bezel and collar flange seat over the stepped edge.
  const plateCut = section(dial.opening.points, -dial.cutawayClearance)
    .map(([x, y]) => [x + dc[0], y + dc[1]]);
  const cutaway = (l, b, r, t) =>
    Math.hypot(Math.max(l - tc[0], 0, tc[0] - r), Math.max(b - tc[1], 0, tc[1] - t)) < tuner.cutawayRadius ||
    [[l, b], [l, t], [r, t], [r, b]].some(([x, y]) => inProfile(plateCut, x, y)) ||
    plateCut.some(([x, y]) => x > l && x < r && y > b && y < t);
  const removed = new Uint8Array(rows * subdivisions);
  const tiles = [];
  for (let row = 0; row < rows; row++) {
    const b = y0 + row * py, t = y0 + (row + 1) * py;
    for (let a = 0; a < subdivisions;) {
      const end = Math.min(subdivisions, a + (a === 0 && row % 2 ? 1 : 2));
      const l = x0 + a * px / 2, r = x0 + end * px / 2;
      if (cutaway(l, b, r, t)) {
        removed.fill(1, row * subdivisions + a, row * subdivisions + end);
      } else {
        const cx = (l + r) / 2, cy = (b + t) / 2;
        const open = end - a === 2 && !insideDial(cx, cy, mouth) && !insideTuner(cx, cy, mouth);
        tiles.push({ l, r, b, t, cx, cy, open });
      }
      a = end;
    }
  }

  const walls = [];
  for (let j = 0; j < rows; j++) for (let i = 0; i < subdivisions; i++) {
    const k = j * subdivisions + i;
    if (!removed[k]) continue;
    const l = x0 + i * px / 2, r = x0 + (i + 1) * px / 2;
    const b = y0 + j * py, t = y0 + (j + 1) * py;
    if (i && !removed[k - 1]) walls.push([l, b, l, t, 1, 0]);
    if (i + 1 < subdivisions && !removed[k + 1]) walls.push([r, t, r, b, -1, 0]);
    if (j && !removed[k - subdivisions]) walls.push([r, b, l, b, 0, 1]);
    if (j + 1 < rows && !removed[k + subdivisions]) walls.push([l, t, r, t, 0, -1]);
  }

  const n = tileLoop.length;
  const opens = tiles.reduce((sum, tile) => sum + Number(tile.open), 0);
  const verts = opens * n * 6 + (tiles.length - opens) * 8 + walls.length * 4;
  const position = new Float32Array(verts * 3);
  const normal = new Float32Array(verts * 3);
  const color = new Uint8Array(verts * 3);
  const index = new Uint32Array(opens * n * 24 + (tiles.length - opens) * 12 + walls.length * 6);
  let vi = 0, ii = 0;
  const vertex = (x, y, h, nx, ny, nz, finish = 255) => {
    const i = 3 * vi++;
    position[i] = x; position[i + 1] = y; position[i + 2] = h;
    normal[i] = nx; normal[i + 1] = ny; normal[i + 2] = nz;
    color[i] = color[i + 1] = color[i + 2] = finish;
  };
  const quad = (a, b, c, d) => {
    index[ii++] = a; index[ii++] = b; index[ii++] = c;
    index[ii++] = a; index[ii++] = c; index[ii++] = d;
  };
  const stitch = (a, b) => {
    for (let i = 0; i < n; i++) {
      const j = (i + 1) % n;
      quad(a + i, a + j, b + j, b + i);
    }
  };
  for (const { l, r, b, t, cx, cy, open } of tiles) {
    if (!open) {
      const v = vi;
      for (const [h, sign] of [[z, 1], [back, -1]]) {
        vertex(l, b, h, 0, 0, sign); vertex(r, b, h, 0, 0, sign);
        vertex(r, t, h, 0, 0, sign); vertex(l, t, h, 0, 0, sign);
      }
      quad(v, v + 1, v + 2, v + 3);
      quad(v + 7, v + 6, v + 5, v + 4);
      continue;
    }
    const v = vi;
    for (const [u, w] of tileLoop) vertex(cx + u * (r - l) / 2, cy + w * (t - b) / 2, z, 0, 0, 1);
    // The warm face is plated; the inside of the punch is darker, not a
    // dot on the face or an emissive fake shadow.
    for (const [u, w] of boreLoop) vertex(cx + u * mouth, cy + w * mouth, z, 0, 0, 1, 221);
    for (const [u, w] of boreLoop) vertex(cx + u * throat, cy + w * throat, z - spec.punchBevel, -u, -w, 0, 67);
    for (const [u, w] of boreLoop) vertex(cx + u * throat, cy + w * throat, back, -u, -w, 0, 57);
    for (const [u, w] of boreLoop) vertex(cx + u * throat, cy + w * throat, back, 0, 0, -1);
    for (const [u, w] of tileLoop) vertex(cx + u * (r - l) / 2, cy + w * (t - b) / 2, back, 0, 0, -1);
    stitch(v, v + n);
    stitch(v + n, v + 2 * n);
    stitch(v + 2 * n, v + 3 * n);
    stitch(v + 4 * n, v + 5 * n);
  }
  for (const [ax, ay, bx, by, nx, ny] of walls) {
    const v = vi;
    vertex(ax, ay, back, nx, ny, 0); vertex(bx, by, back, nx, ny, 0);
    vertex(bx, by, z, nx, ny, 0); vertex(ax, ay, z, nx, ny, 0);
    quad(v, v + 1, v + 2, v + 3);
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(position, 3));
  geometry.setAttribute('normal', new THREE.BufferAttribute(normal, 3));
  geometry.setAttribute('color', new THREE.BufferAttribute(color, 3, true));
  geometry.setIndex(new THREE.BufferAttribute(index, 1));
  return { geometry, opens };
}

function grille(parent, m) {
  const { grille: spec, dial, tuner } = parts;
  const assembly = group(parent, 'Perforated speaker assembly');
  const { edge, counts, pitch, bottom, faceZ } = spec;
  const half = counts[0] * pitch[0] / 2, top = bottom + counts[1] * pitch[1];
  const field = [[-half, bottom], [half, bottom], [half, top], [-half, top]];
  const back = faceZ - edge.depth;
  const uv = geometry => projector(geometry, 134, 78, 0, -4);
  const axleOpening = Array.from({ length: 48 }, (_, i) => {
    const a = -i * tau / 48;
    return [tuner.center[0] + spec.axleOpening * Math.cos(a), tuner.center[1] + spec.axleOpening * Math.sin(a)];
  });
  mesh(assembly, 'Recessed dark woven backing', uv(face(section(edge.points, 0.55), spec.backingZ, [axleOpening])),
    m.cloth);
  const { geometry, opens } = perforations(spec, dial, tuner);
  const finish = m.champagne.clone();
  finish.vertexColors = true;
  const screen = mesh(assembly, 'Champagne sheet with round through-bores', uv(geometry), finish);
  screen.userData.apertures = opens;
  mesh(assembly, 'Grille front perimeter', uv(face(section(edge.points, 0.25), faceZ, [field])), m.champagne);
  mesh(assembly, 'Grille return perimeter', uv(face(section(edge.points, 0.32), back, [field], true)), m.champagne);
  mesh(assembly, 'Rolled champagne sheet edge', uv(belt(edge.points,
    [[back, 0.32], [back + 0.09, 0.03], [back + 0.21, 0], [faceZ - 0.08, 0.08], [faceZ, 0.25]])), m.champagne);
}

function paintScale(ctx, width, height, travel, pivotY) {
  ctx.translate(width / 2, height / 2);
  ctx.scale(width / 35.0, -height / 24.3);
  const [start, end] = travel;
  const outerTick = 15.25;
  ctx.strokeStyle = '#92733b';
  ctx.lineWidth = 0.16;
  ctx.beginPath();
  ctx.arc(0, pivotY, outerTick, Math.PI / 2 - end, Math.PI / 2 - start);
  ctx.stroke();
  for (let i = 0; i <= 24; i++) {
    const a = start + (end - start) * i / 24;
    const x = Math.sin(a), y = Math.cos(a);
    const major = i % 6 === 0;
    const inner = major ? 13.5 : i % 3 === 0 ? 14.05 : 14.55;
    ctx.strokeStyle = major ? '#d8b670' : '#af9054';
    ctx.lineWidth = major ? 0.32 : 0.17;
    ctx.beginPath();
    ctx.moveTo(inner * x, pivotY + inner * y);
    ctx.lineTo(outerTick * x, pivotY + outerTick * y);
    ctx.stroke();
  }
  ctx.scale(1, -1);
  ctx.fillStyle = '#d8b872';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.font = 'bold 2.95px Georgia, serif';
  ['5.5', '7', '9', '12', '16'].forEach((label, i) => {
    const a = start + (end - start) * i / 4;
    ctx.fillText(label, 17.68 * Math.sin(a), -pivotY - 17.68 * Math.cos(a));
  });
  ctx.font = '600 1.4px sans-serif';
  ctx.fillText('kHz ×100', 0, 0.9);

  // Original escutcheon printed on the scale, not on the glazing.
  ctx.fillStyle = '#a68549';
  ctx.beginPath();
  ctx.moveTo(-4.7, 10.5);
  ctx.lineTo(-4.1, 6.8);
  ctx.quadraticCurveTo(-3.7, 4.7, 0, 4.7);
  ctx.quadraticCurveTo(3.7, 4.7, 4.1, 6.8);
  ctx.lineTo(4.7, 10.5);
  ctx.closePath();
  ctx.fill();
  ctx.fillStyle = '#332718';
  ctx.font = 'bold 2.15px Georgia, serif';
  ctx.fillText('P-56', 0, 9.5);
}

function dial(parent, m, travel) {
  const spec = parts.dial;
  const item = group(parent, 'Recessed analog dial', ...spec.center);
  const { bezel, opening, printZ, glassZ } = spec;
  const z0 = 19.18, z1 = z0 + bezel.depth;
  // The return's roll is trimmed where it seats on the grille face, so the
  // visible flank is unchanged; the reveal and plate sit in the sheet cutaway.
  const seat = parts.grille.faceZ, foot = 0.22 * (z0 + 0.43 - seat) / 0.43;
  mesh(item, 'Oxidized brass bezel return', skin([
    [section(bezel.points, foot), seat], [bezel.points, z0 + 0.43], [section(bezel.points, 0.17), z1 - 0.44],
  ]), m.agedBrass);
  mesh(item, 'Burnished brass bezel rim', skin([
    [section(bezel.points, 0.17), z1 - 0.44], [section(bezel.points, 0.55), z1 - 0.12],
    [section(bezel.points, 0.98), z1], [section(opening.points, -0.45), z1], [opening.points, z1 - 0.26],
  ]), m.brass);
  mesh(item, 'Recessed bezel reveal', skin([
    [opening.points, z1 - 0.26], [section(opening.points, 0.24), glassZ + 0.03], [section(opening.points, 0.53), z0],
  ]), m.agedBrass);
  mesh(item, 'Enamel scale plate', plate({ ...opening, depth: 0.32 }), m.scale).position.z = printZ - 0.328;
  const pointerY = -7.6;
  // Ink is opaque on the scale plate at this depth, before the transparent glass.
  const print = ink(item, 'Individually placed dial scale and numerals', [35.0, 24.3], [0, 0, printZ], [896, 622],
    (ctx, w, h) => paintScale(ctx, w, h, travel, pointerY));
  print.material.transparent = false;
  print.material.depthWrite = true;
  const pointer = group(item, 'Dial-pointer-pivot', 0, pointerY, 19.79);
  const axle = new THREE.CylinderGeometry(0.79, 0.79, 0.49, 32).rotateX(Math.PI / 2);
  mesh(item, 'Pointer bearing set into scale plate', axle, m.collar).position.set(0, pointerY, 19.58);
  mesh(pointer, 'Tapered gold traveling needle', plate({
    points: [[-0.61, -0.7], [-0.44, 11.9], [0, 15.27], [0.44, 11.9], [0.61, -0.7]], depth: 0.16, holes: [],
  }), m.pointer);
  mesh(pointer, 'Needle axle cap', new THREE.CylinderGeometry(1.23, 1.36, 0.19, 32).rotateX(Math.PI / 2),
    m.brass).position.z = 0.13;
  const glass = solid(item, 'Recessed smoked glass', opening.points,
    [[glassZ, 0.66], [glassZ + 0.19, 0.54], [glassZ + opening.depth - 0.09, 0.64], [glassZ + opening.depth, 0.94]], m.glass);
  glass.traverse(child => { if (child.isMesh) child.renderOrder = 2; });
  return pointer;
}

function tuner(parent, m) {
  const spec = parts.tuner;
  const housing = group(parent, 'Concentric tuning assembly', ...spec.center);
  turned(housing, 'Fixed stepped annular collar', spec.collar, m.collar, 0, 0, spec.collarZ);
  const axleBase = 17.12, axleTip = 20.84;
  const axle = new THREE.CylinderGeometry(spec.axleRadius, spec.axleRadius, axleTip - axleBase, 48).rotateX(Math.PI / 2);
  mesh(housing, 'Fixed tuner axle seated in cabinet', axle, m.fastener).position.z = (axleBase + axleTip) / 2;
  const turn = group(housing, spec.flutes.parent, 0, 0, spec.turnZ);
  turned(turn, 'Hollow concentric moving spindle', spec.stem, m.collar, 0, 0, 0);

  const count = spec.flutes.count, phase = degToRad(spec.flutes.placement.startAngleDeg);
  const pitch = spec.flutes.placement.radius / 2;
  // The valleys are a contiguous crown surface; the set-in flute inserts
  // share its pitch and phase rather than acting as a ring of separate teeth.
  const profile = (r, amplitude) => Array.from({ length: 8 * count }, (_, i) => {
    const theta = phase - tau * i / (8 * count);
    const radius = r + amplitude * Math.cos(count * (theta - phase));
    return [radius * Math.cos(theta), radius * Math.sin(theta)];
  });
  const frontZ = spec.crownDepth;
  const rings = [
    [profile(13.13, 0.10), 0], [profile(pitch - 0.47, 0.23), 0.58], [profile(pitch - 0.2, 0.14), 1.44],
    [profile(pitch - 0.2, 0.14), 3.64], [profile(pitch - 0.43, 0.25), frontZ - 0.35],
    [profile(13.35, 0.13), frontZ], [profile(12.67, 0.036), frontZ - 0.045],
  ];
  const dish = [rings.at(-1), ...spec.faceRoll.map(([radius, recess]) => [profile(radius, 0), frontZ - recess])];
  mesh(turn, 'Scalloped tuner wall and face roll', skin(rings), m.crown);
  mesh(turn, 'Dished tuner face surround', projector(skin(dish), 28, 28), m.crownFace);
  const [center, centerZ] = dish.at(-1);
  mesh(turn, 'Tuner crown face', projector(face(center, centerZ), 28, 28), m.crownFace);
  const spindleBore = Math.min(...spec.stem.points.map(([r]) => r));
  const pilot = Array.from({ length: spec.stem.segments }, (_, i) => {
    const a = i * tau / spec.stem.segments;
    return [spindleBore * Math.cos(a), spindleBore * Math.sin(a)];
  });
  mesh(turn, 'Tuner skirt underside with axle clearance', face(rings[0][0], 0, [pilot], true), m.crown);
  const flutes = grip(spec.flutes, m.flute);
  flutes.rotation.x = Math.PI / 2;
  flutes.position.z = 2.54;
  turn.add(flutes);
  const index = mesh(turn, 'Warm molded tuning index', new THREE.BoxGeometry(0.45, 0.94, 0.2), m.pointer);
  index.position.set(0, 12.7, frontZ - 0.08);
  index.rotation.x = 0.18;
  return turn;
}

export function createRadioModel() {
  const root = new THREE.Group();
  root.name = 'Seaward P-56 pocket radio';
  const m = materials();
  const front = cabinet(root, m);
  grille(front, m);
  const travel = parts.tuner.travel.map(degToRad);
  const pointer = dial(front, m, travel);
  const knob = tuner(front, m);
  root.userData.scaleReference = parts.scaleReference;
  root.userData.setDetail = t => {
    if (!Number.isFinite(t) || t < 0 || t > 1) throw new RangeError('Detail position must be finite and in 0..1');
    knob.rotation.z = pointer.rotation.z = -THREE.MathUtils.lerp(travel[0], travel[1], t);
  };
  root.userData.setDetail(0);
  return root;
}
