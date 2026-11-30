---
description: Inspect the live img2 plugin catalog and installed plugins, then recommend the minimal plugin ids for a subject without installing them silently.
argument-hint: [subject or plugin id]
---

# Inspect and recommend img2 plugins

Use this command when the user asks which img2 plugin they need, when a domain profile is missing, or before installing any plugin.

Subject or plugin id under consideration, if any: `$ARGUMENTS`.

## 1. Establish the current state

Use the `npx --yes @img2threejs/img2@latest` form for every probe:

```bash
npx --yes @img2threejs/img2@latest --version --json
npx --yes @img2threejs/img2@latest plugins
npx --yes @img2threejs/img2@latest list
```

If the harness is present, also run:

```bash
npx --yes @img2threejs/img2@latest doctor
npx --yes @img2threejs/img2@latest sync --check
```

`list` may report zero registered plugins before setup. `doctor` fails when no harness checkout exists; that is a setup fact, not permission to repair anything silently.

## 2. Compare catalog, installed plugins, and the user's subject

Use the live catalog output as the source of truth. Do not rely on memory for access level, requirements, or plugin ids. As routing hints only:

- CS2 weapon/knife/glove skin → usually `cs2`;
- animated character, GLB skeleton, skinning, clips, action design → usually `character`;
- explicit hosted image-to-GLB mesh reconstruction → usually `img2glb`;
- plugin-contract smoke test → `hello-cube`;
- private environment workflows → `environment` only for authorized users.

A generic object or the built-in non-animated `character` profile needs no img2 plugin. Never install every plugin "just in case".

## 3. Present recommendations before changing anything

Report one compact table:

| plugin | catalog purpose | access | installed? | recommendation |
|---|---|---|---|---|

Then ask for explicit confirmation before any install. With confirmation, install only the confirmed ids:

```bash
npx --yes @img2threejs/img2@latest add <id> --yes
npx --yes @img2threejs/img2@latest list
npx --yes @img2threejs/img2@latest doctor
npx --yes @img2threejs/img2@latest sync --check
```

If no harness exists, do not run `add`; tell the user to run `/img2threejs:setup` first. A private-plugin authentication failure is a user/account setup issue: show the error and stop.

## 4. Finish

Tell the user which plugins were installed or only recommended, which checks passed or failed, and that they must restart Claude Code or start a new session before relying on newly linked img2 domain-plugin skills (`/reload-plugins` reloads Claude plugins, not plain skill-directory links).
