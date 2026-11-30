#!/usr/bin/env node
// Fast, non-destructive SessionStart notice for the Claude Code plugin.
// It never installs or updates anything; it only remembers the last plugin version
// seen in CLAUDE_PLUGIN_DATA and tells Claude which maintenance command applies.

import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const scriptDir = path.dirname(fileURLToPath(import.meta.url))
const fallbackRoot = path.resolve(scriptDir, '..', '..')
const pluginRoot = process.env.CLAUDE_PLUGIN_ROOT || fallbackRoot
const dataDir = process.env.CLAUDE_PLUGIN_DATA || path.join(os.tmpdir(), `img2threejs-claude-plugin-${process.getuid?.() ?? 'user'}`)
const statePath = path.join(dataDir, 'session-start-state.json')

function readJson(file) {
  try {
    return JSON.parse(fs.readFileSync(file, 'utf8'))
  } catch {
    return null
  }
}

function writeJsonAtomic(file, value) {
  fs.mkdirSync(path.dirname(file), { recursive: true })
  const temporary = `${file}.tmp-${process.pid}`
  fs.writeFileSync(temporary, `${JSON.stringify(value, null, 2)}\n`, 'utf8')
  fs.renameSync(temporary, file)
}

function img2RegistryCount() {
  const home = process.env.IMG2_HOME || path.join(os.homedir(), '.img2')
  const registry = readJson(path.join(home, 'plugins.json'))
  if (!registry || !Array.isArray(registry.plugins)) return null
  return registry.plugins.length
}

function main() {
  const manifest = readJson(path.join(pluginRoot, '.claude-plugin', 'plugin.json'))
  const version = typeof manifest?.version === 'string' && manifest.version ? manifest.version : 'unknown'
  const prior = readJson(statePath)
  const priorVersion = typeof prior?.version === 'string' ? prior.version : null
  if (priorVersion === version) return

  const registered = img2RegistryCount()
  const registeredText = registered === null
    ? 'no img2 registry was found'
    : `${registered} img2 plugin${registered === 1 ? ' is' : 's are'} registered`
  const lines = []
  if (priorVersion) {
    lines.push(`img2threejs Claude Code plugin updated from ${priorVersion} to ${version}.`)
    lines.push(`Tell the user to run /img2threejs:update to update the img2 harness and already-registered img2 plugins (${registeredText}). This notice did not install or update anything.`)
  } else {
    lines.push(`img2threejs Claude Code plugin ${version} is active.`)
    lines.push(`Tell the user about /img2threejs:setup once if they need img2 domain plugins; use /img2threejs:plugins to compare the live catalog with installed plugins and choose only the plugins needed for the subject (${registeredText}).`)
  }
  writeJsonAtomic(statePath, { version, writtenAt: new Date().toISOString() })
  process.stdout.write(`${lines.join('\n')}\n`)
}

try {
  main()
} catch {
  // A SessionStart hook must never block or noisy-fail a session because of a local
  // bookkeeping problem. The maintenance commands remain available without the notice.
}
