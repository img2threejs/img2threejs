import assert from 'node:assert/strict';
import { execFile } from 'node:child_process';
import { createServer } from 'node:http';
import { mkdtemp, readFile, rm } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { after, before, test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';

const exec = promisify(execFile);
const root = fileURLToPath(new URL('..', import.meta.url));
const threeBuild = dirname(createRequire(import.meta.url).resolve('three'));
let temp, server, url;

before(async () => {
  temp = await mkdtemp(join(tmpdir(), 'img2-mesh-export-'));
  const packed = await exec('npm', ['pack', '--json', '--pack-destination', temp], { cwd: root });
  await exec('tar', ['-xf', JSON.parse(packed.stdout)[0].filename], { cwd: temp });
  const fixture = await readFile(new URL('fixtures/mesh-export.html', import.meta.url));
  const modules = new Map(await Promise.all(['three.module.js', 'three.core.js'].map(async name =>
    [`/three/${name}`, await readFile(join(threeBuild, name))])));
  server = createServer((req, res) => {
    const pathname = new URL(req.url, 'http://localhost').pathname;
    if (pathname === '/') {
      res.setHeader('Content-Type', 'text/html');
      res.end(fixture);
    } else if (modules.has(pathname)) {
      res.setHeader('Content-Type', 'text/javascript');
      res.end(modules.get(pathname));
    } else {
      res.writeHead(404).end();
    }
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  url = `http://127.0.0.1:${server.address().port}/`;
});

after(async () => {
  if (server) await new Promise(resolve => server.close(resolve));
  if (temp) await rm(temp, { recursive: true, force: true });
});

async function exportMesh(kind, file, { search = '', flags = [] } = {}) {
  const out = join(temp, 'exports', file);
  const script = join(temp, 'package', 'runtime', 'scripts', `export_mesh_${kind}.mjs`);
  const { stdout } = await exec(process.execPath, [script, '--url', url + search, '--out', out, ...flags], { cwd: root });
  return { out, summary: JSON.parse(stdout), payload: JSON.parse(await readFile(out, 'utf8')) };
}

test('packaged world export preserves topology, baked transforms and omission reasons', async () => {
  const { out, summary, payload } = await exportMesh('geometry', 'world.json', {
    flags: ['--ready-flag', 'fixtureReady', '--viewer-handle', 'fixtureViewer',
      '--include', '^(box|sheet|ignored|over-budget|instances|hidden)$', '--exclude', '^ignored$', '--max-triangles', '12'],
  });
  const [box, sheet] = payload.meshes;
  assert.deepEqual(payload.meshes.map(mesh => mesh.name), ['box', 'sheet']);
  assert.equal(summary.triangles, 13);
  assert.equal(box.vertices.length, 24);
  assert.deepEqual(box.vertices[0], [8, 23, 34]);
  assert.deepEqual(box.indices.slice(0, 3), [0, 1, 2]); // reflected winding
  assert.deepEqual(box.normals[0], [-1, 0, 0]);
  assert.deepEqual(sheet.vertices, [[10, 20, 30], [12, 20, 30], [10, 20, 34]]);
  assert.deepEqual(sheet.indices, [0, 1, 2]); // synthesized for non-indexed geometry
  assert.deepEqual(sheet.positions, [10, 20, 30, 12, 20, 30, 10, 20, 34]);
  assert.deepEqual(sheet.colors, [1, 0, 0, 0, 1, 0, 0, 0, 1]);
  assert.ok(Math.abs(sheet.normals[0][0] - 3 / Math.sqrt(13)) < 1e-12);
  assert.ok(Math.abs(sheet.normals[0][1] - 2 / Math.sqrt(13)) < 1e-12);
  assert.deepEqual(Object.fromEntries(payload.skipped.map(({ name, reason }) => [name, reason])), {
    'over-budget': 'triangle cap exceeded', ignored: 'excluded', unselected: 'not included',
    hidden: 'not visible', instances: 'triangle cap exceeded',
  });
  const { stdout } = await exec('python3', ['forge/stage4_review/self_intersection.py', out, '--json'], { cwd: root });
  const review = JSON.parse(stdout);
  assert.equal(review.selfIntersecting, false);
  assert.equal(review.meshCount, 2);
  assert.equal(review.sampledVertexCount, 27);
  assert.deepEqual(review.meshes.map(mesh => mesh.triangleCount), [12, 1]);
});

test('world review includes each transformed instance alongside ordinary geometry', async () => {
  const { payload, summary } = await exportMesh('geometry', 'instance-review.json', {
    flags: ['--include', '^(box|instances)$'],
  });
  assert.deepEqual(payload.meshes.map(mesh => mesh.name), ['box', 'instances#0', 'instances#1']);
  assert.deepEqual(payload.meshes.slice(1).map(mesh => mesh.vertices[0]), [[4, .5, .5], [12, .5, .5]]);
  assert.equal(summary.triangles, 36);
  assert.ok(!payload.skipped.some(mesh => mesh.name === 'instances'));
});

test('world include and exclude filters select emitted instance names before the triangle cap', async () => {
  for (const [flag, pattern, reason] of [
    ['--include', '^instances#1$', 'not included'],
    ['--exclude', '^instances#0$', 'excluded'],
  ]) {
    const flags = flag === '--exclude' ? ['--include', '^instances$'] : [];
    const { payload, summary } = await exportMesh('geometry', `instance-${flag.slice(2)}.json`, {
      flags: [...flags, flag, pattern, '--max-triangles', '12'],
    });
    assert.deepEqual(payload.meshes.map(mesh => mesh.name), ['instances#1']);
    assert.equal(summary.triangles, 12);
    assert.deepEqual(payload.skipped.find(mesh => mesh.name === 'instances#0'), { name: 'instances#0', reason });
  }
});

test('bind-pose and deformed concave skin export pass self-intersection with measured normals', async () => {
  for (const [pose, expectedY] of [['bind', 0], ['posed', .6]]) {
    const { out, payload } = await exportMesh('geometry', `ring-${pose}.json`, {
      search: `?ring=${pose}`, flags: ['--include', '^ring$'],
    });
    assert.ok(Math.abs(payload.meshes[0].vertices[0][1] - expectedY) < 1e-12);
    const { stdout } = await exec('python3', ['forge/stage4_review/self_intersection.py', out, '--json'], { cwd: root });
    const review = JSON.parse(stdout);
    assert.equal(review.meshes[0].normalSource, 'vertexNormals');
    assert.equal(review.meshes[0].normalFallbackCount, 0);
    assert.equal(review.meshes[0].triangleCount, 768);
    assert.equal(review.insideVertexCount, 0);
  }
});

test('invalid skinned indices reach the gate without dropping other meshes', async () => {
  const { out } = await exportMesh('geometry', 'invalid-index.json', {
    search: '?ring=invalid', flags: ['--include', '^(box|ring)$'],
  });
  await assert.rejects(exec('python3', ['forge/stage4_review/self_intersection.py', out, '--json'], { cwd: root }),
    error => {
      assert.equal(error.code, 2);
      const review = JSON.parse(error.stdout);
      assert.deepEqual(review.errors, ['ring: triangle index out of range']);
      assert.equal(review.meshes.find(mesh => mesh.name === 'box').sampledVertexCount, 24);
      return true;
    });
});

test('packaged parity export preserves local buffers across transforms and visibility', async () => {
  const before = await exportMesh('buffers', 'before.json');
  const after = await exportMesh('buffers', 'after.json', { search: '?moved' });
  assert.deepEqual(before.payload.meshes, after.payload.meshes);
  assert.deepEqual(before.payload.meshes.map(mesh => mesh.name),
    ['box', 'sheet', 'over-budget', 'ignored', 'unselected', 'hidden', 'instances']);
  const [box, sheet] = before.payload.meshes;
  assert.equal(box.attributes.position.length, 72);
  assert.equal(box.attributes.normal.length, 72);
  assert.equal(box.attributes.uv.length, 48);
  assert.deepEqual(box.attributes.position.slice(0, 3), [1, 1, 1]);
  assert.equal(box.index.length, 36);
  assert.deepEqual(box.index.slice(0, 3), [0, 2, 1]);
  assert.equal(sheet.index, null);
  assert.deepEqual(sheet.attributes.position, [-0, 0, 0, 1, 0, 0, 0, 0, 1]);
  assert.deepEqual(sheet.attributes.normal, [127, 127, 0, 127, 127, 0, 127, 127, 0]);
  assert.deepEqual(sheet.attributes.skinIndex, [0, 1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0]);
  assert.deepEqual(sheet.attributes.skinWeight, [.75, .25, 0, 0, .75, .25, 0, 0, .75, .25, 0, 0]);
});

test('an entirely omitted scene is an error, not a clean gate input', async () => {
  await assert.rejects(exportMesh('geometry', 'empty.json', { flags: ['--include', '^absent$'] }), error => {
    assert.equal(error.code, 2);
    assert.match(error.stderr, /no meshes exported/);
    return true;
  });
  await assert.rejects(readFile(join(temp, 'exports', 'empty.json')), { code: 'ENOENT' });
});
