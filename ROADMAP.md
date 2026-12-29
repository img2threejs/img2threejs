# img2threejs Roadmap

**Current version · v2.6.1 — Wind effects**

Use a single reference photo to plan the visible parts of an object, build editable
Three.js geometry and inspect the result from several angles. See the
[v2.5 workflow](#v25--editable-procedural-details). v2.5.1 adds an
[optional action runtime](#v251--optional-action-runtime) and v2.6.0 an optional
[weapon VFX library](#v260--weapon-vfx-library). v2.6.1 adds [wind effects](#v261--wind-effects) to that library.

[GitHub release v2.4](https://github.com/img2threejs/img2threejs/releases/tag/v2.4) shipped on 2026-12-14.
It adds a [textured GLB workflow](docs/TEXTURED.md), host-model review with optional Jev,
runtime selection and browser mesh exports for geometry checks.

[Shipped releases](#shipped) · [Roadmap](#roadmap) · [Version details](#version-details) · [Technical plan](docs/UPGRADE_PLAN.md)

### Version labels

The current core version is `2.6.1`. The [skill](SKILL.md), [README](README.md) badge and
new routing records use this version. The latest GitHub release is `v2.6.1`.
The npm installer is versioned separately.

To use source newer than that release, [pin a full commit SHA](docs/INSTALL.md#install-a-pinned-release)
from the revision you want to use.

Automatic release lookup requires a three-part tag (`vX.Y.Z`). The installer rejects
the two-part tag `v2.4` during lookup and when passed as `--ref v2.4`.
For v2.4, pin the release commit
[`fe2b55080d5413cfd7adfa46168e8afca69e493a`](https://github.com/img2threejs/img2threejs/commit/fe2b55080d5413cfd7adfa46168e8afca69e493a).

### Installation integration

The v2.4 code includes validated provisioned selector fallback, selected-plugin preflight,
visible route rejection reasons, and offline Jev release-lock regeneration/checking.
The isolated E2E runner accepts role/observations; pinned routing distinguishes missing
dependency executables from provider errors. Interior discovery and authority use trusted
`IMG2_BLENDER_PYTHON` for `interior-bpy>=4.3`, retaining venv invocation identity. Missing bpy
only makes interior ineligible; it never authorizes another native producer.
The default host routing path needs no Jev. Explicit Jev routing retains paid consent. The routed
release ends at a decided route and pending child states; integrated lifecycle and executable
outage fallback are refused. Standalone textured review defaults to the user-attested host model,
independent of Jev installation or credentials. Review and delivery retain immutable pipeline bindings.
CS2 uses the paired 0.3.0 immutable request ABI with context-bound per-run selection, strict
replay envelopes and non-authorizing evidence checks at the library level; the CS2 evidence CLI
is disabled in v2.4. Generic gate PASS remains mechanical-only; routed source,
held-verifier and semantic requirements are unchanged.
**Remaining work** includes independently reviewed production policies, native integration,
visual evidence, final release pins, bundled installation and repair, and clean-home acceptance
checks for both installation and routing.

## Shipped

| Version | Theme | Date | Highlights |
|---|---|---|---|
| v1.0 | Object pipeline | 2026-07-15 | Staged sculpt pipeline (blockout through optimization), render-vs-reference review loop, action-ready runtime hierarchy |
| v1.1 | Detail-first analysis | 2026-07-15 | Required `detailInventory` artifact (gloss, bevel, fasteners, linework, stains), strict-quality gate blocking shallow specs before codegen |
| v1.2 | Humanoid character generator | 2026-07-21 | Character/hybrid domain detection, anatomy-aware track, proportion-lock and feature-placement gated passes, per-part character materials |
| v1.3 | Quality & efficiency (Divine Eye) | 2026-07-22 | Deterministic multi-signal review harness, input-integrity and geometry-truth gates, reference-grounded texture/material analysis, CIEDE2000 colour math |
| v1.4 | Weapon Pipeline | 2026-07-25–26 | CS2 image-matched reconstruction, provenance-aware intake and local search, projection-first finishes, family-specific adapters, structural review and component-coverage gates |
| v1.5 | The Character Update | 2026-08-12 | Skeleton derived from the component tree and bound to `SkinnedMesh` geometry, geodesic skinning, hair as a five-stage subsystem with a hard scalp-exposure gate, chirality gates, interior-difference review, `tapered-sweep`, material pipeline with a blocking acceptance gate, resumable workflow state |
| v1.5.2 | Character rigging & animation | 2026-08-25 | Clip measurement vocabulary and classifier, corrected loop rule (poseReturn, not travel), proximity weight blending, topology-driven chain resolution, foot-contact gate, and the G1-G10 gate suite where an unmeasured gate reports `unevaluated` rather than a pass |
| v2.0 | The Plugin Update — plugin ecosystem & API | 2026-09-05 | Domain registry (`forge/_shared/domains/`), pull-based spec augmentation with raise-only quality floors, emission-target socket with provenance, per-plugin blocking gates, the img2 harness (`install/add/doctor/sync/capabilities`); CS2 extracted into `plugin-cs2`, `animated-character` served by `plugin-character`, the static `character` domain still built into the core. Pulled forward from the original Procedural World bundle |
| v2.0.1 | Profile preflight and plugin guidance | 2026-11-05 | Pick a profile from what the image shows, list available profiles, never fall back to `generic` silently, and give the user the plugin install commands and wait. Documents the `img2` harness |
| v2.4 (GitHub release) | Textured GLB build path | 2026-12-14 | Generator-made textured GLB (paid per generation), Blender processing, host-model review that needs explicit permission for the named model, Jev optional, clearer routing and runtime selection, browser mesh exporters for review |
| v2.5.0 | Editable procedural details | 2026-12-16 | One-photo guide, shape helpers, editable lens and radio studies, multi-angle and close-up checks |
| v2.5.1 | Optional action runtime | 2026-12-28 | Opt-in projected-size triangle budgets, an action clock with ring and sound adapters, a copyable weapon prompt in the README |
| v2.6.0 | Weapon VFX library | 2026-12-29 | Opt-in library of 12 effects and six presets, an interactive procedural warhammer, an offline director for planning and visual review, Three.js 0.188.0 |
| v2.6.1 | Wind effects | 2026-12-29 | Wind blades, a tornado and a sweeping gust with petals, leaves, dust and stones, the Gale Dance preset on a simple folding fan, a ready line in the demo; the library now has 13 effects and seven presets |

### v1.2 — Humanoid character generator

Characters and hybrid subjects became first-class citizens of the pipeline, alongside a round of
engine work on the code generator itself.

- **Character / hybrid domain detection** — assessment recognises character-like form language and
  routes the reconstruction through an anatomy-aware track instead of the hard-surface object path.
- **Humanoid component template** — measured head-unit proportions, facial landmark placement, and
  pose alignment emitted from the assessment stage.
- **Proportion-lock build pass** — a gated pass enforcing anatomical proportion correctness before
  any form or material work proceeds.
- **Feature-placement build pass** — a gated pass placing and validating facial and body landmarks
  against the reference.
- **Per-part character materials** — skin, hair, cloth, and accessory materials wired into the
  detail machinery, for stylized figures with recognisable likeness.
- **Surface-topology classification** — parts classified by surface topology to drive more accurate
  geometry choices, with per-part colour / RGBA recipes for tighter reference matching.
- **Real extrude / lathe / tube geometry** — genuine geometry generation replaced the prior
  approximations; plus tier-1 diagnostics and content-hash caching across passes.

### v1.3 — Quality & efficiency (Divine Eye)

The review harness became deterministic-first: signals are computed by scripts, and the model's
judgment is spent only where a script cannot decide.

- **Divine Eye** — a deterministic multi-signal ensemble (`divine_eye.py`): IoU and scale hard
  gates; proportion, symmetry-parity, pHash, SSIM, edge, blowout, flatness, and tonal-parity soft
  signals; self-uncertainty `probe` routing.
- **Input integrity** — reference admission and intake-correctness cross-checks, property
  auto-binding, shared pHash.
- **Geometry truth** — curve-sweep, a flatness gate, and Blum lathe-profile derivation.
- **Multi-angle** — degenerate-view detection with reference-free self-consistency, plus
  auto-framing.
- **Eye judgment layers** — a gated VLM check, per-feature verification, a bounded stop policy, and
  a calibration harness (report-only, with a separation check).
- **Texture-finish analysis** — classifies finish (gem-metal / gemstone / painted-metal /
  worn-composite / brushed-steel / plastic / `candy-coat`) and writes doc-grounded
  `MeshPhysicalMaterial` scalars. The `candy-coat` recipe exists so a saturated anodized or doppler
  coat keeps its hue instead of the environment stealing it.
- **Reference-grounded gradient stops** — foreground-masked per-band median sampling extracts a
  material's true gradient from the reference instead of hand-guessing it, and flags blue-leaning
  stops that would collapse to blue under tone-mapping.
- **CIEDE2000 colour math** — full ΔE00 (`_shared/color_metrics.py`), verified against the canonical
  Sharma test pairs, feeding report-only `hue_zone_parity` and `specular_wash` signals that catch
  "purple rendered blue" where luma and structure signals cannot.
- **Objectness** — a pure-stdlib HOG-like descriptor and cosine similarity, wired in as a soft
  signal plus a reconstruction-mode rescue.
- **Efficiency** — per-module codegen cache with neighbour invalidation.
- **Presentation** — reference-conditional post-fx (DOF / bloom) kept strictly off the evaluation
  path, so bloom cannot blow highlights the gate is measuring.

## Roadmap

| Version | Theme | Primary goal | Highlights |
|---|---|---|---|
| v1.0 | Object pipeline | Shipped | Staged sculpt pipeline (blockout through optimization), render-vs-reference review loop, action-ready runtime hierarchy |
| v1.1 | Detail-first analysis | Shipped | Required `detailInventory` artifact (gloss, bevel, fasteners, linework, stains), strict-quality gate blocking shallow specs before codegen |
| v1.2-gates | Portable structural gates | In progress | Host-specific tool-call enforcement is deferred; portable ledger, geometry, evidence, and report gates run in forge scripts. |
| v1.2 | Humanoid character generator | Shipped | Character/hybrid domain detection, anatomy and facial landmarks, proportion-lock and feature-placement build passes, per-part character materials |
| v1.3 | Quality & efficiency (Divine Eye) | Shipped | Deterministic review harness, input-integrity and geometry-truth gates, projection-first texture/material analysis, CIEDE2000 colour math |
| v1.4 | Weapon Pipeline | Shipped | CS2 image-matched reconstruction, provenance-aware intake, projection-first finishes, family-specific adapters, structural and component-coverage gates |
| v1.5 | Character Pipeline | Shipped | Component-derived skeleton bound to `SkinnedMesh` geometry · geodesic skinning · hair subsystem across all five stages · chirality gates · interior-difference review · `tapered-sweep` · material pipeline · resumable workflow state. Not shipped: `hairProfile` compiler, IK, pose-sweep gating, clothing |
| v2.0 | The Plugin Update | Shipped | Domain registry · pull-based spec augmentation with raise-only floors · emission-target socket · per-plugin blocking gates · img2 harness · CS2 and animated-character extracted into installed plugins. The static `character` domain stays in the core |
| v2.0.1 | Profile preflight and plugin guidance | Shipped | Profile chosen from the image · available profiles listed · no silent `generic` fallback · plugin install guidance · img2 harness documented |
| v2.4 (GitHub release) | Textured GLB build path | Shipped | Generator-made textured GLB · Blender processing · host-model review with explicit permission · optional Jev · clearer routing and runtime selection · browser mesh exporters for review |
| v2.5.0 | Editable procedural details | Shipped | One-photo guide · shape helpers · editable lens and radio studies · multi-angle and close-up checks |
| v2.5.1 | Optional action runtime | Shipped | Opt-in projected-size triangle budgets · action clock with ring and sound adapters · copyable weapon prompt |
| v2.6.0 | Weapon VFX library | Shipped | 12 effects, six presets and a touch-enabled procedural warhammer · offline socket, beat, budget and visual review workflow |
| **v2.6.1** | Wind effects | **Current core** | Wind module and Gale Dance preset, for 13 effects and seven presets · demo shows when effects are ready · 2.6.0 modules and presets keep working |
| Unscheduled | Character split | Finish the v2.0 split | Extract the in-repo `character` domain into `plugin-character`, so the base names no domain. CS2 and the full character workflow (anatomy + rig) then ship entirely from external plugins. |
| Unscheduled | Environment Pipeline | Build scenes, not just objects | Buildings · rooms · streets · trees & vegetation · terrain-aware generation · multi-object reconstruction |
| Unscheduled | Game Pipeline | Game-ready assets | Unity exporter · Unreal exporter · Blender bridge · FBX / OBJ / glTF improvements · LOD generation · collision mesh generation |
| Unscheduled | Animation Pipeline | Move assets into production | Auto rigging · auto skin weights · Mixamo compatibility · facial rig · lip-sync preparation · animation-ready exports |
| Unscheduled | AI Studio | Cut the manual work | Web UI · drag & drop workflow · batch processing · visual prompt builder · project management · cloud rendering · public showcase integration |
| **v3.0** (tentative) | Procedural World Generation | Whole worlds from reference images | Multi-view reconstruction · large scene generation · semantic world understanding · procedural city generation · interior reconstruction · multi-agent generation pipeline |

### Release names

- **v1.5 — The Character Update**
- **v2.0 — The Plugin Update**

The **AI Studio** theme has no scheduled version. **v3.0 — The Procedural World Update**
remains a tentative target.

## Version details

### v1.4 — The Weapon Update · *shipped 2026-07-25–26*

v1.4 establishes image-matched reconstruction for CS2 hard-surface assets. The pipeline records
reference admission, family/subtype identity, metadata and texture provenance, exactness tier, and
hidden-region confidence before authoring geometry. It defaults patterned finishes, decals, and skin
surfaces to a de-lit reference projection, rather than presenting a procedural approximation as an
exact match.

The initial family route covers supported knives and the Glock-18 with dedicated component contracts.
Review now combines fixed and orbit renders with family, finish, projection, critical-detail,
geometry-integrity, and component-coverage gates. The v1.4.1 hardening update also requires
map-stripped blockout evidence and ordered pass credit, so a fused or incomplete assembly cannot pass
on the strength of a projected texture alone.

### v1.5 — The Character Update

*Shipped 2026-08-12.*

Characters became a first-class subject rather than a stylized approximation. A skeleton is derived
from the component tree — never authored beside it — and bound to real `SkinnedMesh` geometry through
one shared `Skeleton` and exactly one weight helper, with weights from geodesic distance measured
through the solid. Hair got its own subsystem across all five stages, gated before its generators
were written, because the failure it exists to prevent had already shipped four wrong fixes. Left and
right became an importable constant with two different gates, because a rotated limb pair and a pair
wrong the same way on both sides are different defects. Review learned to measure inside the
silhouette, after an outline metric scored a deleted face identically to a finished one. Optional
local SAM2 masks, MediaPipe face/pose landmarks and Depth Anything V2 relative-depth priors feed
provenance-backed evidence into intake without changing the zero-dependency core or gaining authority
over geometry and review gates. Resumable, evidence-backed workflow state lets character intake and
correction loops continue across agents without turning state into a pass bypass.

**Not shipped in v1.5**, and tracked rather than implied: the `hairProfile` → `componentTree`
compiler, IK (`BoneSpec.ik` exists and nothing populates it), pose-sweep gating, blendshape-driven
expression work beyond the morph-target emitter, and clothing. Hair dynamics and strand-level hair
are out of scope permanently — a single image carries no motion, and this pipeline emits no textures
or alpha.

### v2.0 — The Plugin Update

*Shipped 2026-09-05.*

The plugin ecosystem became the product's spine rather than a line item in a far-future bundle. A
domain registry (`forge/_shared/domains/`) makes profiles pluggable: in-repo modules and installed
plugins register identically, `--profile` choices derive from what is actually present, and an
unregistered profile fails loud naming what is available. CS2 moved out of the base into
`plugin-cs2`; `animated-character` is served by `plugin-character`. The static `character` domain is
still built into the core, and the base infers no domain from a target's name. Specs pull augmentation from plugins with raise-only quality
floors, emission targets are a provenance-tracked socket, and each plugin brings its own blocking
gates. The `img2` harness (`install / add / remove / list / doctor / sync / capabilities`) owns
installation and drift detection across agent hosts.

### v2.0.1 — Profile preflight and plugin guidance

*Shipped 2026-11-05.*

v2.0.1 shipped the `SKILL.md` guidance that landed after v2.0.0 so the skill can route to plugins.
A profile is picked from what the image shows, the available profiles are listed, and the skill
never falls back to `generic` silently. It gives the user the plugin install commands and waits.
The `img2` harness for installing, diagnosing and resolving plugins is documented. `forge/` and
`grimoire/` are unchanged from v2.0.0.

### v2.4 — GitHub release

*Published 2026-12-14 as the latest [GitHub release](https://github.com/img2threejs/img2threejs/releases/tag/v2.4).*

v2.4 adds a textured GLB build path beside the procedural pipeline, as documented in
[docs/TEXTURED.md](docs/TEXTURED.md).

- **Paid generation** — Tripo MCP creates a mesh with baked textures and charges per generation.
  Confirm the cost with the user before requesting a generation.
- **Blender processing** — A `bpy` runtime inspects, normalizes and renders the generated model.
- **Host-model review** — The user explicitly authorizes the named host model before sharing
  images for likeness review. Jev is optional.
- **Routing and runtime selection** — The skill reports route decisions, rejection reasons and
  selected runtimes. Routed tasks remain pending after selection.
- **Browser mesh exporters** — Reviewers can inspect world-space geometry and compare local
  mesh buffers. Unity and Unreal integrations remain planned.

See [Installation integration](#installation-integration) for the remaining lifecycle work
and [Version labels](#version-labels) for the installer requirements.

### v2.5 — Editable procedural details

*Released 2026-12-16 as `v2.5.0`.*

The [one-photo guide](README.md#try-it-with-one-photo) starts with the visible features of
the object. The [construction guide](grimoire/build/detail_construction.md) explains when
to use a hollow sleeve, a plate with cutouts or a ring of repeated details.

- **Build** — Use the [shape helpers](forge/stage2_spec/detail_shapes.py) to describe these
  parts in editable source. Keep assumptions about hidden surfaces explicit.
- **Revise** — Change a grip or grille parameter in the [lens and radio studies](grimoire/build/studies/README.md)
  and rebuild the model.
- **Inspect** — Compare four views and close-ups. Check geometry, fit and surface appearance separately.

These studies demonstrate the authoring process. They do not establish a general improvement
in reconstruction accuracy from a single image.

### v2.5.1 — Optional action runtime

*Released 2026-12-28 as `v2.5.1`.*

The [action runtime](docs/action-runtime.md) is opt-in. It does not change reconstruction,
generator defaults or the offline triangle budget.

- **Triangle budget** — Swap a static mesh to lighter geometry supplied by the application when
  its projected size is small. The original returns up close.
- **Action cues** — One clock drives a ring that follows a socket and a sound that needs an
  explicit unlock.
- **Prompt** — The [README](README.md#create-a-weapon-with-an-epic-ultimate) has a copyable weapon prompt.

### v2.6.0 — Weapon VFX library

*Released 2026-12-29 as `v2.6.0`.*

The [weapon VFX library](docs/weapon-vfx.md) is opt-in. It adds authored actions to an existing
Three.js weapon and does not change reconstruction or generator defaults.

- **Effects** — Twelve modules, from lightning and fire to destruction and generated sound, share one
  clock and one budget for mobile, desktop and cinematic.
- **Presets** — Six ultimates can be played, seeked, replayed or used as a starting point.
- **Director** — An [offline workflow](docs/vfx-director.md) plans the beats, checks captures and keeps
  a revision only with a separate visual review.

### v2.6.1 — Wind effects

*Current core version · 2.6.1*

This patch adds to the opt-in [weapon VFX library](docs/weapon-vfx.md), which now has 13 effects and
seven presets. Modules and presets made for 2.6.0 keep working, unless they already use the newly reserved
fields `optional` or `budgeted`.

- **Wind** — The [wind module](docs/vfx/wind.md) has three looks: a flying wind blade, a tornado and a
  sweeping gust. They carry petals or leaves, dust and stones.
- **Gale Dance** — A new preset on a simple folding fan: three cuts, a tornado, a short pause, then a gust
  across the arena.
- **Demo** — A line under the title shows when the effects are ready. Before that, an early Play can stutter.

### Character split (planned)

v2.0 left one slice unfinished on purpose: two domains had to stay in-repo so the plugin seam would
have two consumers from day one; `cs2` and `animated-character` moved out, `character` stayed.
The character split closes that loop. `character` joins `plugin-character`, whose existing job — Stage R rig and
animation for the `animated-character` profile — folds into the same plugin as the anatomy track.
After the split the base names no domain, finally true without qualification.

The acceptance rule is that the character build keeps emitting the same Three.js output for the same
input across the move. Each line of character anatomy, hair, and material logic is classified as
either base mechanism (driven by spec data the plugin supplies) or domain content (leaves with the
plugin); only then does any file move. The seam itself is hardened at the same time: the pass-id
set the base already enumerates is enforced at the validation site, the one file the base still
imported into the leaving set is broken, and the contract gains a clause forbidding that reverse
direction.

Out of scope: new character features, CS2 changes, environment, game pipeline, animation, AI
studio, and the procedural world bundle — those stay with their own themes.

### Environment (future theme)

The unit of reconstruction grows from one object to a scene. Buildings, rooms, and streets become
buildable subjects; trees and vegetation get procedural treatment suited to code-only generation;
and generation becomes terrain-aware, so objects sit in a scene rather than floating in a void.
Multi-object reconstruction lands here: one reference image, several subjects, correct relative
placement and scale.

### Game Pipeline (future theme)

The aim is a generated model you can drop into an existing production pipeline.
The browser exporters in v2.4 provide review data. Planned production tools
include Unity and Unreal exporters, a Blender bridge, FBX, OBJ and glTF improvements, broader
offline LOD generation and collision meshes. The v2.5.1
[optional runtime](docs/action-runtime.md) already supports a capped procedural geometry swap
by projected size for static meshes and a shared ring/SFX action clock. It does not generate
general-purpose, skinned or deforming LOD tiers.

### Animation (future theme)

Rigging becomes automatic: skeleton generation, skin weights, and a facial rig, with Mixamo
compatibility so existing animation libraries apply without hand work. Lip-sync preparation and
animation-ready exports close the gap between "a model exists" and "a character performs". It builds
on the component-derived skeleton from v1.5 and the clip tooling from v1.5.2.

### AI Studio (unscheduled)

The proposed web interface would support drag-and-drop input, batch processing, a visual
prompt builder, project management and cloud rendering. A direct connection to the
[showcase](https://img2threejs.io/) would let users publish projects from the interface.

### v3.0 — The Procedural World Update (tentative)

Multi-view reconstruction removes the single-image blind-side limit that has bounded every prior
version. Large scene generation, semantic world understanding, procedural city generation, and
interior reconstruction combine into a pipeline that produces a place rather than a prop, driven by
a multi-agent generation pipeline — all riding the plugin ecosystem and API that shipped in v2.0.

## The long view

**Phase 1 (v1.4–v1.5) — Assets.** Build high-quality individual assets: weapons, props, characters.

**Phase 1.5 (v2.0) — Ecosystem.** The plugin architecture shipped ahead of schedule: domains,
emission targets, gates, and augmentation are extension points other people can build on. The
planned character split completes it.

**Phase 2 (future themes) — Worlds.** Build environments and game-ready content: buildings, vegetation,
streets, export pipelines.

**Phase 3 (future themes) — Production.** Turn generated assets into
production-ready content: rigging, animation, Blender, Unity, Unreal, and a web platform. The v2.4
GitHub release already ships a textured GLB route and browser review exporters, which are not Unity
or Unreal adapters.

**Phase 4 (tentative v3.0) — AI game-asset platform.** Generate entire playable worlds from reference images:
multi-view understanding, procedural world generation, and AI planning, all riding the v2.0
plugin ecosystem.

## Known gaps (deep-research audit — 2026-07-22)

The July 2026 audit identified the following gaps. The status column records subsequent progress,
including the fix for instanced meshes (G3).

| # | Gap | Status / plan | Priority |
|---|---|---|---|
| G1 | SkinnedMesh + Bones + Morph targets (organic deform, facial expression) | Partly covered. `SkinnedMesh` binding shipped in v1.5 and a morph-target emitter exists. Automatic rigging and facial rig remain in the future **Animation** theme | deferred |
| G2 | glTF / GLB export + AnimationMixer (engine portability) | The textured workflow delivers GLB. Engine integration remains part of the **Game Pipeline** theme | deferred |
| G3 | ~~**InstancedMesh — real latent bug**: `instanced-cluster` has no `geometry_for()` branch; repetition systems emit a hand-rolled `Mesh` clone loop~~ | **Closed.** `geometry_for()` resolves the cluster's base primitive and the repetition emitter builds `new THREE.InstancedMesh(geo, mat, count)`; `test_repetition_system_scale.py` verifies placement by reading matrices back through `InstancedMesh.getMatrixAt` composed with `cluster.matrixWorld`, not by matching source strings | — |
| G4 | UV unwrapping / atlas, normal+AO baking (high→low), LOD, BVH; procedural-UV seams stretch at primitive joins | Partial today (procedural cyl/triplanar UV + height→normal). Baking and LOD belong to the future **Game Pipeline** theme | med |
| G5 | WebGPURenderer + TSL node materials | Deferred — architecture, not render quality | low |
| G6 | Topology / retopology / CSG boolean-merge (clean welded mesh for skinning) | Feeds **v1.5** rigging-ready topology; `three-bvh-csg` is for export/skinning, not static-prop quality | low |

**Corrections to the audit (verified against code):**
- *"IBL/PMREM not integrated"* — **inaccurate.** The generator emits `create<Type>Environment(renderer)`
  via `PMREMGenerator.fromScene(new RoomEnvironment())` (`generate_threejs_factory.py:1209-1210`);
  the showcase `Viewer` also builds a PMREM environment. IBL **is** integrated.
- *"Only a plain WebGLRenderer / no post-processing"* — **half-true by design.** The generator emits a
  `create<Type>PresentationComposer` (bloom/DOF) for the hero render, but deliberately keeps the
  evaluation render composer-free (`generate_threejs_factory.py:1251`: "plain renderer with NO
  composer — bloom blows highlights and DOF blurs edges"). A bright HDRI/bloom on the *eval* path
  would also **steal hue** from candy/anodized coats — so it must stay off the eval path.

## Contributing

img2threejs welcomes contributions, and the roadmap is responsive to real usage. If you want to work
on something above, see [CONTRIBUTING.md](CONTRIBUTING.md) — say which version's theme your work
belongs to so it lands in the right tranche. Feature requests and bug reports genuinely move
priorities: the [showcase gallery](https://img2threejs-showcase.pages.dev/) tracks likes per
category precisely so that demand, not guesswork, decides what gets built next.
