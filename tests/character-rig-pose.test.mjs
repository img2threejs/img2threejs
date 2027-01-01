// Runs an emitted character against the real three package, turns one joint and checks where the skin goes.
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
const EPS = 1e-6;                       // vertex and weight buffers are Float32; the figure is about 2 units tall
let temp, built = 0;

before(async () => {
  temp = await mkdtemp(join(tmpdir(), 'img2-pose-'));
  // The factory draws its textures on a canvas. Their pixels do not matter here.
  const context = new Proxy({}, { get: (_, key) => key === 'createImageData' || key === 'getImageData'
    ? (...size) => ({ data: new Uint8ClampedArray(size.at(-2) * size.at(-1) * 4) }) : () => context });
  globalThis.document ??= { createElement: () => ({ width: 0, height: 0, style: {}, getContext: () => context }) };
});
after(async () => { if (temp) await rm(temp, { recursive: true, force: true }); });

async function build(jointAngles = {}, edit = () => {}) {
  const base = join(temp, `figure-${built++}`);
  await exec('python3', [join(root, 'forge/stage2_spec/new_pre_spec_assessment.py'), 'Posed Figure', '--out', `${base}-a.json`],
    { cwd: root });
  const assessment = JSON.parse(await readFile(`${base}-a.json`, 'utf8'));
  Object.assign(assessment.preSpecAssessment.anatomy, { applies: true, pose: { jointAngles } });
  await writeFile(`${base}-a.json`, JSON.stringify(assessment));
  await exec('python3', [join(root, 'forge/stage2_spec/new_sculpt_spec.py'), 'Posed Figure', '--character',
    '--assessment', `${base}-a.json`, '--out', `${base}.json`], { cwd: root });
  const spec = JSON.parse(await readFile(`${base}.json`, 'utf8'));
  edit(spec);
  await writeFile(`${base}.json`, JSON.stringify(spec));
  await exec('python3', [join(root, 'forge/stage3_build/generate_threejs_factory.py'), `${base}.json`,
    '--out', `${base}.ts`, '--allow-nonstrict'], { cwd: root });
  // The module lives in the temp directory, where a bare 'three' would not resolve.
  const source = stripTypeScriptTypes(await readFile(`${base}.ts`, 'utf8'))
    .replace(/from '(three[^']*)'/g, (_, name) => `from '${import.meta.resolve(name)}'`);
  await writeFile(`${base}.mjs`, source);
  const { createPosedFigureModel } = await import(pathToFileURL(`${base}.mjs`));
  const model = createPosedFigureModel({ textureSize: 4 });
  model.updateMatrixWorld(true);
  return { model, meshes: model.userData.sculptRuntime.meshes, bones: model.userData.rig.bones };
}

const skin = mesh => {
  mesh.skeleton?.update();
  const position = mesh.geometry.getAttribute('position');
  return Array.from({ length: position.count }, (_, i) => {
    const point = new Vector3().fromBufferAttribute(position, i);
    if (mesh.isSkinnedMesh) mesh.applyBoneTransform(i, point);
    return mesh.localToWorld(point);
  });
};
// How far `after` is from where one bone, moving on its own, takes `before`.
function offFrom(bone, restBone, before, after) {
  const move = bone.matrixWorld.clone().multiply(restBone.matrixWorld.clone().invert());
  return Math.max(...before.map((point, i) => point.clone().applyMatrix4(move).distanceTo(after[i])));
}
const NECK = [25, 30, 10], FACE = ['nose', 'mouth', 'brow-l', 'brow-r', 'ear-l', 'eye-l', 'hair'];

test('turning the neck moves the head, the face and the upper end of the neck as one piece', async () => {
  const rest = await build(), posed = await build({ neck: NECK });
  assert.ok(Math.abs(posed.bones.neck.rotation.y - 30 * DEG) < EPS);
  for (const id of ['head', ...FACE]) {
    assert.ok(offFrom(posed.bones.head, rest.bones.head, skin(rest.meshes[id]), skin(posed.meshes[id])) < EPS, id);
  }
  const before = skin(rest.meshes.neck), after = skin(posed.meshes.neck);
  const [low, high] = [Math.min(...before.map(p => p.y)), Math.max(...before.map(p => p.y))];
  const at = keep => { const s = before.map((p, i) => [p, after[i]]).filter(([p]) => keep((p.y - low) / (high - low)));
    return [s.map(p => p[0]), s.map(p => p[1])]; };
  assert.ok(offFrom(posed.bones.head, rest.bones.head, ...at(t => t > .99)) < EPS, 'the rim inside the skull');
  assert.ok(offFrom(posed.bones.chest, rest.bones.chest, ...at(t => t < .01)) < EPS, 'the rim inside the chest');
});

