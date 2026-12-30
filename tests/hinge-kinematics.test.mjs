// Runs the emitted factory against the real three package and checks where the panels land.
// Expected positions are closed-form, worked out from the carton's own dimensions.
import assert from 'node:assert/strict';
import { execFile } from 'node:child_process';
import { mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { stripTypeScriptTypes } from 'node:module';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { after, before, test } from 'node:test';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { promisify } from 'node:util';
import { Vector3 } from 'three';

const exec = promisify(execFile);
const root = fileURLToPath(new URL('..', import.meta.url));
const DEG = Math.PI / 180;
// Vertex buffers are Float32; everything else in the chain is double precision.
const VERTEX_EPS = 1e-6;
const EXACT_EPS = 1e-12;
let temp, carton, built = 0;

before(async () => {
  temp = await mkdtemp(join(tmpdir(), 'img2-hinge-'));
  carton = JSON.parse(await readFile(join(root, 'forge/tests/fixtures/hinged_carton.json'), 'utf8'));
});
after(async () => { if (temp) await rm(temp, { recursive: true, force: true }); });

async function build(edit = () => {}) {
  const spec = structuredClone(carton);
  edit(spec, Object.fromEntries(spec.componentTree.map(component => [component.id, component])));
  const base = join(temp, `model-${built++}`);
  await writeFile(`${base}.json`, JSON.stringify(spec));
  await exec('python3', [join(root, 'forge/stage3_build/generate_threejs_factory.py'), `${base}.json`,
    '--out', `${base}.ts`, '--allow-nonstrict'], { cwd: root });
  // The module lives in the temp directory, where a bare 'three' would not resolve.
  const source = stripTypeScriptTypes(await readFile(`${base}.ts`, 'utf8'))
    .replace(/from '(three[^']*)'/g, (_, name) => `from '${import.meta.resolve(name)}'`);
  await writeFile(`${base}.mjs`, source);
  const { createHingedCartonModel } = await import(pathToFileURL(`${base}.mjs`));
  return createHingedCartonModel().userData.sculptRuntime;
}

const world = (object, point) => object.localToWorld(new Vector3(...point));
const vertices = mesh => {
  const position = mesh.geometry.getAttribute('position');
  return Array.from({ length: position.count }, (_, i) =>
    mesh.localToWorld(new Vector3().fromBufferAttribute(position, i)).toArray());
};
function near(actual, expected, eps, label) {
  const got = actual.toArray ? actual.toArray() : actual;
  const off = Math.max(...got.map((value, i) => Math.abs(value - expected[i])));
  assert.ok(off <= eps, `${label}: got ${got}, expected ${expected}`);
}
// Rodrigues' rotation of `point` about the line through `start` and `end`.
function rotateAbout(point, start, end, angle) {
  const length = Math.hypot(...end.map((v, i) => v - start[i]));
  const k = end.map((v, i) => (v - start[i]) / length);
  const r = point.map((v, i) => v - start[i]);
  const kr = [k[1] * r[2] - k[2] * r[1], k[2] * r[0] - k[0] * r[2], k[0] * r[1] - k[1] * r[0]];
  const along = k.reduce((sum, v, i) => sum + v * r[i], 0) * (1 - Math.cos(angle));
  return start.map((s, i) => s + r[i] * Math.cos(angle) + kr[i] * Math.sin(angle) + k[i] * along);
}

test('the angle-0 pose is the pose of the same spec without hinges', async () => {
  const hinged = await build();
  const plain = await build(spec => spec.componentTree.forEach(component => delete component.hinge));
  assert.equal(plain.hinges, undefined);
  assert.deepEqual(Object.keys(hinged.hinges), ['spine', 'cover', 'flap']);
  for (const { id, transform } of carton.componentTree) {
    vertices(hinged.meshes[id]).forEach((point, i) => near(point, vertices(plain.meshes[id])[i], EXACT_EPS, `${id} ${i}`));
    assert.deepEqual(hinged.nodes[id].position.toArray(), transform.position);
    assert.deepEqual(hinged.nodes[id].rotation.toArray().slice(0, 3), transform.rotation);
  }
  near(world(hinged.sockets['cover:latch'], [0, 0, 0]), world(plain.sockets['cover:latch'], [0, 0, 0]).toArray(),
    EXACT_EPS, 'socket');
});

test('a single fold turns the panel about its crease and carries the parts attached to it', async () => {
  const { hinges, meshes, nodes } = await build();
  const closed = Object.fromEntries(Object.entries(meshes).map(([id, mesh]) => [id, vertices(mesh)]));
  for (const degrees of [-180, -90, -37, 0, 15, 90, 180]) {
    const angle = degrees * DEG;
    hinges.spine.rotation.y = angle;
    for (const y of [-1.5, 0, 1.5]) {
      near(world(nodes.spine, [-.3, y, 0]), [-1, y, 0], EXACT_EPS, `crease at ${degrees}`);
      near(world(nodes.spine, [.3, y, 0]), [-1 + .6 * Math.sin(angle), y, .6 * Math.cos(angle)], EXACT_EPS,
        `far edge at ${degrees}`);
    }
    vertices(meshes.back).forEach((point, i) => near(point, closed.back[i], EXACT_EPS, 'back stays'));
    for (const id of ['spine', 'cover', 'flap']) {
      vertices(meshes[id]).forEach((point, i) => near(point,
        rotateAbout(closed[id][i], [-1, -1.5, 0], [-1, 1.5, 0], angle), VERTEX_EPS, `${id} ${i} at ${degrees}`));
    }
  }
  // What was available before: turning the part's own node swings it about its centre, off the crease.
  hinges.spine.rotation.y = 0;
  nodes.spine.rotation.y += Math.PI / 2;
  assert.ok(world(nodes.spine, [-.3, 0, 0]).distanceTo(new Vector3(-1, 0, 0)) > .4);
});

