---
name: img2threejs
description: Reconstruct an editable procedural Three.js model from one image with the single-image procedural entry. Also generate textured GLBs with Blender cleanup and host-model likeness review; Jev is optional.
license: Apache-2.0
version: 2.6.1
---

# img2threejs — Editable procedural models and textured GLBs

Resume existing state with `forge/next.py`, never a new `init`; keep the recorded permission lane.
Honor explicit profile, domain, backend and target. Apply [measure-only](grimoire/intake/procedural_decisions.md#measure-only-private-image)
before any access to a restricted image. For a new standalone generic object from one authorized image,
use the [Single-image procedural entry](#single-image-procedural-entry) when the user requests
editable source, procedural reconstruction or code, or names the single-image procedural entry.
Look at the image first if permitted, run [preflight](#profile-preflight-once-per-run-before-forgenextpy)
separately, then run `forge/state.py init` once with profile `procedural-generic` if the preflight policy permits.
This path needs no mesh provider or installer.

A plain request defaults to textured with a configured generator, procedural otherwise.
Configuration does not authorize paid calls. `--target <kind>` transforms only an already-built model.

Textured requirements (fail closed, never a fake model):
- a Tripo MCP tool in the host (`mcp__tripo_make`) with an account and credits — paid, per generation;
- a bpy runtime from `img2 provision`, named by `IMG2_CHARACTER_BPY_PYTHON` or `IMG2_BLENDER_PYTHON`;
- user attestation for the named host model before image review (`forge/route.py attest-host-model`);
  host answers are `model:<id>`, never Jev. Explicit Jev needs separate disclosure and paid consent.

Verify visually with the host's image reader, browser MCP, preview or supplied screenshot.
Read each routed contract at its stage.

## Canonical shared checkout

Use one checkout, symlinked into Hermes, Claude Code, Codex and OpenCode.
`npx --yes img2threejs@latest install` links detected hosts and refuses unmanaged links (exit 2).
For Hermes profile links, manual setup and troubleshooting, see [`docs/INSTALL.md`](docs/INSTALL.md).

For a new standalone generic object request specifying procedural construction, editable code or
no mesh providers, pass `--profile procedural-generic` even with a configured generator. Do not
use Tripo, Hyper3D, Meshy, cloud fallback or imported GLB geometry; Jev is not required. Preserve
explicit profiles and domains, existing state/resume, pending children and stops.

Choose each part's construction, contacts and material from the image before authoring; the user
need not say lathe or bevel ([detail construction](grimoire/build/detail_construction.md)). At the
locked view, revise features still reading wrong, then deliver editable source and the unknowns.
Installed Blender may aid local shaping and inspection, never the factory or a gate. By hand:
[one-photo start](README.md#try-it-with-one-photo).

## When To Use

Object images: textured GLB on the textured route; on `procedural-*`, Three.js models, sculpt
specs, action-ready props, reconstruction, animation, destruction and material studies.

## Route decisions (mandatory for every routed workflow)

Read [routing](grimoire/intake/routing.md) before routing or reporting. Routing creates pending
children with approved harness pins; no integrated build, review, repair or completion, including
Jev. `decision.py`, `terminal.py`, `cs2_evidence.py` and `route.py --complete-child` return
`routing-only` (exit 3). Read status with `forge/next.py --state <child-state>`; no login.
Reject both outage fallback flags and the OMP adapter. Neither a route decision nor a pending
child is a deliverable; never downgrade 3D to 2D.

## Profile preflight (once per run, before `forge/next.py`)

From the skill checkout (use the pinned script path from another directory):

```bash
python3 forge/preflight.py
```

Run separately (no `&&` or `set -e` into `init`). Report exit codes and reasons. Exit 0 covers only
selected domains: an empty selection can hide a corrupt unused registry and does not certify a
healthy install or clear an unselected domain. For a new, explicit standalone `procedural-generic`
run, report unrelated `blocked` rows separately, even on exit 1 or if they indicate damage or
ambiguity. They do not veto `init` or `next`. Continue without repair or proof of absence under
[standalone preflight](grimoire/intake/procedural_decisions.md#standalone-preflight).
Stop on any other error or a blocked requested domain; never ignore them. Never silently substitute generic for a missing domain.
Do not install, authorize, call providers on this lane, bypass state or advance a pending child.

The [manual clean-setup example](docs/INSTALL.md#run-the-first-steps-yourself) has separate stop conditions.

Preflight checks domains selected in `$IMG2_HOME/runtime/selectors.json` (by default or without it:
character, cs2, interior, pixi2d), never Jev by default, even older all-five selections. Explicit
Jev requires `python3 forge/preflight.py --decider jev` plus user image-disclosure and paid-call
consent; registration, pins, decision edges and auth remain mandatory.
Default `--decider model` needs no Jev/TTY: inspect `questionsRef` and bound images; supply real,
accumulated `--model-answers`, never canned. `authorizationId` is routing-only; `host-agent` is
logical, or name the model with `--model-id`. Never type `/dev/tty` consent for the user.
Host usage `0/0` means unavailable or unverified; positive counts are self-reported; ledger totals
are neither measured charges nor an enforced host-spend cap. Refuse a hard-cap requirement with
`--require-enforceable-spend-cap`; the 64,000 v1 decision limit stands.
See [installation](docs/INSTALL.md#3-required-plugins-and-runtime-preflight);
`img2threejs repair` belongs to the bundled installer.
Inspect `forge/route.py` per-object `pluginRejections` (also in decision/journal), even on decided
routes. Follow each installed plugin's `SKILL.md` and step-named contracts. Isolated routing checks:
[`docs/E2E.md`](docs/E2E.md).

## Textured build (default for 3D)

`forge/state.py init --reference <img>` selects `textured` when a generator is configured,
otherwise procedural; `--domain D` keeps that choice and selects the corresponding domain.
Run `forge/next.py --state .img2threejs/state.json` before each row: `reference-admission`,
`generate` (agent calls generator, then `forge/textured/generate.py record`), `inspect`, `normalize`,
`render`, `likeness`, `decide`, `deliver`. At the cap (default 4), choose the best passing candidate
or stop. Delivery: GLB, renders, sheet and report under `.img2threejs/textured/final/`.
`--profile textured --domain animated-character` adds the installed plugin's rig rows; `character`
adds none. See [the textured checklist](docs/TEXTURED.md).

For a video or image-sequence reference, or any request to mirror motion, reflections, or morphing
frame by frame, MUST read `skills/reconstruct-reference-motion/SKILL.md` before image analysis and
validate its motion manifest before implementation. That companion adds temporal evidence; it does
not bypass this skill's state, build-pass, or visual-review gates.

## Core Promise

Procedural: never one-shot a mesh.
1. **Run `python3 forge/next.py --state .img2threejs/state.json [<spec>]`** before checklist work,
   on resume and before corrections. Read the step, command, evidence and budget. Honor hard stops;
   chat and state cannot replace spec/pass gates.
2. **Validate** suitability (`grimoire/intake/validation_rubric.md`); single-image: no catalogue or extra references.
3. **Assess** class and complexity; write the `qualityContract` before code.
4. **Spec** hierarchy, materials, lighting, pivots, sockets and action anchors.
5. **Build** only the unlocked pass: blockout → structure → form → material → lighting → interaction → optimization.
6. **Verify** each pass with a screenshot compared to the reference; a bad identity-defining feature
   fails even with a good global score.

Label approximate, stylized or low-poly output. One photo cannot reveal hidden sides or guarantee exact geometry.

## Single-image procedural entry

Only for the standalone request above, never a pending routed child. Resume the recorded lane with
`next` only; never re-init. Apply [measure-only](grimoire/intake/procedural_decisions.md#measure-only-private-image)
before any image read or script. Without permission to view, leave visual observations unmeasured.
If authorized to start:

1. Observe only the [original](grimoire/intake/image_analysis.md) with permission. No catalogue,
   additional image, prior model or product lookup. Separate measurements, bounded assumptions and
   unknowns; recollection is inference, hidden geometry never observed.

Set `SKILL` to this pinned checkout and `REFERENCE_IMAGE` to the original path. In the run
directory, run [standalone preflight](grimoire/intake/procedural_decisions.md#standalone-preflight)
once, separately. Apply its exit policy before initializing once with the explicit profile:

```bash
python3 "$SKILL/forge/state.py" init --state .img2threejs/state.json \
  --reference "$REFERENCE_IMAGE" --profile procedural-generic --spec object-sculpt-spec.json
python3 "$SKILL/forge/next.py" --state .img2threejs/state.json
```

Resolve printed `forge/...` and `grimoire/...` paths through `$SKILL`; quote script paths (including
`"$SKILL/runtime/..."`). Keep artifacts relative to the run directory.

2. At `local-spec-search`, before assessment, name the discriminating check. Search by mechanism
   (`search_specs.py`: 3 hits, 2 queries per decision, 12 new per run, one reserved for assessment).
   Check prerequisites; apply, estimate, abstain or reject in the run note. [Hits are methods, not object evidence](grimoire/intake/procedural_decisions.md).
3. Build only the unlocked pass; fit per [mechanical fits](grimoire/build/mechanical_fits.md).
4. Read real captures and measurements, compare, repair the first failed cause within budget,
   recheck dependents, honor hard stops: [evidence](grimoire/review/procedural_evidence.md).

Deliver source, views, unknowns and the verified scope.

## Mandatory Local State Gate

`.img2threejs/state.json`, not chat, governs the checklist. Initialize once; gate every step.
Set `PROFILE` to `procedural-generic`, `procedural-character` or `procedural-<id>`, where `<id>` is the installed domain id:

```bash
python3 forge/state.py init --state .img2threejs/state.json --reference <img> --profile "$PROFILE" --spec object-sculpt-spec.json
python3 forge/next.py --state .img2threejs/state.json [object-sculpt-spec.json]
python3 forge/state.py mark <step-id> --state .img2threejs/state.json --evidence <path>
```

- `next.py` prints the current step, pass, incomplete mandatory steps, exact next command and
  `loop/max`. Exit code 3 or `status=stopped` is a hard stop: report the reason and request input.
  Never bypass it by rebuilding progress from chat.
- Every completed step needs evidence; mark a non-applicable step `skipped` only with `--reason`,
  never silently. Loop counts derive from `reviewHistory` actions (`refine-spec`/`refine-code`), not agent
  memory. Defaults: 3 corrections per pass, 6 total.
- Domain profile steps, gates and references come from the **registry** (in-repo `character` and
  installed plugins such as `cs2` register identically). `forge/state.py init` names what is available.
  Profiles add mandatory gates without changing the core order. Domain plugins typically require an
  authoritative classification, intake manifest and machine-readable domain review before AI review.
  `character` requires character contracts and landmark evidence;
  `animated-character` (requires the installed plugin-character) adds all of `character` plus the
  nine Stage R steps (`grimoire/readiness/animation_contract.md`). Pick it whenever the rig must
  MOVE: `character` lacks Stage R gates and completes without them. This order is mandatory:
  repair the mesh, freeze it, bind additively, then verify parity. Every profile records suitability,
  projection and material-evidence applicability. State indexes progress, not visual evidence:
  rely on renders, specs, review history and deterministic gates.

## Required Inputs

- one image path / screenshot / URL / attached image (if missing or unreadable, ask)
- intended use: prop, game object, hero render, playable/destructible object, animation rig
  (default: real-time browser prop with interactive performance)
- for a domain-plugin item, the authoritative record its intake step requires, or an explicit
  request for the user/vision provider to supply one (heuristic detection alone never selects a
  geometry adapter)

## The Loop (scripts do enforcement; agent vision does judgment)

Run scripts from the skill root (`forge/...`). Pure Python 3.10+ stdlib, no pip installs.
Flags: `grimoire/scripts.md`. Never let a script *score* visuals — that is the agent's job.

1. **Analyze the image first** (authorized vision, before scripts): `grimoire/intake/image_analysis.md`
   guides identification/classification, macro→meso→micro decomposition, relationships, PBR materials,
   identity features and hidden regions. Observe before inferring; use controlled 3D object-space
   vocabulary. Then probe local images: `forge/stage1_intake/probe_image.py <image>` (metadata only).
1a. **Local Spec Search** — after image analysis, before writing or refining a spec, pull local
    domain evidence rather than inventing it:
    `python3 forge/stage2_spec/new_pre_spec_assessment.py "Name" --image <img> --out assessment.json`
    (BM25 over `core_3d` or a declared domain's collection, NEVER guessed from the target name; its
    `localSpecSearch` bundle reaches the spec via `new_sculpt_spec.py --assessment`). MUST read
    `grimoire/intake/local_spec_search.md` before retrying an incomplete or domain-specific query.
1b. **Domain intake** — when a domain plugin serves the item, complete its intake steps before
    pre-spec authoring (admission, heuristic signal, classification, family/route resolution).
    MUST read the contract its step names, completely, before creating the manifest or
    running pre-spec assessment.
1c. **Optional fidelity evidence adapters** — only when they improve an observed weak point; the
    stdlib core remains authoritative. Thin/complex masks → local SAM2; character face/pose →
    MediaPipe; weak front/back cues → Depth Anything V2
    (`forge/stage1_intake/run_vision_adapter.py <segment|landmarks|depth> ...`; each emits provenance;
    monocular depth is relative only). **MCP-only scene mutations never count as
    implementation** — write the proven change back to the spec or TypeScript, rebuild, recapture.
    Adapter and MCP authority boundaries: `docs/integrations/reference_fidelity_tooling.md`.
2. **Pre-Spec Assessment Gate** — classify + score complexity + write the quality contract:
   `forge/stage2_spec/new_pre_spec_assessment.py "Name" --image <img> --complexity <simple|moderate|complex|ultra-complex> --out assessment.json`. Rules: `grimoire/intake/quality_contract.md`.
   Set `objectClass.primaryDomain` (`object` | `character` | `hybrid`) and fill the seeded
   `detailInventory` (`targetMinDetails` scales with complexity). Domain augmentation only **raises**
   floors. Where finish, wear or hardware defines a skin, hold the highest fidelity bar. Author
   procedural geometry but project the patterned finish (Doppler, Gamma, Marble or Fade) in step 2c,
   rather than inventing a material. Read the domain's finish rulebook and texture-acquisition guide.
2b. **Detail inventory** (mandatory for detailed subjects): scan identifying details (gloss, bevels,
   fasteners, linework, contours, stains):
   `forge/stage1_intake/build_detail_inventory.py <image> --mode grid-3x3 --out-dir <dir> --out di.json`.
   A turned shoulder, aperture, parting gap, changing bevel or cross-section, joined hard and soft
   forms, repeated grip or close-up calls for [detail construction](grimoire/build/detail_construction.md)
   before authoring, even for a plain editable procedural model request.
   Each detail MUST map to `component.localFeatures` or `material.localOverrides`, never prose alone
   (`grimoire/intake/detail_inventory.md`). Standalone: `di.json` is not read by spec authoring.
   Before authoring, copy filled rows and scan method into `assessment.json` at
   `preSpecAssessment.detailInventory`; preserve `targetMinDetails` and other fields.
   Omit empty placeholders; leave `realization` unset until authoring. Compare draft to assessment:
   `localFeature` rows gain `realization: "unreported"`, `map` rows `"map-only"`; not evidence of completed geometry.
2c. **Projection-first fidelity** (characters and matched painted skins, decals or patterns): use
   the photo's pixels on the mesh instead of approximating a specific finish procedurally. Recipe
   (`grimoire/character/likeness_maximization.md` — its two levers generalize past
   characters): solve the camera (`stage1_intake/solve_camera_pose.py` → `referenceCamera`),
   **de-light** the reference (`stage1_intake/delight_albedo.py`, a hard requirement for safe projection),
   then project the de-lit crop and bake it into UVs
   (`stage3_build/bake_projected_texture.py --mesh-id <id>`). For a painted skin the projected de-lit
   crop IS the finish — no procedural Doppler material. For characters, first capture landmarks
   (`stage1_intake/extract_landmarks.py --out anatomy.json`), fill `preSpecAssessment.anatomy`,
   route `grimoire/character/reconstruction.md`. Report per-region confidence for hidden sides;
   request extra views only outside the standalone one-image lane.
   Character sub-routes, in order (parts before shaping, head before hair):
   - **Parts** — `grimoire/character/structure_decomposition.md`
   - **Head** — `grimoire/character/head_construction.md` (what the likeness gate reads against)
   - **Hair** — `grimoire/character/stylized_hair_threejs.md` + parameter contract in
     `grimoire/character/threejs_hair_parameter_contract.json`. Lock topology only after the
     silhouette review passes, since material tuning cannot repair wrong topology.
2d. **Reference-free humanoid** — with no reference image to measure, fill anatomy from public canon:
   `forge/stage2_spec/humanoid_proportions.py <spec> --style-heads 8 --in-place`. It writes
   `anatomy.source: "canon-table"` so canon is never mistaken for measurement, refuses to run when
   the spec names a reference image, and names anything the corpus does not supply rather than
   interpolating it.
3. Author the spec from the assessment:
   Standalone generic: follow the printed command without domain flags, for example
   `python3 forge/stage2_spec/new_sculpt_spec.py "Name" --image "red block.png" --assessment assessment.json --out object-sculpt-spec.json`.
   Quote the full script path from a separate run directory. Installed domains only, after emitting augmentation:
   `forge/stage2_spec/new_sculpt_spec.py "Name" --image <img> --assessment assessment.json --augmentation spec-augmentation.json --domain <profile> --out object-sculpt-spec.json`.
   For release 2.0.1 only, if the generic command errors on a missing `--augmentation` file, [see this note](grimoire/build/detail_construction.md#if-the-generic-spec-authoring-command-stops).
   Replace starter `featureReviewTargets` with the subject's identity systems (≤5 critical, ≤3 important
   per pass); for characters, `--character` (no augmentation) adds them. Use
   [3D/PBR terms](grimoire/glossary/3d_vocabulary.md), not “nice/smooth/shiny”.
   Classify each component's `topologyClass`/`topologyRationale` per `grimoire/intake/surface_topology.md`
   before picking a `primitive`; don't replace continuous organic forms with boxes.
4. When material fidelity matters and a source image exists, analyze each material's **finish** then
   extract reference PBR evidence, both per crop (verify the crop is on the intended part):
   - `forge/stage1_intake/analyze_texture.py <crop> --spec spec.json --material-id <id> --family <family> --in-place`
     (refuses fabric, leather, wood, skin: keep authored values) classifies the finish, extracts the
     gradient palette and writes MeshPhysicalMaterial scalars. Recipes:
     `grimoire/build/threejs_texture_reference.md`. **Solid albedo for flat paint,
     real reference crop for patterned finishes**.
   - `forge/stage1_intake/extract_pbr_evidence.py <crop> --out-dir <dir> --material-id <id> --target-threshold 0.7`.
     Confidence < 0.7 is a stop/refine-input signal, not a pass. It is inference, not inverse rendering.
   - For multiple named regions: `forge/stage1_intake/material_region_analysis.py --manifest regions.json --out-dir material-evidence --out material-analysis.json`,
     resolve each assignment from `docs/materials/material-reference.json`, wire it in with
     `forge/stage2_spec/apply_material_analysis.py`.
   - Emit the controlled material camera/crop contract (`forge/stage4_review/material_views.py`),
     compare visible-footprint crops (`material_comparator.py`), apply only bounded material-scoped
     corrections (`material_feedback.py`), and record the blocking result (`material_gate.py`).
5. Validate, then strict-validate before generating code:
   `forge/stage2_spec/validate_sculpt_spec.py object-sculpt-spec.json` then `--strict-quality`.
   Strict blocks shallow specs: a one-root complex object without repetition systems, local
   overrides or micro groups is NOT implementation-ready even if JSON validates.
6. **Locked build passes** — only touch the currently unlocked pass:
   `forge/stage3_build/orchestrate_passes.py status object-sculpt-spec.json`
   `forge/stage3_build/generate_threejs_factory.py object-sculpt-spec.json --out src/createObjectModel.ts`
   The generator is fail-closed: `strict-quality` must pass before it writes any factory, and a
   future `--pass-id` fails until prior passes are reviewed `continue`. If blocked, preserve the
   `BLOCKED` artifact and refine the subject-specific spec; do not substitute a generic template.
   The local state adds `--force` only for a new pass or `refine-spec`; `refine-code` edits the
   current artifact without regenerating it. Before overwriting, carry valid hand refinement back
   into the spec; generated code must not be the only copy of reconstruction decisions.
6a. **Hitting a triangle budget.** `performanceBudget.targetTriangles` selects a tessellation tier
   for every primitive with segment counts (low ≤6k, standard ≤60k, else hero) and caps
   implicit-surface sampling grids. Where a tier is not precise enough, add
   `geometryDescriptor.decimate: {"targetRatio": 0.4}` to that component — a quadric collapse in
   the generated factory, run **before** skin binding so weights use surviving vertices. It keeps
   only `position` (normals recomputed) and is refused on an authored/unwrapped `uvStrategy`.
   Offline LOD tiers:
   `forge/stage3_build/decimate.py <mesh.json> --ratio <r> --json`.
   The [optional action runtime](docs/action-runtime.md) adds projected-size LOD for static meshes
   and synchronized ring/SFX cues. It does not replace this offline budget or change Forge defaults.
7. Render the current pass in a browser/preview, capture a screenshot at a review viewpoint.
   `blockout`: also [map-stripped](grimoire/feedback/render_capture.md#map-stripped-blockout-render).
7a. **Off-axis and placement gates — a single review viewpoint is not evidence about the model.**
   Capture a turntable, not one frame, and run all three; each catches defects older gates pass:
   `forge/stage4_review/turntable_gate.py --capture 0=front.png --capture 90=right.png --capture 180=rear.png --capture 270=left.png --json`
   Run `node runtime/scripts/export_mesh_geometry.mjs --url <preview> --out meshes.json` then
   `forge/stage4_review/self_intersection.py meshes.json --json`. For frozen-buffer rig review,
   use `node runtime/scripts/export_mesh_buffers.mjs --url <preview> --out mesh.json`.
   If the checkout lacks the required exporter, the gate is unmeasured; do not pass it.
   `forge/stage4_review/attachment_anchor.py object-sculpt-spec.json --measured measured.json --json`
   All three exit `0` clean / `1` gate failure / `2` error. A failure blocks `continue` even when
   the global fidelity score passes. Read `sampledVertexCount` / `unmeasuredAttachments` /
   `missingAzimuths` before believing a clean verdict: each names what went unchecked.
8. **Run deterministic gates before AI vision.** MUST read
   `grimoire/review/gates_reference.md` and `grimoire/review/self_correction.md` completely.
   Record Tier 1:
   `forge/stage4_review/diagnose_render.py --reference <img> --render <shot> --spec object-sculpt-spec.json --pass-id <pass> --in-place`
   (`blockout`: add `--map-stripped-render <stripped-shot>`); for non-planar forms also run
   `forge/stage4_review/diagnose_render_multi_angle.py` with the fixed view and at least two orbit
   views. Then run
   `forge/stage3_build/orchestrate_passes.py check object-sculpt-spec.json --pass-id <pass>`.
9. Package one side-by-side sheet, then inspect it with agent vision:
   `forge/stage4_review/make_comparison_sheet.py --reference <img> --render <shot> --out cmp.png --json`.
10. Record the review (overall + per-layer + per-feature scores + decision):
    `forge/stage4_review/append_review.py object-sculpt-spec.json --pass-id <pass> --fidelity <0-1> --action <continue|refine-spec|refine-code|request-input|stop> --summary "..." --render-screenshot <shot> --comparison-image cmp.png --ai-vision-score <0-1> --layer-scores-json '{...}' --feature-reviews-json <f.json> --in-place`.
    `blockout`: add `--map-stripped-render <stripped-shot>`. Passes credit in order;
    `--force-out-of-order` only for deliberate re-review.
    For a domain review gate, produce the versioned report the plugin's review step names, attach it with
    `--domain-review-json <report>.json --review-scene-json <the plugin's versioned scene fixture>`
    (paths: checklist). A failed family, painted-region, projection-coverage, critical-detail or
    orbit gate blocks `continue` despite a passing global score (see the plugin's docs).
11. Sync pipeline state after manual review edits, record checklist evidence, then re-run the local
    state gate before another correction or pass:
    `forge/stage3_build/orchestrate_passes.py sync object-sculpt-spec.json --in-place`
    `python3 forge/next.py --state .img2threejs/state.json object-sculpt-spec.json`.
12. Before declaring completion, run
    `forge/stage4_review/check_part_coverage.py --spec object-sculpt-spec.json --manifest parts.json`
    and verify the action-ready hierarchy. Mark `part-coverage` and `action-ready` only with evidence.

## GLB-mediated v2 render-fidelity track (1.5 alpha)

For a user-supplied intermediate GLB, its browser render is the structural and visual baseline for
an independently authored procedural factory. The raw GLB is never pixel evidence and its
topology/materials are never copied into the factory. Before any factory edit (full contract:
`grimoire/build/python_threejs_render_bridge.md`, fail-closed machine-readable schema with example:
`docs/specs/render-profile.v2.schema.json`):

1. `forge/stage1_intake/probe_glb.py` first. A merged one-node/one-mesh asset is `insufficient`
   for semantic labels; request a multipart GLB or a browser semantic-ID pass before claiming
   exact regions.
2. Author ONE shared `render-profile.v2` (`forge/stage4_review/validate_render_profile.py`) used by
   both the GLB and procedural routes. Region IDs are subject-specific, never copied from the
   example profile. Declare required ones in `extensions.requiredSemanticRegions` so omission is a
   hard validation error.
3. Capture six passes per admitted view (`beauty`, `alpha-silhouette`, `semantic-id`, `depth`,
   `normal`, `roughness-material-id`); score with `forge/stage4_review/compare_region_passes.py`.
   Missing semantic-ID data blocks per-region confidence (no whole-image fallback).
4. Use region-specific continuous geometry. Never put floating primitives where a face/head volume,
   cloth shell or tail silhouette needs a continuous surface.
5. Run ONE correction group per loop, in order: `camera → silhouette → face → clothing → accessory
   → materials → lighting`; after each, recapture all passes and record the changed group, hashes
   and score. Never combine groups when diagnosing improvement.

## Gates (do not skip)

Before any visual review or `continue` decision, MUST read the full gate-by-gate contract in
`grimoire/review/gates_reference.md`. In short:

- Validate references first (`grimoire/intake/validation_rubric.md`, `check_reference_admission.py`).
- `divine_eye.py` is deterministic-first; the VLM (`vlm_gate.py`) is a gated last layer, never
  consulted on a hard-gate failure.
- A non-planar form must hold from ≥2 angles (`diagnose_render_multi_angle.py`).
- Measure INSIDE the silhouette every visual pass (`interior_difference.py`): silhouette IoU cannot
  see a deleted face.
- Every `-l`/`-r` pair is a MIRROR, not a rotation — hard at spec time (`validate_chirality`). A pair
  wrong the same way on both sides still passes, and needs `medial_lateral_bias` vs a reference.
- Hair subjects: `scalp_exposure.py` is HARD and runs on geometry before any render; `hair_gate.py`
  is soft and subordinate to it. A coverage shortfall never authorises widening the masses.
- Gate flat, hard-edged identity regions (blaze/bib/socks, livery stripe) on geometry with
  `vertex_region_gate.py`, not a texture; predicates live in `_shared/vertex_paint.py`. Match a
  photographed patterned finish by projection instead (step 2c).
- Silhouette IoU passes a straight "hook" (run `swept_arc_gate.py`) and a constant-width car body
  (`sectionWidths`, `section_width_gate.py`).
- Character builds validate the rig payload (`stage5_rig/validate_rig_payload.py`) before binding a
  `THREE.Skeleton`; it proves payload integrity only, never pose stress or likeness.
- A rig that must MOVE runs the animation gates too (`grimoire/readiness/animation_contract.md`;
  steps and gate come from the installed plugin-character, while in-repo `stage5_rig/` is the
  emitter's library without checklist authority). A clip that exists is not a clip that plays: only G1
  (`maxSampledBindingDelta <= 2^-23`) separates the two, and a gate whose input is missing reports
  `unevaluated`, never a pass. Bind at IDENTITY in attached mode and take the display offset from
  the mesh bounds alone; loop is decided by `poseReturn`, never by travel.
- Reaching a local state correction limit is a hard stop. `correction_loop.py` may stop earlier on
  repeated defects, oscillation or plateau.
- `continue` requires a render + comparison sheet + AI-vision score ≥ threshold, every critical
  feature ≥ its own threshold (`grimoire/feedback/render_capture.md`).
- Every model ships explodable AND clickable — a structure gate, not pixels
  (`check_part_coverage.py`, `grimoire/build/geometry_patterns.md`).
- Action-ready, attachment, material/lighting, detail inventory, and character-track requirements:
  `grimoire/readiness/action_rigging.md`, `grimoire/readiness/joint_attachment.md`,
  `grimoire/feedback/shading_realism.md`, `grimoire/intake/quality_contract.md`,
  `grimoire/intake/validation_rubric.md`.

## Optional weapon VFX director

For explicit cinematic action on a procedural weapon, use the
[weapon VFX director](docs/vfx-director.md): resolve sockets, validate the catalogue and
tier budgets, inspect desktop/390 px captures separately, and retain the best passing correction.
See the [weapon ultimate prompt](docs/standard-prompts/weapon-ultimate.md).

## Self-Correction

After every pass, decide exactly one: `continue | refine-spec | refine-code | request-input | stop`.
`refine-spec` fixes a wrong/missing/shallow spec (re-validate, don't patch code around it);
`refine-code` fixes geometry/material/lighting that doesn't match a sound spec. Before deciding,
MUST read the root-cause guide + fidelity scale in `grimoire/review/self_correction.md`,
record the decision, and re-run the local state gate.

**Small features need a different instrument.** Divine Eye's signals run on a 64×64 luma grid, so a
detail a few pixels wide is absent before any comparison. When fidelity depends on individual tears,
spars, fangs or eyes, use the four-tier microscope: `grimoire/review/divine_eye_microscope.md`.
Two rules from it: measure a component's **visible footprint** (full frame minus a component-hidden
frame), never an isolation render; never colour-gate a **concave** feature, where a dark ratio
captures cavity shading rather than material.

## Transparency and Process Debugging

Report what changed each pass with evidence (exact values/coordinates), name what still doesn't
match, and never claim "done" when only "improved". A passing gate is not proof of 3D realism.
Full rule + examples: `grimoire/review/self_correction.md`.

## Left and right

A left/right pair is a **reflection**, never a rotation: `(x, y, z) → (-x, y, z)`. With `forward: +Z`,
Y up and a right-handed frame, the character's own left is **+X** (`CHARACTER_LEFT_SIGN` in
`forge/_shared/chirality.py`). Reflecting inverts triangle winding: flip it back on the mirrored
side. Gates and measured defects: `grimoire/scripts.md` ("Left and right").

## Hair

Full contract, measurements and non-goals: `docs/HAIR_PIPELINE.md`. The hard rules:

- Roots bind to the scalp as `(u, v)`, never absolute positions (hard validation error).
- `standProud` is generator-enforced, not advisory.
- Default tier is `shell`, not locks; strand impression comes from faceting and material
  (`hair.human.code-only`). No textures are emitted, so `plane-card` is rejected.
- Hair is rigidly parented, never smooth-skinned.

## Domain plugins

A domain plugin adds checklist steps, gates and `spec-augmentation.json` at `spec-authoring`.
When no plugin serves the object and no domain was requested, take the generic path:
no augmentation is expected, and that is not an error or a blocked run. Infer shape from the reference.
A blocked requested domain is not a generic run.

- Plugin steps appear in the checklist with ids and resolved paths; read what each names, as the
  plugin's own contract governs its domain.
- A plugin may **raise** this pipeline's quality floors and can never lower one; the merge clamps.

### The img2 harness

The separate `img2` harness ([img2threejs/img2](https://github.com/img2threejs/img2)) installs and
manages plugins. This skill names and vendors no domain logic and never writes a substitute for it.

```bash
img2 plugins                                      # list plugins
img2 add img2threejs/plugin-<id> --ref <tag>      # install at a tag
img2 doctor                                       # resolved skill, version, plugin gates
img2 capabilities --from-kind image --to-kind glb # which installed plugin serves an edge
```

Setup and CLI reference: README quick start and harness docs.

## Forge Runtime Contracts

Runtime tests compile generated TypeScript against `IMG2THREEJS_SHOWCASE_ROOT`. Without it,
static contracts run and runtime tests skip; `IMG2THREEJS_REQUIRE_SHOWCASE=1` makes absence fail.

```bash
IMG2THREEJS_SHOWCASE_ROOT=/path/to/img2threejs-showcase python3 -m unittest discover -s forge/tests
```

## Implementation Rules (brief)

TypeScript + plain Three.js unless the project uses a wrapper. `Group` factory
`createObjectNameModel(spec, options)`, reconstruction data kept separate from renderer objects,
deterministic seeds for all procedural noise. Prefer primitives / `Shape` extrude / curve+tube /
instancing / displacement / generated canvas textures before any external art. Full geometry &
material recipes + hard-won failure patterns: `grimoire/build/geometry_patterns.md`.

### Optional Python ↔ Three.js render bridge

When Python is requested for character rendering, use it as a deterministic job/evidence layer
around the browser Three.js runtime (camera-batch manifests, hashes, settle checks, screenshots,
masks, diagnostics, comparison packaging). The browser route remains the rendering authority; never
silently replace the procedural TypeScript factory with Blender/VRM/GLB output. Full rules:
`grimoire/build/python_threejs_render_bridge.md`.

### Standard character pipeline (merged 1.5 beta + alpha)

Use `grimoire/readiness/standard_character_pipeline.md` for character work. Beta owns the strict
sculpt/build/review gates; alpha owns camera manifests, browser screenshot evidence and rig
validation. CharacterGen, Tripo, VRM and other neural/asset systems are opt-in adapters with
source, checkpoint, license, coordinate conversion and output hashes; they never silently replace
the procedural factory, and an image-to-mesh output is a static mesh, never animation-ready.
Entry points: `forge/stage4_review/render_bridge.py` and `scripts/capture_threejs_playwright.py`
(`init → browser capture → validate → diagnose`; capture the real browser route, leave readable PNGs).

## Output

- **Analysis-only**: suitability verdict + scores, object extraction, macro→micro hierarchy,
  geometry strategy, material/lighting recipe, animation/destruction feasibility, plan + risks.
- **Implementation**: the above briefly, then edit code; verify by typecheck/build + screenshot.
- **Not feasible**: name the blocker, ask for more views / cleaner image / accepted stylization /
  a narrower target. "This cannot reach the requested fidelity from this image" is a valid result.
