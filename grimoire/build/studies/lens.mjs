import * as THREE from 'three';
import { grip, lathe, plate } from './geometry.mjs';
import parts from './lens-parts.mjs';

const TAU = 2 * Math.PI;
const TO_Z = Math.PI / 2;
const { degToRad, smoothstep } = THREE.MathUtils;
const { profiles, repeats } = parts;
const polar = (r, a) => [r * Math.cos(a), r * Math.sin(a)];
const line = (shape, points) => points.forEach(([x, y], i) => i ? shape.lineTo(x, y) : shape.moveTo(x, y));

function attach(parent, part, name) {
  part.name = name;
  parent.add(part);
  return part;
}

function mesh(parent, name, geometry, material, x = 0, y = 0, z = 0) {
  const part = attach(parent, new THREE.Mesh(geometry, material), name);
  part.position.set(x, y, z);
  return part;
}

function group(parent, name, z = 0) {
  const part = attach(parent, new THREE.Group(), name);
  part.position.z = z;
  return part;
}

function turned(parent, name, material, section, segments = 96) {
  const profile = Array.isArray(section) ? { points: section, segments } : section;
  const part = mesh(parent, name, lathe(profile), material);
  part.rotation.x = TO_Z;
  return part;
}

// Sweep only the stock left after a notch was cut, then close both reveal walls.
function sector(parent, name, material, section, start, span, segments = 128) {
  const points = Array.isArray(section) ? section : section.points;
  const outline = points.map(([r, z]) => new THREE.Vector2(r, z));
  const curve = new THREE.LatheGeometry(outline, Math.ceil(segments * span / TAU), start + TO_Z, span);
  const part = group(parent, name);
  mesh(part, `${name}-sweep`, curve, material).rotation.x = TO_Z;
  for (const [a, sign, side] of [[start, 1, 'entry'], [start + span, -1, 'exit']]) {
    const shape = new THREE.Shape();
    line(shape, points.map(([r, z]) => [r, sign * z]));
    const [x, y] = polar(1, a);
    const basis = new THREE.Matrix4().makeBasis(
      new THREE.Vector3(x, y, 0), new THREE.Vector3(0, 0, sign), new THREE.Vector3(sign * y, -sign * x, 0),
    );
    mesh(part, `${name}-${side}-wall`, new THREE.ShapeGeometry(shape).applyMatrix4(basis), material);
  }
  return part;
}

function canvasTexture(w, h, draw, color = true) {
  const canvas = document.createElement('canvas');
  canvas.width = w;
  canvas.height = h;
  draw(canvas.getContext('2d'));
  const texture = new THREE.CanvasTexture(canvas);
  if (color) texture.colorSpace = THREE.SRGBColorSpace;
  texture.anisotropy = 4;
  return texture;
}