test('spine then cover compose, and two quarter folds lay the carton flat', async () => {
  const { hinges, nodes, sockets } = await build();
  for (const [spine, cover] of [[0, 0], [-90, 0], [0, -90], [-90, -90], [-20, -65], [40, -110]]) {
    const alpha = spine * DEG, phi = (spine + cover) * DEG;
    hinges.spine.rotation.y = alpha;
    hinges.cover.rotation.y = cover * DEG;
    const seam = [-1 + .6 * Math.sin(alpha), 0, .6 * Math.cos(alpha)];
    const label = `${spine}/${cover}`;
    near(world(nodes.spine, [.3, 0, 0]), seam, EXACT_EPS, `spine side of the seam ${label}`);
    near(world(nodes.cover, [-1, 0, 0]), seam, EXACT_EPS, `cover side of the seam ${label}`);
    const edge = [seam[0] + 2 * Math.cos(phi), 0, seam[2] - 2 * Math.sin(phi)];
    near(world(nodes.cover, [1, 0, 0]), edge, EXACT_EPS, `cover edge ${label}`);
    near(world(sockets['cover:latch'], [0, 0, 0]), edge, EXACT_EPS, `socket ${label}`);
  }
  hinges.spine.rotation.y = hinges.cover.rotation.y = -Math.PI / 2;
  near(world(nodes.cover, [1, 1.5, 0]), [-3.6, 1.5, 0], EXACT_EPS, 'open flat');
});

test('restAngleDeg opens the part at build time and is an absolute fold angle', async () => {
  const { hinges, nodes } = await build((_spec, byId) => { byId.flap.hinge.restAngleDeg = 35; });
  const angle = 35 * DEG;
  assert.equal(hinges.flap.rotation.y, angle);
  near(world(nodes.flap, [0, 0, .25]), [0, 1.5, .6], EXACT_EPS, 'flap crease');
  near(world(nodes.flap, [0, 0, -.25]), [0, 1.5 + .5 * Math.sin(angle), .6 - .5 * Math.cos(angle)], EXACT_EPS, 'flap edge');
  hinges.flap.rotation.y = 0;
  near(world(nodes.flap, [0, 0, -.25]), [0, 1.5, .1], EXACT_EPS, 'closed flap edge');
});

test('any axis direction turns by the right-hand rule from axisStart to axisEnd', async () => {
  const start = [.4, -.2, .7];
  for (const direction of [[0, 1, 0], [0, -1, 0], [1, 0, 0], [0, 0, -1], [1, 2, -3], [1e-7, -1, 1e-7],
    [1e-9, -1, 0], [-3e-4, -1, 2e-4], [0, 1e-5, 0]]) {
    const end = start.map((value, i) => value + direction[i]);
    const { hinges, meshes } = await build((_spec, byId) => { byId.spine.hinge = { axisStart: start, axisEnd: end }; });
    const closed = vertices(meshes.spine);
    hinges.spine.rotation.y = 50 * DEG;
    near(world(hinges.spine, [0, 2, 0]), start.map((v, i) => v + 2 * direction[i] / Math.hypot(...direction)),
      1e-10, `hinge +Y for ${direction}`);
    vertices(meshes.spine).forEach((point, i) =>
      near(point, rotateAbout(closed[i], start, end, 50 * DEG), VERTEX_EPS, `axis ${direction} vertex ${i}`));
  }
});

test('a part built from attachment endpoints folds about its hinge too', async () => {
  const lever = {
    id: 'lever', name: 'lever', level: 'macro', role: 'handle', primitive: 'cylinder', parent: 'back', material: 'card',
    transform: { position: [0, 0, 0], rotation: [0, 0, 0] },
    attachment: { parentSocket: 'pin', localStart: [1, 0, 0], localEnd: [3, 0, 0], baseRadius: .1, endRadius: .1,
      contactType: 'hinge', embedDepth: .05, gapTolerance: .01 },
    hinge: { axisStart: [1, 0, -1], axisEnd: [1, 0, 1] },
  };
  const { hinges, meshes } = await build(spec => { spec.componentTree.push(lever); });
  near(world(meshes.lever, [0, 1, 0]), [3, 0, 0], EXACT_EPS, 'closed tip');
  hinges.lever.rotation.y = Math.PI / 2;
  near(world(meshes.lever, [0, -1, 0]), [1, 0, 0], EXACT_EPS, 'pin stays');
  near(world(meshes.lever, [0, 1, 0]), [1, 2, 0], EXACT_EPS, 'open tip');
});
