// Type-checks the emitted animation runtime against the three.js types this repository pins.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtemp, readFile, rm, symlink, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { after, before, test } from 'node:test';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('..', import.meta.url));
// One clip for each loop value the emitter accepts: measured, measured as not looping, not measured.
const EMIT = `
import sys
sys.path.insert(0, sys.argv[1])
from emit_animation_runtime import emit_animation_runtime
clip = lambda name, loop: {"id": name, "label": name, "sourceName": name, "duration": 1.5, "loop": loop}
sys.stdout.write(emit_animation_runtime([clip("walk", True), clip("wave", False), clip("unknown", None)]))
`;
// The checks that the img2threejs-showcase tsconfig turns on, where emitted modules are built.
const compilerOptions = {
  target: 'ES2020', module: 'ESNext', moduleResolution: 'bundler', lib: ['DOM', 'DOM.Iterable', 'ES2020'],
  types: ['three'], skipLibCheck: true, isolatedModules: true, noEmit: true, strict: true,
  noUnusedLocals: true, noUnusedParameters: true, noFallthroughCasesInSwitch: true,
};
let temp;

before(async () => {
  temp = await mkdtemp(join(tmpdir(), 'img2-animation-types-'));
  await symlink(join(root, 'node_modules'), join(temp, 'node_modules'), 'junction');
  await writeFile(join(temp, 'tsconfig.json'), JSON.stringify({ compilerOptions, files: ['animation.ts'] }));
});
after(async () => { if (temp) await rm(temp, { recursive: true, force: true }); });

test('the pinned types describe the pinned three.js release', async () => {
  const { devDependencies } = JSON.parse(await readFile(join(root, 'package.json'), 'utf8'));
  const release = version => version.split('.').slice(0, 2).join('.');
  assert.equal(release(devDependencies['@types/three']), release(devDependencies.three));
});

test('the emitted animation runtime type-checks', async () => {
  const emitted = spawnSync('python3', ['-c', EMIT, join(root, 'forge/stage5_rig')], { encoding: 'utf8' });
  assert.equal(emitted.status, 0, emitted.stderr);
  await writeFile(join(temp, 'animation.ts'), emitted.stdout);
  const checked = spawnSync(process.execPath, [join(root, 'node_modules/typescript/bin/tsc'), '-p', temp],
    { cwd: temp, encoding: 'utf8' });
  assert.equal(checked.status, 0, checked.stdout + checked.stderr);
});
