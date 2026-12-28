// Shared by the browser tests: serves the checkout and opens one software-rendered browser.
import { readFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';
import { pathToFileURL } from 'node:url';

const three = dirname(createRequire(import.meta.url).resolve('three'));
// Other Three.js releases to check: package folders separated by commas, for example one holding three@0.160.1.
export const releases = (process.env.IMG2_VFX_THREE ?? '').split(',').filter(Boolean);
const allowed = /^\/(?:docs\/examples\/weapon-ultimate\.(?:html|mjs)|runtime\/(?:vfx|scripts)\/[a-z-]+\.mjs)$/;

export async function openBrowser() {
  const server = createServer(async (req, res) => {
    const { pathname } = new URL(req.url, 'http://localhost');
    if (pathname === '/') return res.writeHead(200, { 'Content-Type': 'text/html' }).end('<!doctype html><meta charset="utf-8"><title>VFX</title>');
    if (pathname === '/favicon.ico') return res.writeHead(204).end();
    const file = allowed.test(pathname) ? new URL(`..${pathname}`, import.meta.url)
      : /^\/node_modules\/three\/build\/three\.(?:module|core)\.js$/.test(pathname) ? join(three, pathname.split('/').at(-1))
      : /^\/releases\/\d+\/three\.(?:module|core)\.js$/.test(pathname) ? join(releases[pathname.split('/')[2]] ?? '', 'build', pathname.split('/').at(-1)) : null;
    try {
      if (!file) throw new Error('Not found');
      const body = await readFile(file);
      res.writeHead(200, { 'Content-Type': pathname.endsWith('.html') ? 'text/html' : 'text/javascript' }).end(body);
    } catch { res.writeHead(404).end(); }
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  const args = ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--autoplay-policy=user-gesture-required'];
  const cloak = process.env.IMG2_ACTION_CLOAK_MODULE;
  const browser = cloak ? await (await import(pathToFileURL(cloak))).launch({ args, stealthArgs: false })
    : await (await import('playwright-core')).chromium.launch({ args });
  const origin = `http://127.0.0.1:${server.address().port}`;
  return {
    async page(path, options) {
      const page = await browser.newPage(options), errors = [];
      page.on('pageerror', error => errors.push(error.message));
      page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
      await page.goto(origin + path);
      return { page, errors };
    },
    async close() { await browser.close(); await new Promise(resolve => server.close(resolve)); },
  };
}