function materials() {
  // Linear, seeded micrograin. It modulates material response, not albedo or illumination.
  const grain = canvasTexture(256, 256, ctx => {
    let seed = 0x4371cafe;
    const image = ctx.createImageData(256, 256);
    for (let i = 0; i < image.data.length; i += 4) {
      seed ^= seed << 13; seed ^= seed >>> 17; seed ^= seed << 5;
      const value = 187 + (seed & 63);
      image.data.fill(value, i, i + 3);
      image.data[i + 3] = 255;
    }
    ctx.putImageData(image, 0, 0);
  }, false);
  grain.wrapS = THREE.RepeatWrapping;
  grain.wrapT = THREE.RepeatWrapping;
  grain.repeat.set(3, 2);
  const finish = (name, color, roughness, metalness, bumpScale = 0) => new THREE.MeshStandardMaterial({
    name, color, roughness, metalness,
    ...(bumpScale && { bumpMap: grain, bumpScale, roughnessMap: grain }),
  });
  // Normal-blended coatings over the transmitting rear element. The curved surfaces,
  // not a decal or extra light, give the interfaces distinct moving reflections.
  const coating = (name, tint, thickness, opacity, roughness) => new THREE.MeshPhysicalMaterial({
    name, color: 0x050608, opacity, transparent: true, depthWrite: false, roughness,
    specularColor: tint, specularIntensity: 0.9,
    iridescence: 0.45, iridescenceIOR: 1.38, iridescenceThicknessRange: thickness,
  });
  return {
    housing: finish('Satin engineering polymer', 0x303741, 0.57, 0.08, 0.045),
    anodized: finish('Black anodized aluminum', 0x1a2029, 0.36, 0.54, 0.025),
    polished: finish('Machined shoulder', 0x242930, 0.31, 0.48),
    rubber: finish('Dry charcoal elastomer', 0x353a43, 0.85, 0, 0.055),
    crowns: finish('Moulded elastomer crowns', 0x353a43, 0.72, 0),
    cap: finish('Textured satin cap polymer', 0x272e38, 0.46, 0.07, 0.072),
    capFace: finish('Cool satin cap inset', 0x535f77, 0.57, 0.03, 0.034),
    ivory: finish('Filled relief lettering', 0xe6e2d6, 0.51, 0.12),
    alloy: finish('Satin steel spacer', 0xa7b3bd, 0.41, 0.56, 0.025),
    steel: finish('Polished retaining steel', 0xbab9b4, 0.27, 0.76),
    baffle: finish('Light-absorbing optical baffles', 0x090a0d, 0.87, 0),
    blade: new THREE.MeshPhysicalMaterial({
      name: 'Burnished graphite aperture leaves', color: 0x343941, roughness: 0.48, metalness: 0.25,
      anisotropy: 0.66, anisotropyRotation: 0.62,
    }),
    red: finish('Vermilion alignment paint', 0xe2472e, 0.49, 0.13),
    contacts: finish('Gold-plated electrical contacts', 0xd4ab60, 0.29, 0.68),
    frontGlass: coating('Violet-blue front coating', 0xbec8ff, [260, 380], 0.32, 0.21),
    innerGlass: coating('Teal inner coating', 0xa8ddd5, [145, 235], 0.28, 0.17),
    rearGlass: new THREE.MeshPhysicalMaterial({
      name: 'Transmitting rear glass with neutral absorption', color: 0xffffff, roughness: 0.11,
      transmission: 1, thickness: 4.64, attenuationDistance: 2.1,
      attenuationColor: new THREE.Color(0x575960),
    }),
  };
}

function ink(w, h, draw) {
  return new THREE.MeshStandardMaterial({
    name: 'Pad-printed ink', map: canvasTexture(w, h, draw),
    transparent: true, alphaTest: 0.07, depthWrite: false, roughness: 0.78,
  });
}

function bandInk(parent, name, r, z, height, start, span, draw) {
  const band = mesh(parent, name, new THREE.CylinderGeometry(r, r, height, 64, 1, true, start + TO_Z, span),
    ink(1024, 192, draw), 0, 0, z);
  band.rotation.x = TO_Z;
}

function ribCrown(stations) {
  // Tool-local +X is radial, +Y is axial. Loft rounded sections from a buried
  // root to the crown; close both ends below the land, not across the visible tips.
  const sides = 12, base = -0.5;
  const vertices = [], triangles = [];
  for (const [i, [y, width, crown]] of stations.entries()) {
    const middle = (base + crown) / 2;
    for (let j = 0; j < sides; j++) {
      const a = j * TAU / sides;
      vertices.push(middle + (crown - middle) * Math.cos(a), y, width * Math.sin(a) / 2);
      if (i) {
        const a = (i - 1) * sides + j, b = (i - 1) * sides + (j + 1) % sides;
        triangles.push(a, a + sides, b, b, a + sides, b + sides);
      }
    }
  }
  const last = (stations.length - 1) * sides;
  for (let j = 1; j < sides - 1; j++) triangles.push(0, j, j + 1, last, last + j + 1, last + j);
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(vertices, 3));
  geometry.setIndex(triangles);
  geometry.computeVertexNormals();
  return geometry;
}

function repeat(parent, record, material, z, refinedGeometry) {
  const part = grip(record, material);
  if (refinedGeometry) {
    part.geometry.dispose();
    part.geometry = refinedGeometry;
  }
  parent.add(part);
  part.position.z = z;
  part.rotation.x = TO_Z;
  return part;
}

