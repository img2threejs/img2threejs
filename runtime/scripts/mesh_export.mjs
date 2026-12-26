import { randomUUID } from 'node:crypto';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { homedir } from 'node:os';
import { dirname, isAbsolute, join, resolve } from 'node:path';
import { parseArgs } from 'node:util';

function loadChromium(driver) {
  const local = createRequire(resolve('package.json'));
  if (driver) {
    const specifier = driver.startsWith('.') ? resolve(driver) : driver;
    return local(specifier).chromium;
  }
  const home = process.env.IMG2_HOME || process.env.IMG2THREEJS_HOME || join(homedir(), '.img2');
  let provisioned;
  try {
    provisioned = JSON.parse(readFileSync(join(home, 'runtime', 'selectors.json'), 'utf8')).env;
  } catch (error) {
    if (error.code !== 'ENOENT') throw error;
  }
  const browsers = process.env.PLAYWRIGHT_BROWSERS_PATH ?? provisioned?.PLAYWRIGHT_BROWSERS_PATH;
  const loaders = [createRequire(import.meta.url), local];
  if (browsers && isAbsolute(browsers)) {
    // Provision puts the matching Playwright CLI beside the browser cache for that unit.
    process.env.PLAYWRIGHT_BROWSERS_PATH = browsers;
    loaders.unshift(createRequire(resolve(browsers, '..', 'cli', 'package.json')));
  }
  for (const module of ['playwright-core', 'playwright']) {
    for (const load of loaders) {
      let entry;
      try { entry = load.resolve(module); }
      catch (error) { if (error.code !== 'MODULE_NOT_FOUND') throw error; }
      if (entry) return load(entry).chromium;
    }
  }
  throw new Error('Playwright not found; run img2 provision or use --driver with a Playwright installation');
}

