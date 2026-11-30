---
description: Update the img2 harness and already-registered img2 plugins after an img2threejs plugin update, then report plugin recommendations.
argument-hint: [--ref vX.Y.Z]
disable-model-invocation: true
---

# Update the img2threejs ecosystem

Run this as a bounded maintenance procedure. It updates infrastructure that is already installed. It does **not** install new img2 plugins and it does **not** edit dotfiles by hand.

User-supplied arguments, if any: `$ARGUMENTS`. Only a semantic tag explicitly passed as `--ref vX.Y.Z` may be forwarded to the base skill CLI; never invent one.

Standing rules:

- Use the exact `npx --yes …@latest` forms below. Never use a bare `img2threejs` or `img2` command: an old launcher on `PATH` runs old code.
- Do not pass `--ref` unless the user supplied a tag in this invocation. Branch names and short SHAs are invalid.
- Do not move, delete, re-link, or edit files yourself when a CLI refuses. Show the CLI output and stop for that item.
- If a command is blocked by the host, network, sandbox, or permissions, show the exact command and stop that item; do not retry a different way.
- Claude Code plugin updates are applied by Claude Code itself (`claude plugin marketplace update img2threejs`, then `claude plugin update img2threejs@img2threejs`, or the `/plugin` manager). If the user has not reloaded yet, tell them to run `/reload-plugins` or start a new session after this procedure.

## 1. Update legacy skill links, when they exist

Run:

```bash
npx --yes img2threejs@latest --version
npx --yes img2threejs@latest doctor
```

Interpret every `doctor` host line independently:

- `(no link)`: nothing to do for that host. A Claude Code plugin install does not require the legacy `~/.claude/skills/img2threejs` link.
- `managed → …` or a dangling-link error that the installed CLI version documents as replaceable: update that host with `npx --yes img2threejs@latest update --host <host>`. If the user explicitly supplied `--ref vX.Y.Z` in this invocation, append that exact `--ref vX.Y.Z`.
- `unmanaged → <path>` where `<path>` is the user's own img2threejs git clone: run `git -C <path> pull --ff-only`; if it fails, stop for that host.
- `unmanaged → <path>` anything else, or an invalid skill other than a dangling link: stop for that host and let the user decide.

Never run update without `--host` when any host is unmanaged; one unmanaged host must not block or surprise the others.

## 2. Update the img2 harness and registered plugins, when the harness exists

Check for `${IMG2_HOME:-$HOME/.img2}/plugins.json` or `${IMG2_HOME:-$HOME/.img2}/harness`. If neither exists, do not install the harness here; report that `/img2threejs:setup` is the setup command and continue to step 3.

When either exists, run:

```bash
npx --yes @img2threejs/img2@latest update
npx --yes @img2threejs/img2@latest list
npx --yes @img2threejs/img2@latest doctor
npx --yes @img2threejs/img2@latest sync --check
```

Stop the harness/plugin part on the first non-zero `update` exit. A read-only `doctor`, `list`, or `sync --check` failure is evidence to report, not something to repair by hand. Harness 0.4.x updates plugins only; harness 0.5.0+ can also update the harness checkout. Report any printed skip reason verbatim.

## 3. Suggest, but never auto-install, domain plugins

Run the live catalog probe:

```bash
npx --yes @img2threejs/img2@latest plugins
```

Compare the catalog with `img2 list` from step 2. Recommend only plugins relevant to the user's stated subject or workflow:

- `character` for animated-character rigging, skeleton, clips, and action design;
- `cs2` for Counter-Strike 2 weapon, knife, or glove skins;
- `img2glb` only when the user explicitly wants a GLB mesh through the hosted reconstruction service;
- `hello-cube` only for a contract smoke test;
- `environment` only when the user knows they have authorized access to that private plugin.

Do not recommend installing everything. Do not run `img2 add` in this command. If a recommendation is missing, tell the user to run `/img2threejs:plugins <subject or plugin id>` or ask for confirmation first.

## 4. Report

Finish with a compact table or bullets:

- Claude Code plugin reload still needed: yes/no/unknown;
- legacy skill links updated, skipped, or blocked per host;
- harness update result and version evidence when available;
- registered img2 plugins updated or skipped;
- catalog suggestions not installed;
- exact commands or errors the user must act on.