function barrel(root, m) {
  const body = group(root, 'Barrel');
  turned(body, 'Continuous-hollow-housing', m.housing, profiles.housing);
  const back = group(body, 'Rear-control-ring');
  turned(back, 'Rear-flute-land', m.housing,
    [[28.39, -40.43], [28.75, -40.43], [29.1, -40.03], [29.1, -32.75], [28.76, -32.15], [28.39, -32.15], [28.39, -40.43]]);
  repeat(back, repeats.rearGrip, m.housing, -36.27, ribCrown([
    [-0.5, 0.2, -0.35], [-0.44, 0.59, 0.10], [-0.34, 0.96, 0.48],
    [-0.22, 1, 0.5], [0.22, 1, 0.5], [0.36, 0.94, 0.46],
    [0.45, 0.58, 0.10], [0.5, 0.2, -0.35],
  ]));
  turned(body, 'Rear-shoulder-highlight', m.anodized,
    [[29.6, -32.02], [29.88, -32.02], [30.19, -31.77], [30.19, -31.42], [30.04, -31.23], [29.6, -31.23], [29.6, -32.02]]);
  sector(body, 'Interrupted-satin-spacer', m.alloy, profiles.spacer, degToRad(167), degToRad(355));
  const zoom = group(body, 'Zoom-ring');
  turned(zoom, 'Rubber-substrate', m.rubber, profiles.zoomRubber);
  repeat(zoom, repeats.zoomRibs, m.crowns, -1.42, ribCrown([
    [-0.5, 0.08, -0.27], [-0.47, 0.15, 0], [-0.41, 0.32, 0.14],
    [-0.32, 0.59, 0.29], [-0.21, 0.86, 0.43], [-0.09, 0.99, 0.50],
    [0.08, 1, 0.50], [0.19, 0.87, 0.44], [0.31, 0.61, 0.31],
    [0.41, 0.34, 0.15], [0.47, 0.16, 0], [0.5, 0.08, -0.27],
  ]));
  const front = group(body, 'Front-controls');
  sector(front, 'Indexed-steel-hairline', m.steel,
    [[33.36, 12.18], [33.53, 12.18], [33.69, 12.33], [33.69, 12.58], [33.54, 12.74], [33.36, 12.74], [33.36, 12.18]],
    degToRad(176), degToRad(354));
  sector(front, 'Vermilion-zoom-index', m.red,
    [[33.36, 12.19], [33.53, 12.19], [33.68, 12.33], [33.68, 12.59], [33.53, 12.73], [33.36, 12.73], [33.36, 12.19]],
    degToRad(171.1), degToRad(3.8));
  turned(front, 'Polished-focus-shoulder', m.polished,
    [[31.54, 13.48], [32.98, 13.48], [32.97, 14.25], [32.74, 14.72], [32.05, 15.6],
      [31.87, 16.31], [31.87, 17.42], [31.67, 18.06], [31.5, 18.06], [31.54, 13.48]]);
  const focus = group(front, 'Focus-ring');
  turned(focus, 'Focus-ring-wall', m.anodized, profiles.focus);
  // A restrained scallop breaks the focus rim without interrupting its continuous sleeve.
  for (let i = 0; i < 8; i++) {
    sector(focus, `Focus-finger-land-${i + 1}`, m.anodized,
      [[31.01, 20.42], [31.23, 20.51], [31.34, 21.23], [31.34, 23.26], [31.24, 23.61], [31.01, 23.66], [31.01, 20.42]],
      degToRad(8 + i * 45), degToRad(27));
  }
  const filter = group(front, 'Filter-rim');
  turned(filter, 'Filter-rim-wall', m.anodized, profiles.retaining);
  repeat(filter, repeats.fineGrip, m.anodized, 27.57);
  turned(filter, 'Rolled-filter-lip', m.polished,
    [[28.8, 28.99], [29.24, 28.99], [29.38, 29.26], [29.32, 29.58], [29.08, 29.76], [28.8, 29.76], [28.8, 28.99]]);

  bandInk(body, 'Barrel-maker-index', 30.08, -25.6, 10, degToRad(145), degToRad(70), ctx => {
    ctx.textAlign = 'center';
    ctx.fillStyle = '#dbd8cc';
    ctx.font = '600 76px sans-serif';
    ctx.fillText('V E L U N', 512, 91);
    ctx.font = '500 33px sans-serif';
    ctx.fillText('M O D U L A R   Z O O M', 512, 150);
    ctx.fillStyle = '#d6432f';
    ctx.beginPath();
    ctx.arc(142, 62, 21, 0, TAU);
    ctx.fill();
  });
  bandInk(front, 'Focus-travel-scale', 31.89, 16.87, 1.08, degToRad(146), degToRad(64), ctx => {
    ctx.fillStyle = '#d8d4c8';
    ctx.textAlign = 'center';
    ctx.font = '600 114px sans-serif';
    ['W', '1', '2', '3', 'T'].forEach((mark, i) => {
      const x = 145 + 184 * i;
      ctx.fillRect(x - 4, 5, 8, i % 2 ? 28 : 47);
      ctx.fillText(mark, x, 175);
    });
  });

  // The selector is tangent to the shoulder; its stamped bezel has a through cutout.
  const selector = group(body, 'Rear-release-selector', -25.6);
  selector.rotation.z = degToRad(218);
  const bezel = mesh(selector, 'Release-bezel-with-opening', plate(parts.selectorBezel), m.anodized, 29.69);
  bezel.rotation.y = TO_Z;
  const rockerShape = new THREE.Shape();
  rockerShape.absellipse(0, 0, 3.05, 1.02, 0, TAU, false);
  const rocker = mesh(selector, 'Release-rocker', new THREE.ExtrudeGeometry(rockerShape, {
    depth: 0.56, bevelEnabled: true, bevelSize: 0.11, bevelThickness: 0.11, bevelSegments: 2, curveSegments: 16,
  }), m.housing, 30.03);
  rocker.rotation.y = TO_Z;
}

