import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import test from 'node:test'

const script = fileURLToPath(new URL('./session-start.mjs', import.meta.url))

function fixture(version) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'img2-claude-hook-'))
  const pluginRoot = path.join(root, 'plugin')
  const dataDir = path.join(root, 'data')
  const img2Home = path.join(root, 'img2')
  fs.mkdirSync(path.join(pluginRoot, '.claude-plugin'), { recursive: true })
  fs.writeFileSync(path.join(pluginRoot, '.claude-plugin', 'plugin.json'), JSON.stringify({ version }))
  fs.mkdirSync(img2Home, { recursive: true })
  fs.writeFileSync(path.join(img2Home, 'plugins.json'), JSON.stringify({ version: 1, plugins: [{ id: 'cs2' }, { id: 'character' }] }))
  return { root, pluginRoot, dataDir, img2Home }
}

function run(env, extraEnv = {}) {
  return spawnSync(process.execPath, [script], {
    encoding: 'utf8',
    env: { ...process.env, ...env, ...extraEnv },
  })
}

test('first run announces activation once, then stays silent', () => {
  const { root, pluginRoot, dataDir, img2Home } = fixture('9.9.9')
  try {
    const env = { CLAUDE_PLUGIN_ROOT: pluginRoot, CLAUDE_PLUGIN_DATA: dataDir, IMG2_HOME: img2Home }
    const first = run(env)
    assert.equal(first.status, 0, first.stderr)
    assert.match(first.stdout, /img2threejs Claude Code plugin 9\.9\.9 is active/)
    assert.match(first.stdout, /2 img2 plugins are registered/)
    const second = run(env)
    assert.equal(second.status, 0, second.stderr)
    assert.equal(second.stdout, '')
  } finally {
    fs.rmSync(root, { recursive: true, force: true })
  }
})

test('a version change announces the bounded update command', () => {
  const { root, pluginRoot, dataDir, img2Home } = fixture('9.9.8')
  try {
    const env = { CLAUDE_PLUGIN_ROOT: pluginRoot, CLAUDE_PLUGIN_DATA: dataDir, IMG2_HOME: img2Home }
    assert.equal(run(env).status, 0)
    fs.writeFileSync(path.join(pluginRoot, '.claude-plugin', 'plugin.json'), JSON.stringify({ version: '9.9.9' }))
    const changed = run(env)
    assert.equal(changed.status, 0, changed.stderr)
    assert.match(changed.stdout, /updated from 9\.9\.8 to 9\.9\.9/)
    assert.match(changed.stdout, /\/img2threejs:update/)
    assert.match(changed.stdout, /did not install or update anything/)
  } finally {
    fs.rmSync(root, { recursive: true, force: true })
  }
})