// This function runs inside Chromium, with no imports or dependency on a global THREE symbol.
function collectMeshes({ scene, mode, include, exclude, maxTriangles, includeInvisible }) {
  const selected = include === undefined ? null : new RegExp(include);
  const excluded = exclude === undefined ? null : new RegExp(exclude);
  const meshes = [], skipped = [];
  const world = mode === 'geometry';
  if (world) scene.updateMatrixWorld(true);

  function rawBuffer(attribute) {
    if (!attribute.isInterleavedBufferAttribute) return Array.from(attribute.array);
    const { array, stride } = attribute.data;
    const { count, itemSize, offset } = attribute;
    return Array.from({ length: count * itemSize }, (_, i) =>
      array[Math.floor(i / itemSize) * stride + offset + i % itemSize]);
  }

  function surfaceNormals(vertices, indices) {
    // Match the deformed surface, not the rest buffers. Accumulate area-weighted face normals.
    const normals = vertices.map(() => [0, 0, 0]);
    for (let i = 0; i < indices.length; i += 3) {
      const a = vertices[indices[i]], b = vertices[indices[i + 1]], c = vertices[indices[i + 2]];
      if (!a || !b || !c) return undefined; // Preserve the bad indices for the geometry gate.
      const ax = b[0] - a[0], ay = b[1] - a[1], az = b[2] - a[2];
      const bx = c[0] - a[0], by = c[1] - a[1], bz = c[2] - a[2];
      const x = ay * bz - az * by, y = az * bx - ax * bz, z = ax * by - ay * bx;
      for (let j = 0; j < 3; j++) {
        const n = normals[indices[i + j]];
        n[0] += x; n[1] += y; n[2] += z;
      }
    }
    for (const n of normals) {
      const length = Math.hypot(n[0], n[1], n[2]);
      if (length) { n[0] /= length; n[1] /= length; n[2] /= length; }
    }
    return normals;
  }

  function worldMesh(obj, name, matrixWorld, position, index, triangleCount) {
    const { geometry, userData } = obj;
    const coords = obj.position.clone();
    const deformed = obj.isSkinnedMesh || obj.morphTargetInfluences?.some(weight => weight !== 0);
    const normal = deformed ? null : geometry.getAttribute('normal');
    const normalMatrix = normal ? matrixWorld.clone().invert().transpose() : null;
    const color = geometry.getAttribute('color');
    const vertices = [], positions = [];
    const normals = normal ? [] : undefined;
    const colors = color ? [] : undefined;
    for (let i = 0; i < position.count; i++) {
      if (deformed) obj.getVertexPosition(i, coords);
      else coords.fromBufferAttribute(position, i);
      coords.applyMatrix4(matrixWorld);
      vertices.push([coords.x, coords.y, coords.z]);
      positions.push(coords.x, coords.y, coords.z);
      if (normal) {
        coords.fromBufferAttribute(normal, i).transformDirection(normalMatrix);
        normals.push([coords.x, coords.y, coords.z]);
      }
      if (color) colors.push(color.getX(i), color.getY(i), color.getZ(i));
    }
    const indices = index ? rawBuffer(index) : Array.from({ length: position.count }, (_, i) => i);
    if (matrixWorld.determinant() < 0) {
      // Three.js flips front-face winding when drawing a mirrored mesh.
      for (let i = 0; i < indices.length; i += 3) {
        const previous = indices[i + 1];
        indices[i + 1] = indices[i + 2];
        indices[i + 2] = previous;
      }
    }
    return { id: name, name, vertices, positions, indices, colors, triangleCount,
      normals: deformed ? surfaceNormals(vertices, indices) : normals,
      role: userData.role, attachment: userData.attachment, explodeWithParent: userData.explodeWithParent };
  }

  let ordinal = 0;
  scene.traverse(obj => {
    if (!obj.isMesh) return;
    const name = obj.name || `mesh-${ordinal}`;
    ordinal++;
    const skip = (reason, id = name) => skipped.push({ name: id, reason });
    const cluster = world && obj.isInstancedMesh;
    const included = !selected || selected.test(name);
    if (excluded?.test(name)) return skip('excluded');
    if (!included && !cluster) return skip('not included');
    if (world && !includeInvisible) {
      for (let parent = obj; parent; parent = parent.parent) {
        if (parent.visible === false) return skip('not visible');
      }
    }
    if (obj.isBatchedMesh) return skip('batched mesh');
    const geometry = obj.geometry;
    const position = geometry?.getAttribute('position');
    if (!position || position.itemSize !== 3 || !position.count) return skip('no 3D position buffer');
    const index = geometry.getIndex();
    const elements = index?.count ?? position.count;
    if (elements < 3 || elements % 3) return skip('incomplete triangle buffer');
    const triangleCount = elements / 3;
    if (cluster && obj.count === 0) return skip('no active instances');
    // Source-name filters address the whole cluster; member-name filters can narrow it.
    const members = cluster && (!included || excluded) ? [] : null;
    if (members) {
      for (let i = 0; i < obj.count; i++) {
        const id = `${name}#${i}`;
        if (excluded?.test(id)) skip('excluded', id);
        else if (!included && !selected.test(id)) skip('not included', id);
        else members.push(i);
      }
    }
    const instances = members?.length ?? (cluster ? obj.count : 1);
    if (!instances) return;
    if (maxTriangles !== undefined && triangleCount * instances > maxTriangles) return skip('triangle cap exceeded');
    if (cluster) {
      // Each instance has a distinct world volume; collapsing a cluster hides penetrations.
      const matrix = obj.matrixWorld.clone();
      for (let i = 0; i < instances; i++) {
        const instance = members ? members[i] : i;
        obj.getMatrixAt(instance, matrix);
        matrix.premultiply(obj.matrixWorld);
        meshes.push(worldMesh(obj, `${name}#${instance}`, matrix, position, index, triangleCount));
      }
    } else if (world) {
      meshes.push(worldMesh(obj, name, obj.matrixWorld, position, index, triangleCount));
    } else {
      // Freeze the source numbers, not normalized attribute getters, GPU deformation or transforms.
      const attributes = Object.fromEntries(Object.entries(geometry.attributes).map(([key, value]) => [key, rawBuffer(value)]));
      meshes.push({ name, attributes, index: index ? rawBuffer(index) : null, triangleCount });
    }
  });
  return { meshes, skipped };
}

function exportJson(payload, mode) {
  let negativeZero;
  const json = JSON.stringify(payload, (_key, value) => {
    if (typeof value !== 'number') return value;
    if (!Number.isFinite(value)) throw new Error('mesh contains a non-finite number');
    // JSON.stringify writes -0 as 0. The parity gate compares parsed IEEE-754 bits.
    if (mode === 'buffers' && Object.is(value, -0)) return negativeZero ??= randomUUID();
    return value;
  });
  return negativeZero ? json.replaceAll(JSON.stringify(negativeZero), '-0.0') : json;
}