// A real recessed biconvex element, not a flat alpha disk. Sags and stops are original inferences.
function lensElement(parent, name, material, r, center, halfEdge, frontSag, rearSag) {
  const section = [];
  for (let i = 0; i <= 16; i++) {
    const t = i / 16;
    section.push([r * t, -halfEdge - rearSag * (1 - t * t)]);
  }
  for (let i = 16; i >= 0; i--) {
    const t = i / 16;
    section.push([r * t, halfEdge + frontSag * (1 - t * t)]);
  }
  // Each convex pair occupies its own depth interval; the renderer can sort the coatings by depth.
  turned(parent, name, material, section, 96).position.z = center;
}

function optics(root, m) {
  const throat = group(root, 'Optical-cell');
  turned(throat, 'Rear-cell-sleeve', m.baffle, profiles.rearChamber);
  turned(throat, 'Stepped-light-trap', m.baffle, [
    [22, 10.95], [24.8, 10.95], [25.2, 11.37], [25.2, 27.85], [24.95, 28.15], [24.18, 28.15],
    [23.94, 27.86], [23.94, 26.96], [24.31, 26.68], [24.31, 25.39], [23.56, 25.39],
    [23.34, 25.08], [23.34, 24.01], [23.82, 23.79], [23.82, 22.51], [23.19, 22.51],
    [22.87, 22.18], [22.87, 18.76], [22.31, 18.51], [22, 18.18], [22, 10.95],
  ]);
  const rim = [[24.14, 29.03], [24.9, 29.03], [25.27, 29.49], [25.27, 30.22],
    [25.04, 30.48], [24.35, 30.48], [24.14, 30.12], [24.14, 29.03]];
  for (let i = 0; i < 2; i++) {
    sector(throat, `Spanner-slotted-retainer-${i + 1}`, m.polished, rim, degToRad(5 + i * 180), degToRad(174));
  }
  const index = ink(1024, 1024, ctx => {
    // Small, original pad print on the stock outside the spanner slots.
    ctx.translate(512, 512);
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    ctx.font = '600 31px sans-serif';
    ctx.fillStyle = '#c7cbd0';
    for (const [word, angle, sign] of [['VELUN', 0, 1], ['FIELD CELL', 180, -1]]) {
      for (const [i, glyph] of [...word].entries()) {
        ctx.save();
        ctx.rotate(degToRad(angle + sign * (i - (word.length - 1) / 2) * 2.55));
        ctx.translate(0, -473);
        if (sign < 0) ctx.rotate(Math.PI);
        ctx.fillText(glyph, 0, 0);
        ctx.restore();
      }
    }
    for (const angle of [-99, -92, -85, 82, 89, 96]) {
      ctx.save();
      ctx.rotate(degToRad(angle));
      ctx.fillRect(-1.5, -481, 3, 12);
      ctx.restore();
    }
    ctx.fillStyle = '#ad513d';
    ctx.beginPath();
    ctx.arc(456, -121, 4.5, 0, TAU);
    ctx.fill();
  });
  const ringFaceZ = Math.max(...profiles.retaining.points.map(([, z]) => z));
  mesh(throat, 'Retaining-ring-index-ink', new THREE.RingGeometry(25.95, 28.65, 128), index, 0, 0, ringFaceZ + 0.02);
  lensElement(throat, 'Convex-front-element', m.frontGlass, 23.65, 18.18, 0.76, 7.8, 0.58);
  lensElement(throat, 'Inner-optical-element', m.innerGlass, 21.85, 9.38, 0.7, 5.4, 0.86);
  turned(throat, 'Inner-cell-spacer', m.baffle,
    [[21.64, 8.53], [22.2, 8.53], [24.98, 8.19], [25.14, 8.44], [25.14, 11.7],
      [24.91, 11.91], [22.47, 11.91], [22.1, 11.57], [21.64, 10.34], [21.64, 8.53]]);
  turned(throat, 'Aperture-seat', m.baffle,
    [[17, -2.4], [19.1, -2.4], [20.23, -1.46], [22.28, 7.59], [22.28, 9.47], [21.6, 9.47],
      [21.28, 8.63], [19.06, 0.29], [17.08, 0.29], [17, -2.4]]);
  const { outline, count, depth, axialPitch } = parts.iris;
  const blade = new THREE.Shape();
  line(blade, outline);
  const bevel = 0.08;
  const leaf = new THREE.ExtrudeGeometry(blade, {
    depth: depth - 2 * bevel, bevelEnabled: true, bevelThickness: bevel, bevelSize: 0.09, bevelSegments: 2,
  });
  for (let i = 0; i < count; i++) {
    const z = (i - (count - 1) / 2) * axialPitch;
    const part = mesh(throat, `Iris-leaf-${i + 1}`, leaf, m.blade, 0, 0, z);
    part.rotation.z = i * TAU / count;
  }
}

