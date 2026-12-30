// Builds the emitted factory with the real three package and measures the claw's vertices (issue #111).
import assert from 'node:assert/strict';
import { execFile } from 'node:child_process';
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { stripTypeScriptTypes } from 'node:module';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { after, before, test } from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { promisify } from 'node:util';
import { CatmullRomCurve3, Vector3 } from 'three';

const exec = promisify(execFile);
const root = fileURLToPath(new URL('..', import.meta.url));
// Half the diagonal of the 0.06 x 0.06 section, plus Float32 and curve-sampling slack.
const REACH = Math.hypot(.03, .03) + 2e-3;
let temp, spec, built = 0;

before(async () => {
  temp = await mkdtemp(join(tmpdir(), 'img2-curve-'));
  spec = JSON.parse(await readFile(join(root, 'forge/tests/fixtures/attached_hook.json'), 'utf8'));
});
after(async () => { if (temp) await rm(temp, { recursive: true, force: true }); });

async function claw(edit = () => {}) {
  const input = structuredClone(spec);
  edit(input.componentTree[1]);
  const base = join(temp, `model-${built++}`);
  await writeFile(`${base}.json`, JSON.stringify(input));
  await exec('python3', [join(root, 'forge/stage3_build/generate_threejs_factory.py'), `${base}.json`,
    '--out', `${base}.ts`, '--allow-nonstrict'], { cwd: root });
  // The module lives in the temp directory, where a bare 'three' would not resolve.
  const source = stripTypeScriptTypes(await readFile(`${base}.ts`, 'utf8'))
    .replace(/from '(three[^']*)'/g, (_, name) => `from '${import.meta.resolve(name)}'`);
  await writeFile(`${base}.mjs`, source);
  const { createAttachedHookModel } = await import(pathToFileURL(`${base}.mjs`));
  const model = createAttachedHookModel();
  model.updateMatrixWorld(true);
  const mesh = model.userData.sculptRuntime.meshes.claw;
  const position = mesh.geometry.getAttribute('position');
  const points = Array.from({ length: position.count }, (_, i) =>
    mesh.localToWorld(new Vector3().fromBufferAttribute(position, i)));
  return { type: mesh.geometry.type, points };
}

// The authored centreline in world space: head at y 0.5, claw joint at (-0.25, 0.05, 0) on it.
const centreline = points => new CatmullRomCurve3(points.map(([x, y, z]) => new Vector3(x - .25, y + .55, z)))
  .getPoints(400);
const distance = (point, line) => Math.min(...line.map(other => other.distanceTo(point)));

function assertFollows(points, line) {
  for (const point of points) {
    assert.ok(distance(point, line) <= REACH, `${point.toArray()} is ${distance(point, line)} off the authored curve`);
  }
  for (const target of [line[0], line[200], line.at(-1)]) {
    assert.ok(distance(target, points) <= REACH, `no geometry near ${target.toArray()}`);
  }
}

test('an attached curve-sweep is built along its authored spine', async () => {
  const { type, points } = await claw();
  assert.equal(type, 'ExtrudeGeometry');
  assertFollows(points, centreline(spec.componentTree[1].geometryDescriptor.curveSweep.spine));
});

test('an attached tube is built along its authored path', async () => {
  const { spine } = spec.componentTree[1].geometryDescriptor.curveSweep;
  const { type, points } = await claw(part => {
    part.primitive = 'tube';
    part.geometryDescriptor = { tubePath: { points: spine, radius: .03 } };
  });
  assert.equal(type, 'TubeGeometry');
  assertFollows(points, centreline(spine));
});

test('the same part without a path is still the straight member between its endpoints', async () => {
  const { type, points } = await claw(part => { delete part.geometryDescriptor; });
  assert.equal(type, 'CylinderGeometry');
  const start = new Vector3(-.25, .55, 0), axis = new Vector3(-.3, -.12, 0), length = axis.length();
  axis.normalize();
  for (const point of points) {
    const along = point.clone().sub(start).dot(axis);
    assert.ok(along > -1e-6 && along < length + 1e-6, `${along} is outside the member`);
    assert.ok(point.distanceTo(start.clone().addScaledVector(axis, along)) < .06 + 1e-6);
  }
});