export async function runExporter(mode) {
  const script = `export_mesh_${mode}.mjs`;
  const usage = `Usage: node runtime/scripts/${script} --url URL --out FILE
  [--include RE] [--exclude RE] [--max-triangles N] [--ready-flag F] [--viewer-handle H]
  [--driver PATH] [--browser PATH] [--headed]${mode === 'geometry' ? ' [--include-invisible] [--triangle-budget N]' : ''}

Waits for window.__IMG2THREEJS_READY__ and reads window.__IMG2THREEJS_VIEWER__.scene.
Uses Playwright/Chromium from img2 provision, or an existing Playwright installation.
`;
  try {
    const options = Object.fromEntries(['url', 'out', 'include', 'exclude', 'max-triangles', 'ready-flag',
      'viewer-handle', 'driver', 'browser'].map(name => [name, { type: 'string' }]));
    if (mode === 'geometry') {
      options['triangle-budget'] = { type: 'string' };
      options['include-invisible'] = { type: 'boolean' };
    }
    const { values } = parseArgs({ options: { ...options, headed: { type: 'boolean' }, help: { type: 'boolean', short: 'h' } } });
    if (values.help) { process.stdout.write(usage); return; }
    if (!values.url || !values.out) throw new Error('--url and --out are both required');
    const positiveInt = key => {
      if (values[key] === undefined) return undefined;
      const n = Number(values[key]);
      if (!Number.isSafeInteger(n) || n < 1) throw new Error(`--${key} must be a positive integer`);
      return n;
    };
    const maxTriangles = positiveInt('max-triangles');
    const triangleBudget = positiveInt('triangle-budget');
    const chromium = loadChromium(values.driver || process.env.IMG2THREEJS_PLAYWRIGHT);
    const browser = await chromium.launch({ headless: !values.headed, executablePath: values.browser || process.env.IMG2THREEJS_CHROMIUM });
    let payload;
    try {
      const page = await browser.newPage();
      const response = await page.goto(values.url, { waitUntil: 'domcontentloaded' });
      if (response && response.status() >= 400) throw new Error(`viewer returned HTTP ${response.status()}`);
      const readyFlag = (values['ready-flag'] ?? '__IMG2THREEJS_READY__').replace(/^window\./, '');
      const viewerHandle = values['viewer-handle']?.replace(/^window\./, '');
      const scene = await page.waitForFunction(({ readyFlag, viewerHandle }) => {
        if (window[readyFlag] !== true) return null;
        const viewer = window[viewerHandle ?? '__IMG2THREEJS_VIEWER__'];
        const scene = viewer?.scene ?? viewer
          ?? (viewerHandle === undefined ? window.__IMG2THREEJS_SCENE__ ?? window.__THREE_SCENE__ : null);
        return typeof scene?.traverse === 'function' ? scene : null;
      }, { readyFlag, viewerHandle }).catch(error => {
        throw new Error(`waiting for window.${readyFlag} and scene on window.${viewerHandle ?? '__IMG2THREEJS_VIEWER__'}: ${error.message}`);
      });
      payload = await page.evaluate(collectMeshes, { scene, mode, include: values.include, exclude: values.exclude,
        maxTriangles, includeInvisible: values['include-invisible'] });
    } finally {
      await browser.close();
    }
    const { meshes, skipped } = payload;
    if (!meshes.length) throw new Error(`no meshes exported; skipped: ${JSON.stringify(skipped)}`);
    payload.source = values.url;
    if (triangleBudget !== undefined) payload.performanceBudget = { triangleBudget };
    const json = exportJson(payload, mode);
    mkdirSync(dirname(values.out), { recursive: true });
    writeFileSync(values.out, `${json}\n`);
    process.stdout.write(`${JSON.stringify({ out: values.out, meshes: meshes.length,
      triangles: meshes.reduce((sum, mesh) => sum + mesh.triangleCount, 0), skipped: skipped.length })}\n`);
  } catch (error) {
    process.stderr.write(`${script}: ${error.message}\n`);
    process.exitCode = 2;
  }
}