function screwHead(parent, m, radius) {
  const id = parent.name;
  const base = new THREE.CylinderGeometry(radius, radius, 0.22, 24).rotateX(TO_Z);
  mesh(parent, `${id}-shoulder`, base, m.steel, 0, 0, 0.08);
  const half = new THREE.Shape();
  const cut = Math.asin(0.15 / radius);
  half.absarc(0, 0, radius, cut, Math.PI - cut, false);
  const face = new THREE.ExtrudeGeometry(half, {
    depth: 0.12, bevelEnabled: true, bevelThickness: 0.04, bevelSize: 0.04, bevelSegments: 1, curveSegments: 12,
  });
  mesh(parent, `${id}-slotted-head-upper`, face, m.steel, 0, 0, 0.17);
  mesh(parent, `${id}-slotted-head-lower`, face, m.steel, 0, 0, 0.17).rotation.z = Math.PI;
}

function mount(root, m) {
  const rear = group(root, 'Rear-bayonet-mount');
  turned(rear, 'Rear-flange', m.alloy,
    [[23.4, -40.44], [26.73, -40.44], [27.05, -40.15], [27.05, -39], [26.71, -38.71],
      [22.85, -38.71], [22.85, -40.06], [23.4, -40.44]]);
  turned(rear, 'Rear-light-trap', m.baffle,
    [[19.5, -40.55], [22.6, -40.55], [22.95, -40.29], [22.95, -39.62], [23.38, -39.13],
      [25.24, -38.74], [25.24, -33.42], [18.2, -33.42], [18.2, -34.79], [17.73, -35.09],
      [17.73, -36.33], [18.33, -36.59], [18.33, -38.01], [18.74, -38.37], [18.74, -39.71],
      [19.11, -39.98], [19.11, -40.23], [19.5, -40.55]]);
  for (const [i, [angle, width]] of [[10, 55], [130, 49], [252, 61]].entries()) {
    sector(rear, `Bayonet-catch-${i + 1}`, m.steel,
      [[22.65, -40.71], [23.36, -40.71], [23.71, -40.48], [23.71, -39.94],
       [23.19, -39.72], [22.53, -39.78], [22.53, -40.54], [22.65, -40.71]],
      degToRad(angle), degToRad(width));
  }
  sector(rear, 'Insulated-contact-arc', m.housing,
    [[18.47, -40.46], [21.54, -40.46], [21.85, -40.23], [21.85, -39.75],
      [21.59, -39.39], [18.4, -39.39], [18.3, -40.12], [18.47, -40.46]], degToRad(196), degToRad(82));
  const button = new THREE.SphereGeometry(1, 12, 8).scale(0.83, 1.13, 0.38);
  for (let i = 0; i < 8; i++) {
    const a = degToRad(204 + 9.3 * i);
    mesh(rear, `Contact-${i + 1}`, button, m.contacts, ...polar(20.2, a), -40.39).rotation.z = a;
  }
  for (const [i, angle] of [39, 107, 185, 318].entries()) {
    const a = degToRad(angle);
    const screw = group(rear, `Mount-screw-${i + 1}`, -40.42);
    const [x, y] = polar(25.44, a);
    screw.position.set(x, y, -40.42);
    screw.rotateX(Math.PI);
    screw.rotateZ(a + 0.55);
    screwHead(screw, m, 1.1);
  }
  turned(rear, 'Rear-element-seat', m.baffle,
    [[17.73, -34.58], [18.37, -34.58], [18.44, -33.57], [18.14, -33.57], [17.79, -33.82], [17.73, -34.58]]);
  lensElement(rear, 'Recessed-rear-element', m.rearGlass, 17.98, -33.95, 0.52, 0.94, 2.66);
}

