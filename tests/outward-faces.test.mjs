// Builds emitted parts with the real three package and checks that their faces and normals point outwards.
import assert from 'node:assert/strict';
import { execFile } from 'node:child_process';
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { stripTypeScriptTypes } from 'node:module';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { after, before, test } from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { promisify } from 'node:util';

const exec = promisify(execFile);
const root = fileURLToPath(new URL('..', import.meta.url));
let temp, spec, built = 0;

before(async () => {
  temp = await mkdtemp(join(tmpdir(), 'img2-faces-'));
  spec = JSON.parse(await readFile(join(root, 'forge/tests/fixtures/attached_hook.json'), 'utf8'));
});
after(async () => { if (temp) await rm(temp, { recursive: true, force: true }); });

// Signed volume (negative when the faces look inwards), bounds, and how many normals oppose their face.
async function measure(primitive, geometryDescriptor = {}, scale = [1, 1, 1]) {
  const input = structuredClone(spec);
  const part = input.componentTree[1];
  delete part.attachment;
  const transform = { position: [0, 0, 0], rotation: [0, 0, 0], scale };
  Object.assign(part, { primitive, geometryDescriptor, transform });
  const base = join(temp, `model-${built++}`);
  await writeFile(`${base}.json`, JSON.stringify(input));
  await exec('python3', [join(root, 'forge/stage3_build/generate_threejs_factory.py'), `${base}.json`,
    '--out', `${base}.ts`, '--allow-nonstrict'], { cwd: root });
  const source = stripTypeScriptTypes(await readFile(`${base}.ts`, 'utf8'))
    .replace(/from '(three[^']*)'/g, (_, name) => `from '${import.meta.resolve(name)}'`);
  await writeFile(`${base}.mjs`, source);
  const { createAttachedHookModel } = await import(pathToFileURL(`${base}.mjs`));
  const { geometry } = createAttachedHookModel().userData.sculptRuntime.meshes.claw;
  const { position, normal } = geometry.attributes;
  const index = geometry.getIndex();
  const at = (attribute, i) => [attribute.getX(i), attribute.getY(i), attribute.getZ(i)];
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const sub = (a, b) => a.map((value, i) => value - b[i]);
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  let volume = 0, opposed = 0;
  for (let i = 0; i < (index ?? position).count; i += 3) {
    const corners = [i, i + 1, i + 2].map(k => index ? index.getX(k) : k);
    const [a, b, c] = corners.map(k => at(position, k));
    const face = cross(sub(b, a), sub(c, a));
    volume += dot(a, cross(b, c)) / 6;
    if (Math.hypot(...face) > 1e-7 && corners.reduce((sum, k) => sum + dot(at(normal, k), face), 0) <= 0) opposed += 1;
  }
  const axes = [0, 1, 2].map(k => Array.from({ length: position.count }, (_, i) => at(position, i)[k]));
  const bounds = [Math.min, Math.max].map(pick => axes.map(values => pick(...values)));
  return { volume, opposed, bounds };
}

const BOTTLE = [[0, -.5], [.3, -.5], [.3, .1], [.1, .3], [.1, .5], [0, .5]];
const PLATE = { points: [[0, 0], [0, .1], [.2, 0]], depth: .1 };
const PARTS = [['box'], ['cylinder'], ['ellipsoid'], ['lathe', { latheProfile: { points: BOTTLE } }],
  ['extrude', { profile2D: PLATE }]];

test('a mirrored part keeps its faces and normals outwards', async () => {
  for (const [primitive, descriptor] of PARTS) {
    const plain = await measure(primitive, descriptor, [1, 2, .5]);
    assert.ok(plain.volume > 0 && plain.opposed === 0, `${primitive} before mirroring`);
    for (const scale of [[-1, 2, .5], [1, -2, .5], [-1, -2, -.5], [-1, -2, .5]]) {
      const mirrored = await measure(primitive, descriptor, scale);
      assert.ok(Math.abs(mirrored.volume - plain.volume) < 1e-5, `${primitive} ${scale}: volume ${mirrored.volume}`);
      assert.equal(mirrored.opposed, 0, `${primitive} ${scale}: normals against their faces`);
    }
  }
});

test('a lathe profile may be written in either direction', async () => {
  // A hollow sleeve: outer wall, rim, bore, rim.
  const sleeve = [[.2, -.5], [.3, -.5], [.3, .5], [.2, .5], [.2, -.5]];
  for (const points of [BOTTLE, sleeve, BOTTLE.slice(1, -1)]) {
    const up = await measure('lathe', { latheProfile: { points } });
    const down = await measure('lathe', { latheProfile: { points: points.toReversed() } });
    assert.ok(up.volume > .01);
    assert.ok(Math.abs(up.volume - down.volume) < 1e-5, `${down.volume} against ${up.volume}`);
    assert.deepEqual([up.opposed, down.opposed], [0, 0]);
    assert.deepEqual(down.bounds, up.bounds);
  }
});
