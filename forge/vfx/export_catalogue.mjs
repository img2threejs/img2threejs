// Offline exporter for the integrated runtime. Import trusted local modules only.
import { mkdir, realpath, stat, writeFile } from 'node:fs/promises';
import { basename, dirname, join, relative, isAbsolute, resolve, sep } from 'node:path';
import { pathToFileURL } from 'node:url';

const IDS = ['lightning', 'fire', 'smoke', 'weapon-trail', 'shockwave', 'destruction',
  'energy', 'particles', 'atmosphere', 'spirit', 'camera-fx', 'sound'];

// Resolve links in the part of the path that exists; the file or its folders may not exist yet.
async function realOutput(path) {
  try {
    return await realpath(path);
  } catch (error) {
    if (error.code !== 'ENOENT' || dirname(path) === path) throw error;
    return join(await realOutput(dirname(path)), basename(path));
  }
}

async function main([runtime, option, out, ...extra]) {
  if (!runtime || option !== '--out' || !out || extra.length) {
    throw new Error('usage: node forge/vfx/export_catalogue.mjs <runtime/vfx> --out <vfx-catalogue.json>');
  }
  const files = await Promise.all(['core', ...IDS].map(async id => {
    try {
      return await realpath(resolve(runtime, `${id}.mjs`));
    } catch (error) {
      if (error.code !== 'ENOENT') throw error;
      throw new Error(`missing runtime module ${id}.mjs`);
    }
  }));
  const output = resolve(out);
  const inside = relative(await realpath(runtime), await realOutput(output));
  if (!isAbsolute(inside) && inside !== '..' && !inside.startsWith(`..${sep}`)) {
    throw new Error(`output path is inside the runtime folder: ${out}`);
  }
  const target = await stat(output, { bigint: true }).catch(error => {
    if (error.code !== 'ENOENT') throw error;
    return null;
  });
  if (target) {
    for (const file of files) {
      const input = await stat(file, { bigint: true });
      if (input.dev === target.dev && input.ino === target.ino) {
        throw new Error(`output path aliases a runtime module: ${out}`);
      }
    }
  }
  const [{ QUALITY }, ...entries] = await Promise.all(files.map(file => import(pathToFileURL(file).href)));
  if (!QUALITY || typeof QUALITY !== 'object' || Array.isArray(QUALITY)) {
    throw new Error('core.mjs must export QUALITY');
  }
  const modules = entries.map(({ META }, index) => {
    const id = IDS[index];
    if (META?.id !== id) throw new Error(`${id}.mjs must export META.id ${JSON.stringify(id)}`);
    return META;
  });
  await mkdir(dirname(output), { recursive: true });
  await writeFile(output, `${JSON.stringify({ modules, quality: QUALITY }, null, 2)}\n`);
  console.log(`wrote ${output} (${modules.length} modules)`);
}

try {
  await main(process.argv.slice(2));
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