test('turning the wrist moves the palm and the fingers as one piece', async () => {
  const rest = await build(), posed = await build({ leftWrist: [60, 0, 20] });
  for (const id of ['hand-l', 'thumb-l-1', 'thumb-l-3', 'middle-l-1', 'little-l-3']) {
    assert.ok(offFrom(posed.bones['hand-l'], rest.bones['hand-l'], skin(rest.meshes[id]), skin(posed.meshes[id])) < EPS, id);
  }
});

test('bending one finger leaves the palm and the other fingers where they are', async () => {
  const { model, meshes, bones } = await build();
  const ids = ['hand-l', 'middle-l-1', 'middle-l-3', 'thumb-l-2'], before = ids.map(id => skin(meshes[id]));
  bones['index-l-1'].rotation.x = 1.2;
  model.updateMatrixWorld(true);
  ids.forEach((id, k) => skin(meshes[id]).forEach((point, i) => assert.ok(point.distanceTo(before[k][i]) < EPS, id)));
});

test('the rest pose does not depend on the skin rule, and a rig without one keeps its weights', async () => {
  const ruled = await build(), plain = await build({}, spec => spec.rig.bones.forEach(bone => delete bone.skin));
  for (const id of Object.keys(ruled.meshes)) {
    const other = skin(plain.meshes[id]);
    skin(ruled.meshes[id]).forEach((point, i) => assert.ok(point.distanceTo(other[i]) < EPS, id));
  }
  const weights = mesh => [...mesh.geometry.getAttribute('skinWeight').array];
  assert.deepEqual(weights(ruled.meshes.chest), weights(plain.meshes.chest));
  assert.notDeepEqual(weights(ruled.meshes.head), weights(plain.meshes.head));
});

test('turning a bone at runtime takes the face, the sockets and the pivots with it', async () => {
  for (const pose of [{}, { neck: NECK }]) {
    const { model, meshes, bones } = await build(pose);
    const { nodes, sockets } = model.userData.sculptRuntime;
    const things = Object.values({ ...nodes, ...sockets });
    const old = bones.head.matrixWorld.clone(), body = nodes.pelvis.matrixWorld.clone();
    const before = FACE.map(id => skin(meshes[id]));
    const onHead = things.filter(thing => {
      for (let up = thing; up; up = up.parent) if (up === nodes.head) return true;
      return false;
    });
    assert.ok(onHead.length > FACE.length);
    const places = onHead.map(thing => thing.getWorldPosition(new Vector3()));
    bones.head.rotation.set(.3, .7, 0);
    bones.neck.rotation.x += .2;
    model.updateMatrixWorld(true);
    const move = bones.head.matrixWorld.clone().multiply(old.invert());
    FACE.forEach((id, k) => skin(meshes[id]).forEach((point, i) =>
      assert.ok(point.distanceTo(before[k][i].clone().applyMatrix4(move)) < EPS, id)));
    onHead.forEach((thing, i) =>
      assert.ok(thing.getWorldPosition(new Vector3()).distanceTo(places[i].applyMatrix4(move)) < EPS, thing.name));
    assert.deepEqual(nodes.pelvis.matrixWorld.toArray(), body.toArray());
    // Joints are written with five decimals, and a fingertip hangs on nine of them.
    for (const [id, bone] of Object.entries(bones)) {
      assert.ok(nodes[id].getWorldPosition(new Vector3()).distanceTo(bone.getWorldPosition(new Vector3())) < 1e-4, id);
    }
  }
});

test('a bone called root does not take the model itself', async () => {
  const { model, bones } = await build({}, spec => {
    // Without a component of that name, nodes.root is the model.
    spec.componentTree = spec.componentTree.filter(component => component.id !== 'root');
    spec.componentTree.forEach(component => { if (component.parent === 'root') component.parent = null; });
    spec.rig.bones.push({ id: 'root', parent: null, jointPos: [0, 0, 0], tipPos: [0, .3, 0], component: 'root', role: 'skinned', chain: 'spine' });
    spec.rig.bones.find(bone => bone.id === 'pelvis').parent = 'root';
  });
  assert.equal(bones.root.parent, model);
  assert.equal(model.parent, null);
  assert.equal(bones.pelvis.parent, bones.root);
});