function reliefWord(parent, material) {
  // Original filled, beveled letter outlines (not a textured plaque).
  const glyphs = [
    [[0, 6], [1.2, 6], [2.5, 1.55], [3.82, 6], [5, 6], [3.08, 0], [1.93, 0]],
    [[0, 0], [4.35, 0], [4.35, 1.03], [1.08, 1.03], [1.08, 2.55], [3.78, 2.55], [3.78, 3.57],
      [1.08, 3.57], [1.08, 4.97], [4.35, 4.97], [4.35, 6], [0, 6]],
    [[0, 0], [4.45, 0], [4.45, 1.04], [1.11, 1.04], [1.11, 6], [0, 6]],
    [[0, 6], [1.1, 6], [1.1, 1.75], [1.66, 1.05], [3.29, 1.05], [3.86, 1.75], [3.86, 6], [4.96, 6],
      [4.96, 1.31], [3.85, 0], [1.1, 0], [0, 1.31]],
    [[0, 0], [1.08, 0], [1.08, 4.03], [3.92, 0], [5, 0], [5, 6], [3.92, 6], [3.92, 1.96], [1.08, 6], [0, 6]],
  ];
  const lettering = group(parent, 'Raised-VELUN-wordmark', 39.23);
  lettering.rotation.z = degToRad(76);
  for (const [i, points] of glyphs.entries()) {
    const shape = new THREE.Shape();
    line(shape, points);
    mesh(lettering, `Letter-${'VELUN'[i]}`, new THREE.ExtrudeGeometry(shape, {
      depth: 0.24, bevelEnabled: true, bevelThickness: 0.065, bevelSize: 0.063, bevelSegments: 2,
    }), material, -14.51 + i * 6.02, -2.35);
  }
  mesh(lettering, 'Cap-subtitle-ink', new THREE.PlaneGeometry(20, 2.6), ink(512, 64, ctx => {
    ctx.textAlign = 'center';
    ctx.fillStyle = '#aeb3b7';
    ctx.font = '500 41px sans-serif';
    ctx.fillText('F I E L D   O P T I C S', 256, 47);
  }), 0, -5.7, 0.039);
}

