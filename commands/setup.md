---
description: Install or repair the img2 harness for domain plugins, then optionally install explicitly confirmed plugin ids.
argument-hint: [plugin-id ...]
disable-model-invocation: true
---

# Set up the img2 harness for img2threejs

This command changes the user's machine. Before running it, state exactly what will change and ask for confirmation unless the invoking message already gave that confirmation:

- create `${IMG2_HOME:-$HOME/.img2}` with the harness checkout, registry, backups, and generated indexes;
- link an `img2` launcher into a writable standard launcher directory when one is on `PATH`;
- when `~/.claude/` exists, the harness may add that directory to `permissions.additionalDirectories` in `~/.claude/settings.json`;
- install only plugin ids explicitly passed to this command or confirmed in the conversation.

The base img2threejs skill does not require the harness for `generic` or built-in non-animated `character` work.

Plugin ids requested in the invocation, if any: `$ARGUMENTS`. An id typed into this command counts as explicitly requested, but still verify it in the live catalog before installing it. Never add any other id.

## 1. Preflight

Verify the requirements without changing anything:

```bash
node --version
git --version
python3 --version
```

Required: Node.js 18 or newer, Git, Python 3.10 or newer. On Windows, stop and report that the current img2 installer contract supports macOS and Linux.

## 2. Install the harness after confirmation

Use the npx form, never a bare launcher:

```bash
npx --yes @img2threejs/img2@latest install --yes
npx --yes @img2threejs/img2@latest --version --json
npx --yes @img2threejs/img2@latest doctor
```

Non-zero exit: show the output and stop. Do not edit `~/.claude/settings.json`, create launchers, or clone the harness by hand.

## 3. Optionally install explicitly confirmed plugins

List the live catalog first:

```bash
npx --yes @img2threejs/img2@latest plugins
```

Install only ids passed to this command or explicitly confirmed by the user, one at a time:

```bash
npx --yes @img2threejs/img2@latest add <id> --yes
```

After each install attempt, run:

```bash
npx --yes @img2threejs/img2@latest list
npx --yes @img2threejs/img2@latest doctor
npx --yes @img2threejs/img2@latest sync --check
```

Do not install the base img2threejs repository through `img2 add`; it is the core skill, not an img2 domain plugin. Do not install private plugins unless the user confirms they have access.

## 4. Finish

Report what changed, including the harness version, registered plugins, launcher path or npx fallback, any settings change the harness printed, and failed checks. Tell the user to restart Claude Code or start a new session before relying on newly linked img2 domain-plugin skills (`/reload-plugins` reloads Claude plugins, not plain skill-directory links).
