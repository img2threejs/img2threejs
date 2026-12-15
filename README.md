<div align="center">

<img src="assets/logo.svg" width="112" height="104" alt="img2threejs logo" />

# img2threejs

**Turn one photo into a Three.js model you can edit part by part.**

A skill for Claude Code, Codex, OpenCode and Hermes. [Try it with one photo](#try-it-with-one-photo) to build editable procedural Three.js without a mesh generator.

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Version](https://img.shields.io/badge/version-2.0.1-green.svg)](CHANGELOG.md)

[Quick start](#quick-start) · [Live demos](#live-demos) · [Documentation](#documentation) · [Sponsors](#sponsors)

</div>

<p align="center">
  <a href="https://github.com/img2threejs/img2threejs-showcase/blob/8f79d4fe6bfe1af02e44bff94e25b62f629b6111/src/eos-m6-lens-studio/README.md"><img src="https://raw.githubusercontent.com/img2threejs/img2threejs-showcase/8f79d4fe6bfe1af02e44bff94e25b62f629b6111/public/references/eos-m6-lens-studio.webp" width="600" alt="Studio render of an EOS M6 camera body and lens, built in Three.js from measured surfaces and procedural parts"></a>
</p>

<p align="center">
  <em>EOS M6 lens studio, a hand-built benchmark that combines measured surfaces with procedural parts. Expect a run from one photo to differ.</em>
</p>

## Quick start

You need Node.js 18 or newer, Python 3.10 or newer, Git and one coding agent. The installer supports macOS and Linux.

Download this revision with Code, then Download ZIP on its GitHub page, and unzip it somewhere you trust and can write to. A checkout you already trust works too. Your agent reads its `SKILL.md` and runs its scripts, as shown next in [Try it with one photo](#try-it-with-one-photo).

<details>
<summary>Install a pinned release instead</summary>

The latest release may predate the one-photo procedural path, so pin a tag or commit that contains it. Replace the placeholder on the first line.

```sh
REF="REPLACE-WITH-A-TAG-OR-40-CHARACTER-SHA"
npx --yes img2threejs@latest doctor
npx --yes img2threejs@latest install --ref "$REF"
npx --yes img2threejs@latest doctor
```

- `@latest` only picks which installer runs. Without `--ref`, install and update follow GitHub's latest release, which must be a plain `vX.Y.Z` tag.
- `--ref` takes a `vX.Y.Z` tag or a full 40-character lowercase commit SHA. Branches and short SHAs are refused.
- Without `--host` (`claude`, `codex`, `opencode` or `hermes`), install and update change every detected agent.
- `doctor` only reads. Run it before and after, since `install --ref` can move an agent to an older version and `update --ref` refuses a downgrade.

Restart your agent afterwards. [docs/INSTALL.md](docs/INSTALL.md) covers Hermes profiles, plugins, troubleshooting and the [update procedure](docs/INSTALL.md#4-update-an-existing-install).

</details>

## Try it with one photo

Use a photo you have the right to use. In your agent, start in a new folder outside the unzipped one and paste this prompt, replacing the path with your unzipped folder.

> Read /path/to/img2threejs/SKILL.md and use it on this photo. Rebuild the object as editable procedural Three.js with no mesh providers, in a new folder. Show real captures and tell me what you inferred or could not see.

With a release that contains this path installed, you can start with "Use img2threejs on this photo" instead. A successful run gives you four things.

- A spec, which is a JSON file that lists each part, how it is built and what the photo does not show.
- An editable Three.js factory that returns a `THREE.Group`, built from the spec one pass at a time.
- Real captures and checks from several views, close-ups included, compared with your photo.
- A list of what was inferred or unknown, such as the back and the inside.

A run can also end with open questions and no finished model.

After the first result, pick a control you can see in your photo, such as a dial, knob or switch, and ask for one change. For a photographed dial it could read like this.

> Give the dial grip twice as many ribs. Leave every other part alone and show the close-up again.

The agent edits that one part in the spec, regenerates the factory and rechecks the views. Your wording also picks the route.

- **Plain request.** The default is a textured GLB when an image-to-3D generator is configured, and procedural code otherwise. A configured generator is not permission for a paid call.
- **Procedural.** Ask for procedural code, editable code or no mesh providers. This route needs no mesh provider, and Jev, an optional routing adviser, is not required. Blender is optional here, for local shape measurements of a tricky section with the [Blender shape bench](grimoire/build/detail_construction.md#optional-blender-shape-bench-evaluate-and-transfer-a-section). It never builds the factory or approves a check.
- **Textured GLB.** This route needs a Tripo account with credits, paid per generation, a Blender Python runtime and your attestation for the host model's review. See [docs/TEXTURED.md](docs/TEXTURED.md).

<details>
<summary>Run the first steps yourself</summary>

Use your unzipped folder as `SKILL`.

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

</details>

## See one edit change one part

The [construction studies](grimoire/build/studies/README.md) are a lens and a pocket radio, authored by hand as editable Three.js geometry. Each is a worked example of the method that you run from a disposable local copy and change one number at a time.

- `--grip-count 72` takes the lens grip from 48 to 72 ribs and changes nothing else.
- `--flutes 28` takes the radio tuner knob from 40 to 28 flutes. The knob's wall and face surfaces and its flute inserts are rebuilt to match, and the cabinet, grille and dial glazing stay as they were.

In the viewer, turning the tuner turns its pointer with it and rebuilds nothing. A flag regenerates the part itself. Look through the grille's round bores in the Clay view, which shows one neutral surface, under the moving key light. They show a recessed dark backing and can close at steep angles. When an opening looks filled, use the [ray probe](grimoire/build/detail_construction.md#when-a-real-opening-looks-filled). The [construction guide](grimoire/build/detail_construction.md) shows how each part is authored.

## Honesty about limits

One photo cannot show hidden sides or guarantee exact geometry, so no result is guaranteed to match it. The skill labels what it could not see as inferred or unknown, and it says when output is approximate, stylized or low-poly. It mirrors a visible side only where the visible form supports that symmetry. Hard-surface objects fit best, and characters are stylized reconstructions without a promise of photographic likeness. "This cannot reach the requested fidelity from this image" is a valid and expected result.

## Live demos

[Open the live gallery](https://img2threejs.io/) to orbit each model in your browser and read its source. The entries mix provenance. They differ in technique, skill version and how much was authored by hand, and some load assets, so read an entry's source before judging what a one-photo run produces.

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

The list is generated from the gallery's [`demos.json`](https://img2threejs.io/demos.json) by `scripts/ci/showcase_table.py`. **Built with** is the version tag in each demo's own `generatedWith` record, shown as — when it names none. The gallery source is [img2threejs/img2threejs-showcase](https://github.com/img2threejs/img2threejs-showcase).

</details>

## Plugins and routing

The procedural path above needs no plugin. Plugins add domains such as rigged characters and CS2 skins and install through the separate `img2` harness, see [docs/INSTALL.md](docs/INSTALL.md#3-required-plugins-and-runtime-preflight) and [docs/PLUGINS.md](docs/PLUGINS.md). The base skill ships the generic and character profiles, which need no plugin. A profile whose plugin is missing fails and names what is installed. The base skill is not a plugin, so do not install this repository with `img2 add`.

Routing decides which plugin could own a request and can create pending child runs. In this release it builds nothing, and `decision.py`, `terminal.py`, `cs2_evidence.py` and `route.py --complete-child` exit 3 with `routing-only`. Jev routing is optional and needs your own login and per-run consent. Details are in [grimoire/intake/routing.md](grimoire/intake/routing.md).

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

The table is generated from the live catalog by `scripts/ci/plugin_table.py`. `img2 plugins` lists the same catalog.

</details>

## Documentation

- **Use it.** [Install and update](docs/INSTALL.md), [standard prompts](docs/standard-prompts/README.md) for building, polishing and effects, and the [textured GLB route](docs/TEXTURED.md).
- **How it works.** [Architecture](docs/ARCHITECTURE.md) for the pipeline and its checks, [script reference](grimoire/scripts.md) for every flag, [token cost](docs/TOKEN_COST.md) per stage and [plugins](docs/PLUGINS.md).
- **Project.** [Roadmap](ROADMAP.md), [changelog](CHANGELOG.md), [contributing](CONTRIBUTING.md) and [license](LICENSE).

## Support the project

img2threejs is free and open source. You can support it on [Ko-fi](https://ko-fi.com/O8A625YLSR) or through the [donate page](https://img2threejs.io/donate.html), which also lists VietQR, MoMo and PayPal.

## Sponsors

Five sponsors pay for the inference behind this project's check reruns, render comparisons and material fits.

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

These descriptions are provided by the sponsors and were not checked independently here. The Infistar link is a referral link.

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

It pairs with img2threejs as the measuring stick. A procedural rebuild lives or dies on silhouette, proportion and joint placement, and a quad mesh plus an auto-rig of the same subject gives those gates a second read that one reference photograph cannot settle on its own.

**→ [Open Tripo Studio](https://www.tripo3d.ai/)**

### Hyper3D

<picture><source media="(prefers-color-scheme: dark)" srcset="assets/sponsors/hyper3d-logomark-white.png" /><source media="(prefers-color-scheme: light)" srcset="assets/sponsors/hyper3d-logomark-black.png" /><img alt="" src="assets/sponsors/hyper3d-logomark-black.png" width="36" height="36" hspace="1" align="right" /></picture>

**[Hyper3D](https://hyper3d.ai/)** builds **Rodin**, which generates a 3D asset from a prompt or an image in seconds with high reference fidelity and coherent detail across views. Generation is steerable rather than a dice roll: bounding-box, voxel and point-cloud ControlNet guidance, partial editing to refine one region without disturbing the rest, smart low-poly optimisation, and ChatAvatar for rigged production faces. Exports STL, FBX, OBJ, GLB, glTF and USDZ.

It answers the one question a single photograph never can — what the back looks like. Generate the subject, orbit it, and the hidden sides become references the material and surface gates can actually be run against, instead of assumptions the pipeline has to make silently.

**→ [Open Hyper3D Rodin](https://hyper3d.ai/)**

### Infistar

<a href="https://www.infistar.cc/register?aff=5HFLFPHZ&ref_source=link"><picture><img alt="" src="assets/sponsors/infistar-logomark.png" width="36" height="36" hspace="1" align="right" /></picture></a>

**[Infistar](https://www.infistar.cc/register?aff=5HFLFPHZ&ref_source=link)** is a unified multi-model API platform giving developers access to 200+ official models from 16 brands (Claude, GPT, Gemini, Grok, DeepSeek, and more) with one key. With pricing from 0.1x official rates (up to 99% off) and 1,000+ redundant routes with automatic failover, it supports vision and code generation workflows reliably. Recommended by 100+ top open-source projects, Infistar offers img2threejs users ¥5 in free credit when signing up via our exclusive link.

**→ [Open Infistar](https://www.infistar.cc/register?aff=5HFLFPHZ&ref_source=link)**

</details>

Sponsorship pays for compute. No check, default or benchmark in this repository is weighted toward a sponsor. To add your logo, open an issue or [write to the maintainer](mailto:hoainho.work@gmail.com).

## Contributing

Contributions are welcome, especially procedural material recipes, new checks, host coverage and demos. See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

Apache License 2.0. See [LICENSE](LICENSE).
