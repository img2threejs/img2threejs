---
name: img2threejs
description: Reconstruct an editable procedural Three.js model from one image with the single-image procedural entry. Also generate textured GLBs with Blender cleanup and host-model likeness review; Jev is optional.
license: Apache-2.0
version: 2.5.0
---

# img2threejs — Editable procedural models and textured GLBs

**Single-image procedural entry.** Resume any existing run with `forge/next.py`, never a new `init`.
A new standalone generic object, requested as editable code from one authorized image, is built with no
mesh provider. Look at the image first. Run the
[preflight](#profile-preflight-once-per-run-before-forgenextpy), then `forge/state.py init` once with
profile `procedural-generic` and follow `forge/next.py`: observe, choose each part's construction,
write a sculpt spec, build pass by pass and compare real captures.

A plain request keeps the default: textured with a configured generator, procedural otherwise.
Configuration is not permission for a paid call. `--target <kind>` only transforms an already-built
model.

Textured requirements (fail closed, never a fake model):
- a Tripo MCP tool in the host (`mcp__tripo_make`) with an account and credits — paid, per generation;
- a bpy runtime from `img2 provision`, named by `IMG2_CHARACTER_BPY_PYTHON` or `IMG2_BLENDER_PYTHON`;
- user attestation for the named host model before image review (`forge/route.py attest-host-model`);
  host answers are `model:<id>`, never Jev. Explicit Jev needs separate disclosure and paid consent.

Use the host's image reader, browser MCP, project preview or supplied screenshot for visual checks.

Follow this router in order. Read each named `grimoire/` or `docs/` contract at its stage.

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

For object images: textured GLB on the default textured route; on `procedural-*`, Three.js
models, reconstruction/animation/destruction plans, sculpt specs, code or material studies.
Examples: action-ready props, game objects, botanical/mechanical parts and stylized models.

## Route decisions (mandatory for every routed workflow)

Read [`grimoire/intake/routing.md`](grimoire/intake/routing.md) before routing or reporting results.
This release decides routes and creates pending children with approved harness pins. Integrated
build strategy, review, repair and completion are unavailable for everyone, including Jev:
`decision.py`, `terminal.py`, `cs2_evidence.py` and `route.py --complete-child` return `routing-only`
(exit 3). Use `forge/next.py --state <child-state>` for read-only status; do not request login.
Executable outage fallback is disabled; reject both fallback flags and do not use the OMP adapter.
Do not report a decided route or pending child as a deliverable. Never downgrade 3D to 2D.

## Profile preflight (once per run, before `forge/next.py`)

Before routing, run from the skill checkout:

```bash
python3 forge/preflight.py
```

Run it separately (no `&&` or `set -e` into `init`) and report its exit code. Exit 0 covers only
selected domains (with none selected, the same rows print over a corrupt unused registry), so never
infer a healthy install, permission for an unselected domain, or an error from empty selection alone.
Even on 0, stop and report, never ignore: invalid selectors, known or signaled damage, partial,
ambiguous or inaccessible setup, dangling links, relative paths, a blocked requested domain or any
other error; otherwise continue (a new, explicit standalone `procedural-generic` request may use an
empty selection).
Exit 1 with `blocked` rows for unrelated plugins is not enough: only that request may go on to `init`
without repair, and only if this read-only check exits 0 because neither `$IMG2_HOME` (default
`~/.img2`) nor `$IMG2_HARNESS_DIR` (default `$IMG2_HOME/harness`) exists; rows cannot show that.
Never silently substitute generic for a missing domain, install, authorize, bypass state or advance a
pending child.

```bash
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
        raise SystemExit(path)
PY
```

It checks domains selected in `$IMG2_HOME/runtime/selectors.json` (by default or without it:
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

## Core Promise

Procedural opt-in: sculpt from a photo, in order — never one-shot a mesh:
1. **Run `python3 forge/next.py --state .img2threejs/state.json [<spec>]` first**, at every start,
   resume, and before every correction iteration; it never replaces the spec/pass gates. Obey a
   hard stop; never continue from memory.
2. **Validate** the image is a suitable 3D target (`grimoire/intake/validation_rubric.md`).
3. **Assess** object class + complexity, then write a `qualityContract` before any code.
4. **Spec** it: component hierarchy, materials, lighting, pivots, sockets, action anchors.
5. **Build pass-by-pass** from blockout → structure → form → material → lighting → interaction → optimization.
6. **Verify** each pass with a screenshot compared against the reference; fail a pass if an
   identity-defining feature is wrong even when the global score looks fine.

State explicitly when output is approximate/stylized/low-poly. A single image cannot reveal
hidden sides or guarantee exact geometry — say so instead of faking confidence.

## Mandatory Local State Gate

`.img2threejs/state.json` is the local checklist authority.
Initialize once per reconstruction, then gate every step through it:

```bash
python3 forge/state.py init --state .img2threejs/state.json --reference <img> --profile <procedural-generic|procedural-character|procedural-installed-domain> --spec object-sculpt-spec.json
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
  MOVE: `character` has no Stage R gates and completes without them, which once shipped broken
  animation. Its order is load-bearing: repair the mesh,
  freeze it, bind additively, then verify parity. Every profile records suitability, projection
  and material-evidence applicability. The state file is a resumability index, not visual evidence:
  renders, specs, review history, and deterministic gates remain the authoritative artifacts.

## Required Inputs

- one image path / screenshot / URL / attached image (if missing or unreadable, ask)
- intended use: prop, game object, hero render, playable/destructible object, animation rig
  (default: real-time browser prop with interactive performance)
- for a domain-plugin item, the authoritative record its intake step requires, or an explicit
  request for the user/vision provider to supply one (heuristic detection alone never selects a
  geometry adapter)

## The Loop (scripts do enforcement; agent vision does judgment)

Run scripts from the skill root (`forge/...`). Pure Python 3.10+ stdlib, no pip installs.
Full flags: `grimoire/scripts.md`. Never let a script *score* visuals — that is the agent's job.

1. **Analyze the image first** (agent vision, before any script): work the layered observation
   protocol in `grimoire/intake/image_analysis.md` — identify/classify, decompose macro→meso→micro,
   map part relationships, name materials in PBR terms, list identity-defining features, and flag
   what the single view hides. Observation before inference; controlled 3D vocabulary; 3D
   object-space not 2D image-space. Then probe local images:
   `forge/stage1_intake/probe_image.py <image>` (metadata only, not a visual check).
1a. **Local Spec Search** — after image analysis, before writing or refining a spec, pull local
    domain evidence (anatomy/PBR/wear/geometry/runtime/physics) rather than inventing it:
    `python3 forge/stage2_spec/new_pre_spec_assessment.py "Name" --image <img> --out assessment.json`
    (auto-runs BM25 over the `core_3d` collection, or the collection a declared domain contributes
    -- the collection is NEVER guessed from the target name; writes a `localSpecSearch` bundle that
    `new_sculpt_spec.py --assessment` carries into the spec). Full query-expansion recipe
    (bilingual terms, focused `search_specs.py` retrieval, cache rules):
    `grimoire/intake/local_spec_search.md`. MUST read it before retrying an incomplete or
    domain-specific query.
1b. **Domain intake** — when a domain plugin serves the item, complete its intake steps before
    pre-spec authoring (admission, heuristic signal, classification, family/route resolution).
    MUST read the contract its step names, completely, before creating the manifest or
    running pre-spec assessment.
1c. **Optional fidelity evidence adapters** — only when they improve an observed weak point; the
    stdlib core remains authoritative. Thin/complex masks → local SAM2; character face/pose →
    MediaPipe; weak front/back cues → Depth Anything V2
    (`forge/stage1_intake/run_vision_adapter.py <segment|landmarks|depth> ...`; every adapter emits
    provenance; monocular depth is relative only). **MCP-only scene mutations never count as
    implementation** — write the proven change back to the spec or TypeScript, rebuild, recapture.
    Full adapter + MCP routing and authority boundaries:
    `docs/integrations/reference_fidelity_tooling.md`.
2. **Pre-Spec Assessment Gate** — classify + score complexity + write the quality contract:
   `forge/stage2_spec/new_pre_spec_assessment.py "Name" --image <img> --complexity <simple|moderate|complex|ultra-complex> --out assessment.json`. Rules: `grimoire/intake/quality_contract.md`.
   Set `objectClass.primaryDomain` (`object` | `character` | `hybrid`) and fill the seeded
   `detailInventory` (its `targetMinDetails` scales with complexity). Domain augmentation only
   **raises** these floors. Where a skin's finish/wear/hardware IS the item, hold
   the top fidelity bar: author procedural GEOMETRY but route the FINISH through step 2c projection,
   since a procedural patterned finish (Doppler/Gamma/Marble/Fade) reads visibly wrong against the
   reference. Read the finish rulebook and texture-acquisition guide its checklist steps name.
2b. **Detail inventory** (do not skip for detailed subjects) — scan zones and enumerate every
   identity-defining small detail (gloss, bevel, fasteners, linework, contours, stains):
   `forge/stage1_intake/build_detail_inventory.py <image> --mode grid-3x3 --out-dir <dir> --out di.json`.
   When the object itself shows a turned shoulder, aperture, visible parting gap, changing bevel
   or cross-section, joined hard and soft forms or repeated grip, or a close-up is requested, read
   [detail construction](grimoire/build/detail_construction.md) before authoring, even if the user
   only asked for an editable procedural model.
   Each detail MUST map to a `component.localFeatures` or `material.localOverrides` entry — never
   prose only. Taxonomy + 3D-term recipes: `grimoire/intake/detail_inventory.md`.
2c. **Projection-first fidelity** (characters AND reference-matched surfaces — painted skins,
   decals, painted patterns) — when the goal is matching a specific reference's surface, put the
   photo's own pixels on the mesh instead of approximating them procedurally. This is the single
   biggest fidelity lever; a procedural material for a patterned surface is the #1 reconstruction
   failure. Recipe (`grimoire/character/likeness_maximization.md` — its two levers generalize past
   characters): solve the camera (`stage1_intake/solve_camera_pose.py` → `referenceCamera`),
   **de-light** the reference (`stage1_intake/delight_albedo.py`, a hard requirement for safe projection),
   then project the de-lit crop and bake it into UVs
   (`stage3_build/bake_projected_texture.py --mesh-id <id>`). For a painted skin the projected de-lit
   crop IS the finish — no procedural Doppler material. For characters, first capture landmarks
   (`stage1_intake/extract_landmarks.py --out anatomy.json`), fill `preSpecAssessment.anatomy`,
   route `grimoire/character/reconstruction.md`. A single view hides sides, so report per-region
   confidence and request more views when it matters.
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
   `forge/stage2_spec/new_sculpt_spec.py "Name" --image <img> --assessment assessment.json --augmentation spec-augmentation.json --domain <profile> --out object-sculpt-spec.json` (the checklist step carries the resolved flags).
   Generic only, when the printed `--augmentation` file is missing: [see this note](grimoire/build/detail_construction.md#if-the-generic-spec-authoring-command-stops).
   Replace generic starter `featureReviewTargets` with the object's real identity-defining
   systems (≤5 critical, ≤3 important per pass); for characters add `anatomy-proportion`,
   `face-landmark-placement`, `pose-silhouette`, `outfit-and-palette`. Use 3D-graphics terms only
   (`grimoire/glossary/3d_vocabulary.md`), never "nice/smooth/shiny". Classify every component's
   `topologyClass`/`topologyRationale` per `grimoire/intake/surface_topology.md` before picking a
   `primitive` — so a continuous organic form is not picked as a box.
4. When material fidelity matters and a source image exists, analyze each material's **finish** then
   extract reference PBR evidence, both per crop (verify the crop is on the intended part):
   - `forge/stage1_intake/analyze_texture.py <crop> --spec spec.json --material-id <id> --in-place`
     classifies the finish, extracts the gradient palette and writes doc-grounded
     MeshPhysicalMaterial scalars. Three.js recipes and PBR rules:
     `grimoire/build/threejs_texture_reference.md`. Rule of thumb: **solid albedo for flat paint,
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
7. Render the current pass in a browser/preview, capture a screenshot at a review viewpoint.
7a. **Off-axis and placement gates — a single review viewpoint is not evidence about the model.**
   Capture a turntable, not one frame, and run all three; each catches a defect class the older
   gates pass by construction (a hole through a skull, a hat at hip height and a floating charm all
   survived eight front-only review rounds):
   `forge/stage4_review/turntable_gate.py --capture 0=front.png --capture 90=right.png --capture 180=rear.png --capture 270=left.png --json`
   Run `node runtime/scripts/export_mesh_geometry.mjs --url <preview> --out meshes.json` then
   `forge/stage4_review/self_intersection.py meshes.json --json`. For frozen-buffer rig review,
   use `node runtime/scripts/export_mesh_buffers.mjs --url <preview> --out mesh.json`.
   If the installed checkout lacks the required exporter, the gate is unmeasured; do not pass it.
   `forge/stage4_review/attachment_anchor.py object-sculpt-spec.json --measured measured.json --json`
   All three exit `0` clean / `1` gate failure / `2` error. A failure blocks `continue` even when
   the global fidelity score passes. Read `sampledVertexCount` / `unmeasuredAttachments` /
   `missingAzimuths` before believing a clean verdict: each names what the gate did not look at.
8. **Run deterministic gates before AI vision.** MUST read
   `grimoire/review/gates_reference.md` and `grimoire/review/self_correction.md` completely. Run
   `forge/stage4_review/diagnose_render.py` and record the passing Tier 1 result with
   `--spec object-sculpt-spec.json --pass-id <pass> --in-place`; for non-planar forms also run
   `forge/stage4_review/diagnose_render_multi_angle.py` with the fixed view and at least two
   meaningful orbit views. Then run
   `forge/stage3_build/orchestrate_passes.py check object-sculpt-spec.json --pass-id <pass>`.
9. Package one side-by-side sheet, then inspect it with agent vision:
   `forge/stage4_review/make_comparison_sheet.py --reference <img> --render <shot> --out cmp.png --json`.
10. Record the review (overall + per-layer + per-feature scores + decision):
    `forge/stage4_review/append_review.py object-sculpt-spec.json --pass-id <pass> --fidelity <0-1> --action <continue|refine-spec|refine-code|request-input|stop> --summary "..." --render-screenshot <shot> --comparison-image cmp.png --ai-vision-score <0-1> --layer-scores-json '{...}' --feature-reviews-json <f.json> --in-place`.
    For a domain review gate, first produce its versioned report with the command the plugin's
    review step names, then attach it with
    `--domain-review-json <report>.json --review-scene-json <the plugin's versioned scene fixture>`
    (the checklist has the paths). A failed family, painted-region, projection-coverage,
    critical-detail or orbit gate blocks `continue` even when the global score passes. See the
    plugin's review-gate documentation.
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
`grimoire/review/gates_reference.md` (Divine Eye, VLM rescue, multi-angle, interior difference,
chirality, hair, domain review, bounded correction, Divine Eye fitting, screenshot feedback, assembly,
attachment, material, detail inventory, rig payload, character track). In short:

- Validate references first (`grimoire/intake/validation_rubric.md`, `check_reference_admission.py`).
- `divine_eye.py` is deterministic-first; the VLM (`vlm_gate.py`) is a gated last layer, never
  consulted on a hard-gate failure.
- A non-planar form must hold from ≥2 angles (`diagnose_render_multi_angle.py`).
- Measure INSIDE the silhouette every visual pass (`interior_difference.py`). Silhouette IoU reads
  ~11% of figure cells: a model with its face deleted scored the same 0.8803 as the finished face.
- Every `-l`/`-r` pair is a MIRROR, not a rotation — hard at spec time (`validate_chirality`). A pair
  wrong the same way on both sides still passes, and needs `medial_lateral_bias` vs a reference.
- Hair subjects: `scalp_exposure.py` is HARD and runs on geometry before any render; `hair_gate.py`
  is soft and subordinate to it. A coverage shortfall never authorises widening the masses.
- Flat colour regions with hard boundaries (blaze/bib/socks, livery stripe, painted marking) are an
  identity feature, so their boundaries are gated on geometry: `vertex_region_gate.py`. Never a
  texture — this pipeline emits code; the shape predicates live in `_shared/vertex_paint.py`.
- A curve claim ("curled into a hook, not a straight cone") needs `swept_arc_gate.py`: silhouette IoU
  passes a straight cone occupying roughly the right cells.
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

## Self-Correction

After every pass, decide exactly one: `continue | refine-spec | refine-code | request-input | stop`.
`refine-spec` fixes a wrong/missing/shallow spec (re-validate, don't patch code around it);
`refine-code` fixes geometry/material/lighting that doesn't match a sound spec. Before deciding,
MUST read the root-cause guide + fidelity scale in `grimoire/review/self_correction.md`,
record the decision, and re-run the local state gate.

**Small features need a different instrument.** Divine Eye's SSIM/tonal/edge signals run on a 64×64
luma grid, so a detail a few pixels wide is absent before any comparison happens. When fidelity
depends on individual tears, spars, fangs or eyes, use the four-tier microscope:
`grimoire/review/divine_eye_microscope.md`. Two empirically established rules from it: measure
fidelity on a component's **visible footprint** (full frame minus a component-hidden frame), never
on an isolation render; and never colour-gate a **concave** feature, where a dark ratio captures
cavity shading rather than material.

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
- `scalp_exposure.py` is a HARD pre-render geometry gate; a coverage shortfall never authorises
  widening the masses.
- Default tier is `shell`, not locks; strand impression comes from faceting and material
  (`hair.human.code-only`). No textures are emitted, so `plane-card` is rejected.
- Hair is rigidly parented, never smooth-skinned.

## Domain plugins

A domain plugin makes a run exact where this pipeline would infer: it adds checklist steps and gates
and publishes a `spec-augmentation.json`, pulled at `spec-authoring`. Unserved items get no
augmentation: normal, not an error or blocked run; author the skeleton and infer the shape from the
reference. The stock generic command can still fail on that absent file while the state stays
active: follow step 3.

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

## Forge Runtime Contracts

Subdivision runtime tests compile generated TypeScript against the showcase checkout. Set
`IMG2THREEJS_SHOWCASE_ROOT` to it, or runtime-only tests skip. In CI, set
`IMG2THREEJS_REQUIRE_SHOWCASE=1` to fail instead.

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
around the browser Three.js runtime: camera-batch manifests, source/output hashes, readiness and
settle checks, screenshot persistence, masks, diagnostics, and comparison packaging. The target
Three.js browser route remains the rendering authority. Do not silently replace the procedural
TypeScript factory with Blender/VRM/GLB output. Full routing, manifest fields, and failure rules:
`grimoire/build/python_threejs_render_bridge.md`.

### Standard character pipeline (merged 1.5 beta + alpha)

Use `grimoire/readiness/standard_character_pipeline.md` for character work. Beta owns the
strict sculpt/build/review gates; alpha owns deterministic camera manifests, browser screenshot
evidence and UniRig-shaped rig validation. CharacterGen, Tripo, VRM and other neural/asset
systems are opt-in adapters with source, checkpoint, license, coordinate conversion and output
hashes. They never silently replace the procedural TypeScript factory. Image-to-mesh systems emit a
static mesh with no skeleton, so their output is never animation-ready however good it looks.
Executable entry points: `forge/stage4_review/render_bridge.py` and
`scripts/capture_threejs_playwright.py` (`init → browser capture → validate → diagnose`; capture
must operate on the real showcase/browser route and leave readable PNGs in the workspace).

## Output

- **Analysis-only**: suitability verdict + scores, object extraction, macro→micro hierarchy,
  geometry strategy, material/lighting recipe, animation/destruction feasibility, plan + risks.
- **Implementation**: the above briefly, then edit code; verify with typecheck/build + a screenshot.
- **Not feasible**: name the blocker, ask for more views / cleaner image / accepted stylization /
  a narrower target. "This cannot reach the requested fidelity from this image" is a valid result.
