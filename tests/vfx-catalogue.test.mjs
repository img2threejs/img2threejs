import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtemp, readFile, rm, symlink, writeFile, mkdir } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';

const exporter = fileURLToPath(new URL('../forge/vfx/export_catalogue.mjs', import.meta.url));
const fixture = new URL('../forge/tests/fixtures/vfx/catalogue.json', import.meta.url);

async function setup(t) {
  const temp = await mkdtemp(join(tmpdir(), 'vfx catalogue '));
  t.after(() => rm(temp, { recursive: true, force: true }));
  const runtime = join(temp, 'runtime vfx');
  await mkdir(runtime);
  const expected = JSON.parse(await readFile(fixture, 'utf8'));
  const core = join(runtime, 'core.mjs');
  await writeFile(core, `export const QUALITY = ${JSON.stringify(expected.quality)};\n`);
  for (const meta of expected.modules) {
    await writeFile(join(runtime, `${meta.id}.mjs`), `export const META = ${JSON.stringify(meta)};\n`);
  }
  const output = join(temp, 'vfx-catalogue.json');
  const run = (out = output) => spawnSync(process.execPath, [exporter, runtime, '--out', out], { encoding: 'utf8' });
  return { runtime, output, core, run, expected };
}

test('exports real fixture META plus QUALITY deterministically', async t => {
  const { run, output, expected } = await setup(t);
  const first = run();
  assert.equal(first.status, 0, first.stderr);
  const original = await readFile(output, 'utf8');
  const data = JSON.parse(original);
  assert.deepEqual(data.quality, expected.quality);
  assert.deepEqual(Object.fromEntries(data.modules.map(meta => [meta.id, meta])),
    Object.fromEntries(expected.modules.map(meta => [meta.id, meta])));
  const second = run();
  assert.equal(second.status, 0, second.stderr);
  assert.equal(await readFile(output, 'utf8'), original);
});

test('refuses missing and misidentified modules without replacing the output', async t => {
  const { runtime, output, run, expected } = await setup(t);
  await writeFile(output, 'previous catalogue');
  const sound = join(runtime, 'sound.mjs');
  await rm(sound);
  let result = run();
  assert.notEqual(result.status, 0);
  assert.match(result.stderr, /missing.*sound/i);
  assert.equal(await readFile(output, 'utf8'), 'previous catalogue');
  await writeFile(sound, `export const META = ${JSON.stringify(expected.modules[0])};\n`);
  result = run();
  assert.notEqual(result.status, 0);
  assert.match(result.stderr, /sound.*META\.id/);
  assert.equal(await readFile(output, 'utf8'), 'previous catalogue');
});

test('cannot overwrite runtime inputs', async t => {
  const { core, run } = await setup(t);
  const original = await readFile(core, 'utf8');
  const result = run(core);
  assert.notEqual(result.status, 0);
  assert.match(result.stderr, /output path/);
  assert.equal(await readFile(core, 'utf8'), original);
});

test('refuses any output inside the runtime folder', async t => {
  const { runtime, run } = await setup(t);
  const helper = join(runtime, 'presets.mjs');
  await writeFile(helper, 'export const PRESETS = {};\n');
  const alias = `${runtime}-alias`;
  await symlink(runtime, alias);
  for (const out of [helper, join(alias, 'presets.mjs'), join(runtime, 'new.json'), join(runtime, 'new', 'deep.json')]) {
    const result = run(out);
    assert.notEqual(result.status, 0, out);
    assert.match(result.stderr, /output path.*runtime/, out);
  }
  assert.equal(await readFile(helper, 'utf8'), 'export const PRESETS = {};\n');
  await assert.rejects(readFile(join(runtime, 'new.json')), { code: 'ENOENT' });
  const sibling = run(`${runtime}-catalogue.json`);
  assert.equal(sibling.status, 0, sibling.stderr);
});