function frontCap(root, m) {
  const cap = group(root, 'Removable-front-cap');
  turned(cap, 'Cap-seat-and-skirt', m.cap,
    [[29.52, 29.1], [29.74, 29.1], [30.05, 29.41], [30.22, 30.52], [30.53, 31.18],
      [30.18, 32.05], [29.47, 32.05], [29.43, 31.66], [29.43, 30.62], [29.52, 29.1]]);
  const face = turned(cap, 'Recessed-cap-face', m.capFace,
    [[0, 33.74], [25.7, 33.74], [26.5, 34.5], [26.5, 38.9], [26.23, 39.79],
      [26.04, 40.11], [25.76, 40.29], [25.42, 40.32], [25.1, 40.21], [24.79, 39.95],
      [24.58, 39.65], [24.29, 39.4], [23.93, 39.28], [23.42, 39.25], [0, 39.25]]);
  // Planar mapping keeps the face grain isotropic instead of stretching it at the pole.
  const { position, uv } = face.geometry.attributes;
  for (let i = 0; i < position.count; i++) uv.setXY(i, 0.5 + position.getX(i) / 54, 0.5 - position.getZ(i) / 54);
  const hoodProfile = [
    [29.32, 30.8], [30.55, 30.8], [31.03, 31.35], [31.08, 33.15], [30.93, 36.2],
    [30.48, 38.02], [29.83, 39.45], [29.19, 40.15], [28.36, 40.59], [27.69, 40.73], [26.88, 40.65],
    [26.46, 40.38], [26.15, 39.96], [26.1, 36.06], [28.87, 32.3], [29.32, 30.8],
  ];
  const latchAxis = 76;
  const pads = [];
  for (let i = 0; i < 2; i++) {
    const a = degToRad(latchAxis + 180 * i);
    sector(cap, `Cap-shell-shoulder-${i + 1}`, m.cap, hoodProfile, a + degToRad(12), degToRad(156));
    const pad = group(cap, `Pinch-pad-${i + 1}`);
    pads.push([pad, Math.cos(a), Math.sin(a)]);
    sector(pad, `Pinch-pad-guide-tongue-${i + 1}`, m.housing,
      [[25.88, 34.21], [28.91, 34.21], [29.1, 34.42], [29.1, 35.21], [25.88, 35.21], [25.88, 34.21]],
      a - degToRad(5.6), degToRad(11.2));
    sector(pad, `Recessed-pad-crown-${i + 1}`, m.housing,
      [[28.56, 32.82], [29.26, 32.18], [30.15, 32.23], [30.37, 32.68], [30.16, 35.5],
       [29.61, 37.1], [29.09, 37.92], [28.79, 37.94], [28.61, 36.86], [28.56, 32.82]],
      a - degToRad(8.4), degToRad(16.8));
    for (let j = 0; j < 4; j++) {
      const z = 33.3 + j * 0.78;
      const r = 30.31 - j * 0.069;
      sector(pad, `Pinch-pad-${i + 1}-traction-${j + 1}`, m.polished,
        [[r - 0.2, z], [r + 0.1, z], [r + 0.18, z + 0.16], [r + 0.03, z + 0.31],
         [r - 0.2, z + 0.31], [r - 0.2, z]], a - degToRad(6.8), degToRad(13.6));
    }
  }
  reliefWord(cap, m.ivory);
  return { cap, pads };
}

export function createLensModel() {
  const root = new THREE.Group();
  root.name = 'VELUN-capped-zoom-lens';
  const m = materials();
  barrel(root, m);
  optics(root, m);
  mount(root, m);
  const { cap, pads } = frontCap(root, m);
  root.userData.setDetail = t => {
    if (!Number.isFinite(t) || t < 0 || t > 1) throw new RangeError('Detail must be finite and within [0, 1]');
    // Squeeze before the axial lift; then move the loose cap clear of the view.
    const pinch = 0.86 * (smoothstep(t, 0, 0.22) - smoothstep(t, 0.43, 0.72));
    for (const [pad, x, y] of pads) pad.position.set(-x * pinch, -y * pinch, 0);
    cap.position.set(0, 62 * smoothstep(t, 0.45, 0.9), 19 * smoothstep(t, 0.14, 0.56));
    cap.visible = t < 0.93;
  };
  root.userData.setDetail(0);
  return root;
}
