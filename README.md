<div align="center">

<img src="assets/logo.svg" width="64" alt="img2threejs logo" />

# img2threejs

**Build editable Three.js models from a single photograph.**

A procedural modeling skill for Claude Code, Codex, OpenCode and Hermes. No mesh generator required.

The output is a staged, reference-reviewed, animation-ready TypeScript `THREE.Group` factory with editable parts. It is a reconstruction and not a guaranteed match.

**[Showcase](https://img2threejs.io/)** · **[Playground](https://playground.img2threejs.io/)** <sub>(sign-in required)</sub>

[Quick start](#quick-start) · [Try it with one photo](#try-it-with-one-photo) · [Documentation](#documentation) · [Sponsors](#sponsors)

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-2.0.1-green.svg)](CHANGELOG.md)
[![GitHub stars for img2threejs](https://img.shields.io/github/stars/img2threejs/img2threejs?style=flat)](https://github.com/img2threejs/img2threejs/stargazers)
[![GitHub forks for img2threejs](https://img.shields.io/github/forks/img2threejs/img2threejs?style=flat)](https://github.com/img2threejs/img2threejs/forks)

<sub>[Trendshift · #1 daily in Python · 24 Jul 2026](#achievements)</sub>

</div>

<p align="center">
  <a href="https://img2threejs.io/#/demo/eos-m6-lens-studio"><img src="assets/eos-m6-lens-studio.png" width="720" alt="Studio render of a Canon EOS M6 camera body and lens, built in Three.js from measurements and procedural geometry"></a>
</p>

<p align="center">
  <sub>Canon EOS M6 · Lens Studio, a hand-built benchmark from measurements and procedural geometry. <a href="https://github.com/img2threejs/img2threejs-showcase/blob/8f79d4fe6bfe1af02e44bff94e25b62f629b6111/src/eos-m6-lens-studio/README.md">Study source</a></sub>
</p>

<p align="center">
  <a href="https://trendshift.io/repositories/83608#achievements"><img src="https://trendshift.io/api/badge/trendshift/repositories/83608/daily?language=Python" alt="Trendshift badge for img2threejs, #1 daily among Python repositories, 24 Jul 2026" width="250"></a>
  <a href="https://trendshift.io/repositories/83608#achievements"><img src="https://trendshift.io/api/badge/trendshift/repositories/83608/daily" alt="Trendshift badge for img2threejs, #4 daily across all languages, 24 Jul 2026" width="250"></a>
  <br />
  <a href="https://trendshift.io/repositories/83608#achievements"><img src="https://trendshift.io/api/badge/trendshift/repositories/83608/weekly?language=Python" alt="Trendshift badge for img2threejs, #4 weekly among Python repositories, Week 30, 2026" width="250"></a>
  <a href="https://trendshift.io/repositories/83608#achievements"><img src="https://trendshift.io/api/badge/trendshift/repositories/83608/weekly" alt="Trendshift badge for img2threejs, #10 weekly across all languages, Week 30, 2026" width="250"></a>
</p>

## Quick start

You need Node.js 18+, Python 3.10+, Git and a supported coding agent. The installer supports macOS and Linux.

1. Get a trusted, writable checkout of this revision. On GitHub you can also choose **Code → Download ZIP** and extract it.
2. Point your agent at the folder's `SKILL.md`.
3. Continue with [Try it with one photo](#try-it-with-one-photo).

<details>
<summary>Install a pinned release</summary>

The latest release may predate the one-photo procedural path, so pin a tag or commit that contains it. To pin an unreleased feature, check that the commit includes it. Replace the placeholder on the first line, and replace `codex` with your agent (`claude`, `codex`, `opencode` or `hermes`) in the install command.

```sh
REF="REPLACE-WITH-A-TAG-OR-40-CHARACTER-SHA" &&
npx --yes img2threejs@latest doctor &&
npx --yes img2threejs@latest install --host codex --ref "$REF" &&
npx --yes img2threejs@latest doctor
```

- `@latest` only picks which installer runs. Without `--ref`, install and update follow GitHub's latest release, which must be a plain `vX.Y.Z` tag.
- `--ref` takes a release or prerelease tag (`vX.Y.Z` or `vX.Y.Z-beta.N`) or a full 40-character lowercase commit SHA. Branches and short SHAs are refused.
- Without `--host`, install and update change every detected agent.
- `doctor` only reads. Run it before and after, since `install --ref` can move an agent to an older version. `update --ref` refuses a lower skill version but accepts an older commit at the same version.

Stop if installation fails. Check that `doctor` shows `managed` for the agent you selected.

For Hermes, the default profile already uses the shared link once `doctor` shows `managed`, so it needs nothing more. An existing named profile also needs [the extra link from the Hermes step](docs/INSTALL.md#1-install-the-skill), made with its actual ID before you restart. `doctor` checks only the shared location, so it does not report that link. The linked command already double-quotes its `$HOME/` paths.

Then restart your agent. [docs/INSTALL.md](docs/INSTALL.md) covers Hermes profiles, plugins, troubleshooting and the [update procedure](docs/INSTALL.md#4-update-an-existing-install).

</details>

## Try it with one photo

[Get this revision](#quick-start), then open a fresh project outside the skill folder. Attach a photo you have permission to use and replace the path in this prompt.

> Read /path/to/img2threejs/SKILL.md. Rebuild the object in this photo as editable procedural Three.js without mesh providers. Show close-ups and several views. Label any details you inferred.

If the skill is installed, replace only the first sentence with "Use img2threejs." and keep the procedural request.

A successful run gives you an editable JSON spec, a Three.js factory that returns a `THREE.Group`, rendered views and notes on uncertainty.

### Driving it harder

After the one-photo prompt, a second prompt can change one part. If the object has a ribbed dial, try this.

> Give the dial grip twice as many ribs. Leave every other part alone and show the close-up again.

Without a stated preference, a configured generator defaults to a textured GLB. Otherwise the default is procedural.

- **Procedural.** Asking for editable, procedural or no-mesh output selects this local route even when a generator is configured. It needs no mesh provider or Jev, an optional routing adviser. Blender can measure a tricky section with the [Blender shape bench](grimoire/build/detail_construction.md#optional-blender-shape-bench-evaluate-and-transfer-a-section).
- **Textured GLB.** This route needs a Tripo MCP account with credits, paid per generation, a Blender Python (`bpy`) runtime and your attestation for the host model's review. No paid call happens without your permission. See the [textured GLB guide](docs/TEXTURED.md).

<details>
<summary>Run the first steps yourself</summary>

The example uses Claude Code's installed path. For a ZIP or checkout, replace the value of `SKILL` below with the full path to the folder containing `SKILL.md`.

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

Exit 0 covers only the plugin domains you selected. With none selected it prints the same rows even over a corrupt unused registry, so it never means a healthy installation or permission for an unselected domain, and an empty selection alone is not an error. Even on 0, stop and report known or signaled damage, a partial or ambiguous setup or any other error. Otherwise carry on, because a new, explicit standalone `procedural-generic` request works with an empty selection.

Exit 1 is what you get without plugins. It lists `blocked` rows, but a damaged setup prints the same rows, so exit 1 alone settles nothing. It does not stop a new generic procedural run, which can go on without repair only if this read-only check exits 0 because neither `$IMG2_HOME` (default `~/.img2`) nor `$IMG2_HARNESS_DIR` (default `$IMG2_HOME/harness`) exists:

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

Anything else stops the run until you report it. That includes invalid selectors, an existing damaged, partial, ambiguous or unreadable setup, a dangling link, a relative path and any other error. Do not repair, install or authorize anything to get past it. The static character profile `procedural-character` is built-in and needs no plugin. A plugin domain such as `procedural-animated-character` or `--profile procedural-cs2` is refused until its plugin is installed. Do not swap in generic.

Start the run:

```sh
ls "$SKILL/forge/state.py" "$REFERENCE_IMAGE" &&
mkdir "$RUN_DIR" &&
cd "$RUN_DIR" &&
python3 -B "$SKILL/forge/state.py" init --state .img2threejs/state.json --reference "$REFERENCE_IMAGE" \
  --profile procedural-generic --spec object-sculpt-spec.json &&
python3 -B "$SKILL/forge/next.py" --state .img2threejs/state.json
```

It writes only `.img2threejs/state.json` in the new folder, and `next.py` exits 0 at `step=image-analysis`, which is a normal handoff and not a stop. You or your model must look at the photo before anything is analysed. Do not mark a step you have not done. The `forge/` and `grimoire/` paths it prints are inside `$SKILL`.

Later, resume without initializing again:

```sh
cd "$RUN_DIR" &&
python3 -B "$SKILL/forge/next.py" --state .img2threejs/state.json
```

If you are stuck:

- If `mkdir` says the folder exists, resume it or pick a new name. Never delete or re-initialize to get past a stop.
- A `STOP:` line or exit 3 is a real stop, so report the reason and give the input it asks for.
- If `spec-authoring` asks for a missing augmentation file (release 2.0.1, generic only), [follow this note](grimoire/build/detail_construction.md#if-the-generic-spec-authoring-command-stops).
- If the skill does not load or link, see [installation troubleshooting](docs/INSTALL.md#6-when-something-is-off).

One photo cannot show the back or the inside. Treat those as inferred or unknown, never as captured.

</details>

## Edit a lens or a radio

The [construction studies](grimoire/build/studies/README.md) are a hand-authored lens and pocket radio in editable Three.js. Run them from a disposable local copy.

- **Lens.** `--grip-count 72` changes the 48 grip ribs to 72 and nothing else.
- **Radio.** `--flutes 28` rebuilds the 40-flute tuner knob with 28 flutes and leaves the cabinet, grille and dial untouched.

In the viewer, turning the tuner moves its pointer. The grille is a punched sheet with 2,268 modeled round bores, and the installed trim covers some of them. In the Clay view, move the key light and look through the bores, which can close at steep angles. Use the [ray probe](grimoire/build/detail_construction.md#when-a-real-opening-looks-filled) when an opening looks filled. [Author your own parts](grimoire/build/detail_construction.md) the same way.

The [lens](forge/tests/test_detail_lens.py) and [radio](forge/tests/test_detail_radio.py) tests check the rib spacing and the bore count.

## Honesty about limits

A single photo cannot establish depth or hidden surfaces. The skill uses symmetry only where the visible shape supports it, labels inferred details and can stop to ask for more evidence. Expect stylized characters and the best results on hard-surface objects.

## Live demos

[Open the live gallery](https://img2threejs.io/) to orbit each model and inspect the source. Some demos include imported assets or hand-authored geometry.

<details>
<summary>Recent demos (generated list)</summary>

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

The list is generated from the gallery's [`demos.json`](https://img2threejs.io/demos.json) by `scripts/ci/showcase_table.py`. **Built with** is the version tag in each demo's own `generatedWith` record. It shows — when the record names none. The gallery source is [img2threejs/img2threejs-showcase](https://github.com/img2threejs/img2threejs-showcase).

</details>

## Plugins and routing

Generic objects and static characters are built in. Animated characters and other plugin domains need their plugin, installed through the separate `img2` harness after [harness setup](docs/PLUGINS.md#install), and a missing domain stops the run. Run the [preflight](docs/INSTALL.md#3-required-plugins-and-runtime-preflight) to check plugin readiness. Routing can start a pending child run. It does not build the model. Optional Jev routing needs your own login and per-run consent. See [plugins](docs/PLUGINS.md) and [routing](grimoire/intake/routing.md).

<details>
<summary>Plugin catalog (generated list)</summary>

<!-- plugins:start -->
| Plugin / source README | Adds | Access | Install after harness setup |
|---|---|---|---|
| [character](https://github.com/img2threejs/plugin-character) | Character rigging and animation: skeleton from a GLB, skin conditioning, clip measurement, action design, and a twelve-check rig gate. | Public | `img2 add character --yes` |
| [cs2](https://github.com/img2threejs/plugin-cs2) | Counter-Strike 2 weapon and glove skin reconstruction: intake contract, authoritative classification, finish/material recipes, and a blocking review gate. | Public | `img2 add cs2 --yes` |
| [environment](https://github.com/img2threejs/plugin-environment) | Install and manage the private img2 environment plugin through the img2 harness. Authorized GitHub access is required. | **Private — authorized Git access required** | `img2 add environment --yes` |
| [hello-cube](https://github.com/img2threejs/plugin-hello-cube) | Turn an image into a deterministic Three.js cube (contract exerciser) | Public | `img2 add hello-cube --yes` |
| [img2glb](https://github.com/img2threejs/plugin-img2glb) | Turn an image into a GLB 3D mesh via the hosted TRELLIS space | Public | `img2 add img2glb --yes` |
<!-- plugins:end -->

This table is a snapshot generated by `scripts/ci/plugin_table.py`. `img2 plugins` lists the current catalog.

</details>

## Documentation

- **Use it.** [Install and update](docs/INSTALL.md), [standard prompts](docs/standard-prompts/README.md) and the [textured GLB route](docs/TEXTURED.md).
- **How it works.** [Architecture](docs/ARCHITECTURE.md), [script reference](grimoire/scripts.md), [token cost](docs/TOKEN_COST.md) and [plugins](docs/PLUGINS.md).
- **Project.** [Roadmap](ROADMAP.md) and [changelog](CHANGELOG.md).

[![Runtime](https://img.shields.io/badge/runtime-Three.js-000000.svg)](https://threejs.org)
[![Tooling](https://img.shields.io/badge/tooling-Python%203.10%2B%20stdlib-3776ab.svg)](forge)
[![Scripts](https://img.shields.io/badge/scripts-forge%20%2F%20scripts-3776ab.svg)](scripts)

## Achievements

These are historical results. Each one names the source that reported it.

### GitHub

Repository snapshot for [img2threejs/img2threejs](https://github.com/img2threejs/img2threejs) on 15 Dec 2026.

- [**23,237 stars**](https://github.com/img2threejs/img2threejs/stargazers)
- [**1,976 forks**](https://github.com/img2threejs/img2threejs/forks)
- [**77 watchers**](https://github.com/img2threejs/img2threejs/watchers)
- [**9 releases**](https://github.com/img2threejs/img2threejs/releases)

GitHub Traffic recorded the following from 30 Nov to 13 Dec 2026 (UTC), as [defined by GitHub](https://docs.github.com/en/repositories/viewing-activity-and-data-for-your-repository/viewing-traffic-to-a-repository).

- **22,579 views** by **12,330 unique visitors**
- **26,350 full clones** by **9,610 unique cloners**

### npm downloads

The `img2threejs` CLI installer on npm recorded [**13,437 downloads**](https://api.npmjs.org/downloads/point/2026-10-07:2026-12-13/img2threejs) from 7 Oct to 13 Dec 2026, including [**2,415**](https://api.npmjs.org/downloads/point/2026-11-30:2026-12-13/img2threejs) during 30 Nov to 13 Dec 2026.

GitHub counts full clones separately. The npm figures cover downloads of the installer.

### Trendshift

These are historical rankings reported by Trendshift and not current standings.

[Trendshift](https://trendshift.io/repositories/83608#achievements) ranked img2threejs **[#22](https://trendshift.io/api/badge/trendshift/repositories/83608/monthly?language=Python)** among Python repositories in July 2026.

<a href="https://trendshift.io/repositories/83608#achievements"><img src="https://trendshift.io/api/badge/trendshift/repositories/83608/monthly?language=Python" alt="Trendshift badge for img2threejs, #22 monthly among Python repositories, July 2026" width="250"></a>

In the table, Python covers Python repositories only. Overall covers all languages.

| Period | Python | Overall |
| :--- | :---: | :---: |
| 24 Jul 2026 | **[#1](https://trendshift.io/api/badge/trendshift/repositories/83608/daily?language=Python)** | **[#4](https://trendshift.io/api/badge/trendshift/repositories/83608/daily)** |
| Week 30, 2026 | **[#4](https://trendshift.io/api/badge/trendshift/repositories/83608/weekly?language=Python)** | **[#10](https://trendshift.io/api/badge/trendshift/repositories/83608/weekly)** |

## Star history

If img2threejs is useful to you, a star helps others find it.

<a href="https://www.star-history.com/#img2threejs/img2threejs&amp;Timeline">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/chart?repos=img2threejs/img2threejs&amp;type=timeline&amp;legend=top-left&amp;theme=dark" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/chart?repos=img2threejs/img2threejs&amp;type=timeline&amp;legend=top-left" />
    <img alt="Line chart of GitHub stars for img2threejs over time, linking to the Star History page" src="https://api.star-history.com/chart?repos=img2threejs/img2threejs&amp;type=timeline&amp;legend=top-left" width="100%" />
  </picture>
</a>

## Support the project

img2threejs is free and open source. If it saved you time or found its way into your project, consider supporting continued development.

[![Support on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/O8A625YLSR)
[![Sponsor](https://img.shields.io/badge/Sponsor-Ko--fi-FF5E5B.svg?logo=kofi&logoColor=white)](https://ko-fi.com/iamnick)

VietQR, MoMo and PayPal also work on the [donate page](https://img2threejs.io/donate.html).

## Sponsors

Five sponsors fund the inference behind check reruns, render comparisons and material fits. The Infistar link is a referral link.

[![Sponsored by MiniMax](https://img.shields.io/badge/Sponsored%20by-MiniMax-000000.svg?labelColor=1a1a1a&logo=MiniMax&logoColor=white)](https://platform.minimax.io/subscribe/token-plan)
[![Sponsored by Atlas Cloud](https://img.shields.io/badge/Sponsored%20by-Atlas%20Cloud-000000.svg?labelColor=1a1a1a&logo=data:image/svg%2Bxml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCA4NDUuOTUgNzkyIj48cGF0aCBmaWxsPSIjZmZmIiBkPSJNNzEyLjA1LDU5NC4zTDQyMi45OCwxNS40NiwxMzMuOSw1OTQuM2wtOTEuMDEsMTgyLjI1YzU3LjE4LTM0LjU1LDExOS40OS02MS40LDE4NS40NC03OS40NSw2Mi4wMi0xNi45NywxMjcuMjQtMjYuMjEsMTk0LjY1LTI2LjIxLDM0LjY5LDAsNjguNzksMi40OSwxMDIuMTksNy4xOGwtNjUuNzItMTQxLjc2Yy0xOC42MS0zLjIzLTEwMS4yOC0zLjIzLTE2MS44Myw5Ljg0bDEyNS4zNi0yNzMuMTYsMTk0LjY1LDQyNC4xMmMuMzUuMS42OS4yMSwxLjAzLjMsNjUuNTcsMTguMDQsMTI3LjUzLDQ0Ljc4LDE4NC40MSw3OS4xNGwtOTEuMDEtMTgyLjI1WiIvPjwvc3ZnPg%3D%3D)](https://www.atlascloud.ai/console/coding-plan)
[![Sponsored by Tripo](https://img.shields.io/badge/Sponsored%20by-Tripo-000000.svg?labelColor=1a1a1a&logo=data:image/svg%2Bxml;base64,PHN2ZyB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciIHZpZXdCb3g9IjAgMCAyNCAyNCIgZmlsbC1ydWxlPSJldmVub2RkIj48cGF0aCBmaWxsPSIjZmFjZTAwIiBkPSJNMTIuNjYxIDQuNzUyYS4wNC4wNCAwIDAwLS4wMTMtLjA1NS4wMzguMDM4IDAgMDAtLjAyLS4wMDVINi40OTZhLjE5LjE5IDAgMDEtLjE2NS0uMDkyTDQuMjQ1IDEuMDUyYS4wMzQuMDM0IDAgMDEuMDE0LS4wNDdBLjAzOC4wMzggMCAwMTQuMjc1IDFjNS40OTIgMCAxMC43MzMgMCAxNS43MjEuMDAyIDIuMDg5IDAgMy42OTkgMS41NCA0LjAwMyAzLjU5OC4wMDguMDYyLS4wMTkuMDkyLS4wOC4wOTJoLTYuNjdhLjIwNC4yMDQgMCAwMC0uMTc0LjFjLTEuNDE0IDIuNDEtMi44MiA0LjgwMy00LjIxOCA3LjE3OC0uMjguNDcyLS45Mi42Mi0xLjM3My4zNDItLjE5LS4xMTYtLjM1Ny0uMzA0LS41MDItLjU2MWEzNy45MTcgMzcuOTE3IDAgMDAtLjg4Mi0xLjQ4OWMtLjIyMi0uMzU2LS4yMzQtLjcwNy0uMDM1LTEuMDUyYTY2MS43NyA2NjEuNzcgMCAwMTIuNTk3LTQuNDZ2LjAwMnoiLz48cGF0aCBmaWxsPSIjZmZmIiBkPSJNMTAuNzcyIDE2Ljk4NmMuNTcuOTcyIDEuOTM1LjkxNiAyLjQ4OS0uMDI4TDE5IDcuMTY0YS4xMjcuMTI3IDAgMDEuMTE2LS4wNjdoNC4yM2MuMDE3IDAgLjAzLjAxNC4wMjguMDMgMCAuMDA1LS4wMDEuMDEtLjAwMy4wMTMtMi42MDUgNC40MzItNS4yMzIgOC45MDYtNy44OCAxMy40Mi0xLjI4MyAyLjE5MS00LjI3OCAyLjUxNy02LjE3OS45NDctLjMwOC0uMjU0LS42NjUtLjcyNy0xLjA2OS0xLjQxNy0yLjUyNS00LjMyNC01LjA5OC04LjcxLTcuNzItMTMuMTYyLTEuMDYzLTEuODAzLS40MjQtMy45NDcgMS4xOS01LjIuMDUzLS4wNDEuMDk1LS4wMzMuMTI5LjAyMyAyLjkwNSA0Ljk1IDUuODgyIDEwLjAyOSA4LjkzIDE1LjIzNnoiLz48L3N2Zz4%3D)](https://www.tripo3d.ai/)
[![Sponsored by Hyper3D](https://img.shields.io/badge/Sponsored%20by-Hyper3D-000000.svg?labelColor=1a1a1a&logo=data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAYAAABzenr0AAAAAXNSR0IArs4c6QAAAERlWElmTU0AKgAAAAgAAYdpAAQAAAABAAAAGgAAAAAAA6ABAAMAAAABAAEAAKACAAQAAAABAAAAIKADAAQAAAABAAAAIAAAAACshmLzAAADlElEQVRYCeWWbWiOURjH9wzDZoYs5i3aF%2FEBiTYZRQ35qGxS%2B2AoFNoHRcl7vlETGcWX1aLkLbKsJTNiXmpKpExt5v2lGWNte%2Fz%2Bd%2Ff9dO6z57mfe08p5arfc851netc57rP23PS0v53iYSZgGg0Ogy%2F5VACU%2BAnnIlEIjWUf1cYvAgaIZ7sxxjqI1LKkuCb4Ue8kV1bB%2BXElIIn60TgLdDnDhRULEsWa8DtjKZp7woa1W37TTljwAMEdSBgFjS5AyQrzuOQ7jKCcnBQ7FBtBCmHZPIdh0oYpaCUObATnoCS3wPzwwzo28F0GkKnezDX7fyJ8gF8hT54Bc3wmCP4mtIn9C%2FCcBbyoQv2QSW%2BqicXAhRAL7yFU3AI6uEoTE8ewZmNqfg%2BB8kL0FFdEqavpnI9qPNe0HRKdkOGHQBbBIbbdunYi6EbfsER%2BAC6yBILDgqoo3cavBOwPXEPZyDNWNxjiP0iSA6CTks7zAyKp8xLwBv8ZKCz24j%2FMVhj%2B2JbCRItoy4syW0YavvGdBovywvRHpgcawio4LcBWmG06YaeB7pFlUAneFJm%2BqWbCvWXrn6FndtqtSVSJ9GgPTLecviG3gDZYH71VjLRn5sjdgKNrv2CWwYWBNItOBZqYZ7l3IN%2BHyaAeUHNQS8AR8wGGe6AvlznP64w6FIaRrosoNTAs6AOTNGXt8Em00hdH10It8CXWRrT%2FpEBTmA3p0x%2BppSj2JtOF403e56vlmA25HoGo1TijtgzIONxiK2R4%2BX%2F6fWrjnaO3xbLnoduJ%2Bq55HgVew%2FIHoUMZiLTc7JKe3Y09TuYPV3VpixE8Z0Ms9Grx2aAAZWMprcCpsEzbFUErqJuyk0Ubbz3oMFr8NETzZagS6fddtYltBbiyeF%2BziEMBCqNF8y1lfpCYNQ1fDegw0batPNDCb6ZkAstYMsjDP6lwaA1b7Y9DV033S5YB1mJsqAtGyrAeSVRFkIj6CbUdVwH%2BWb%2F2HuAhus0rDAbrXotus61LhKt%2FTX4DBLNjv7tVkE9bGNfaDNrabW3dBx74Klnp%2B4XHBeD%2FrWCpJpGvRNMP%2FPh%2BoC20EvlzwCNzmVg%2FnGg9pOHWA7AJdDSeHKVyoCf6LEl8LIhiN5yekoVQ7x7Qq468w2gP68meAc3mN5uygFJvwS83iSyiPpqUELjYAwooU7QgG%2BgGjTwF8qUJGECZjSS0bWqy2cQdEBbKl9Lv39P%2FgAQ2ul5m76dAQAAAABJRU5ErkJggg%3D%3D)](https://hyper3d.ai/)
[![Sponsored by Infistar (referral link)](https://img.shields.io/badge/Sponsored%20by-Infistar-000000.svg?labelColor=1a1a1a)](https://www.infistar.cc/register?aff=5HFLFPHZ&ref_source=link)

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

<details>
<summary>About the sponsors</summary>

These descriptions are provided by the sponsors and were not checked independently here.

### MiniMax

<picture><img alt="" src="assets/sponsors/minimax-logomark.svg" width="38" height="36" hspace="0" align="right" /></picture>

**[MiniMax](https://platform.minimax.io/subscribe/token-plan)** is a global AI foundation model company founded in early 2022, committed to advancing the frontiers of AI towards AGI under the mission "Intelligence with Everyone." MiniMax has independently developed a family of multimodal foundation models with strong code and agent capabilities plus ultra-long context processing — spanning text, audio, image, video, and music. The same company publishes [MiniMax Code](https://code.minimax.io), [MiniMax Design](https://design.minimax.io/), [MiniMax Audio](https://www.minimax.io/audio) and [Talkie](https://www.talkie-ai.com/), and serves a token-plan API platform for developers and enterprises. Check the token plan for budget-friendly access to the M3, M2.7, M2.5, H3, Speech 2.8 and Music 3.0 model families.

**→ [Open MiniMax token plan](https://platform.minimax.io/subscribe/token-plan)**

### Atlas Cloud

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/sponsors/atlas-cloud-logomark-white.svg" /><source media="(prefers-color-scheme: light)" srcset="assets/sponsors/atlas-cloud-logomark-black.svg" /><img alt="" src="assets/sponsors/atlas-cloud-logomark-black.svg" width="36" height="36" hspace="1" align="right" /></picture>

**[Atlas Cloud](https://www.atlascloud.ai/console/coding-plan)** is a full-modal AI inference platform: one AI API for video generation, image generation and LLM access, with unified access to 300+ curated models across every modality instead of a separate integration per vendor.

That single endpoint is what keeps this project's loop affordable — the pipeline is token-hungry by design, because gating a spec before codegen means running the analysis more than once. Atlas Cloud's coding plan is the budget-friendly route to that API.

**→ [Open the Atlas Cloud coding plan](https://www.atlascloud.ai/console/coding-plan)**

### Tripo

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/sponsors/tripo-logomark-white.svg" /><source media="(prefers-color-scheme: light)" srcset="assets/sponsors/tripo-logomark-black.svg" /><img alt="" src="assets/sponsors/tripo-logomark-black.svg" width="36" height="36" hspace="1" align="right" /></picture>

**[Tripo](https://www.tripo3d.ai/)** turns a prompt or a reference image into a production 3D asset: High Detail meshes up to 2M polygons for render and print, artist-grade quad **Smart Mesh** from 500 to 50K triangles for real-time engines, AI auto-rigging, PBR texturing up to 8K, and part-level segmentation. Exports GLB, FBX, OBJ, USD, STL and 3MF, with first-party plugins for Blender, Unity, Unreal, Godot, Cocos and ComfyUI.

A Tripo mesh and auto-rig of the same subject can serve as a baseline for comparing a procedural rebuild's silhouette, proportion and joint placement. The generated geometry is a hypothesis about surfaces the photo does not show, so hidden sides still need real photos or measurements.

**→ [Open Tripo Studio](https://www.tripo3d.ai/)**

### Hyper3D

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/sponsors/hyper3d-logomark-white.png" /><source media="(prefers-color-scheme: light)" srcset="assets/sponsors/hyper3d-logomark-black.png" /><img alt="" src="assets/sponsors/hyper3d-logomark-black.png" width="36" height="36" hspace="1" align="right" /></picture>

**[Hyper3D](https://hyper3d.ai/)** builds **Rodin**, which generates a 3D asset from a prompt or an image in seconds with high reference fidelity and coherent detail across views. Generation is steerable rather than a dice roll: bounding-box, voxel and point-cloud ControlNet guidance, partial editing to refine one region without disturbing the rest, smart low-poly optimisation, and ChatAvatar for rigged production faces. Exports STL, FBX, OBJ, GLB, glTF and USDZ.

A generated back is a design hypothesis, and only real photos or measurements of the subject count as evidence of its hidden sides.

**→ [Open Hyper3D Rodin](https://hyper3d.ai/)**

### Infistar

<a href="https://www.infistar.cc/register?aff=5HFLFPHZ&ref_source=link"><picture><img alt="" src="assets/sponsors/infistar-logomark.png" width="36" height="36" hspace="1" align="right" /></picture></a>

**[Infistar](https://www.infistar.cc/register?aff=5HFLFPHZ&ref_source=link)** is a unified multi-model API platform giving developers access to 200+ official models from 16 brands (Claude, GPT, Gemini, Grok, DeepSeek, and more) with one key. With pricing from 0.1x official rates (up to 99% off) and 1,000+ redundant routes with automatic failover, it supports vision and code generation workflows reliably. Recommended by 100+ top open-source projects, Infistar offers img2threejs users ¥5 in free credit when signing up via our exclusive link.

**→ [Open Infistar](https://www.infistar.cc/register?aff=5HFLFPHZ&ref_source=link)**

</details>

Sponsorship pays for compute. No check, default or benchmark in this repository is weighted toward a sponsor. To add your logo, open an issue or [write to the maintainer](mailto:hoainho.work@gmail.com).

## Contributing

[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](CONTRIBUTING.md)

Share a procedural material recipe, add a validation check, extend host coverage or contribute a demo. See the [contributing guide](CONTRIBUTING.md) and [roadmap](ROADMAP.md).

## License

img2threejs is released under the Apache License 2.0. See [LICENSE](LICENSE).

### Image attribution

The 180 mm lens in the EOS M6 render was modelled from [Lucasbosch’s photograph](https://commons.wikimedia.org/wiki/File:Canon_EF_180mm_f3.5L_Macro_USM_front_angled.jpg). The adapted lens artwork and its renderings are available under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). These terms cover that artwork and its renderings and leave the software license unchanged. [Credits and modifications](https://github.com/img2threejs/img2threejs-showcase/blob/8f79d4fe6bfe1af02e44bff94e25b62f629b6111/src/eos-m6-lens-studio/CREDITS.md#attribution-for-the-macro-artwork).
