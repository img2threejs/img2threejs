<div align="center">

<img src="assets/logo.svg" width="112" height="104" alt="img2threejs logo" />

# img2threejs

**Turn one photo into a Three.js model you can edit part by part.**

Ask for procedural or editable code and your agent builds the object from one photo with local tools and no mesh provider. It checks how the visible parts join, how fine detail responds to changing light and which parts the photo leaves uncertain. It shows real close-ups and labels what it inferred, and a run may end with open questions instead of a finished model. Jev is optional, and `--profile` picks the path explicitly. [Try it with one photo](#try-it-with-one-photo).

A plain request keeps the existing default. That is a textured GLB when an image-to-3D generator is configured (the generator makes the mesh and PBR textures, Blender cleans and renders it, the host model reviews likeness), and procedural code otherwise. A configured generator is not permission for a paid call.

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-2.0.1-green.svg)](CHANGELOG.md)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)
[![Runtime](https://img.shields.io/badge/runtime-Three.js-000000.svg)](https://threejs.org)
[![Tooling](https://img.shields.io/badge/tooling-Python%203.10%2B%20stdlib-3776ab.svg)](forge)
[![Sponsor](https://img.shields.io/badge/Sponsor-Ko--fi-FF5E5B.svg?logo=kofi&logoColor=white)](https://ko-fi.com/iamnick)
[![Scripts](https://img.shields.io/badge/scripts-forge%20%2F%20scripts-3776ab.svg)](scripts)
[![Sponsored by MiniMax](https://img.shields.io/badge/Sponsored%20by-MiniMax-000000.svg?labelColor=1a1a1a&logo=MiniMax&logoColor=white)](https://platform.minimax.io/subscribe/token-plan)
[![Sponsored by Atlas Cloud](https://img.shields.io/badge/Sponsored%20by-Atlas%20Cloud-000000.svg?labelColor=1a1a1a&logo=data:image/svg%2Bxml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCA4NDUuOTUgNzkyIj48cGF0aCBmaWxsPSIjZmZmIiBkPSJNNzEyLjA1LDU5NC4zTDQyMi45OCwxNS40NiwxMzMuOSw1OTQuM2wtOTEuMDEsMTgyLjI1YzU3LjE4LTM0LjU1LDExOS40OS02MS40LDE4NS40NC03OS40NSw2Mi4wMi0xNi45NywxMjcuMjQtMjYuMjEsMTk0LjY1LTI2LjIxLDM0LjY5LDAsNjguNzksMi40OSwxMDIuMTksNy4xOGwtNjUuNzItMTQxLjc2Yy0xOC42MS0zLjIzLTEwMS4yOC0zLjIzLTE2MS44Myw5Ljg0bDEyNS4zNi0yNzMuMTYsMTk0LjY1LDQyNC4xMmMuMzUuMS42OS4yMSwxLjAzLjMsNjUuNTcsMTguMDQsMTI3LjUzLDQ0Ljc4LDE4NC40MSw3OS4xNGwtOTEuMDEtMTgyLjI1WiIvPjwvc3ZnPg%3D%3D)](https://www.atlascloud.ai/console/coding-plan)
[![Sponsored by Tripo](https://img.shields.io/badge/Sponsored%20by-Tripo-000000.svg?labelColor=1a1a1a&logo=data:image/svg%2Bxml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgZmlsbC1ydWxlPSJldmVub2RkIj48cGF0aCBmaWxsPSIjZmFjZTAwIiBkPSJNMTIuNjYxIDQuNzUyYS4wNC4wNCAwIDAwLS4wMTMtLjA1NS4wMzguMDM4IDAgMDAtLjAyLS4wMDVINi40OTZhLjE5LjE5IDAgMDEtLjE2NS0uMDkyTDQuMjQ1IDEuMDUyYS4wMzQuMDM0IDAgMDEuMDE0LS4wNDdBLjAzOC4wMzggMCAwMTQuMjc1IDFjNS40OTIgMCAxMC43MzMgMCAxNS43MjEuMDAyIDIuMDg5IDAgMy42OTkgMS41NCA0LjAwMyAzLjU5OC4wMDguMDYyLS4wMTkuMDkyLS4wOC4wOTJoLTYuNjdhLjIwNC4yMDQgMCAwMC0uMTc0LjFjLTEuNDE0IDIuNDEtMi44MiA0LjgwMy00LjIxOCA3LjE3OC0uMjguNDcyLS45Mi42Mi0xLjM3My4zNDItLjE5LS4xMTYtLjM1Ny0uMzA0LS41MDItLjU2MWEzNy45MTcgMzcuOTE3IDAgMDAtLjg4Mi0xLjQ4OWMtLjIyMi0uMzU2LS4yMzQtLjcwNy0uMDM1LTEuMDUyYTY2MS43NyA2NjEuNzcgMCAwMTIuNTk3LTQuNDZ2LjAwMnoiLz48cGF0aCBmaWxsPSIjZmZmIiBkPSJNMTAuNzcyIDE2Ljk4NmMuNTcuOTcyIDEuOTM1LjkxNiAyLjQ4OS0uMDI4TDE5IDcuMTY0YS4xMjcuMTI3IDAgMDEuMTE2LS4wNjdoNC4yM2MuMDE3IDAgLjAzLjAxNC4wMjguMDMgMCAuMDA1LS4wMDEuMDEtLjAwMy4wMTMtMi42MDUgNC40MzItNS4yMzIgOC45MDYtNy44OCAxMy40Mi0xLjI4MyAyLjE5MS00LjI3OCAyLjUxNy02LjE3OS45NDctLjMwOC0uMjU0LS42NjUtLjcyNy0xLjA2OS0xLjQxNy0yLjUyNS00LjMyNC01LjA5OC04LjcxLTcuNzItMTMuMTYyLTEuMDYzLTEuODAzLS40MjQtMy45NDcgMS4xOS01LjIuMDUzLS4wNDEuMDk1LS4wMzMuMTI5LjAyMyAyLjkwNSA0Ljk1IDUuODgyIDEwLjAyOSA4LjkzIDE1LjIzNnoiLz48L3N2Zz4%3D)](https://www.tripo3d.ai/)
[![Sponsored by Hyper3D](https://img.shields.io/badge/Sponsored%20by-Hyper3D-000000.svg?labelColor=1a1a1a&logo=data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAYAAABzenr0AAAAAXNSR0IArs4c6QAAAERlWElmTU0AKgAAAAgAAYdpAAQAAAABAAAAGgAAAAAAA6ABAAMAAAABAAEAAKACAAQAAAABAAAAIKADAAQAAAABAAAAIAAAAACshmLzAAADlElEQVRYCeWWbWiOURjH9wzDZoYs5i3aF%2FEBiTYZRQ35qGxS%2B2AoFNoHRcl7vlETGcWX1aLkLbKsJTNiXmpKpExt5v2lGWNte%2Fz%2Bd%2Ff9dO6z57mfe08p5arfc851netc57rP23PS0v53iYSZgGg0Ogy%2F5VACU%2BAnnIlEIjWUf1cYvAgaIZ7sxxjqI1LKkuCb4Ue8kV1bB%2BXElIIn60TgLdDnDhRULEsWa8DtjKZp7woa1W37TTljwAMEdSBgFjS5AyQrzuOQ7jKCcnBQ7FBtBCmHZPIdh0oYpaCUObATnoCS3wPzwwzo28F0GkKnezDX7fyJ8gF8hT54Bc3wmCP4mtIn9C%2FCcBbyoQv2QSW%2BqicXAhRAL7yFU3AI6uEoTE8ewZmNqfg%2BB8kL0FFdEqavpnI9qPNe0HRKdkOGHQBbBIbbdunYi6EbfsER%2BAC6yBILDgqoo3cavBOwPXEPZyDNWNxjiP0iSA6CTks7zAyKp8xLwBv8ZKCz24j%2FMVhj%2B2JbCRItoy4syW0YavvGdBovywvRHpgcawio4LcBWmG06YaeB7pFlUAneFJm%2BqWbCvWXrn6FndtqtSVSJ9GgPTLecviG3gDZYH71VjLRn5sjdgKNrv2CWwYWBNItOBZqYZ7l3IN%2BHyaAeUHNQS8AR8wGGe6AvlznP64w6FIaRrosoNTAs6AOTNGXt8Em00hdH10It8CXWRrT%2FpEBTmA3p0x%2BppSj2JtOF403e56vlmA25HoGo1TijtgzIONxiK2R4%2BX%2F6fWrjnaO3xbLnoduJ%2Bq55HgVew%2FIHoUMZiLTc7JKe3Y09TuYPV3VpixE8Z0Ms9Grx2aAAZWMprcCpsEzbFUErqJuyk0Ubbz3oMFr8NETzZagS6fddtYltBbiyeF%2BziEMBCqNF8y1lfpCYNQ1fDegw0batPNDCb6ZkAstYMsjDP6lwaA1b7Y9DV033S5YB1mJsqAtGyrAeSVRFkIj6CbUdVwH%2BWb%2F2HuAhus0rDAbrXotus61LhKt%2FTX4DBLNjv7tVkE9bGNfaDNrabW3dBx74Klnp%2B4XHBeD%2FrWCpJpGvRNMP%2FPh%2BoC20EvlzwCNzmVg%2FnGg9pOHWA7AJdDSeHKVyoCf6LEl8LIhiN5yekoVQ7x7Qq468w2gP68meAc3mN5uygFJvwS83iSyiPpqUELjYAwooU7QgG%2BgGjTwF8qUJGECZjSS0bWqy2cQdEBbKl9Lv39P%2FgAQ2ul5m76dAQAAAABJRU5ErkJggg%3D%3D)](https://hyper3d.ai/)

<table align="center">
  <tr>
    <td align="center"></td>
    <td align="center"><sub><b>DAILY</b></sub></td>
    <td align="center"><sub><b>WEEKLY</b></sub></td>
  </tr>
  <tr>
    <td align="right"><sub><b>Python</b></sub></td>
    <td><a href="https://trendshift.io/repositories/83608?utm_source=trendshift-badge&amp;utm_medium=badge&amp;utm_campaign=badge-trendshift-83608" target="_blank" rel="noopener noreferrer"><img src="https://trendshift.io/api/badge/trendshift/repositories/83608/daily?language=Python" alt="hoainho%2Fimg2threejs | Trendshift" width="250" height="55"/></a></td>
    <td><a href="https://trendshift.io/repositories/83608?utm_source=trendshift-badge&amp;utm_medium=badge&amp;utm_campaign=badge-trendshift-83608" target="_blank" rel="noopener noreferrer"><img src="https://trendshift.io/api/badge/trendshift/repositories/83608/weekly?language=Python" alt="img2threejs%2Fimg2threejs | Trendshift" width="250" height="55"/></a></td>
  </tr>
  <tr>
    <td align="right"><sub><b>All languages</b></sub></td>
    <td><a href="https://trendshift.io/repositories/83608?utm_source=trendshift-badge&amp;utm_medium=badge&amp;utm_campaign=badge-trendshift-83608" target="_blank" rel="noopener noreferrer"><img src="https://trendshift.io/api/badge/trendshift/repositories/83608/daily" alt="img2threejs%2Fimg2threejs | Trendshift" width="250" height="55"/></a></td>
    <td><a href="https://trendshift.io/repositories/83608?utm_source=trendshift-badge&amp;utm_medium=badge&amp;utm_campaign=badge-trendshift-83608" target="_blank" rel="noopener noreferrer"><img src="https://trendshift.io/api/badge/trendshift/repositories/83608/weekly" alt="img2threejs%2Fimg2threejs | Trendshift" width="250" height="55"/></a></td>
  </tr>
</table>

</div>

<p align="center">
  <a href="https://github.com/img2threejs/img2threejs-showcase/blob/8f79d4fe6bfe1af02e44bff94e25b62f629b6111/src/eos-m6-lens-studio/README.md"><img src="https://raw.githubusercontent.com/img2threejs/img2threejs-showcase/8f79d4fe6bfe1af02e44bff94e25b62f629b6111/public/references/eos-m6-lens-studio.webp" width="600" alt="Studio render of an EOS M6 camera body and lens, built in Three.js from measured surfaces and procedural parts"></a>
</p>

<p align="center">
  <em>The EOS M6 lens studio is a hand-built benchmark that combines measured surfaces with procedural parts. It shows the craft the <a href="grimoire/build/detail_construction.md">construction guide</a> teaches. It is not a one-photo automatic result, and nothing here depends on the gallery at run time.</em>
</p>

**What you can change on your own object**

- Give each part its own profile and cut. Check real openings under changing light.
- Change one value and recheck other views. A tricky section can use the [optional local Blender step](grimoire/build/detail_construction.md#optional-blender-shape-bench-evaluate-and-transfer-a-section).

**Worked examples you can run now**

The [construction studies](grimoire/build/studies/README.md) are authored models, not automated reconstructions. Run them from a disposable local copy.

- `--grip-count 72` takes the lens grip from 48 to 72 ribs.
- `--flutes 28` takes the radio tuner knob from 40 to 28 flutes.

The grip edit changes the ribs on the lens grip and nothing else. The flute edit rebuilds the tuner knob's wall and face surfaces to match the new count, along with its flute inserts, while the cabinet, grille and dial stay as they were. Turn the tuner and its pointer follows. The grille's punched metal sheet has 2,268 modeled bores, and installed trim covers some of them. Inspect the openings you can see in Clay under a moving light, then settle doubts with the [ray probe](grimoire/build/detail_construction.md#when-a-real-opening-looks-filled).

## Try it with one photo

Install the skill first ([Quick start](#quick-start)). With a photo you are allowed to use, ask your agent:

> Use img2threejs on this photo. Rebuild the object as editable procedural Three.js with no mesh
> providers, in a new folder. Show real captures and tell me what you inferred or could not see.

The agent runs these steps for you. To take the first ones yourself, set three full paths:

```sh
export SKILL="$HOME/.claude/skills/img2threejs"       # your pinned img2threejs checkout
export REFERENCE_IMAGE="$HOME/Pictures/red block.png" # the photo
export RUN_DIR="$HOME/red block run"                  # a new folder outside the checkout
```

Check optional plugin readiness, which is separate from this run, and note its exit code:

```sh
python3 -B "$SKILL/forge/preflight.py"
```

Exit 0 covers only the plugin domains you selected. With none selected it prints the same rows even over a corrupt unused registry, so it never means a healthy installation or permission for an unselected domain, and an empty selection alone is not an error. Even on 0, stop and report known or signaled damage, a partial or ambiguous setup or any other error; otherwise carry on: a new, explicit standalone `procedural-generic` request works with an empty selection.

Exit 1 is what you get without plugins: it lists `blocked` rows, but a damaged setup prints the same rows, so exit 1 alone settles nothing. It does not stop a new generic procedural run, and you do not need the suggested repair for one, only if this read-only check exits 0 because neither `$IMG2_HOME` (default `~/.img2`) nor `$IMG2_HARNESS_DIR` (default `$IMG2_HOME/harness`) exists:

```sh
python3 - <<'PY'
import os, pathlib
home = pathlib.Path(os.environ.get("IMG2_HOME") or pathlib.Path.home() / ".img2")
for path in (home, pathlib.Path(os.environ.get("IMG2_HARNESS_DIR") or home / "harness")):
    if not path.is_absolute():
        raise SystemExit(path)
    try:
        os.lstat(path)
    except FileNotFoundError:
        if path.parent != home:
            path.parent.resolve(strict=True)
    else:
        raise SystemExit(f"{path} exists")
PY
```

Anything else stops the run until you report it: invalid selectors, an existing damaged, partial, ambiguous or unreadable setup, a dangling link, a relative path, or any other error. Do not repair, install or authorize anything to get past it. The static character profile `procedural-character` is built-in and needs no plugin. A plugin domain such as `procedural-animated-character` or `--profile procedural-cs2` is refused until its plugin is installed. Do not swap in generic.

Start the run:

```sh
ls "$SKILL/forge/state.py" "$REFERENCE_IMAGE" &&
mkdir "$RUN_DIR" &&
cd "$RUN_DIR" &&
python3 -B "$SKILL/forge/state.py" init --state .img2threejs/state.json --reference "$REFERENCE_IMAGE" \
  --profile procedural-generic --spec object-sculpt-spec.json &&
python3 -B "$SKILL/forge/next.py" --state .img2threejs/state.json
```

It writes only `.img2threejs/state.json` in the new folder, and `next.py` exits 0 at `step=image-analysis`: a normal handoff, not a stop. You or your model must look at the photo before anything is analysed. Do not mark a step you have not done. The `forge/` and `grimoire/` paths it prints are inside `$SKILL`.

Later, resume without initializing again:

```sh
cd "$RUN_DIR" &&
python3 -B "$SKILL/forge/next.py" --state .img2threejs/state.json
```

If you are stuck:

- `mkdir` says the folder exists: resume it or pick a new name. Never delete or re-initialize to get past a stop.
- A `STOP:` line or exit 3 is a real stop: report the reason and give the input it asks for.
- `spec-authoring` asks for a missing augmentation file (release 2.0.1, generic only): [follow this note](grimoire/build/detail_construction.md#if-the-generic-spec-authoring-command-stops).
- The skill does not load or link: [installation troubleshooting](docs/INSTALL.md#6-when-something-is-off).

One photo cannot show the back or the inside. Treat those as inferred or unknown, never as captured.

---

> **Textured path.** Requires a Tripo MCP account (paid per generation), a bpy runtime from
> `img2 provision` (`IMG2_CHARACTER_BPY_PYTHON` / `IMG2_BLENDER_PYTHON`), and user attestation for
> review by the named host model (`model:<id>`, not Jev). See [docs/TEXTURED.md](docs/TEXTURED.md).

### [→ Open the Live Demo Gallery](https://img2threejs.io/)

The gallery runs Three.js projects live in your browser. Each demo links its source, so you can check how it was built and what it loads.

> Rebuild this kitchen timer in editable procedural Three.js, no mesh providers. Make the dial
> turn in its seat; model the real openings, rim bevels and grip, and keep the index printed flat.
> Show close-ups and tell me which details were inferred.

See [close-up detail construction](grimoire/build/detail_construction.md) for the authoring methods
and the [construction studies](grimoire/build/studies/README.md) for runnable examples.

---

## Live demos

These projects use different techniques and may also load assets. Open a model to orbit it, inspect any reference it shows, and read its source.

<!-- showcase:start -->
| Demo | Subject | Built with | View | Source |
| --- | --- | --- | --- | --- |
| Tropical Island — Code-only Diorama | object | — | [Live](https://img2threejs.io/#/demo/tropical-island) | [code](https://github.com/img2threejs/img2threejs-showcase/blob/main/src/demos/tropical-island/createTropicalIslandModel.ts) |
| Man Robot · Segment Color Studio | character | — | [Live](https://img2threejs.io/#/demo/man-robot-studio) | [code](https://github.com/img2threejs/img2threejs-showcase/blob/main/src/demos/man-robot-studio/robotModel.ts) |
| Snowbound Crossing — Mini Game | object | — | [Live](https://img2threejs.io/#/demo/snowy-village) | [code](https://github.com/img2threejs/img2threejs-showcase/blob/main/src/demos/snowy-village/createSnowyVillageModel.ts) |
| Ocean Blue PRS Guitar — Measured Surface Flow | object | `v1.5.2` | [Live](https://img2threejs.io/#/demo/prs-ocean) | [code](https://github.com/img2threejs/img2threejs-showcase/blob/main/src/demos/prs-ocean/createPrsOceanModel.ts) |
| Groot — Heart of the Forest | character | `v1.5.2` | [Live](https://img2threejs.io/#/demo/monster-tree) | [code](https://github.com/img2threejs/img2threejs-showcase/blob/main/src/demos/monster-tree/createMonsterTreeModel.ts) |
| Raz — Detonating Strike VFX | character | `v1.5.2` | [Live](https://img2threejs.io/#/demo/raz) | [code](https://github.com/img2threejs/img2threejs-showcase/blob/main/src/demos/raz/razVfx.ts) |
| Starship + Super Heavy | object | `v1.2.0` | [Live](https://img2threejs.io/#/demo/starship-super-heavy) | [code](https://github.com/img2threejs/img2threejs-showcase/blob/main/src/demos/starship-super-heavy/createStarshipSuperHeavyModel.ts) |
| Mars Cat — Measured Procedural Surfaces | character | `v1.5.1` | [Live](https://img2threejs.io/#/demo/mars-cat) | [code](https://github.com/img2threejs/img2threejs-showcase/blob/main/src/demos/mars-cat/createMarsCatModel.ts) |
| Lee Sin — Game Character | character | `v1.5.1` | [Live](https://img2threejs.io/#/demo/leesin) | [code](https://github.com/img2threejs/img2threejs-showcase/blob/main/src/demos/leesin/createLeesinModel.ts) |
| Dual-Sword Warrior — Procedural Character | character | `v1.5.1` | [Live](https://img2threejs.io/#/demo/girl-character-3) | [code](https://github.com/img2threejs/img2threejs-showcase/blob/main/src/demos/girl-character-3/createGirlCharacter3Model.ts) |
| AWP \| Medusa (Minimal Wear) · V2 rebuild | object | `v1.4.4` | [Live](https://img2threejs.io/#/demo/awp-medusa-v2) | [code](https://github.com/img2threejs/img2threejs-showcase/blob/main/src/demos/awp-medusa-v2/createAwpMedusaModelV2.ts) |
| ★ Talon Knife \| Doppler Ruby (Factory New) | object | `v1.4.4` | [Live](https://img2threejs.io/#/demo/talon-doppler-ruby) | [code](https://github.com/img2threejs/img2threejs-showcase/blob/main/src/demos/talon-doppler-ruby/createTalonDopplerRubyModel.ts) |
<!-- showcase:end -->

The newest finished demos, generated from the gallery's
[`demos.json`](https://img2threejs.io/demos.json) by `scripts/ci/showcase_table.py`. The gallery
also has work in progress. **Built with** is the version tag in each demo's own `generatedWith`
record (— when it names none).

The gallery source lives in [img2threejs/img2threejs-showcase](https://github.com/img2threejs/img2threejs-showcase). If this project is useful, a star on this repo helps others find it.

---

## What it does

You give it one reference image of an object. It produces a `THREE.Group` factory written in TypeScript that recreates that object from primitives, procedural shaders, and generated geometry — with a runtime hierarchy (pivots, sockets, colliders) so the result is ready to animate, not an inert lump.

It runs under Hermes, Claude Code, Codex, or OpenCode. It is agent-agnostic: wherever the docs say "agent vision" or "agent browser tool", it uses whatever the host provides — native image reading, a browser MCP, the project preview, or a user-supplied screenshot.

### Subjects and detail accuracy

- **Objects and characters.** Each subject is classified `object`, `character`, or `hybrid`. Objects follow the hard-surface pipeline; characters route through an anatomy-aware track (head-unit proportions, facial landmarks, pose) documented in `grimoire/character/reconstruction.md`.
- **Detail-first analysis.** Before code generation the pipeline enumerates a `detailInventory` of identity-defining small details (gloss, bevel/rounding, screws/rivets, engraved or painted linework, contours, stains and wear). Every detail must map to a real component or material entry, and a strict-quality gate blocks generation until the inventory is complete. Taxonomy: `grimoire/intake/detail_inventory.md`.
- **Maximum likeness for a specific person or character.** An opt-in projection-first path fits a parametric template to image landmarks, de-lights the photo, camera-matches the render, and projects the reference onto the mesh. A single image cannot guarantee 100 percent likeness, so the pipeline reports per-region confidence and asks for more views when it matters. Details: `grimoire/character/likeness_maximization.md`.
- **Multi-view silhouette carving.** An opt-in `geometryDescriptor.visualHull` intersects at least two deterministic orthographic binary silhouettes into a bounded, welded voxel mesh. It records unseen areas as low-confidence rather than inventing hidden detail. Schema and runtime check: `grimoire/scripts.md`.
- **CS2 weapon review gates.** Knife and Glock-18 routes use family-specific component contracts. The review records exactness tier, family identity, painted-region and projection coverage, per-region confidence, approximation notes, and versioned review-scene metadata; component-coverage and map-stripped blockout gates prevent a convincing texture from standing in for real structure. Ships with the CS2 domain plugin; see its `docs/cs2/review-gates.md`.
- **Resumable local workflow.** `forge/state.py` records an ordered, evidence-backed intake/pass checklist for the generic profile and every registered domain (in-repo `character`, plus installed domain plugins such as CS2 and `animated-character` from plugin-character). `forge/next.py --state` resumes from that checklist while the existing spec, render, and review gates remain authoritative.
- **Material reference pipeline.** Every visible material region can be cropped, analyzed, resolved against the versioned Three.js material registry, fitted into `ObjectSculptSpec`, rendered from controlled camera views, and accepted only after a per-region comparison gate. See [`docs/materials/README.md`](docs/materials/README.md).
- **Python-assisted browser rendering.** Python may orchestrate camera batches, hashes, manifests, and deterministic diagnostics, but the target browser Three.js route remains the rendering authority. See [`grimoire/build/python_threejs_render_bridge.md`](grimoire/build/python_threejs_render_bridge.md).

---

## How it works

A staged sculpting pipeline turns the reference image into a spec, then generates and vision-reviews one build pass at a time — `blockout → structural → form → material → surface → lighting → interaction → optimization` — self-correcting until every identity-defining feature clears its threshold. Deterministic Python scripts handle validation and gating; model tokens are spent only on visual judgment and code.

**→ Full pipeline diagram, gates, self-correction logic, script reference, and the token-efficiency design: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)**

---

## Quick start

Needs **Node.js ≥ 18, Git and Python ≥ 3.10**, and one of Claude Code, Codex, OpenCode or Hermes.

### 1. Install the base skill

```bash
npx --yes img2threejs@latest install   # links the skill into every agent it finds
npx --yes img2threejs@latest doctor    # one line per agent: "managed" means installed
```

`@latest` only selects which npm CLI runs. Without `--ref`, `install` and `update` follow GitHub's latest release redirect and reject a tag that is not a three-part `vX.Y.Z`. They do not search older tags for a stable one.

If you see `latest release lookup returned HTTP`, or the release lacks a change you need, confirm a `vX.Y.Z` tag or full 40-character lowercase commit SHA that contains the change. Run `npx --yes img2threejs@latest install --ref <tag-or-sha>`. To pin just one agent, add `--host <agent>`. Without `--host`, `install` and `update` change every detected agent. Branches and short SHAs are refused.

`doctor` is read-only. Run it before pinning, because `install --ref` can move an agent back to an older version (`update --ref` refuses that). Run it again afterwards to confirm the result.

**Hermes users**, also link the skill into your profile (the installer only writes `~/.hermes/skills/`):

```bash
ln -sfn ~/.hermes/skills/img2threejs ~/.hermes/profiles/${HERMES_ACTIVE_PROFILE:-img2threejs}/skills/img2threejs
```

Then **restart your agent** and go to [step 4](#4-run-a-reconstruction-in-your-agent). Prefer to let
your agent install it, want a manual or single-agent install, or something failed:
[`docs/INSTALL.md`](docs/INSTALL.md) (paste-to-agent prompt, expected output, troubleshooting,
update and uninstall, other agents such as Cursor).

**Already installed?** Update with the row that matches your install in
[`docs/INSTALL.md` §4](docs/INSTALL.md#4-update-an-existing-install).

### 2. Install the plugin harness

The default install selects character, cs2, interior and pixi2d; Jev is opt-in.
An explicit subset is allowed; a missing domain must not silently become generic.
Plugins use the separate `img2` harness (`~/.img2`); bootstrap it once:

```bash
npx --yes @img2threejs/img2@latest install --yes
npx --yes @img2threejs/img2@latest plugins       # the live catalog
```

It links an `img2` command if `~/.local/bin`, `/opt/homebrew/bin` or `/usr/local/bin` is on your
`PATH`; otherwise use the `npx --yes @img2threejs/img2@latest` form, or
`alias img2='npx --yes @img2threejs/img2@latest'`. What it changes on your machine:
[`docs/INSTALL.md` §3](docs/INSTALL.md#3-required-plugins-and-runtime-preflight).

### 3. Plugin selection and readiness

<!-- plugins:start -->
| Plugin / source README | Adds | Access | Install after harness setup |
|---|---|---|---|
| [character](https://github.com/img2threejs/plugin-character) | Character rigging and animation: skeleton from a GLB, skin conditioning, clip measurement, action design, and a twelve-check rig gate. | Public | `img2 add character --yes` |
| [cs2](https://github.com/img2threejs/plugin-cs2) | Counter-Strike 2 weapon and glove skin reconstruction: intake contract, authoritative classification, finish/material recipes, and a blocking review gate. | Public | `img2 add cs2 --yes` |
| [environment](https://github.com/img2threejs/plugin-environment) | Install and manage the private img2 environment plugin through the img2 harness. Authorized GitHub access is required. | **Private — authorized Git access required** | `img2 add environment --yes` |
| [hello-cube](https://github.com/img2threejs/plugin-hello-cube) | Turn an image into a deterministic Three.js cube (contract exerciser) | Public | `img2 add hello-cube --yes` |
| [img2glb](https://github.com/img2threejs/plugin-img2glb) | Turn an image into a GLB 3D mesh via the hosted TRELLIS space | Public | `img2 add img2glb --yes` |
<!-- plugins:end -->

The table above is generated from the live catalog (`scripts/ci/plugin_table.py`); list all
plugins with `img2 plugins`. Open each plugin's linked README for its input requirements,
dependencies and tool setup.

The catalog includes optional extras; the routed set is pinned separately in the
harness's `plugins.lock.json`. Provisioning records an explicit subset (default character, cs2,
interior and pixi2d) in `$IMG2_HOME/runtime/selectors.json`. Run `python3 forge/preflight.py`
from this checkout before routing: default host-model preflight requires selected domain plugins
at their pins and resolved route dependencies, without probing Jev even in older all-five selections.
Jev is not required for host routing or likeness review. Only `python3 forge/preflight.py --decider jev`
requires pinned Jev and usable auth. Unselected capabilities say `not installed by choice`.
Older published installers may still install only the skill; bundled install/repair integration
is not supplied by this core check. See [§3](docs/INSTALL.md#3-required-plugins-and-runtime-preflight).
The isolated [E2E runner](docs/E2E.md) accepts object roles and typed observations for room
routing; interior requires `interior-bpy>=4.3` through trusted `IMG2_BLENDER_PYTHON`, not a separate Blender CLI.

Manual registry inspection example (not a complete default installation):

```bash
img2 add cs2 --yes
img2 list
img2 doctor
img2 sync --check
```

An installed domain plugin contributes its checklist steps, evidence collection, spec
augmentation (quality floors merge raise-only), and blocking review gates. With no plugins
installed, the base has `generic` and `character` profiles. A profile whose plugin is
missing (`cs2`, `animated-character`) fails loud naming what is installed; it never silently
downgrades. The base skill is not a plugin: **do not use `img2 add` to install this repository.**

**Private `environment` plugin:** needs a GitHub account with access to its repository and working
Git credentials. The public [`img2-environment`](https://www.npmjs.com/package/img2-environment)
installer can bootstrap the harness but does not grant that access. Hermes users link each plugin
by hand ([`docs/INSTALL.md` §3](docs/INSTALL.md#3-required-plugins-and-runtime-preflight)). Why a run
cannot see an installed plugin, and how plugins reach the pipeline: [`docs/PLUGINS.md`](docs/PLUGINS.md).
To write a plugin, follow [WRITING_A_PLUGIN.md](https://github.com/img2threejs/img2/blob/main/docs/WRITING_A_PLUGIN.md).

**Routed integration: routing only.** Read [`grimoire/intake/routing.md`](grimoire/intake/routing.md)
before routing or creating children. Decide an eligible owner, then optionally initialize pending
child states with independently approved harness pins. Neither result builds or accepts anything.
Ordinary `forge/route.py` uses `--decider model` (default), with no Jev installation, login or TTY
requirement. Missing answers return `questions-ready` and a `questionsRef`; read the bound images,
answer with the current host model, then resume using accumulated `--model-answers`. The local
`authorizationId` binds this routing request only, not build/review/repair or delivery authority.
`--model-id` defaults to the logical selector `host-agent`; it is not a verified provider identity.
Explicit `--decider jev` still requires pinned Jev and the user's image-disclosure and paid-call
consent for routing. Integrated build strategy, review, repair and completion are unavailable
for everyone in this release, including with explicit Jev or caller-supplied policy. No production
lifecycle policy ships; do not request login to unlock these commands.

Host usage: `0/0` means unavailable or unverified, not measured zero. Positive counts are
self-reported. CLI receipt displays and exports are not measured charges; `--token-budget` limits
supplied counters, not host spend. `--require-enforceable-spend-cap` refuses before routing.
The v1 per-decision limit remains 64,000 tokens: the 227,239-token dragon case still overruns it.
See [deciders](grimoire/intake/routing.md#51-explicit-no-account-routing-decider).

| Plugin | Adds | Output kind | Reached when |
|---|---|---|---|
| `interior` | One enclosed metric Blender room, PBR/export and composition handoff | `3d-scene` | one enclosed `scene-container`; native geometry, material/part captures and semantic review remain separate gates |
| `character` | Rigged characters with frozen-pose parity and blocking rig gates | `rigged-3d` | explicit rig intent and actual per-child approved runtime/rig evidence; a narrow live probe is not blanket qualification |
| `cs2` | CS2 skin spec augmentation inside a base child | `spec-augmentation`, ending as a `3d-object` | authoritative source/classification approval plus mechanical and semantic terminal gates |
| `pixi2d` | Editable artwork in an existing PixiJS host | `2d-scene` | explicitly `--expected-output 2d`; never a downgrade from 3D |
| `jev` | Optional image-aware routing advice | none; advice only | explicit login and per-run four-purpose disclosure/paid-call consent |

`interior`, `pixi2d` and `jev` are absent from the generated catalog table above: confirm local
availability with `img2 plugins` and `img2 doctor`; routing installs nothing. Only if the user
chooses Jev, the **user**, not the agent, runs:

```bash
img2-jev login
img2-jev consent authorize-decisions --workspace WS --run-id RUN --token-budget N \
  --accept-image-disclosure --accept-paid-calls
```

Never paste a key into chat. Missing consent suspends explicit Jev routing; an authenticated
decline is distinct from an outage. Neither permits disclosure to another recipient.
`--fallback-command` and `--fallback-sha256` are refused before any executable fallback work;
the standalone OMP fallback adapter also refuses.

CS2 0.3.0 uses a paired, incompatible `--terminal-request` gate ABI. Core binds an immutable
per-run descriptor into the authenticated review; the global locator is discovery only.
`forge/cs2_evidence.py prepare|consult` returns `routing-only` before policy loading or capture.
The retained [CS2 evidence protocol](docs/PLUGINS.md#cs2-run-request-protocol) is not a supported
CLI workflow or a terminal acceptance path in this release.

Observed evidence is narrow: actual Chrome scene placement/composition/measurement and CS2
capture/replay fixtures, a bpy interior geometry audit with four views, 925 character pose vertex
comparisons, and Pixi authority/replay probes. Synthetic self-reference does not prove identity or
artwork quality. No held-out real-image/expert qualification, renewed live Jev delivery or release
acceptance is claimed. Initialized children and completed child rows remain progress; composition
and independent scene acceptance are separate. Commands, exact trust boundaries and integration
status: [`grimoire/intake/routing.md`](grimoire/intake/routing.md); plugin-side contract:
[`docs/PLUGINS.md`](docs/PLUGINS.md#routed-plugins-and-the-advisory-boundary).

### 4. Run a reconstruction in your agent

Restart the agent (or start a new session) after installing skills.
In Claude Code, attach an image or give its path and invoke:

```text
/img2threejs Rebuild the object in ./reference.png as a procedural Three.js model.
Keep its proportions, silhouette and colours. Follow the quality gates.
Report the output files, render-review evidence and any inferred regions.
```

In another host, ask the agent to use the installed `img2threejs` skill with that image.
For a plugin workflow, name the profile explicitly, for example:

```text
Use img2threejs with the installed cs2 domain and ./reference.png.
Follow the cs2 profile and its family-specific reconstruction and review gates.
```

```text
Use img2threejs with the installed character plugin and ./reference.png.
Follow the animated-character profile. Do not claim animation readiness until its rig gates pass.
```

The agent validates the image, writes an assessment and spec, generates the factory pass
by pass, and reviews rendered comparisons. Installation alone does none of that.
For a multi-session reconstruction, run these from the skill root:

```bash
python3 forge/state.py init --reference <image> --profile procedural-character --spec object-sculpt-spec.json
python3 forge/next.py --state .img2threejs/state.json
```

### 5. Audit and maintain the installation

```bash
npx --yes img2threejs@latest doctor   # base-skill host/link report
img2 doctor                         # static audit of registered plugins
img2 update cs2 --check              # read-only check for a newer plugin version
img2 update cs2                     # install a newer available plugin version
img2 remove cs2                     # unlink owned links and back up the managed checkout
```

Neither doctor command proves visual likeness or animation quality; those require the
reconstruction's render and domain gates. `img2 update --check` exits 1 when an update is
pending, not only on errors. Local `--link` checkouts are live and are not fetched by update.

Symptoms and fixes: [`docs/INSTALL.md` §6](docs/INSTALL.md#6-when-something-is-off); plugin
audit exit codes and replacement behaviour: the
[img2 README](https://github.com/img2threejs/img2#refs-replacement-and-common-refusals).

### Driving it harder

The one-liner leaves the judgement calls to the skill. When you already know what "correct" means for your subject, say so — each line below maps onto a real gate or artifact in the pipeline, so it changes what gets enforced rather than just adding adjectives:

```
/img2threejs Rebuild the subject in this image as a procedural Three.js model.

Fidelity   Hold proportions and silhouette to the reference. Enumerate the identity-defining
           details first — bevels and rounding, panel seams, fasteners, engraved or painted
           linework, gloss vs matte zones, wear — and drop any detail you cannot place on a
           real component instead of faking it.
Materials  Derive the finish class and gradient stops from the reference pixels, not from
           memory. Flag any colour that will not survive tone-mapping.
Runtime    Expose pivots and sockets for whatever should move, plus a userData.tick for a
           looping idle animation.
Gates      Run --strict-quality, and do not advance a pass until the side-by-side review
           passes. Report per-region confidence for anything the image cannot show.
```

Useful additions depending on the subject:

- **A specific person or character** — `Maximize likeness: fit the parametric template to the landmarks, de-light and camera-match the reference, then project it. Tell me which regions are inferred.`
- **An animal or creature** — `This is a creature, not a humanoid — use the quadruped body plan and the body-unit proportion system.`
- **A saturated anodized or candy finish** — `The coat is candy-coat, not gem-metal. Keep the hue; do not let the environment steal it.`
- **A cost ceiling** — `Stay at low effort and skip the presentation composer; I only need the evaluation render.`

The scripts run from the skill root and need only Python 3.10+ — nothing to install.

```bash
python3 forge/stage1_intake/probe_image.py <image>
python3 forge/stage2_spec/new_pre_spec_assessment.py "Name" --image <image> --out assessment.json
python3 forge/stage2_spec/new_sculpt_spec.py "Name" --image <image> --assessment assessment.json --out spec.json
python3 forge/stage2_spec/validate_sculpt_spec.py spec.json --strict-quality
python3 forge/stage3_build/generate_threejs_factory.py spec.json --out src/createObjectModel.ts
```

The factory generator repeats the strict-quality gate and is fail-closed: on failure it returns
`BLOCKED` with the spec artifact, failure metrics, causes, and next action, and does not write a
factory. `--allow-nonstrict` is only for explicit legacy test fixtures, never production output.

### Copy-paste prompts for the GLB-reference route

Rebuilding a character from a **GLB reference** rather than a photo is a different route with its own
gates — the GLB is a measurement instrument and never ships. Three prompts cover it, each in its own
copy block:

| Prompt | Use it when | Do not use it when |
|---|---|---|
| [Build](docs/GLB_CHARACTER_PROMPT.md) | you have a GLB and no built surfaces yet | there is no GLB, or the build already completed and merely looks wrong |
| [Polish](docs/GLB_CHARACTER_POLISH_PROMPT.md) | the build completed and the result does not look like the GLB | the surfaces were never built — that is a build re-run, not a polish |
| [Animation](docs/GLB_CHARACTER_ANIMATION_PROMPT.md) | the figure looks right standing still and has passed the build gates | the surface is ungated, or `joint_loops.py` fails — that is a surface finding no weight tuning reaches |

They force every parameter the GLB genuinely carries — size, proportions, per-band widths and
centroids, base colour, roughness and metalness — to the measured value, with the check that proves
it landed. Three things are **not** 1:1 and each prompt says so: rigging and animation are usually
absent from the asset (`skinCount: 0`, `animationCount: 0`), texture images and normal maps are
deliberately not copied per this skill's code-only contract, and nothing finer than the node's cell
size can be carried at all.

**These are reference material, not a guarantee.** They are written to be general, so the measured
figures in them came from one character and are there to show what to measure — not values to copy.
Run the one that matches your situation rather than all three in sequence; each notes the cost of
being used out of turn.

For the script-by-script reference, the full scripts table, and expected artifacts, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## Why it is token-efficient

Most image-to-3D agent loops burn tokens by asking the model to do mechanical work — re-reading the whole model every pass, scoring pixels, validating JSON by hand, re-running steps it already did. img2threejs pushes all of that into deterministic scripts and spends model tokens only where judgment is actually required.

- **Scripts enforce, the model judges.** The Python scripts handle validation, gating, spec authoring, PBR extraction, comparison-sheet packaging, and pipeline state. They never score visuals. The model's tokens go to one thing: looking at a single side-by-side sheet and deciding pass or fail.
- **Zero dependencies, zero install churn.** Every script is pure Python 3.10+ standard library. No pip, no PIL, no numpy, no Playwright. PNG read/write is done with `struct` and `zlib`. Nothing to install means nothing to debug in-context.
- **Pass-gated generation.** The code generator emits only the currently unlocked build pass. The model does not regenerate or re-read the entire model on every iteration — each step is small and scoped.
- **Fail fast, before codegen.** A strict-quality gate blocks shallow specs before a single line of Three.js is generated, so you never spend tokens rendering a model that was underspecified from the start.
- **One image per review.** Each pass is judged from exactly one packaged comparison sheet (reference beside render), not a scattering of screenshots.
- **Text output, not binaries.** The result is diffable TypeScript plus a JSON spec — small, reviewable, and version-controllable, instead of multi-megabyte mesh files.

The net effect: you still get a faithful 3D model from an image, but the expensive model context is reserved for visual judgment and code, not bookkeeping. For the full per-stage and per-cycle token breakdown, see [docs/TOKEN_COST.md](docs/TOKEN_COST.md).

---

## Scripts

| Script | Role |
| --- | --- |
| `route.py` | Route eligible owners and initialize pending children; refuses `--complete-child`. |
| `decision.py` | Integrated strategy, review and repair commands refuse in the routing-only release. |
| `terminal.py` | Integrated `prepare` and `consult` refuse in the routing-only release. |
| `stage1_intake/probe_image.py` | Image metadata and obvious technical issues (not a visual check). |
| `stage2_spec/new_pre_spec_assessment.py` | Classify the object, score complexity, emit a quality contract. |
| `stage2_spec/new_sculpt_spec.py` | Author the ObjectSculptSpec from the assessment. |
| `stage2_spec/validate_sculpt_spec.py` | Validate the spec; `--strict-quality` blocks shallow specs before codegen. |
| `stage1_intake/extract_pbr_evidence.py` | Reference-derived PBR evidence per crop (inference, not inverse rendering). |
| `stage1_intake/material_region_analysis.py` | Crop material regions, run texture/PBR evidence, and resolve registry profiles. |
| `stage2_spec/apply_material_analysis.py` | Wire region assignments, priors, maps, and provenance into ObjectSculptSpec. |
| `stage3_build/orchestrate_passes.py` | Locked pass state: status, check, sync. |
| `stage3_build/generate_threejs_factory.py` | Emit the Three.js `Group` factory for the current unlocked pass. |
| `stage4_review/material_views.py` | Emit multi-angle, zoomed, microscope, environment, and capture-readback contracts. |
| `stage4_review/material_comparator.py` | Compare the visible material crop and classify per-channel mismatches. |
| `stage4_review/material_feedback.py` | Apply bounded, material-scoped corrections through the existing stop policy. |
| `stage4_review/material_gate.py` | Block material-pass until registry, crop, render, compatibility, and comparison evidence passes. |
| `stage4_review/make_comparison_sheet.py` | Package one reference-vs-render sheet for review. |
| `stage4_review/append_review.py` | Record a per-pass review: scores, decision, evidence. |
| `_shared/feature_acceptance_policy.py` | Internal helper enforcing per-feature score thresholds. |
| `stage1_intake/build_detail_inventory.py` | Slice the reference into zones and scaffold a detail inventory. |
| `stage1_intake/extract_landmarks.py` | Overlay a landmark grid and scaffold an anatomy block for characters. |
| `stage1_intake/solve_camera_pose.py` | Emit a reference-camera block so the render can be camera-matched. |
| `stage1_intake/delight_albedo.py` | Approximate a neutral albedo from the photo before texture projection. |
| `stage3_build/bake_projected_texture.py` | Emit a projection/UV-bake descriptor for photo-texture projection. |

| `stage5_rig/rig_spec.py` | Derive and validate a skeleton from the component tree, so bones cannot drift from the geometry. |
| `stage5_rig/geodesic_skinning.py` | Vertex weights from distance measured through the solid; keeps rigid roles out of smooth skinning. |
| `stage5_rig/validate_rig_payload.py` | Blocking payload-integrity gate before a `THREE.Skeleton` is bound. |
| `stage1_intake/extract_hair_evidence.py` | Hair/skin split, banded coverage, hairline, highlight band, root-to-tip delta. |
| `stage4_review/scalp_exposure.py` | HARD gate: finds bald patches on geometry, before any render. |
| `stage4_review/hair_gate.py` | Soft gate: hair coverage, hairline and highlight offsets against the reference. |
| `stage4_review/interior_difference.py` | Appearance difference inside the silhouette, banded by height. Required per visual pass. |
| `_shared/chirality.py` | Left/right as an importable convention, with the two gates the two chirality defects need. |
| `_shared/pipeline_routing.py` | Fail-closed weapon/character routing; low confidence resolves to `request-input`. |

This is a curated selection — `forge/` holds around ninety modules. The executable reference with every flag is [`grimoire/scripts.md`](grimoire/scripts.md), and the gate-by-gate contract is [`grimoire/review/gates_reference.md`](grimoire/review/gates_reference.md). The rest of `grimoire/` holds the rubrics each gate applies (validation, pre-spec assessment, procedural patterns, material and lighting realism, attachment correctness, action-ready models, self-correction).

### Routed entrypoints (routing only)

Run from the base checkout. `WS` is the parent workspace. Interior/native 3D uses the object
proposals and intent; Pixi requires explicit 2D:

```bash
python3 forge/route.py --workspace WS --run-id RUN --image ref.png --objects objects.json --explicit-route interior
python3 forge/route.py --workspace WS --run-id RUN --image ref.png --objects objects.json --explicit-route base:generic
python3 forge/route.py --workspace WS --run-id RUN --image ref.png --expected-output 2d --explicit-route pixi2d
```

Child creation additionally needs the independently approved harness pins. Resume with real,
accumulated host answers before requesting pending child states:

```bash
# Independently approved canonical paths and digests, never workspace-supplied approvals.
PINS=(--harness-root R --harness-sha COMMIT --harness-executable R/bin/img2.mjs --harness-sha256 HEX)
python3 forge/route.py --workspace WS --run-id RUN --image ref.png --objects objects.json \
  --model-answers answers.json --create-children "${PINS[@]}"
```

`decision.py`, `terminal.py`, `cs2_evidence.py` and `route.py --complete-child` return exit 3
with `status: unsupported` and `reasonCode: routing-only`, even through `img2 core-run` with
policy flags. Run `forge/next.py --state <child-state>` to inspect a pending checklist without
changing it. A pending child is not a build or a deliverable. Standalone textured `likeness.py`
is separate; its explicit Jev path still requires the existing image-disclosure and paid-call consent.

### Optional reference-fidelity tooling

The stdlib-only core can use an isolated evidence layer without taking on runtime dependencies:
SAM2 component masks, Depth Anything V2 relative-depth priors, MediaPipe face/pose landmarks,
Chrome DevTools diagnostics, Three.js scene inspection, Playwright cross-browser fallback, and
version-aware Context7 retrieval. These tools never approve a pass or silently provide geometry.
Install, routing, provenance rules and exact commands:
[`docs/integrations/reference_fidelity_tooling.md`](docs/integrations/reference_fidelity_tooling.md).

### Optional GLB-baseline character pipeline

[`integrations/glb_character_pipeline`](integrations/glb_character_pipeline) reconstructs a character
from a **multipart GLB used as a measurement instrument plus its diffuse image**, and emits the
procedural TypeScript the demo actually ships — no `.glb` or `.bin` is fetched at runtime. It carries
its own `pyproject.toml`/`uv.lock` so the stdlib-only `forge` core stays dependency-free, and operates
on a companion showcase checkout via `IMG2THREEJS_SHOWCASE_ROOT`.

It applies **only** when a build has a GLB to measure — skip it entirely otherwise, and use the core
image-driven pipeline instead. Reproduces `girl-character`'s shipped `crossSections.ts` exactly (748
rings, 86,240 ring points). Method and per-stage rationale:
[`PIPELINE.md`](integrations/glb_character_pipeline/PIPELINE.md).

---

## What you get

- An `ObjectSculptSpec` JSON: the full component tree, materials, repetition systems, sockets, and a recorded review history for every pass.
- A TypeScript `createObjectNameModel(spec, options)` factory returning a `THREE.Group`, with `root.userData.sculptRuntime` exposing nodes, sockets, colliders, and destruction groups.
- For character builds, `root.userData.rig`: bones, one shared `Skeleton`, bone order and index map, and a `bound` flag computed from whether every skinned mesh actually bound.
- A render plus comparison sheets documenting the fidelity at each pass.
For the script-by-script reference and the full list of output artifacts, see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## Roadmap

**Shipped:**

- **v1.0** — object pipeline: staged sculpt, render-vs-reference review loop, action-ready hierarchy.
- **v1.1** — detail-first analysis: required detail inventory, strict-quality gate.
- **v1.2** — humanoid character generator: anatomy track, proportion-lock and feature-placement passes.
- **v1.3** — quality & efficiency: the Divine Eye deterministic review harness, input-integrity and geometry-truth gates, reference-grounded texture and gradient analysis, CIEDE2000 colour math.
- **v1.4 — The Weapon Update** — CS2 image-matched reconstruction: provenance-aware intake, projection-first finishes, family-specific weapon adapters, and structural review gates.
- **v1.4.1** — CS2 hardening: explicit component coverage, a dedicated Glock-18 assembly contract, map-stripped blockout evidence, and stricter geometry-integrity checks.
- **creature generator** — 4 body plans (quadruped / avian / winged-dragon / serpentine), `animalAnatomy` spec, spine-loft geometry, ΔE00 colour gates.
- **v1.5 — The Character Update** — a skeleton derived from the component tree and bound to `SkinnedMesh` geometry, geodesic skinning, hair as a five-stage subsystem with a hard scalp-exposure gate, chirality gates, interior-difference review, the `tapered-sweep` primitive, the material pipeline with a blocking acceptance gate, and resumable workflow state. Not included: the `hairProfile` compiler, IK, pose-sweep gating, clothing.
- **v2.0 — The Plugin Update** — the domain registry, pull-based spec augmentation
  with raise-only quality floors, the emission-target socket with provenance, per-plugin blocking
  gates, and the img2 harness (`img2 install/add/doctor`). CS2 extracted into `plugin-cs2`,
  `animated-character` served by `plugin-character`; the base names no domain. The "plugin
  ecosystem and API" originally slotted for the Procedural World bundle, shipped first as its own major.

**Next — one theme per release:**
- **v2.1 — The Character Split**: the in-repo `character` domain joins `plugin-character`, so the base names no domain and the v2.0 plugin split closes.
- **v2.2 — The Environment Update**: buildings, rooms, streets, vegetation, terrain-aware and multi-object reconstruction.
- **v2.3 — The Game Pipeline Update**: Unity and Unreal exporters, a Blender bridge, LOD and collision-mesh generation.
- **v2.4 — The Animation Update**: auto rigging, auto skin weights, Mixamo compatibility, facial rig.
- **v2.5 — The AI Studio Update**: web UI, batch processing, visual prompt builder, cloud rendering.
- **v3.0 — The Procedural World Update**: multi-view reconstruction, procedural city generation, semantic world understanding.

The arc: assets (v1.4–v1.5) → the plugin ecosystem (v2.0–v2.1) → worlds (v2.2–v2.3) → production (v2.4–v2.5) → an AI game-asset platform that generates playable worlds from reference images (v3.0).

**→ Full roadmap** — per-version detail, the four-phase long view, and the tracked capability gaps: **[ROADMAP.md](ROADMAP.md)**. Technical specification: [docs/UPGRADE_PLAN.md](docs/UPGRADE_PLAN.md).

---

## Honesty about limits

A single image cannot reveal hidden sides or guarantee exact geometry. The skill states plainly when output is approximate, stylized, or low-poly. Unseen faces are labelled inferred or unknown, never observed; a visible side is mirrored only where the visible form supports that symmetry. It is strong for hard-surface objects; characters are stylized reconstructions, not photoreal likeness. "This cannot reach the requested fidelity from this image" is a valid, expected result.

---

## Star history

If img2threejs is useful to you, a star helps others find it.

<a href="https://www.star-history.com/#hoainho/img2threejs&Timeline">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/chart?repos=hoainho/img2threejs&type=timeline&theme=dark&legend=top-left&sealed_token=HhzHOwb32twyQntl75HMLNf5E7hkH9aNTaSpn20ZThsyQC2Rt7fA_Wthz0osSgItW_WUiwA3MUa5-7GXquQCVL1uHLePUOUN9uVoiArBCm-l21DXJ51yVQ" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/chart?repos=hoainho/img2threejs&type=timeline&legend=top-left&sealed_token=HhzHOwb32twyQntl75HMLNf5E7hkH9aNTaSpn20ZThsyQC2Rt7fA_Wthz0osSgItW_WUiwA3MUa5-7GXquQCVL1uHLePUOUN9uVoiArBCm-l21DXJ51yVQ" />
    <img alt="Star History Chart" src="https://api.star-history.com/chart?repos=hoainho/img2threejs&type=timeline&legend=top-left&sealed_token=HhzHOwb32twyQntl75HMLNf5E7hkH9aNTaSpn20ZThsyQC2Rt7fA_Wthz0osSgItW_WUiwA3MUa5-7GXquQCVL1uHLePUOUN9uVoiArBCm-l21DXJ51yVQ" width="600" />
  </picture>
</a>

---

## Support the project

img2threejs is free and open source. If it saved you time or found its way into your project, consider supporting continued development:

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/O8A625YLSR)

VietQR / MoMo / PayPal also work — see the [donate page](https://img2threejs.io/donate.html).

---

## Sponsors

Reconstruction-by-code is an inference workload before it is a graphics one: every gate rerun, every
render-vs-reference pass and every material fit spends tokens. These five pay for that loop.

<table>
  <tr>
    <td align="center" valign="top" width="200">
      <a href="https://platform.minimax.io/subscribe/token-plan" target="_blank" rel="noopener noreferrer">
        <picture>
          <source media="(prefers-color-scheme: dark)" srcset="assets/sponsors/minimax-logomark.svg" />
          <source media="(prefers-color-scheme: light)" srcset="assets/sponsors/minimax-logomark.svg" />
          <img alt="MiniMax" src="assets/sponsors/minimax-logomark.svg" width="67" height="62" />
        </picture>
      </a>
      <br /><sub><b>MiniMax</b></sub>
      <br /><sub>Token-plan model API</sub>
    </td>
    <td align="center" valign="top" width="200">
      <a href="https://www.atlascloud.ai/console/coding-plan" target="_blank" rel="noopener noreferrer">
        <picture>
          <source media="(prefers-color-scheme: dark)" srcset="assets/sponsors/atlas-cloud-logomark-white.svg" />
          <source media="(prefers-color-scheme: light)" srcset="assets/sponsors/atlas-cloud-logomark-black.svg" />
          <img alt="Atlas Cloud" src="assets/sponsors/atlas-cloud-logomark-black.svg" width="62" height="62" />
        </picture>
      </a>
      <br /><sub><b>Atlas Cloud</b></sub>
      <br /><sub>Full-modal AI inference</sub>
    </td>
    <td align="center" valign="top" width="200">
      <a href="https://www.tripo3d.ai/" target="_blank" rel="noopener noreferrer">
        <picture>
          <source media="(prefers-color-scheme: dark)" srcset="assets/sponsors/tripo-logomark-white.svg" />
          <source media="(prefers-color-scheme: light)" srcset="assets/sponsors/tripo-logomark-black.svg" />
          <img alt="Tripo" src="assets/sponsors/tripo-logomark-black.svg" width="62" height="62" />
        </picture>
      </a>
      <br /><sub><b>Tripo</b></sub>
      <br /><sub>Image &amp; text to 3D</sub>
    </td>
    <td align="center" valign="top" width="200">
      <a href="https://hyper3d.ai/" target="_blank" rel="noopener noreferrer">
        <picture>
          <source media="(prefers-color-scheme: dark)" srcset="assets/sponsors/hyper3d-logomark-white.png" />
          <source media="(prefers-color-scheme: light)" srcset="assets/sponsors/hyper3d-logomark-black.png" />
          <img alt="Hyper3D" src="assets/sponsors/hyper3d-logomark-black.png" width="62" height="62" />
        </picture>
      </a>
      <br /><sub><b>Hyper3D</b></sub>
      <br /><sub>Rodin generative 3D</sub>
    </td>
    <td align="center" valign="top" width="200">
      <a href="https://www.infistar.cc/register?aff=5HFLFPHZ&ref_source=link" target="_blank" rel="noopener noreferrer">
        <picture>
          <source media="(prefers-color-scheme: dark)" srcset="assets/sponsors/infistar-logomark.png" />
          <source media="(prefers-color-scheme: light)" srcset="assets/sponsors/infistar-logomark.png" />
          <img alt="Infistar" src="assets/sponsors/infistar-logomark.png" width="62" height="62" />
        </picture>
      </a>
      <br /><sub><b>Infistar</b></sub>
      <br /><sub>Unified multi-model API (200+ models, one key)</sub>
    </td>
  </tr>
</table>

### MiniMax

<picture>
  <img alt="" src="assets/sponsors/minimax-logomark.svg" width="38" height="36" hspace="0" align="right" />
</picture>

**[MiniMax](https://platform.minimax.io/subscribe/token-plan)** is a global AI foundation model company founded in early 2022, committed to advancing the frontiers of AI towards AGI under the mission "Intelligence with Everyone." MiniMax has independently developed a family of multimodal foundation models with strong code and agent capabilities plus ultra-long context processing — spanning text, audio, image, video, and music. The same company publishes [MiniMax Code](https://code.minimax.io), [MiniMax Design](https://design.minimax.io/), [MiniMax Audio](https://www.minimax.io/audio) and [Talkie](https://www.talkie-ai.com/), and serves a token-plan API platform for developers and enterprises at <https://platform.minimax.io/subscribe/token-plan>. Check the token plan for budget-friendly access to the M3, M2.7, M2.5, H3, Speech 2.8 and Music 3.0 model families.

### Atlas Cloud

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/sponsors/atlas-cloud-logomark-white.svg" />
  <source media="(prefers-color-scheme: light)" srcset="assets/sponsors/atlas-cloud-logomark-black.svg" />
  <img alt="" src="assets/sponsors/atlas-cloud-logomark-black.svg" width="36" height="36" hspace="1" align="right" />
</picture>

**[Atlas Cloud](https://www.atlascloud.ai/console/coding-plan)** is a full-modal AI inference
platform: one AI API for video generation, image generation and LLM access, with unified access to
300+ curated models across every modality instead of a separate integration per vendor.

That single endpoint is what keeps this project's loop affordable — the pipeline is token-hungry by
design, because gating a spec before codegen means running the analysis more than once. Atlas Cloud's
coding plan is the budget-friendly route to that API.

**→ [Open the Atlas Cloud coding plan](https://www.atlascloud.ai/console/coding-plan)**

### Tripo

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/sponsors/tripo-logomark-white.svg" />
  <source media="(prefers-color-scheme: light)" srcset="assets/sponsors/tripo-logomark-black.svg" />
  <img alt="" src="assets/sponsors/tripo-logomark-black.svg" width="36" height="36" hspace="1" align="right" />
</picture>

**[Tripo](https://www.tripo3d.ai/)** turns a prompt or a reference image into a production 3D asset:
High Detail meshes up to 2M polygons for render and print, artist-grade quad **Smart Mesh** from 500
to 50K triangles for real-time engines, AI auto-rigging, PBR texturing up to 8K, and part-level
segmentation. Exports GLB, FBX, OBJ, USD, STL and 3MF, with first-party plugins for Blender, Unity,
Unreal, Godot, Cocos and ComfyUI.

It pairs with img2threejs as the measuring stick. A procedural rebuild lives or dies on silhouette,
proportion and joint placement, and a quad mesh plus an auto-rig of the same subject gives those
gates a second read that one reference photograph cannot settle on its own.

**→ [Open Tripo Studio](https://www.tripo3d.ai/)**

### Hyper3D

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/sponsors/hyper3d-logomark-white.png" />
  <source media="(prefers-color-scheme: light)" srcset="assets/sponsors/hyper3d-logomark-black.png" />
  <img alt="" src="assets/sponsors/hyper3d-logomark-black.png" width="36" height="36" hspace="1" align="right" />
</picture>

**[Hyper3D](https://hyper3d.ai/)** builds **Rodin**, which generates a 3D asset from a prompt or an
image in seconds with high reference fidelity and coherent detail across views. Generation is
steerable rather than a dice roll: bounding-box, voxel and point-cloud ControlNet guidance, partial
editing to refine one region without disturbing the rest, smart low-poly optimisation, and
ChatAvatar for rigged production faces. Exports STL, FBX, OBJ, GLB, glTF and USDZ.

It answers the one question a single photograph never can — what the back looks like. Generate the
subject, orbit it, and the hidden sides become references the material and surface gates can actually
be run against, instead of assumptions the pipeline has to make silently.

**→ [Open Hyper3D Rodin](https://hyper3d.ai/)**

### Infistar

<a href="https://www.infistar.cc/register?aff=5HFLFPHZ&ref_source=link">
  <picture>
    <img alt="" src="assets/sponsors/infistar-logomark.png" width="36" height="36" hspace="1" align="right" />
  </picture>
</a>

**[Infistar](https://www.infistar.cc/register?aff=5HFLFPHZ&ref_source=link)** is a unified multi-model API platform giving developers access to 200+ official models from 16 brands (Claude, GPT, Gemini, Grok, DeepSeek, and more) with one key. With pricing from 0.1x official rates (up to 99% off) and 1,000+ redundant routes with automatic failover, it supports vision and code generation workflows reliably. Recommended by 100+ top open-source projects, Infistar offers img2threejs users ¥5 in free credit when signing up via our exclusive link.

**→ [Open Infistar](https://www.infistar.cc/register?aff=5HFLFPHZ&ref_source=link)**

---

Sponsorship pays for compute, not for coverage: a sponsor's product is described here in its own
terms, and no gate, default or benchmark in this repository is weighted toward one. Want your logo in
this row? Open an issue or write to <hoainho.work@gmail.com>.

---

## Contributing

Contributions are welcome — procedural material recipes, new gates, host coverage, and demos especially. See [CONTRIBUTING.md](CONTRIBUTING.md) and the [roadmap](ROADMAP.md) for where the project is headed.

## License

Apache License 2.0. See [LICENSE](LICENSE).
