<div align="center">

<img src="assets/logo.svg" width="112" height="104" alt="img2threejs logo" />

# img2threejs

**Build editable Three.js models from a single photo.**

For the highest quality, we recommend **native procedural Three.js**. Refine the shape and materials of each part in code, without a mesh provider or Jev. [Try it with one photo](#try-it-with-one-photo).

For a quick textured GLB draft, you can use **Hyper3D** or **Tripo**. Both generators are optional.

[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg?logo=apache&logoColor=white)](LICENSE)
[![Version](https://img.shields.io/badge/version-2.6.1-green.svg?logo=semver&logoColor=white)](CHANGELOG.md)
[![npm downloads](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fimg2threejs%2Fimg2threejs%2Fdownload-stats%2Fbadge-npm.json&logo=npm&logoColor=white)](https://www.npmjs.com/package/img2threejs)
[![git clones](https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2Fimg2threejs%2Fimg2threejs%2Fdownload-stats%2Fbadge-clones.json&logo=git&logoColor=white)](https://github.com/img2threejs/img2threejs/tree/download-stats)
[![PRs welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg?logo=github&logoColor=white)](CONTRIBUTING.md)
[![Runtime](https://img.shields.io/badge/runtime-Three.js-000000.svg?logo=threedotjs&logoColor=white)](https://threejs.org)
[![Tooling](https://img.shields.io/badge/tooling-Python%203.10%2B%20stdlib-3776ab.svg?logo=python&logoColor=white)](forge)
[![Scripts](https://img.shields.io/badge/scripts-forge%20%2F%20scripts-3776ab.svg?logo=gnubash&logoColor=white)](scripts)

[![Sponsor](https://img.shields.io/badge/Sponsor-Ko--fi-FF5E5B.svg?logo=kofi&logoColor=white)](https://ko-fi.com/iamnick)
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

### [Showcase](https://img2threejs.io/)&#8239;↗ · [Playground](https://playground.img2threejs.io/)&#8239;↗ <sub>(sign&#8209;in&nbsp;required)</sub>
<!-- showcase:link-only -->

</div>

<a id="textured-glb-requirements"></a>

<a id="optional-tripo-setup-for-textured-glbs"></a>

### Optional textured GLB workflows

- **Generation** — Choose **Hyper3D** or **Tripo**. Export a GLB from Hyper3D or connect your Tripo MCP account for built-in generation. Check the credit cost first.
- **Rendering** — For the built-in workflow, set up Blender’s `bpy` with `img2 provision` or [use an existing runtime](docs/TEXTURED.md#requirements).
- **Review** — [Authorize the host model](docs/TEXTURED.md#host-model-review-default) (`model:<id>`) before sharing images. Jev is optional.

---

## Try it with one photo

Open a trusted, writable checkout of this revision, or extract its ZIP from **Code → Download ZIP** on GitHub. Start a new project outside that folder, attach a photo of an object you have permission to use, and give your agent this prompt with the real path to `SKILL.md`.

> Read /path/to/img2threejs/SKILL.md. Rebuild the object in this photo as editable procedural Three.js without mesh providers. Compare your renders with the photo, show close-ups and label any details you inferred.

If the skill is already installed in your agent, replace only the first sentence with "Use img2threejs." and keep the rest. You do not need a command line, because the agent runs every step for you.

A successful run gives you an editable JSON spec, a Three.js factory that returns a `THREE.Group`, rendered views and notes on uncertainty. One photo cannot show the back or the inside, so those stay inferred or unknown.

Starting from a clean setup and prefer to run the commands yourself? Follow the [manual steps](docs/INSTALL.md#run-the-first-steps-yourself), which have their own exit-1 stop conditions. To see how parts are built, read the [construction guide](grimoire/build/detail_construction.md) and try the [lens and radio studies](grimoire/build/studies/README.md).

### Create a weapon with an epic ultimate

Attach a weapon reference image to an agent with img2threejs installed and paste this prompt:

```text
Create a detailed 3D warhammer from this reference. Give it a devastating thunder ultimate with branching lightning, a ground-shattering impact, flying debris, volumetric dust, and cinematic sound effects. Make it feel like a legendary AAA weapon. Keep it interactive and optimized for mobile.
```

Use the [weapon VFX library and weapon demo](docs/weapon-vfx.md) for the action, and the
[weapon VFX director](docs/vfx-director.md) to plan the beats and review the captures.

---

## What it does

You give it one reference image of an object. It produces a `THREE.Group` factory written in TypeScript that recreates that object from primitives, procedural shaders, and generated geometry — with a runtime hierarchy (pivots, sockets, colliders) so the result is ready to animate, not an inert lump.

It runs under Hermes, Claude Code, Codex, or OpenCode. It is agent-agnostic: wherever the docs say "agent vision" or "agent browser tool", it uses whatever the host provides — native image reading, a browser MCP, the project preview, or a user-supplied screenshot.

### Optional Three.js action runtime

Count normal mesh triangle submissions, switch a static procedural mesh to a lighter geometry at
smaller projected sizes, and drive a socket-following ring and explicitly enabled sound from the
same action cue. These [runtime modules and example](docs/action-runtime.md) are opt-in; the
reconstruction pipeline and its offline triangle budget are unchanged.

For a cinematic weapon action, the optional [weapon VFX director](docs/vfx-director.md) turns a
sculpt spec and the runtime module catalogue into a five-beat plan with tier budgets, then checks
local captures and requires separate visual evidence. Start with the
[weapon ultimate prompt](docs/standard-prompts/weapon-ultimate.md). The director runs offline;
it does not render the action, certify photosensitivity safety, or measure FPS.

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

## Glass Logo Studio (web app)

`web/` contains a Nuxt 4 app that turns any uploaded logo, icon or image into a true-to-size 3D
glass model in the browser: trace the silhouette, extrude it in millimetres with a rounded bevel,
render it with a refractive glass material, and export GLB / STL / PNG.

```bash
cd web && pnpm install && pnpm dev
```

See [web/README.md](web/README.md) for how the trace and glass pipeline work.

---

## Quick start

Needs **Node.js ≥ 18, Git and Python ≥ 3.10**, and one of Claude Code, Codex, OpenCode or Hermes. The installer supports macOS and Linux.

### 1. Install the base skill

Install the skill by following [`docs/INSTALL.md` §1](docs/INSTALL.md#1-install-the-skill), or paste its [prompt for your agent](docs/INSTALL.md#paste-this-to-your-agent) and let the agent do it. Hermes users with a named profile also link the skill into that profile, as §1 describes. Then **restart your agent** and go to [step 4](#4-run-a-reconstruction-in-your-agent).

Want a specific release or commit rather than the latest? See [Install a pinned release](docs/INSTALL.md#install-a-pinned-release). Want a manual or single-agent install, or did something fail? [`docs/INSTALL.md`](docs/INSTALL.md) covers expected output, [troubleshooting](docs/INSTALL.md#6-when-something-is-off), uninstall and other agents such as Cursor.

**Already installed?** Update with the row that matches your install in [`docs/INSTALL.md` §4](docs/INSTALL.md#4-update-an-existing-install).

### 2. Install the plugin harness

The default install selects character, cs2, interior and pixi2d, and Jev is opt-in. An explicit subset is allowed, and a missing domain must not silently become generic. Plugins use the separate `img2` harness (`~/.img2`), which you set up once. [`docs/INSTALL.md` §3](docs/INSTALL.md#3-required-plugins-and-runtime-preflight) has the setup and says what it changes on your machine.

A new, explicit standalone `procedural-generic` run can work without plugins. That is separate from the full installation and from any plugin domain you request.

### 3. Plugin selection and readiness

Generic objects and the static `procedural-character` profile are built in. Animated characters and other plugin domains need their plugin, installed through the separate `img2` harness after [harness setup](docs/PLUGINS.md#install). A missing requested domain stops the run, and the skill never swaps in generic.

<!-- plugins:start -->
| Plugin / source README | Adds | Access | Install after harness setup |
|---|---|---|---|
| [character](https://github.com/img2threejs/plugin-character) | Character rigging and animation: skeleton from a GLB, skin conditioning, clip measurement, action design, and a twelve-check rig gate. | Public | `img2 add character --yes` |
| [cs2](https://github.com/img2threejs/plugin-cs2) | Counter-Strike 2 weapon and glove skin reconstruction: intake contract, authoritative classification, finish/material recipes, and a blocking review gate. | Public | `img2 add cs2 --yes` |
| [environment](https://github.com/img2threejs/plugin-environment) | Install and manage the private img2 environment plugin through the img2 harness. Authorized GitHub access is required. | **Private — authorized Git access required** | `img2 add environment --yes` |
| [hello-cube](https://github.com/img2threejs/plugin-hello-cube) | Turn an image into a deterministic Three.js cube (contract exerciser) | Public | `img2 add hello-cube --yes` |
| [img2glb](https://github.com/img2threejs/plugin-img2glb) | Turn an image into a GLB 3D mesh via the hosted TRELLIS space | Public | `img2 add img2glb --yes` |
<!-- plugins:end -->

The table above is generated from the live catalog (`scripts/ci/plugin_table.py`). `img2 plugins` lists all plugins. Open each plugin's linked README for its input requirements, dependencies and tool setup.

Plugins are optional unless you request their domain. The catalog includes optional extras, and the routed set is pinned separately in the harness's `plugins.lock.json`. Provisioning records an explicit subset (default character, cs2, interior and pixi2d) in `$IMG2_HOME/runtime/selectors.json`. Before routing, run the [preflight](docs/INSTALL.md#3-required-plugins-and-runtime-preflight), which requires the selected domain plugins at their pins and resolved route dependencies without probing Jev, even in older all-five selections. Jev is not required for host routing or likeness review, and only an explicit Jev decider requires pinned Jev and usable auth. Unselected capabilities say `not installed by choice`. Older published installers may still install only the skill, and bundled install and repair is not supplied by this core check. The isolated [E2E runner](docs/E2E.md) accepts object roles and typed observations for room routing, and interior requires `interior-bpy>=4.3` through trusted `IMG2_BLENDER_PYTHON`, not a separate Blender CLI.

An installed domain plugin contributes its checklist steps, evidence collection, spec augmentation (quality floors merge raise-only), and blocking review gates. With no plugins installed, the base has `generic` and `character` profiles. A profile whose plugin is missing (`cs2`, `animated-character`) fails loud naming what is installed. It never silently downgrades. The base skill is not a plugin, so **do not use `img2 add` to install this repository.**

**Private `environment` plugin:** needs a GitHub account with access to its repository and working
Git credentials. The public [`img2-environment`](https://www.npmjs.com/package/img2-environment)
installer can bootstrap the harness but does not grant that access. Hermes users link each plugin
by hand ([`docs/INSTALL.md` §3](docs/INSTALL.md#3-required-plugins-and-runtime-preflight)). Why a run
cannot see an installed plugin, and how plugins reach the pipeline: [`docs/PLUGINS.md`](docs/PLUGINS.md).
To write a plugin, follow [WRITING_A_PLUGIN.md](https://github.com/img2threejs/img2/blob/main/docs/WRITING_A_PLUGIN.md).

**Routed integration: routing only.** Read [`grimoire/intake/routing.md`](grimoire/intake/routing.md) before routing or creating children. Routing decides an eligible owner and can then initialize pending child states with independently approved harness pins. Neither result builds or accepts anything, and a pending child is not a build or a deliverable. Ordinary routing uses the host model by default, with no Jev installation, login or terminal requirement. Missing answers return `questions-ready`, and you answer them from the bound images with the current host model before resuming. The local `authorizationId` binds this routing request only, not build, review, repair or delivery authority. Integrated build strategy, review, repair and completion are unavailable for everyone in this release, including with explicit Jev or caller-supplied policy. Their commands return `routing-only` with exit 3, so do not request login to unlock them. Standalone textured `likeness.py` is separate, and its explicit Jev path still requires the existing image-disclosure and paid-call consent.

Host usage of `0/0` means unavailable or unverified, not measured zero, and positive counts are self-reported. Receipt displays and exports are not measured charges, and a token budget limits the counters you supply, not host spend. The v1 per-decision limit remains 64,000 tokens, and the 227,239-token dragon case still overruns it. See [deciders](grimoire/intake/routing.md#51-explicit-no-account-routing-decider).

| Plugin | Adds | Output kind | Reached when |
|---|---|---|---|
| `interior` | One enclosed metric Blender room, PBR/export and composition handoff | `3d-scene` | one enclosed `scene-container`; native geometry, material/part captures and semantic review remain separate gates |
| `character` | Rigged characters with frozen-pose parity and blocking rig gates | `rigged-3d` | explicit rig intent and actual per-child approved runtime/rig evidence; a narrow live probe is not blanket qualification |
| `cs2` | CS2 skin spec augmentation inside a base child | `spec-augmentation`, ending as a `3d-object` | authoritative source/classification approval plus mechanical and semantic terminal gates |
| `pixi2d` | Editable artwork in an existing PixiJS host | `2d-scene` | explicitly `--expected-output 2d`; never a downgrade from 3D |
| `jev` | Optional image-aware routing advice | none; advice only | explicit login and per-run four-purpose disclosure/paid-call consent |

`interior`, `pixi2d` and `jev` are absent from the generated catalog table above. Confirm local availability with `img2 plugins` and `img2 doctor`, because routing installs nothing. Jev is optional. Only if you choose Jev, you rather than the agent sign in and grant its per-run consent for image disclosure and paid calls, with the commands in the [routing guide](grimoire/intake/routing.md). Never paste a key into chat. Missing consent suspends explicit Jev routing, and an authenticated decline is distinct from an outage. Neither permits disclosure to another recipient. Executable fallback commands are refused before any fallback work, and the standalone OMP fallback adapter also refuses.

CS2 0.3.0 uses a paired, incompatible terminal-request gate ABI. Core binds an immutable per-run descriptor into the authenticated review, and the global locator is discovery only. The CS2 evidence helper returns `routing-only` before policy loading or capture. The retained [CS2 evidence protocol](docs/PLUGINS.md#cs2-run-request-protocol) is not a supported CLI workflow or a terminal acceptance path in this release.

Observed evidence is narrow: actual Chrome scene placement/composition/measurement and CS2
capture/replay fixtures, a bpy interior geometry audit with four views, 925 character pose vertex
comparisons, and Pixi authority/replay probes. Synthetic self-reference does not prove identity or
artwork quality. No held-out real-image/expert qualification, renewed live Jev delivery or release
acceptance is claimed. Initialized children and completed child rows remain progress; composition
and independent scene acceptance are separate. Commands, exact trust boundaries and integration
status: [`grimoire/intake/routing.md`](grimoire/intake/routing.md); plugin-side contract:
[`docs/PLUGINS.md`](docs/PLUGINS.md#routed-plugins-and-the-advisory-boundary).

### 4. Run a reconstruction in your agent

Restart the agent (or start a new session) after installing skills, then give it the prompt from [Try it with one photo](#try-it-with-one-photo). In Claude Code you can also attach an image or give its path and invoke the skill by name.

> /img2threejs Rebuild the object in ./reference.png as a procedural Three.js model. Keep its proportions, silhouette and colours. Follow the quality gates. Report the output files, render-review evidence and any inferred regions.

In another host, ask the agent to use the installed `img2threejs` skill with that image.
A request for an editable, procedural or code-built model of one object from one image uses the
[single-image procedural entry](SKILL.md#single-image-procedural-entry): use
`--profile procedural-generic`, record method decisions in a run note, and distinguish observations,
inferences and unknowns. Method cards and retrieval limits guide decisions; they do not measure
the object. The [mechanical recipes](grimoire/build/mechanical_fits.md) use manual checks and static
samples, not verified fastener fit or continuous clearance. A private image limited to local
measurement is never shown to a model. Report unavailable checks as not measured.

Under [standalone preflight](grimoire/intake/procedural_decisions.md#standalone-preflight), report
unrelated domain preflight failures separately: they do not block standalone `init` or `next`. A
requested domain keeps its own preflight and never falls back to generic. Generic lookup uses
bundled `core_3d`; an explicit `--collection` selects only the search corpus. Stop if a required
local tool is missing; this lane does not install, repair or call a provider. The plain default
and provider selection are unchanged.

For a plugin workflow, name the profile explicitly, for example:

> Use img2threejs with the installed cs2 domain and ./reference.png. Follow the cs2 profile and its family-specific reconstruction and review gates.

> Use img2threejs with the installed character plugin and ./reference.png. Follow the animated-character profile. Do not claim animation readiness until its rig gates pass.

The agent validates the image, writes an assessment and spec, generates the factory pass by pass, and reviews rendered comparisons. Installation alone does none of that. To resume a multi-session reconstruction, ask the agent to continue from the saved state in your project folder, or take the steps yourself with the [manual steps](docs/INSTALL.md#run-the-first-steps-yourself).

### 5. Audit and maintain the installation

The [base skill’s `doctor` report](docs/INSTALL.md#4-update-an-existing-install) shows which agents link to the skill. The [harness checks](https://github.com/img2threejs/img2#troubleshooting) cover registered plugins and their runtimes. Assess visual likeness and animation quality with rendered comparisons and the relevant domain checks.

A [plugin update check](docs/INSTALL.md#4-update-an-existing-install) can exit 1 when an update is pending. Local `--link` checkouts are live and update leaves them in place. See [installation troubleshooting](docs/INSTALL.md#6-when-something-is-off) and [plugin replacement rules](https://github.com/img2threejs/img2#refs-replacement-and-common-refusals).

### Driving it harder

The one-liner leaves the judgement calls to the skill. When you already know what "correct" means for your subject, say so in a short follow-up that changes one part. If the object has a ribbed dial, try this.

> Give the dial grip twice as many ribs. Leave every other part alone and show the close-up again.

Add a line like one of these when it fits your subject.

- **A specific person or character** — `Maximize likeness: fit the parametric template to the landmarks, de-light and camera-match the reference, then project it. Tell me which regions are inferred.`
- **An animal or creature** — `This is a creature, not a humanoid — use the quadruped body plan and the body-unit proportion system.`
- **A saturated anodized or candy finish** — `The coat is candy-coat, not gem-metal. Keep the hue; do not let the environment steal it.`
- **A cost ceiling** — `Stay at low effort and skip the presentation composer; I only need the evaluation render.`

### Choosing a workflow

- **Native procedural Three.js** — Ask for editable code, procedural geometry or no mesh providers to select this workflow even when a generator is configured. You can refine individual parts against the photo and use the [Blender shape bench](grimoire/build/detail_construction.md#optional-blender-shape-bench-evaluate-and-transfer-a-section) to measure complex cross-sections.
- **Hyper3D (optional)** — Generate a model in [Hyper3D Rodin](#hyper3d) and export it as a GLB. For character projects, you can use that file as a [measurement reference](#copy-paste-prompts-for-the-glb-reference-route).
- **Tripo (optional)** — The built-in textured workflow uses Tripo MCP. Each generation costs credits. Confirm the cost before generating, then use Blender’s `bpy` to inspect and render the model. [Authorize the host model](docs/TEXTURED.md#host-model-review-default) before sharing images for review. See the [textured GLB guide](docs/TEXTURED.md).

If you leave the choice open, img2threejs selects a textured GLB when a generator is configured and procedural Three.js otherwise. Configuring a generator does not authorize a paid call.

The [standard prompts](docs/standard-prompts/README.md) are four copy-paste prompts, one per job.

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

The executable reference for every script flag is [`grimoire/scripts.md`](grimoire/scripts.md), and the gate-by-gate contract is [`grimoire/review/gates_reference.md`](grimoire/review/gates_reference.md).

---

## Why it is token-efficient

Most image-to-3D agent loops burn tokens by asking the model to do mechanical work — re-reading the whole model every pass, scoring pixels, validating JSON by hand, re-running steps it already did. img2threejs pushes all of that into deterministic scripts and spends model tokens only where judgment is actually required.

- **Scripts enforce, the model judges.** The Python scripts handle validation, gating, spec authoring, PBR extraction, comparison-sheet packaging, and pipeline state. They never score visuals. The model's tokens go to one thing: looking at a single side-by-side sheet and deciding pass or fail.
- **Standard-library validation.** The core Python validation helpers use the Python 3.10+ standard library. The installer, rendering tools and optional workflows have their own [requirements](docs/INSTALL.md).
- **Pass-gated generation.** The code generator emits only the currently unlocked build pass. The model does not regenerate or re-read the entire model on every iteration — each step is small and scoped.
- **Fail fast, before codegen.** A strict-quality gate blocks shallow specs before a single line of Three.js is generated, so you never spend tokens rendering a model that was underspecified from the start.
- **One image per review.** Each pass is judged from exactly one packaged comparison sheet (reference beside render), not a scattering of screenshots.
- **Text output, not binaries.** The result is diffable TypeScript plus a JSON spec — small, reviewable, and version-controllable, instead of multi-megabyte mesh files.

The net effect: you still get a faithful 3D model from an image, but the expensive model context is reserved for visual judgment and code, not bookkeeping. For the full per-stage and per-cycle token breakdown, see [docs/TOKEN_COST.md](docs/TOKEN_COST.md).

---

## Optional tooling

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

**Current version · v2.6.1 — Wind effects**

Start with [one photo](#try-it-with-one-photo) and build [close-up details](grimoire/build/detail_construction.md)
in native Three.js. The [lens and radio studies](grimoire/build/studies/README.md) show how to
change a dimension, rebuild the model and check the result from several angles. The
[action runtime](docs/action-runtime.md) and the [weapon VFX library](docs/weapon-vfx.md) are for
applications that choose to import them.

**Latest GitHub release · [v2.6.1](https://github.com/img2threejs/img2threejs/releases/tag/v2.6.1)** · 2026-12-29

- **Wind effects** — Wind blades, a tornado and a sweeping gust carry petals, leaves, dust and stones. The [library](docs/weapon-vfx.md) now has 13 effects and 7 ready-made ultimates.
- **Gale Dance** — A new ultimate on a simple folding fan: three cuts, a tornado, then a gust across the arena. The demo now shows when its effects are ready.

To use source newer than this release, [pin its full commit SHA](docs/INSTALL.md#install-a-pinned-release).
The installer expects a three-part release tag. For the two-part `v2.4` tag, use the
[release commit](ROADMAP.md#version-labels).

**Shipped earlier**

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
  `animated-character` served by `plugin-character`. The static `character` domain is still built into the core. The "plugin
  ecosystem and API" originally slotted for the Procedural World bundle, shipped first as its own major.
- **v2.0.1** (2026-11-05) — Profile preflight and plugin setup guidance help users identify missing plugins before a build.
- **v2.4** — textured GLB build path, host-model review with explicit permission, clearer routing and browser mesh exporters.
- **v2.5.0 — Editable procedural details** — one-photo guide, shape helpers and editable lens and radio studies.
- **v2.5.1 — Optional action runtime** — projected-size triangle budgets, one action clock for a ring and a sound, and a copyable weapon prompt.
- **v2.6.0 — Weapon VFX library** — twelve effects, six ready-made ultimates, a procedural warhammer demo and an offline VFX director.

**Future themes** — none has a confirmed date or number.
- **Character split** — the in-repo static `character` domain joins `plugin-character`, so the base names no domain and the v2.0 plugin split closes.
- **Environment** — buildings, rooms, streets, vegetation, terrain-aware and multi-object reconstruction.
- **Game Pipeline** — Unity and Unreal exporters, a Blender bridge, LOD and collision-mesh generation.
- **Animation** — auto rigging, auto skin weights, Mixamo compatibility, facial rig.

**Tentative planning targets**
- **AI Studio** (unscheduled) — web UI, batch processing, visual prompt builder, cloud rendering.
- **v3.0 — The Procedural World Update** — multi-view reconstruction, procedural city generation, semantic world understanding.

**→ Full roadmap** — per-version detail, the four-phase long view, and the tracked capability gaps: **[ROADMAP.md](ROADMAP.md)**. Technical specification: [docs/UPGRADE_PLAN.md](docs/UPGRADE_PLAN.md).

---

## Honesty about limits

A single photo cannot establish depth or hidden surfaces. The skill uses symmetry only where the visible shape supports it, labels inferred details and can stop to ask for more evidence. Expect stylized characters and the best results on hard-surface objects.

One photo in does not mean one pass. The agent builds in stages, compares each render with the photo and corrects it, by default up to 3 times per stage and 6 in total. A person or character takes the most work: the built-in starting point is a neutral two-legged adult whose face, hair, hands and clothes are placeholders. There is no starter template for animals and mascots.

---

## Star history

If img2threejs is useful to you, a star helps others find it.

<a href="https://www.star-history.com/#img2threejs/img2threejs&amp;Timeline">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/chart?repos=img2threejs/img2threejs&amp;type=timeline&amp;legend=top-left&amp;theme=dark" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/chart?repos=img2threejs/img2threejs&amp;type=timeline&amp;legend=top-left" />
    <img alt="Line chart of GitHub stars for img2threejs over time, linking to the Star History page" src="https://api.star-history.com/chart?repos=img2threejs/img2threejs&amp;type=timeline&amp;legend=top-left" width="600" />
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
render-vs-reference pass and every material fit spends tokens. These five pay for that loop. The Infistar link is a referral link.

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

A Tripo mesh and auto-rig of the same subject can serve as a baseline for comparing a procedural rebuild's silhouette, proportion and joint placement. The generated geometry is a hypothesis about surfaces the photo does not show, so hidden sides still need real photos or measurements.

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

A generated back is a design hypothesis, and only real photos or measurements of the subject count as evidence of its hidden sides.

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

### Image attribution

The 180 mm lens in the EOS M6 render (`assets/eos-m6-lens-studio.png`) was modelled from [Lucasbosch’s photograph](https://commons.wikimedia.org/wiki/File:Canon_EF_180mm_f3.5L_Macro_USM_front_angled.jpg). The adapted lens artwork and its renderings are available under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). These terms cover that artwork and its renderings and leave the software license unchanged. [Credits and modifications](https://github.com/img2threejs/img2threejs-showcase/blob/8f79d4fe6bfe1af02e44bff94e25b62f629b6111/src/eos-m6-lens-studio/CREDITS.md#attribution-for-the-macro-artwork).
