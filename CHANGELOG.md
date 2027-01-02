# Changelog

All notable changes to **img2threejs** are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### 2.5.0 — Editable procedural details

- Add the single-image procedural entry: `SKILL.md` routes an editable, procedural or code request
  for one standalone generic object to `--profile procedural-generic`; plain default and provider
  selection are unchanged, and this entry makes no provider calls. Six bilingual method cards
  (`core.procedural.*`, `inferred`, confidence 0.5) join bundled `core_3d` for manual decisions, not
  object evidence. Retrieval limits (3 hits, 2 queries per decision, 12 new queries per run with one
  reserved for assessment; reuse keyed on query, index fingerprint and source policy) and the plain
  run note are operator instructions, not enforced by tools. Object facts come from one image;
  additional references need separate permission and reporting. Lookup is local-only by default;
  permitted generic technical docs need recorded permission and a source receipt (URL, version,
  access time, content hash). Set the private measure-only lane before any read: approved local
  tools only; no image reader, model vision, crops, pixel logs or network. Missing tools leave
  checks `unmeasured`.
  Guide commands use the quoted skill root (`"$SKILL/forge/..."`, `"$SKILL/runtime/..."`).
  Manual fastener registration compares centres and axes against an independent datum, not mating
  fit or bearing contact; attachment proximity does not verify seating. No bundled registration
  or sweep verifier ships. Check the studied pair in both directions at each exported pose:
  `--allow` omits both. Review undecided counts and leave missing or inconclusive checks `unmeasured`.
  Static samples do not establish continuous clearance or motion. Flush contact can be flagged;
  reported depth is a bounding-box estimate, not physical penetration depth. The legacy 0.15
  whole-view collapse ratio can flag a real thin plate; it does not measure per-part thickness.
  Report a loadable model with a failed required gate as `draft`; no side-wall discriminator ships.
  Standalone generic spec authoring no longer asks for a domain augmentation. Initial state bytes
  are unchanged; legacy runs already at authoring get the corrected command without a state rewrite.
  No threshold or gate behaviour changed; no live agent choice or reconstruction quality is claimed.
- Set the core version to `2.5.0` in the skill, README badge and new routing records.
- Guide editable models through [detail construction](grimoire/build/detail_construction.md) for
  stepped hollow rims, asymmetric plates with real cutouts and phased radial details. Check fit,
  print and material response without changing existing gates. Local search finds sleeve,
  plate and grip methods in English and Vietnamese. Use the guide at detail inventory when the
  object shows these cues, changing sections or joined hard and soft forms. The editable
  [construction studies](grimoire/build/studies/README.md) show what to change, what to keep fixed,
  how to transfer the methods and when a soft form needs a different one.
- Lead `SKILL.md` and the README with the one-image procedural path (#209): choose construction per
  part without needing jargon, deliver editable source and label unseen details inferred or unknown.
  The [one-photo start](README.md#try-it-with-one-photo) links a
  [manual clean-setup example](docs/INSTALL.md#run-the-first-steps-yourself) that starts outside the
  checkout and hands off at image analysis (exit 0, not a stop). Its separate exit-1 absence check
  requires both plugin roots absent; that is not a prerequisite for the agent entry from #210.
  Exit 0 covers only selected domains and does not certify the installation. #209 added that manual
  check, `forge/stage2_spec/detail_shapes.py` and the
  [study modules](grimoire/build/studies/README.md); it changed no default, resolver, gate or existing
  workflow script (`forge/preflight.py`, `forge/state.py`, `forge/next.py`). The no-augmentation
  generic authoring behavior above is from #210; the detail guide's missing-augmentation workaround
  applies only to release 2.0.1.

### Optional vision adapters

- Security: `integrations/vision` now needs `transformers>=5.10.1,<6` (locked at 5.10.1) instead of `>=4.56,<5`. 4.57.6 is
  listed in six advisories, four of them code execution. `forge/` is unchanged and still stdlib-only. If you already have
  `integrations/vision/.venv`, run `uv sync --project integrations/vision --python 3.11` again. That moves huggingface-hub
  to 1.x; models you already downloaded keep working, so no new `prefetch` is needed.
- Tests: `test_optional_vision_adapter_smoke.py` runs `health`, `segment` and `depth` against the real weights when
  `IMG2THREEJS_VISION_SMOKE=1` is set. It skips otherwise.

### Added

- Let a component declare its width at stations along its length (`sectionWidths`), and check the
  exported meshes against it with `forge/stage4_review/section_width_gate.py`. A car body with one
  constant width from axle to axle passed the existing checks, because a side or three-quarter view
  hardly shows the plan view (#38). Without a declaration the gate checks nothing.
  `make_comparison_sheet.py --top-render` adds a top-down panel. New generic specs name both in the
  `form-refinement` acceptance text. The field is optional, existing specs keep their verdicts, and
  this is not a vehicle adapter.
- A component can declare `hinge: {axisStart, axisEnd, restAngleDeg}`, an axis line in its parent's
  frame, so lids, doors, covers and carton panels turn about an edge instead of their own centre
  (#118). The factory exposes the fold as `sculptRuntime.hinges[id].rotation.y`, in radians;
  children of a hinged part swing with it, so hinges chain. The authored transform is the angle-0
  pose. Specs without a hinge generate the same source as before. Validation refuses a hinge
  without a usable axis, and one that would have to move a skinned mesh.
  Contract: `grimoire/readiness/joint_attachment.md`.
- Zoomed feature crops of reference and render now line up. `make_comparison_sheet.py --feature
  ID=X,Y,WIDTH,HEIGHT` cuts that box out of the reference and the same place out of the render, with the
  scale and centre crop the sheet itself uses, and writes `<out>.<ID>.png` (#165). Sheets are unchanged.

### Changed

- New specs state how to judge `surface-pass` on dark, rough materials (#120). There a normal map moves
  the lit band by only a few levels out of 255, so detail is compared relative to that band's brightness
  and to a relief-free patch of the reference, and relief the map cannot show needs displacement or
  geometry. `grimoire/feedback/shading_realism.md` explains the steps. No gate or threshold changed, and
  existing specs keep their acceptance text.
- `generate_threejs_factory.py --force` no longer destroys a factory that was edited by hand. The
  edited file stays beside the new one as `<out>.<n>.bak` and stderr names it (#165). A written factory
  now ends with one comment line that holds a digest of its text; that is how an edit is recognised. A
  factory from an earlier version has no such line, so it is kept once. Stdout and exit codes are unchanged.

### Fixed

- `blockout` can be credited by following the documentation. `SKILL.md`, `grimoire/scripts.md` and the
  checklist rows that `forge/next.py` prints now name `--map-stripped-render`, which `diagnose_render.py` and
  `append_review.py` already required, and `grimoire/feedback/render_capture.md` says how to capture it. The
  refusals say what to capture and which flag to add. `append_review.py` now reads completed passes with the
  same rule as `orchestrate_passes.py`, so a run whose `blockout` was reviewed before the flag existed goes on
  instead of being told two different current passes. A new `blockout` review still needs the flag, and
  `--require-screenshot-files` now checks that file too (#33).
- Build parts at the size in `dimensions` (#108). `new_sculpt_spec.py` writes `transform.scale: [1, 1, 1]`
  into every component, and that key won over `dimensions` by being there: every box, sphere or cylinder
  came out one unit wide, and `--strict-quality` passed. `[1, 1, 1]` now gives way to usable
  `dimensions` on those primitives. A torus and a capsule, whose unit shapes are not 1 x 1 x 1, now measure
  what `dimensions` say. A ball given by `radius` alone stays round, a card may have `depth: 0`, and skin
  weights and the surface that hair stands proud of follow the size that is built. Shapes drawn in
  finished units (profiles, lathe, sweeps, paths, SDF, visual hull) and any other scale stay as they were.
  **Your model can change when you generate its factory again.** Factories you have already generated stay
  as they are. These change: a plain part with `[1, 1, 1]` and other `dimensions`, which is how every new
  spec starts; without a `scale`, a torus, a capsule, a ball given by `radius`, a card with `depth: 0` and
  how far a bone reaches; hair on a capsule. Compare after regenerating: positions, attachments and painted regions may
  have been tuned to the old parts. Set the size you want in `dimensions`; 1, 1, 1 keeps the unit shape
  (a torus is then 1.06 x 1.06 x 0.16, a capsule 0.7 x 1.4 x 0.7). `units` is a label and is not
  converted, so 520 with `"mm"` is 520 scene units.
- An attached `curve-sweep` or `tube` that authors its own path (`geometryDescriptor.curveSweep.spine`
  or `geometryDescriptor.tubePath.points`) is now built along it. Before, the attachment that strict
  quality requires on such a part replaced the curve with a straight cylinder between its endpoints
  (#111, and the tube case left in #91). The part is placed by its own `transform`, like every other
  authored shape, so output changes for specs with this combination. Strict quality now reports a
  path that cannot be built (too few points, coincident points, a section with no area, tube radius 0;
  the part stays a straight cylinder), a path that `dimensions` resize because `transform.scale` is not
  set (use `[1, 1, 1]` for finished units), and a path placed away from `attachment.localStart`.
  `geometryDescriptor.subdivide` on such a part is now a validation error, as it already was on an
  unattached curve; before, it subdivided the cylinder. Remove `subdivide` there. Parts without an
  authored path are unchanged.
- Print on a console or pipe that is not UTF-8 (#107, #139). On a default Windows pipe the mandatory spec
  search ended with `UnicodeEncodeError` on its own Vietnamese and Chinese snippets, other scripts could
  not even print `--help`, and most of the pipeline stopped when a name or the folder was not Latin, such
  as a Windows user name with accents. Every script under `forge/` that prints, and the
  Playwright capture, now sends UTF-8, also when
  `PYTHONIOENCODING` or the console asks for something else, and reads and writes its JSON as UTF-8.
- Make the built-in character path work as it is written (#74, #116, #126, #163). For
  `--profile procedural-character` the checklist printed an authoring command that needs
  `spec-augmentation.json`. No step writes that file for the built-in character, so the command
  stopped with exit 2. It now prints `--character`, also for a run saved before this fix. Plugin
  domains and the `state.json` a new run starts with are unchanged.
- Read `anatomy.pose.jointAngles` as degrees, the unit `grimoire/character/reconstruction.md` asks for.
  They were used as radians, so a shoulder recorded as 15 degrees turned 139 degrees. Existing specs
  keep their rotations. An assessment that held radians needs converting before a new spec is authored
  from it, and the tool says so when the angles look like radians.
- Turn the head of the built-in character in one piece (#74, #116, #126, #163). Skin weights came from
  distance alone, so the lower half of the head followed the chest: a `neck` angle in the assessment
  stretched the head by up to a quarter of its size and left the mouth in the air. A bent wrist did the
  same to the palm and fingers. New character specs carry `rig.bones[].skin`; a spec without it, and the
  rest pose, stay as they were.
- Take the face along when a bone of a character turns at runtime. Parts without a bone of their own
  (eyes, nose, ears, sockets, colliders, repeated parts) hung on pivots that stood still, so turning
  `userData.rig.bones.head` left the face behind. The pivots now hang on their bones. Nothing moves at
  rest or in the authored pose of a template character. Turn the bone alone: `nodes[id]` of a part with
  a bone is now placed relative to that bone. Generate the factory again to get it.
- Define `torso` in the character contract as shoulder line to hip line, which is what the template
  builds. Say on starting from the template that it is a neutral two-legged adult and not a reading of
  the image, and in the README that one photo is not one pass.
- Tell the agent to turn OrbitControls back on after capture and to hand over a served page. The capture
  rules turned them off and nothing turned them on again, so a page could stay a still picture.
- `sculptPipeline.completedPasses` can no longer pass for review evidence (#119). It is a cache of
  `reviewHistory`: when it lists a pass the ledger does not credit, `--strict-quality` now fails and
  the generator refuses to write; plain validation still passes with a warning. The `STATUS` line of
  the pipeline scripts is computed from the ledger instead of repeating the stored values.
  `orchestrate_passes.py sync` removes false claims even when it exits 1 for a ledger disagreement.
- Make the built-in character hold together (#74, #116, #126, #163). The mouth and the outer half of
  the brows hung in front of the face, the nose stuck out by 13% of head height, the legs started
  below the pelvis, the shoulders were bare skin outside the shirt, and the chest was as deep as it
  was wide. Every part now runs into the next one, for child, adult and three-heads proportions and
  with accessories, and a raised arm no longer twists at the shoulder. The figure is about 0.3 head
  units shorter, which matches its measured ratios. Existing specs keep their parts. `chest` and
  `abdomen` are now `lathe` parts and the clavicles `tapered-sweep`, with the same ids, parents,
  bones and attachments. The figure is still a neutral mannequin and not a likeness.
- Use the measured head of a character (#74, #116, #126, #163). The contract asks for `styleHeads` and
  `faceLandmarks`, and the built-in character ignored both without a word: a figure measured at 7.5
  heads came out at 6.4, with the eyes, nose and mouth always in the same place. The head is now sized
  to give the measured head count, and `eyeLine`, `noseBase`, `mouthLine` and `eyeSpacing` place the
  face. The tool names a value that cannot be right, a head count that does not fit `torso` and `legs`,
  and every filled field it does not read (`headUnit`, `hairline`, ears). An assessment without these
  fields gives the same spec as before, and existing specs are unchanged. It is still not a likeness.
  `extract_landmarks.py` no longer writes a guess of 6 heads: `styleHeads` stays null until
  `--style-heads` or the author gives it.
- `humanoid_proportions.py` writes `shoulderWidth` and `hipWidth` in head units, as the character
  contract and the template read them (2.0 and 1.5 at 8 heads). They were fractions of height, so
  a character authored from that canon had a chest a sixth of a head wide.
- Keep files named after an id inside the output directory (#103). A `build_detail_inventory.py`
  `--components` name such as `../../x` or `/tmp/x` wrote its crop elsewhere on any system; a material
  `regionId` with backslashes could do so on Windows only. Unsafe characters (path separators, `:`,
  other characters Windows forbids, control characters) become `-`, and names over 240 bytes are cut
  instead of failing; both get a short hash of the original id. JSON keeps the original id. Ordinary
  names, including spaces and non-ASCII text, keep the same files. A zone name containing `/` now makes
  one file instead of a subdirectory.
- Stop the pHash and the Divine Eye luma grids from inventing black cells for small images (#171).
  An axis shorter than the grid now spreads each pixel over the cells it covers, weighted by overlap;
  a longer axis is still averaged. Hashes of images with both sides at least 32 px are bit-identical,
  so stored reference hashes stay valid; every admitted reference is at least 64 px. Divine Eye
  scores change, in either direction, only when the reference or the render has a side under 96 px
  (64 px for SSIM, tonal, blowout and flat signals, 32 px for pHash). Without the
  black cells faults in small renders passed more often, so a pair with a side under 96 px can no longer
  pass there. A right one comes back as `low-confidence` at best, with the reason in
  `resolutionWarning`, and `fit_against_divine_eye()` stops with that reason. Capture renders at 96 px
  or more. With a reference of 64 to 95 px no render can pass: compare by eye or use a larger image.
- `analyze_texture.py` no longer gives cloth, leather, wood, skin, hair, fur, stone or ceramic a metal,
  coating or plastic finish (#137). It has no class for them, so it exits 2 and leaves the spec
  untouched. The family comes from the new `--family` flag, the material's `materialFamily`, or an
  unambiguous textile or leather word in its id or name. When a recipe is applied, each authored
  scalar it replaces is printed and kept in `finishAnalysis.replaced`, one set by hand between two
  runs included. A material with no declared family, or with a declared word the command does not
  know, is still patched, with a warning. Region analysis reports no finish class for the refused
  families.
- Measure a crop taken from inside a material instead of masking the material away (#136).
  `extract_pbr_evidence.py` and `analyze_texture.py` accept `--interior-crop`, and a region in a
  `material_region_analysis.py` manifest accepts `"interiorCrop": true`; every opaque pixel then counts.
  Without it an image is masked as before. When it drops over 10% of the picture, the commands now print the share
  and the average colour of what was dropped and report the line as `maskNote`. For a whole image this is
  a message and never stops it, so a crop that lost its colour can still pass: check the colour. It is also
  listed under `warnings` when at least half was dropped and the corner colour is close to the average colour.
  A region that lost over 10% is capped at confidence 0.60, below the default 0.70 target, so a loose region
  box that used to pass now needs a tighter box or the mark. With the flag, `maskNote` says when the picture looks as if it has
  a backdrop after all, and asks for a box or crop fully inside the material. An image or region with no visible pixels is an error.
  When under 3.5% of it is visible, as in a small cut-out, an image is warned about and a region is capped
  the same way. So is an opaque region whose subject is too small to be told from its background (under
  3.5%), and one with an even colour round its edge and a mark of another colour within, such as a subject
  on a coloured backdrop: the two were measured together. A thin even margin all round a tight box, under
  a tenth of the region (a fifth with its soft edge), is passed over and what lies inside it is judged. Region crops keep their transparency (RGBA), so
  a cut-out pixel no longer counts as black material, in `analyze_texture.py` too.

### Earlier changes

- Make named host-model likeness review and candidate comparison available without installing or
  logging in to Jev. User attestation is required even when a Jev key exists. At the generation cap,
  choose only among passing candidates or stop without delivery.
- Use the generator-based profile default for `state.py init --domain D`, and print the chosen path.
- Limit the integration release to deciding routes and creating pending children (`--create-children`).
  Refuse integrated build, consultation and completion (`routing-only`, exit 3) before work,
  disclosure or policy loading, including with explicit Jev and through direct core entrypoints.
  No production lifecycle policy ships. Explicit Jev routing still requires its separate paid consent.
  Pending child checklist status remains read-only through `next.py --state`.
- Refuse executable outage fallback at CLI ingress, shared dispatch and the standalone OMP adapter
  (`fallback-disabled`). Neither outage nor Jev consent authorizes another image recipient.
- Label default-host usage in questions and CLI receipt exports: `0/0` is unavailable/unverified;
  positive counts are self-reported. Ledger totals are not measured charges or an enforceable host
  spend cap; `--require-enforceable-spend-cap` refuses before routing. V1 accounting is unchanged:
  the 64,000 per-decision limit still rejects the reported 227,239-token dragon case.
- Make ordinary routing use local host-model questions by default (`--decider model`), with
  accumulated typed answers and honest non-Jev provenance. Journal-backed `authorizationId`
  scopes the workspace/run/source/request/model/budget to routing only, without Jev auth or TTY.
  Explicit `--decider jev` routing retains paid-call consent and release pins. Eligibility and
  confidence thresholds are unchanged.
  Default preflight likewise excludes Jev, including older all-five selections; explicit
  `preflight.py --decider jev` adds its unchanged registration, pin, decision-edge and auth gates.
  Explicit Jev can discover a registered pinned provider outside domain download selection;
  the dedicated consented E2E Jev runner now selects `--decider jev` explicitly.
  Expanded boundary regressions cover malformed/untrusted answer files, source/request replay,
  workspace isolation, reservation-safe retries, Unicode paths, 2D routing, and refusals that must
  not grant lifecycle, paid-action or native execution authority.
- Prefer the selected Jev installation for explicit legacy no-account credential probes;
  a stale default install cannot shadow valid selected auth, while invalid selected bytes
  still fail closed and per-user credential presence remains a veto.
- Verify committed Jev inventories with one bounded archive from a separately pinned host Git,
  not per-file harness invocations. Live no-follow hashes and full harness execution checks
  remain in place; no time- or modification-based trust cache is introduced.
- Pair the CS2 0.3.0 immutable run-request gate ABI with authenticated context/run/report bindings;
  reject incompatible gates and authorizing or mismatched replay envelopes. Global selection is
  discovery only. Keep non-routed CS2 evidence protocol checks and non-authorizing receipts at the
  library level; `cs2_evidence.py prepare|consult` refuses before policy loading, capture or consultation.
  The required CI fixture is the exact published CS2 `edec2d3afcf9b4d63376ef63938d5727ea1baa20`,
  not a final release-lock update. Native source/classification/calibration and semantic approval remain separate.
- Render embedded GLB textures in delivered-model captures by allowing only the required blob
  connections; image-loader failures now refuse capture instead of silently producing an untextured success.
- Require typed placement camera/depth/support/size-prior facts from current hash-bound records;
  reject missing, invalid or contradictory facts before Jev CLI dispatch. Legacy placement contexts
  need fresh producer facts, never model-invented metric defaults; pin the complete Jev 0.5.0 CLI import surface.
- Treat `invalid-credential`, `request-too-large`, `credential-in-context`,
  `missing-placement-evidence` and `consent-busy` as hard input refusals, not model outages;
  these errors never masquerade as provider outages; unproven send liabilities remain reserved.
- Consume nonce/context/consent/prepared-asset-bound Jev send receipts with an exact 64000-token
  reservation. Proven unsent/rejected calls release it, billed malformed responses keep their
  actual debit, and unknown sends cannot authorize fallback. Cached reuse requires a persisted
  host-verified settlement for the same request, subject and live consent; it never double-debits.
- Parse bounded prepared-image manifests separately from model context JSON, so legitimate
  base64 image bodies do not hit the 16384-character context-string limit before settlement.
  Metadata, duplicate/nonfinite JSON rejection, manifest hashes and receipt bindings remain strict;
  real pinned Jev CLI regressions exercise large images with mocked HTTPS, not paid API calls.
- Retain purpose-scoped v2 legacy grant validation and unchanged historical records. A v1 grant
  requires personal re-attestation; absent or inconclusive pinned auth is not proof of no account.
  Only routing is exposed in this release, even with a broader historical grant.
- Bind textured likeness to the complete generated/inspected/normalized/rendered/reference/sheet
  hash chain and make judged receipts immutable. Model answers require a live v2 run/reference/
  generation/model grant; they cannot replace Jev verdicts or declare an outage. `decide` and
  delivery revalidate every binding; `--gen` cannot bypass acceptance. Render copy inputs are
  confined and collision-free; delivery stages first and restores the prior final on activation failure.
- Count superseded generation attempts against the original canonical workspace cap; refuse
  duplicate historical inputs and cap increases. Legacy textured receipts without cap/hash authority
  fail closed for explicit owner reconciliation; procedural sculpt specs are unchanged. OBJ material
  references are checked regardless of filename extension.
- Account known Jev usage before semantic validation and retain full reservations for invalid usage;
  rejected responses remain auditable and identical requests are not resent. Allowlist authority/
  best-of-N subprocess environments and durably record unsafe trial outputs as failures without suppressing `unsafe-output` rejection.
- Restore Python 3.10 browser hashing, the existing skill budget and plugin install anchor.
  CS2 contract fixtures now require an explicit pinned checkout rather than a guessed sibling;
  CI runs disjoint unit and mandatory code-only CS2 profiles, with isolated HOME and no missing-fixture skip.
  Jev 0.5.0 now has a complete verified CLI import pin; coordinated Harness pins remain PR candidates.
  Full native/visual quality acceptance and character material baselines remain separate and unverified.
- Add the `textured` build profile and `forge/textured/` (inspect, normalize, render, sheet, generate, likeness, decide, deliver): a reference image becomes a generated, textured GLB, cleaned and rendered with bpy, measured with a Jev likeness loop (consent-gated, budgeted, never printing keys; no-account mode journals `model:<id>`), with up to four generations. It is now the default for `forge/state.py init` when a generator MCP tool is configured; procedural profiles are an explicit opt-in (`--profile generic|<domain>` or `procedural-*`). Routing and plugin ownership are unchanged. SKILL.md and README now describe the textured product; `docs/TEXTURED.md` is the contract. Intentional test changes: tests that start a procedural run through `state.py init` now pass `--profile generic`, and the degraded `--profile` choice set is `generic,textured,procedural-generic`. Not done: no generator call is made by this repository (the host's MCP tool is an agent step), no rig/LOD, no live Jev run.
- Harden the textured build path: the Jev plugin pin now covers every `REQUIRED_PROVIDER_FILES` entry (no-follow reads, verified bytes staged privately and run from the copy, scrubbed child environment); `generate.py` takes the generation cap only from the workflow state (`--max-generations` can only lower it), refuses `--overwrite` once a likeness or decision exists, and archives replaced receipts as `superseded-K.json` so credit totals are append-only; `generate.json` asset paths must resolve inside `gen-N/` (inspect, normalize); docs name `--domain animated-character` for the rig track and `state.py init` says when a domain adds no rig rows.
- Close three textured-profile gaps: `generate.py record` now fails closed on the generation cap (a missing, unreadable or invalid state, or `textured.maxGenerations` outside 1..8 or non-int, refuses recording, and workflow validation enforces the same range); inspect and normalize share one `require_contained_model` check that refuses a `.gltf`/`.glb`/`.obj`/`.mtl` whose external buffers, textures or material libraries are absolute, `..`, `file:`/`http(s):` or resolve (symlinks followed) outside `gen-N/` (binary FBX is not parsed); and credit totals enumerate every `superseded-*.json` so a missing archive number cannot hide receipts.
- Report missing allowlisted dependency executables as `dependency-missing:<probe>` in pinned
  routing; permission errors, harness execution and all pin verification remain fail-closed.
  Add E2E `--role` and repeatable JSON-or-string `--observation key=value`, binding both to
  workspace reuse. The runner retains caller PATH/runtime selectors; interior now uses trusted
  `IMG2_BLENDER_PYTHON` for `interior-bpy>=4.3`, never an unrelated Blender CLI. See `docs/E2E.md`.
- Add fail-closed provisioned runtime selector fallback without changing real environment
  precedence, selected-plugin installation preflight, and visible per-object route rejection
  reasons. Ordinary installation selects the four domain plugins, with Jev explicitly optional.
  Routing's explicit no-account authority is implemented as described above.
- Add offline Jev release-lock regeneration/checking from the harness plugin pin and exact Git
  object bytes. Regenerate the core lock for published Jev `4961464246734dbfbc0e4b8b60adbe9a9b8192e9`
  and enforce pin parity in tests when the harness lock is available.
- Document the E2E root `provision.json` schema and distinguish it from harness `setup`
  runtime receipts; missing/invalid route-runner records now name the path and recovery docs.
- Fix character dependency probe: `character-bpy>=` now accepts the single `" LTS"` suffix LTS bpy builds print (e.g. `4.5.15 LTS`), so the character plugin is no longer rejected as `dependency-missing:character-bpy>=4.3` and the router no longer falls back to the generic route. Every other version shape still fails closed.
- Fix routed character owner profile: `forge/route.py` now writes the plugin-declared domain id `animated-character` (was `character`), so a routed character child can pass the native terminal authority profile check. The pinned `domain.json` id and definition are now verified for the character provider like every other plugin; the in-repo `character` domain is no longer trusted for routing. A state file written with profile `character` fails closed (no bypass).

- Reject unsafe native state locks (symlinks, non-regular files, multiple links or the controller lock's device/inode) with `state-lock-unsafe`. Nonblocking acquisition retries for at most 10 seconds before `state-lock-timeout`; either refusal publishes nothing and releases the controller lock.
- Add an opt-in `native-character-v1` routed child: `OwnerProfile.workflow` is only a claim, and `RouteParent` creates the native checklist and `native-plan.json` solely when the host `AggregateAuthority.approve_native_character` (new, additive; default rejects) approves the exact workflow/profile/provider/subject/revision/crop, re-checked on resume and before any write. `forge/next.py --state` resolves such a child's pass only through the host `NativePolicy` callbacks with live authorization (never sculpt synchronization, budgets preserved); completion still needs journal-verified lifecycle receipts and independent terminal verification. No production authority ships here, and sculpt children are unchanged.
- Harden the native child path: native-ness is cross-checked against the parent descriptor, plan artifact and native rows so a deleted or altered `routeChild.workflow` fails closed; `--excluded-root` and the policy module are canonicalised before comparison; the policy pin and run are verified before any journal write; native completion re-reads the authorised plan and state under the lease before publishing and requires every setup row `done`.
- Close the remaining native-character review findings: native-ness is read only from the explicit `workflow` claim in the child and the parent descriptor, never from the `native-plan.json` file name or checklist ids, so a standalone sculpt spec with that name behaves exactly as before; a skipped `repair-decision` completes a native child only when its evidence resolves to a journal-verified, passing `quality-review` receipt; native pass publication now runs inside an exclusive `fcntl.flock` critical section beside the state (read, verify, authorize, write, rename), re-reads state under the lock, and aborts without publishing if the plan or state drifted. Where `flock` is unavailable only the pre-rename drift check remains. A writer who erases every native claim in both child and parent state is still not detected (review P1-1, owner design decision; recorded as an expected-failure test).
- Routing questions v3 separate typed object localization from route selection, expose the full current inventory, and keep valid absence as reconciliation data. File-backed second-proposal inputs are pinned into routing identity and proof verification; all existing routing and crop gates remain unchanged.
- Child completion accepts a skipped repair only after journal-backed lifecycle verification proves passing quality; every other required native, final and rig gate remains mandatory.
- Record the isolated 44-case routing-v3 repair regression: derived-owner accuracy 26/50 and human Box recall 46/60, below both promotion floors. The campaign charged 334,113 ledger tokens across 129 completed durable attempts; 44 consents were revoked. No threshold calibration, fresh held-out quality, native delivery or release qualification is inferred.

- Composition gate checks now re-hash the current scene module and recorded input files before assessing supplied measurements. These checks do not authenticate the manifest or measurement producers.
- Composition distinguishes group-scoped `capability-unavailable` from run-wide Jev outages when validating fallback placements.
- Invalid composition artifacts return structured JSON refusals instead of uncaught exceptions.
- Parent `forge/next.py --state` now prints a runnable command to inspect the first pending routed child from its own workspace.
- Repeated routed instances share their leader's child; completion requires the leader artifact to name the exact group and owner route.
- Routed parent status reports never load or synchronize an unrelated sculpt spec.
- Composition resolves artifact file paths relative to each child manifest, matching child terminal validation.
- Add an offline compose-request command joining parent child descriptors to supplied placement evidence; it does not authenticate producers or approve delivery.

- Document the routed four-group decision lifecycle in `grimoire/intake/routing.md` and add one mandatory decision-lifecycle entry to `SKILL.md`. The page covers the four decision groups and their typed edges (routing, build strategy, quality review, repair); candidate enumeration and eligibility; per-object children, revisions and the parent checklist; login, four-purpose consent and the single shared token budget; the host-model fallback and its proven-outage rule; the explicit-2D rule; terminal artifact ownership (`ownerRoute`, `ownedObjectIds`, `excludeComponents`); and the reason codes a caller can observe.
- Routing is advisory and base-owned. A provider answer (Jev or a host-approved model fallback) can only choose among candidates the base already admitted and never grants acceptance. Pixi2D is reached only by an explicit 2D request (`--expected-output 2d`); a 3D request is never downgraded to it.
- Add routed-child `forge/decision.py` boundaries and `forge/terminal.py prepare|consult`, with separately pinned host policy, immutable candidate receipts and verified completion through `route.py --complete-child`. Reconcile routing guidance with conditional native/Pixi/CS2 authorities, actual placement/measurement producers and the explicitly selected OMP adapter; landed commands and narrow runtime observations do not establish integrated terminal, held-out-corpus or release qualification.
- Add an optional host model fallback through paired `--fallback-command PATH` and `--fallback-sha256 HEX`. The host-named program is re-verified before/after use and is consulted only after journalled Jev unavailability/request failure or an authenticated explicit refusal—never a valid Jev answer. Image-capable fallback receives projected JSON plus only bound PNG/JPEG copies through a private pinned manifest and requires fresh exact program-digest approval; declining Jev alone enrolls no other program. File pins cover only the named program, not its interpreter/imports, and this is not a sandbox.
- Close semantic repair around journal-authenticated before/after quality, exact host-admitted physical capture configuration and frozen improvement/regression criteria; journal deterministic hard-gate blocks without fabricating visual review. Only repair starts count against correction ceilings, and terminal quality must still pass. CS2 terminal approval now also pins the complete host-reviewed browser bundle, not just its executable.
- Expose post-repair `quality` operation `trial` only for a journal-begun successor; repair finish
  consumes its stored review without prematurely advancing canonical quality or the incumbent.
  Native setup-scoped workflows preserve their pass sentinel while the actual native resolver
  still validates the requested pass. Fallback deadlines cover preflight and supervised descendants.
- Allow a complete host-approved harness pin bundle for decision-only routing; partial bundles
  still refuse before journal creation, and no child is created without `--create-children`.
- Describe the routed plugins (`interior`, `character`, `cs2`, `pixi2d`, `jev`) in the README and `docs/PLUGINS.md`: what each adds, its output kind and the advisory boundary.
- Qualification remains limited: no real-image held-out quality, general Blender export parity, live Jev delivery or end-to-end scene/release acceptance is claimed. Narrow observed character parity, reviewed Pixi replay and nonprivate OMP transport results are distinguished from per-child semantic/terminal gates and independent scene acceptance in `grimoire/intake/routing.md`.
- Trim `SKILL.md` below its word budget by condensing the `Left and right` and `Hair` sections, which restate `grimoire/scripts.md` and `docs/HAIR_PIPELINE.md`, and by replacing the long routing development note with one pointer to `grimoire/intake/routing.md`. The routed-child rules (login, consent, explicit 2D, `--create-children`, `--complete-child`, progress-not-delivery) now live in that page.
- Routed interior children now use the native interior workflow and an explicit component-exclusion step instead of the generic sculpt checklist. Native evidence and terminal acceptance remain independently gated.
- Routed interior scene children receive sorted `routeChild.excludedObjectIds` from the authenticated aggregate. Each excluded object ID must also be its intake component identity and Blender component tag; no label mapping is inferred. Completion independently rederives the list and rejects missing, malformed or stale admitted intake/spec exclusions before terminal verification. Multiple interior containers are refused; other child profiles and independent native/visual authority gates are unchanged.
- Validate each interior artifact's owner route and owned object IDs against its verified child descriptor before terminal review.
- Add a `--complete-child` entry point that revalidates the saved route and terminal gates without rerouting or a new model call.

**The Character Split — planned.** The base `character` domain joins
`plugin-character`, so the base names no domain and the v2.0 plugin split closes.

- The in-repo `character` domain is removed; `plugin-character` (already serving
  `animated-character`) carries the full character workflow — anatomy, hair, materials, Stage R
  rig and animation.
- The seam is hardened: pass-id enforcement at the validation site, the inbound base-to-plugin
  import is broken, and the contract gains a clause forbidding the base from importing plugin
  code.
- Acceptance rule: the character build keeps emitting the same Three.js output for the same
  input across the move. The partition of every character/rig-named line as base mechanism or
  domain content is written down *before* any file moves.

### Added — Jev decision foundation (internal)

- Add a standard-library shared controller for routing, build strategy, quality review and repair:
  evidence/revision-bound decisions, explicit login suspension and unavailable-provider fallback,
  durable leases/journals, token reservations and single-successor trial recovery.
- Add deterministic supplied-report quality/regression checks and an offline benchmark CLI that
  keeps missing evidence unevaluated and never qualifies real-image fidelity from protocol fixtures.
- Add independently versioned scene checks for bound supplied measurements, including object
  coverage, contact, scale, interpenetration, silhouette and interior difference. These do not
  produce measurements or independently authorise delivery.
- These are internal foundation APIs. Automatic profile selection, plugin adapters, pass hooks,
  scene composition and live Jev qualification are not implied by these modules or their tests.

## [2.6.1] — 2026-12-29

### Added

- [Wind effects](docs/vfx/wind.md) for the optional [weapon VFX library](docs/weapon-vfx.md): flying wind
  blades, a tornado and a sweeping gust, with petals or leaves, dust and stones. The library now has 13
  effects and 7 ready-made ultimates.
- Gale Dance, a new preset on a simple folding fan: three cuts, a tornado, a short pause, then a gust across
  the arena. It is in the weapon demo next to the six hammer presets.
- The demo shows when its effects are ready. Playing or seeking early only delays the preparation, which
  continues when the player is at rest.
- A preset can list a weapon trail in a cue's `optional` field, so it is left out when the page has no blade
  sampler. That field is now reserved for this list.

### Changed

- A custom effect module can ask for the particles and debris that are still free with `budgeted: true`. Such
  a module fills and returns a borrowed stats object. Modules and presets made for 2.6.0 keep working,
  unless they already use the newly reserved fields `optional` or `budgeted`.
- Set the core version to `2.6.1` in the skill, README badge and new routing records.

### Known limits

- Some older transparent effects (lightning, weapon trails, energy, fire and destruction) can blend slightly
  differently after a different first frame. The demo's preparation does not count as one. Wind does not do this.
- Pressing Play before the demo says "Effects ready" works, but the first run can stutter.
- Not measured on a physical phone or in Safari. The budgets are resource limits, not frame rates.
- The limit of 2.6.0 still holds: with three or more overlapping fires on one anchor in a custom preset, a
  returning fire can light the floor twice for about half a second. The bundled presets do not do this.

## [2.6.0] — 2026-12-29

### Added

- The optional [weapon VFX library](docs/weapon-vfx.md): twelve independent effects, six authored
  presets, shared mobile-to-cinematic budgets, exact seek/replay, and gesture-enabled sound.
- A procedural warhammer viewer with touch orbit, reduced camera motion, quality selection and
  playback controls. The offline [VFX director](docs/vfx-director.md) briefs sockets, validates cue
  plans and requires capture-bound desktop/mobile review before retaining a revision.

### Changed

- Test and draw the runtime and its examples with Three.js 0.188.0. The VFX library was also drawn
  on r160, r164, r165, r170 and r186. The character route stays on 0.186.1.
- Set the core version to `2.6.0` in the skill, README badge and new routing records.

### Known limits

- With three or more overlapping fires on one anchor in a custom preset, a returning fire can light
  the floor twice for about half a second. The bundled presets do not do this.
- Not tested on a physical phone or in Safari. The budgets are resource limits, not frame rates.

## [2.5.1] — 2026-12-28

### Added

- Opt-in [Three.js action runtime](docs/action-runtime.md): count ordinary visible mesh triangle
  submissions, cache one capped procedural LOD with hysteresis and exact near geometry, and
  synchronize pooled socket-following rings with explicitly enabled Web Audio transients or
  caller-owned buffers. Includes a runnable example and WebGL/OfflineAudioContext checks. No
  changes to generated defaults, offline budgets, or Forge gates.
- A copyable [weapon ultimate prompt](README.md#create-a-weapon-with-an-epic-ultimate) in the README.

### Changed

- Set the core version to `2.5.1` in the skill, README badge and new routing records.

## npm CLI 0.3.0 — 2026-12-19

- The npm tarball now also ships the browser mesh exporters
  (`runtime/scripts/export_mesh_geometry.mjs`, `export_mesh_buffers.mjs` and their shared
  `mesh_export.mjs`), as `package.json` has listed since #205. 0.2.0 shipped `bin/img2threejs.mjs`
  only. The installer itself is unchanged and still installs the latest GitHub Release.
- Add a daily `download-stats` workflow that records npm downloads, git clones and views, release
  asset downloads, stars and forks on the `download-stats` branch, so all-time totals outlive
  GitHub's 14-day traffic window. README badges read its totals.

## [2.0.1] — 2026-11-05

Ships the `SKILL.md` guidance that landed on `main` after v2.0.0, so that `npx img2threejs install`
(which now follows the latest GitHub release, #186) gives existing users a skill that can route to
plugins. `forge/` and `grimoire/` are unchanged since v2.0.0.

- Profile preflight: pick a profile from what the image shows, list available profiles, and never
  fall back to `generic` silently; give the user the plugin install commands and wait.
- Document the `img2` harness: install, diagnose, and resolve plugins.
- Release notes are generated from v2.0.0 (`previous-governed-tag`), not v1.4.3.

## npm CLI 0.2.0 — 2026-11-05

- `docs/INSTALL.md` §4 is now "Update an existing install": a one-line prompt the user pastes, and
  a procedure for the agent that maps each `doctor` state (managed, dangling link, own clone,
  copied folder) and each exit code to one action, and stops instead of moving anything itself.
- Without `--ref`, `install` and `update` resolve the latest GitHub Release
  (`/releases/latest` redirect) instead of a pinned `v2.0.0`. A tag counts only once the
  governed release workflow has published its Release; prerelease, SHA and branch targets
  from the redirect are refused (exit 1). `--ref` behaves as before.
- `update` reports `already up to date` when the host already links the resolved commit.
- A beta install ahead of the latest stable release is left alone (exit 0) instead of
  failing with "refusing downgrade". Plain `install` without `--ref` no longer downgrades
  a beta install either (0.1.1 silently replaced it with the pinned stable).
- Known limit: Node's `fetch` ignores `HTTPS_PROXY`, so behind a proxy the latest-release
  lookup fails (exit 1); pass `--ref <tag>`, which only uses Git.
- A dangling host link is replaced and reported. An unmanaged link to an `img2threejs`
  checkout now names `git -C <path> pull --ff-only` or moving the link as the way forward.
- `version` reports `default skill ref: latest GitHub release`; `--dry-run` stays offline.
- Help notes that Windows is not supported yet.

## npm CLI 0.1.1 — 2026-10-07

- Add tag-driven trusted publishing for independent `cli-vX.Y.Z` CLI releases.
- Publish the tested installer tarball from GitHub Actions without a stored npm write
  token; keep skill `vX.Y.Z` releases and the default skill `v2.0.0` independent.
- Document npx/global npm installation and the npm trusted publisher configuration.

## npm CLI 0.1.0 — 2026-10-07

Published [`img2threejs@0.1.0`](https://www.npmjs.com/package/img2threejs) to the public
npm registry with the `latest` tag. CLI versions are independent of skill releases;
the default installed skill remains `v2.0.0`.

- Install the base skill directly from a pinned GitHub tag or commit instead of invoking
  the unpublished `img2` npm package and its plugin-only `add` command.
- Honor `--host` for Hermes, Claude Code, Codex, and OpenCode; share one managed checkout
  per commit and preserve manual installs, unrelated symlinks, and locally edited releases.
- Make `--dry-run` offline and side-effect-free, and enforce skill-version downgrade
  rejection in `update`, including SHA refs and prerelease precedence.
- Replace source-text self-tests with isolated real-Git installation/update regressions;
  exclude the test runner from the published tarball and validate the CLI in CI.

## [2.0.0] — 2026-09-05

**The Plugin Update.** The plugin ecosystem — domain registry, img2 harness, plugin-served
domains — ships as its own major, pulled forward from the original Procedural World bundle.

### Changed — BREAKING

- **`cs2` is served by the installed `plugin-cs2`** (`img2 add img2threejs/plugin-cs2`, requires
  harness >= 0.2.1). The in-repo domain module is removed; without the plugin the profile fails loud
  naming what is available, and an in-flight workspace is refused while the provider is absent,
  resuming unchanged on reinstall. Domain coherence is still enforced by the base's
  `validate_cs2_contract`; the plugin ships its own blocking `cs2-review` gate.

- **`animated-character` is served by the installed plugin-character** (`img2 add
  img2threejs/plugin-character`, requires harness >= 0.2.3). The in-repo domain module is removed;
  without the plugin the profile fails loud naming what is available, and an in-flight workspace is
  refused while the provider is absent, resuming unchanged on reinstall. Persisted checklists do NOT
  migrate: a workspace initialized before the switch keeps base `forge/stage5_rig/...` commands and
  runs the base library copies -- re-init to adopt the plugin's steps. Gate participation is now
  rig-aware: a domain declaring `rigSteps` is not due until its rig track begins, so the plugin-gates
  sweep no longer fires a rig gate one phase early. `state.py` degrades to generic-only profile
  choices when the registry itself is broken instead of dying for every profile.

- **A domain is no longer inferred from the target's name.** `detect_cs2_intent` and its 17-keyword
  table (including bare `"fade"` and `"karambit"`) are removed, so a target called
  `"AK-47 | Redline"` or `"Karambit Doppler"` no longer identifies itself as CS2 — it resolves to the
  generic `core_3d` evidence collection like any other object. Declare the domain instead; `--cs2`
  and `--profile cs2` are unchanged. Name similarity is not a legitimate resolution input
  (`PLUGIN_CONTRACT.md` §13), and the old heuristic silently applied CS2's quality floors and
  evidence collection to anything whose name happened to contain one of those words.
- The local-spec-search collection now defaults to `core_3d` rather than `cs2`. That step runs on
  every profile, so every generic run was previously searching a domain corpus by default.
- `objectClass.cs2: true` is replaced by `objectClass.domain: "<id>"`. Specs authored before this
  change carry the old field.
- `weapon-v1.4` no longer requires a CS2 marker to pass strict validation. It is the weapon *shape*
  template, keyed by classified kind, and CS2 is a finish/material domain riding the generic
  hard-surface path — so requiring the marker meant a plain sword could pass only by being labelled a
  CS2 skin. Domain coherence is still enforced by `validate_cs2_contract`.

### Added

- `forge/_shared/domains/` — a domain registry. Each module declares one `DOMAIN` mapping
  contributing checklist steps, a splice anchor, and an evidence collection; registration is by
  presence, so the base pipeline holds no list of domain names. `--profile` choices derive from it,
  and an unregistered profile fails loud naming what is available instead of quietly running as
  generic. `workflow_state.py` and `forge/state.py` now contain no domain name at all.

**Theme: rigging may only ADD.** The 1.5.2 modules existed and nothing ever ran them; animation
broke meshes because no step in the workflow forbade it and no gate could tell a rigged mesh from a
damaged one. This closes the loop between the gates and the pipeline that is supposed to enforce them.

### Added (rigging and animation workflow, merged from main)

- **`animated-character` workflow profile** (now `forge/_shared/domains/animated_character.py` --
  ported from the hardcoded `RIG_STEPS` into the domain registry when this branch merged v1.5.2;
  the registry gained a `rigSteps` key, appended after the FINAL steps). Nine Stage R steps join the checklist: read the contract, read the rig from the
  GLB, repair the mesh, freeze it, validate the payload, bind, verify parity, measure the clips, run
  the gates. Every `forge/stage5_rig/` module was callable before this and nothing in the workflow
  ever told anyone to call one — `next.py` walks the checklist, so a gate absent from the checklist
  never runs, and a gate that never runs reports a clean verdict forever.
- The Stage R order is enforced by `forge/tests/test_rig_workflow_steps.py`, not by convention.
  Repair precedes the freeze; the freeze precedes every rig step; parity is verified after the bind.
  Moving the freeze later would let a bind rewrite vertices and then certify the rewritten buffer,
  so the manifest would attest to the damage instead of catching it.
- **`forge/stage5_rig/mesh_parity.py`** — freeze the geometry, then prove it survived. Hashes are
  taken over packed bytes rather than JSON text, so a formatter changing its mind is not a reported
  change while a changed number cannot be formatted into a collision. `position`, `normal`, `uv` and
  `index` are frozen; `skinIndex` and `skinWeight` are deliberately not, because adding them is the
  entire legal purpose of rigging — freezing them would fail every successful rig and the gate would
  be switched off within a day. A single nudged float is caught and located to the mesh, the
  attribute, the element and both values.
- **`forge/stage5_rig/glb_rig_reference.py`** — read the skeleton, the skin's joint ordering, the
  inverse bind matrices and the clips FROM the GLB, and sample its own animation channels into the
  payload `clip_features` consumes. Joint correspondence to a procedural skeleton is matched by
  measured position, never by name, and reports `usable: false` when any joint on either side is
  unmatched. A GLB's channels target its node indices and its `skinIndex` values address its joint
  array; fed to a procedurally authored skeleton they index a different rig entirely.
- **`runtime/scripts/export_mesh_buffers.mjs`** — raw geometry buffers, no `matrixWorld`.
  `export_mesh_geometry.mjs` emits world space, which is correct for self-intersection and wrong for
  parity in both directions: posing changes `matrixWorld` without touching a byte of the buffer, and
  a real buffer edit cancelled by a compensating transform would read as unchanged.
- **`docs/GLB_ANIMATED_CHARACTER_PROMPT.md`** — one copy-paste prompt carrying a subject from a GLB
  to a rigged, animated, gate-cleared character in a single pass.

### Fixed

- `forge/stage5_rig/emit_rig.py` constructed `THREE.Skeleton` before `updateMatrixWorld`, so
  `calculateInverses()` captured identity matrices, the rest pose never cancelled, and every vertex
  sat displaced by its bone's offset. That failure compiles, binds, reports `bound: true` and
  renders a corpse. The main factory emitter already ordered this correctly; only the Milestone-0
  emitter did not.
- `forge/stage3_build/generate_threejs_factory.py` now refuses to bake a geometry twice.
  `applyMatrix4` mutates in place and is not idempotent, so a second pass applies the world matrix
  squared and scatters the parts. It throws rather than skipping, because a silent skip would leave
  a mesh in the wrong space and resurface later as a subtler misplacement.

### Changed

- `docs/pipelines/character-rigging-animation-1.5.2.md` §R0.1 carried a claim that did not
  reproduce. It cited the Lee Sin rig for "clips target technical nodes that are not joints";
  re-measured on that asset, **all 1,353 channels across all 11 clips target deform joints and zero
  target technical nodes.** The rule stands — it is what keeps the skin's index space intact — but
  it is now stated as the risk it guards against rather than as an observation, and
  `deformVsTechnical` reports the real count per asset.

### Known limits at this release

- The base skill still names the `character` domain (`forge/_shared/domains/character.py`).
  Full extraction — anatomy, hair, materials — lands in v2.1 and closes the v2.0 split.

## [1.5.2] — 2026-08-25

**Theme: a clip that exists is not a clip that plays.** Rigging failures in 1.5.1 were not "the
animation looks slightly wrong" — they were total and silent: eleven clips held actions, the mixer
held state, buttons dispatched, nothing moved. Two separate bugs each produced a plausible scene
with zero motion, and neither was visible in code review. This release turns the pipeline distilled
from that build into executable modules and gates.

### Added

**The animation pipeline — `forge/stage5_rig/`**
- `clip_features.py`: the §1 measurement vocabulary (duration, travel, rise, speed, handRange,
  footRange, headRise, scaleDelta, poseReturn) sampled at N = 25, the §2 classifier, §3 naming with
  the `inferred` honesty flag, and the §4 loop rule. `scaleDelta` is a tripwire, not a descriptor:
  a non-zero value means the source rig scales joints, which changes what R2 may legally do to skin
  weights, and it is surfaced before anything else proceeds.
- **The loop rule is corrected, and the old one is pinned as a regression test.** 1.5.1 used "a clip
  that neither travels nor rises can repeat seamlessly", which contradicted its own data —
  `idle-gesture` travels 0.121H, six times the idle threshold, and is correctly loopable. Loop is
  now `poseReturn ≤ 0.5°` **and** `‖hip(T) − hip(0)‖ ≤ 0.01H`. A host that cannot measure
  `poseReturn` gets `loop = None`, never a defaulted `false` — "measured, does not loop" and
  "nobody looked" are different answers.
- `skin_conditioning.py`: proximity weight blending for characters built from overlapping parts.
  Dense accumulation before mixing, buffered writes so the result is order-independent, a uniform
  grid hash at one cell per radius (≤ 27 buckets per query), and interior vertices left
  bit-identical. Coincidence-welding is kept as an executed negative result: it closes one crack and
  leaves 28 frames cracked, because adjacent parts overlap rather than share a rim.
- The R2 trade is stated wherever it runs rather than buried: blending closes holes (974 px in 30
  blobs → 287 px in 15) and makes creases ~16% worse (31,316 px → 36,470 px). A hole shows the
  background, a crease shows skin. A later stage must not "fix" the crease count by disabling it.
- `action_design.py`: §R4 target bands, topology-driven chain resolution (arms, legs and spine
  resolved without reading a single joint name), the medial/lateral gate that catches a mirrored
  rig, gait as a phase machine with real stance/swing intervals, and `foot_slide` — the gate that
  catches a gait reading as "floaty" or "skating" while being hard to name by eye.
- `rig_gates.py`: the G1–G10 runner. **A gate whose input is absent reports `unevaluated`, never a
  pass**, and any unevaluated gate makes the whole report not-ok.
- `emit_animation_runtime.py`: emits the R1/R5 runtime as TypeScript — identity bind in attached
  mode, display offset from mesh bounds alone, `refreshTickers()` for lazily-built characters, the
  explode-offset order around the tick loop, and the controller contract. A clip whose loop was
  never measured emits `LoopOnce` with a comment saying so, never a silent `LoopRepeat`.
- `docs/pipelines/character-rigging-animation-1.5.2.md` (the derivation and the failure log),
  `forge/stage5_rig/CONTRACT_1.5.2.md` (module map and payload shape) and
  `grimoire/readiness/animation_contract.md` (the routing file read at Stage R).

### Fixed

- **§R4's limb bands were unsatisfiable as written, and the implementation proved it.** §1 defines
  `handRange`/`footRange` as world-space ranges; under that definition a forward-travelling gait
  gives `footRange ≈ travel` and `handRange ≈ travel + swing`, so no speed lands in the stated
  `0.15H–0.25H` / `≈ travel/2` bands. The limb bands are hip-relative and now say so; the global
  features stay world-space, the only frame the §2 classifier is meaningful in.
- `footRange ≈ travel / 2` compared two different quantities: `travel / 2` is the step length
  between alternating footfalls, `footRange` is a positional range. The `≈` is read as ±30%.

## [1.5.1] — 2026-08-22

### Added

- Add code-only skin and cloth material profiles with validation for engine clamps, folded
  uniforms, and sheen configuration.
- Label multipart GLB nodes from measured bounds while keeping semantic assignments explicitly
  provisional until render confirmation.
- Add executed-geometry gates for flat-colour vertex regions and swept-arc bend, span, and taper,
  plus required semantic-region declarations in render-profile v2.

### Fixed

- Deduplicate `SKILL.md` into one continuous reconstruction loop so every host loads one canonical
  sequence of gates.
- Bound all three axes in the SDF quad pass, preventing out-of-range and aliased cell reads at the
  sampling-grid boundary.

## [1.5.0] — 2026-08-12

**Theme: The Character Update.** A character stops being a stylized approximation. A skeleton is
derived from the component tree and bound to real `SkinnedMesh` geometry, hair gets its own
subsystem spanning all five stages, and left/right becomes an importable constant instead of a
comment. Every gate added here traces to a regression that was measured, not imagined.

This release supersedes the unreleased `1.4.4-beta.1`/`1.4.4-beta.2` line and the `v1.5-beta` tags.
`1.4.4` was never published as a stable version.

### Added

**Animation-ready rigs — new `forge/stage5_rig/`**
- Derive a validated `RigSpec` from the component tree rather than authoring a skeleton beside it,
  so the bones cannot drift from the geometry they drive. A generated humanoid is 61 components and
  49 bones (pelvis, 3 spine, 2 clavicle, 8 arm, 6 leg, head, neck, 30 digit phalanges).
- Emit the bone hierarchy parents-first, one shared `THREE.Skeleton`, exactly one vertex-weight
  helper, and bind every skinned component as a `THREE.SkinnedMesh`. `root.userData.rig` reports
  `bound` honestly rather than asserting it. Enforced: `|Σw − 1| < 1e-5`, every `skinIndex` in
  range, no zero-weight-sum vertex, bone lookup through a `Map`.
- `root.updateMatrixWorld(true)` before constructing the `Skeleton`, because `calculateInverses()`
  reads each bone's current world matrix and those inverses are what cancel the rest pose. Built in
  the wrong order it captures identity matrices and every vertex is displaced by its bone's offset
  at rest — measured, not assumed.
- Add `forge/stage5_rig/geodesic_skinning.py`: weights from distance measured *through the solid*
  on a voxel grid with 26-connectivity and true step lengths, so falloff does not bias along grid
  axes. A vertex no bone can reach is reported, never quietly pinned to the nearest bone in space.
- Add `forge/stage5_rig/validate_rig_payload.py`, which proves structural payload integrity only.
  Pose stress, dynamic bounds and visual likeness remain separate gates, and this is stated rather
  than implied.
- Add canonical humanoid proportions (`forge/stage2_spec/humanoid_proportions.py`) and reachable
  character sub-routes.

**Hair — a subsystem spanning all five stages**
- Replace the single `ellipsoid` that was the entirety of hair generation. Full contract, every
  measurement behind it, and every stated non-goal: `docs/HAIR_PIPELINE.md`.
- Add `forge/_shared/scalp_field.py`: signed distance to a skull built as a stack of ellipse rings,
  derived from the head component rather than authored twice. The sign is exact; the magnitude is a
  first-order estimate that errs toward pushing further, which is the safe direction.
- Add `forge/stage1_intake/extract_hair_evidence.py`, which finally writes the
  `faceLandmarks.hairline` slot that has existed unfilled since v1.2, and measures banded coverage,
  highlight-band position and root-to-tip luminance delta. Views never seen are reported as
  `notObserved` instead of authored as if measured.
- Add `forge/stage2_spec/hair_profile.py`: the hairstyle schema and its validation. Roots bind to
  the scalp as `(u, v)`; an absolute root position is a hard error, which makes the recorded
  "mass slides off the skull" failure structurally impossible rather than a matter of care.
- Add `standProud` as a component property, enforced by an emitted per-vertex clearance march
  (`applyStandProud`). This generalises `hug` out of the hand-written showcase demo and into the
  skill. `maxPush` is required, not optional: an uncapped march walks inner vertices through the
  target and out the far side.
- Add `forge/stage4_review/scalp_exposure.py`, a HARD gate that finds bald patches geometrically
  before anything is rendered. Silhouette IoU is blind to them (only ~11% of figure cells lie on the
  outline) and interior difference cannot separate them from a colour shift. It counts only hair
  *outside* the skull — a nearest-neighbour test passes the failing build, because those vertices
  were still nearby, merely sunk below the surface.
- Add `forge/stage4_review/hair_gate.py`, separating hard failures (a bald patch, always wrong) from
  soft signals (a coverage shortfall, often the right compromise) so the two stop being answered the
  same way. A shortfall never authorises widening the masses on its own.
- Add a `hair.human.code-only` material profile requiring no maps, and a `rootTipGradient` vertex
  colour ramp that runs along the mass's own axis rather than world Y.

**Left and right**
- Add `forge/_shared/chirality.py`. `CHARACTER_LEFT_SIGN` is derived, not chosen: with `forward: +Z`,
  Y up and a right-handed frame, the character's own left is `+X`. It is a constant because a comment
  cannot be imported and two checkouts had already diverged on it.
- `validate_chirality` is a hard spec-time gate naming the actual relation between a pair
  (`rotation` / `translation` / `unrelated`) instead of reporting "mismatch". A pair built by negating
  x *and* z is a 180° rotation, and rotation preserves handedness, so both limbs come out the same
  hand. Fixing that moved the humanoid's hand region 46% closer to the reference in front.
- `chirality.medial_lateral_bias` catches what a pair test structurally cannot: a pair that is wrong
  the *same* way on both sides is still a perfect mirror of itself. Threshold `0.025` is calibrated
  against measured reference feet (`+0.0403`, `+0.0579`) — the first guess of `0.05` would have made
  the gate blind to the defect it was written for.

**Review gates**
- Add `forge/stage4_review/interior_difference.py`: appearance difference *inside* the silhouette,
  banded by height, and required per visual pass. Silhouette IoU reads ~11% of figure cells, so a
  finished face and the same model with its face deleted both scored `0.8803`, and adding an entire
  mouth moved it `-0.0002` — in the wrong direction. An outline metric must not be the signal a
  correction loop optimises for interior work.
- Add the Divine Eye fitting loop (`forge/stage4_review/fit_params.py`), connecting deterministic
  parameter-to-render callbacks to bounded, gate-aware optimisation with explicit provenance.
- Add per-feature correction, self-intersection, turntable, attachment-anchor, joint-loop,
  pairwise-penetration and geometry-integrity gates.
- Add the Python ↔ Three.js render bridge and render profile v2, with capture-readback validation.
- Add `forge/stage4_review/compare_region_passes.py`, which blocks per-region claims that paired
  browser diagnostic passes do not support.

**Material pipeline**
- Add region crop admission, PBR extraction and registry resolution
  (`material_region_analysis.py`, `forge/materials/reference.py`), the spec hand-off
  (`apply_material_analysis.py`), the deterministic camera/crop/microscope plan (`material_views.py`),
  the per-region comparator, bounded material feedback, cross-pass compatibility, and a blocking
  `material_gate.py`. The registry never decides from colour alone; an ambiguous or low-confidence
  region stays `probe`/`request-input`.

**Build**
- Add the `tapered-sweep` primitive: `rx`/`rz` vary per station and framing uses parallel transport,
  because `extrudePath`'s Frenet frames flip 180° at an inflection. Nothing that came to a point
  could be built before, so hair locks, horns and tails were assembled from constant-radius pieces
  that read as noodles. The validator warns when stations do not actually taper.
- Add SDF primitives and subdivision surfaces capped to tessellation tiers, UV unwrap, visual-hull
  carving, morph targets and quadric decimation.

**Intake**
- Add the camera-fitting solver, `probe_glb.py` (provenance, bounds, scene inventory and a
  conservative semantic-readiness assessment), and semantic decomposition.
- Add optional isolated SAM2 / MediaPipe / Depth Anything V2 evidence adapters
  (`run_vision_adapter.py`). They never approve a pass and never supply geometry.
- Add a pure-stdlib baseline JPEG decoder with an explicit fallback for unsupported
  progressive/12-bit/CMYK modes, removing the macOS-only `sips` dependency for common inputs.

**Workflow**
- Add a repository-local mandatory workflow checklist, resume gate, and evidence-backed step
  tracking under `.img2threejs/state.json`, with `generic`, `character` and `cs2` profiles inserting
  their required intake gates in order.
- Add per-pass and total correction ceilings derived from `reviewHistory`; `forge/next.py` hard-stops
  when either limit is reached.
- Add fail-closed pipeline routing (`forge/_shared/pipeline_routing.py`): below a confidence of
  `0.82` the track resolves to `request-input` rather than guessing between weapon and character.
- Add an executable CS2 review CLI and profile-specific CS2/character checklist gates.
- Add explicit suitability, projection-route, and material-evidence decisions to every profile.

### Changed
- Resolve the hair strategy question open since v1.2. `plane-card` is rejected for hair: it needs an
  alpha texture this skill cannot emit. The default representation tier is `shell`, not locks —
  measured on the reference GLB, hair surface roughness is 0.00338 against a torso control of
  0.00312, so its hair is a smooth shell with all strand detail in textures. `tube` and `box` are
  rejected for hair as well.
- Exclude `hair`, `detail`, `decal` and `panel` roles from geodesic skinning. The field measures
  distance through the solid, so on the test fixture a crown vertex takes 8.1% neck weight through
  the skull and shears against it under rotation. Rigid components are excluded from the returned
  weights, not merely noted beside them.
- Give the primitive list one owner. `generate_threejs_factory.py` kept its own copy of
  `VALID_PRIMITIVES`; a primitive present in one list and absent from the other did not error, it
  was silently rewritten to `box`.
- Keep progressive-disclosure references while making CS2 intake, deterministic review gates,
  self-correction, multi-angle review, part coverage, and action-ready validation explicit router
  requirements.
- Order each pass as build, render, Tier 1, multi-angle, deterministic pass check, profile review,
  AI review, and sync.
- Make regeneration action-aware so `refine-code` cannot overwrite the artifact it must repair,
  and reject spec paths that disagree with local state.
- Make the material aliases, CS2 vocabularies and spec-search examples English-only; the dataset
  vocabulary stays bilingual by design.
- Resolve the companion showcase through `IMG2THREEJS_SHOWCASE_ROOT` instead of an absolute path, and
  remove machine-specific paths from the shipped skill. Research distillations stay local.

### Fixed
- Let a `tapered-sweep` station collapse to a real point. A ring of radius zero still carried
  coincident vertices and zero-area triangles, so a sweep ended in a blunt cap the width of
  floating-point noise — and the taper warning would have passed it.
- Resolve the instanced-cluster base primitive through the shared subdivision helper, so emitted
  helpers and geometry calls cannot drift at that seam.
- Read the version front-matter key the release tooling actually writes.
- Score an empty IoU/edge union as `0`, not `1`, and treat inverted or tiny foreground masks as
  unusable evidence rather than a perfect match.

### Known limits at this release
Stated because a schema reads exactly like a working feature:
- There is no `hairProfile` → `componentTree` compiler. The schema is validated; a spec still authors
  its hair components directly.
- `scalp_exposure` measures spec-derived points while the clearance march displaces vertices at
  runtime, so the gate does not measure the geometry that ships. Moving the march into Python at
  build time is the largest improvement still available in that subsystem.
- Lock-tier hair parameters and every hair gate threshold are derived, not measured, and report
  themselves as such. No multipart GLB with separated hair geometry exists to calibrate against.
- `BoneSpec.ik` exists in the schema and nothing populates it. Pose-sweep gating is not implemented.
- Hair dynamics and strand-level hair are permanently out of scope: a single image carries no motion,
  and this pipeline emits no textures or alpha.

## [1.4.3] — 2026-07-30

The accepted current release line is `1.4.x`. GitHub Releases are the canonical changelog from
the governed `v1.4.3` tag onward.

### Changed
- Release publication now occurs only from an approved annotated version tag; merging a pull
  request never changes the version or creates a release.

## Invalid historical record: 1.5.0 — not released

The entry below was generated by the retired push-to-`main` release automation. It is retained as
historical context only and does not represent an accepted release or release-note baseline.

### Added
- add Python CI and automated releases
- update changelog and roadmap
- enhance skill and strict cs2 component render

### Fixed
- stabilize pHash brightness invariance
- align tests with review evidence gates
- sponsor donate link + weekly and all-language Trendshift badges (#42)
- use the logo mark for the README, at its real aspect ratio (#36)
- restore assets/logo.svg so the README logo stops 404-ing (#35)

## [1.4.1] — 2026-07-26

The hardening update for the CS2 reconstruction pipeline: explicit component coverage, a pistol
assembly contract, and review evidence that distinguishes real structure from a convincing texture.

### Added
- **Assembly coverage gate** — `stage4_review/check_part_coverage.py` verifies that every specified
  component is built, prevents multiple specified components from collapsing into one mesh, and
  reports unowned meshes and inventory details that never reached the spec.
- **Glock-18 adapter** — the CS2 route now supports a dedicated `pistol` / `glock-18` component tree
  with separate slide, frame, magazine, trigger-guard, control, barrel, and internal-mechanism
  contracts; it does not reuse the knife topology.
- **Structure-first guidance** — documented rules for named, explodable and selectable parts, plus
  correct layout scaling for exploded views in `SKILL.md` and
  `grimoire/build/geometry_patterns.md`.

### Changed
- **Strict review evidence** — the pipeline requires map-stripped blockout evidence, ordered pass
  credit, and thickness- and long-axis viewpoints before a visual pass can continue.
- **Geometry-integrity checks** — Tier 1 now surfaces open separate geometry, insufficient seams,
  constant blade grinds, and missing distal taper so projection cannot hide structural defects.

## [1.4.0] — 2026-07-25

**Theme: Weapon Pipeline.** Image-matched CS2 hard-surface reconstruction: evidence-backed identity,
projection-first finish matching, family-specific geometry, and gate-driven review.

### Added
- **CS2 intake and provenance contract** — reference admission, technical probing, identity routing,
  metadata lookup, VPK/texture discovery, and an atomic `cs2-intake.json` hand-off that preserves
  uncertainty instead of guessing.
- **CS2 knowledge base and local search** — bilingual BM25 search profiles, curated vocabulary and
  anatomy references, plus provenance-aware result handling for specification work.
- **Family-specific reconstruction** — knife adapters, supported subtype validation, component-tree
  contracts, projected-texture baking, and a strict-quality route for CS2 assets.
- **Evidence-backed CS2 review** — `cs2_review.py`, geometry-integrity measurements, fixed and orbit
  review views, family/finish/projection/critical-detail gates, and versioned review-scene metadata.
- **Reference preview and prompt assets** — a browser smoke-tested CS2 knife preview, reference
  fixture, and focused knife, pistol, and technical-analysis skill prompts.

### Changed
- **Projection-first finish workflow** — de-lit reference crops are the default path for matching
  skin patterns, decals, and painted surfaces; procedural finishes remain an explicitly disclosed
  fallback.
- **Divine Eye calibration** — scale and aspect signals are live, and the reconstruction rescue path
  now requires objectness, soft-fidelity, and proportion evidence rather than accepting an IoU-only
  result.

## [1.3.0] — 2026-07-22

The "quality & efficiency" line: a deterministic-first review harness (Divine Eye), stronger
input integrity, geometry-truth gates, and reference-grounded texture/material analysis.

### Added — Plan 1.3 (Phases 1–7)
- **Input integrity** — reference admission (`check_reference_admission.py`), intake-correctness
  cross-check (`check_intake_correctness.py`), property auto-binding, shared pHash.
- **Geometry truth** — curve-sweep (F.6), flatness gate (G.1), Blum lathe-profile derivation.
- **Divine Eye** — deterministic multi-signal ensemble (`divine_eye.py`): IoU/scale hard gates;
  proportion / symmetry-parity / pHash / SSIM / edge / blowout / flat / tonal-parity soft signals;
  self-uncertainty `probe` routing.
- **Multi-angle** — degenerate-view detection (`diagnose_render_multi_angle.py`) with reference-free
  self-consistency; auto-framing.
- **Eye judgment layers** — gated VLM gate (`vlm_gate.py`), per-feature verification (§3.8),
  bounded stop policy (§3.6), calibration harness (report-only + separation check).
- **Efficiency** — per-module codegen cache (§3.7 neighbor invalidation).
- **Presentation** — reference-conditional post-fx (DOF/bloom) strictly off the evaluation path.

### Added — session capability work (folded into 1.3)
- **Texture-finish analysis** — `stage1_intake/analyze_texture.py`: classifies finish
  (gem-metal / gemstone / painted-metal / worn-composite / brushed-steel / plastic) and writes
  doc-grounded MeshPhysicalMaterial scalars; `grimoire/build/threejs_texture_reference.md`.
- **Objectness (OSIM-lite)** — `stage4_review/objectness.py`: pure-stdlib HOG-like descriptor +
  cosine similarity; wired into Divine Eye as a soft signal + reconstruction-mode rescue.
- **`ground-blade` primitive** — lofted beveled cross-section (primary bevel + swedge/false edge)
  in the generator + validator whitelist.
- **Color-gate fix** — `diagnose_render.py` `color_is_gated(pass_id)` (color hard-fail only from
  the material pass onward, so clay blockouts don't false-fail).

### Added — reconstruction-fidelity upgrades (folded into 1.3)
- **Reference-grounded gradient stops** — `stage1_intake/extract_gradient_stops.py`: foreground-masked
  per-band median sampling extracts a material's true gradient from the reference (kills hand-guessed
  STOPS), names hue zones, and flags blue-leaning violet/blue stops (`B > R`) as `blue-collapse`
  (collapses to blue under tone-mapping) with a magenta-lean suggested correction.
- **`candy-coat` finish class** — `stage1_intake/analyze_texture.py`: an anodized/PVD/doppler
  dielectric-led recipe (metalness 0.35 / clearcoat 0.60 / envMapIntensity 0.70) so a saturated
  coloured coat keeps its hue instead of the environment stealing it; chrome-specular stays
  `gem-metal`, bright-clean stays `gemstone`. Plus a `paletteHueRisk` hue-survival annotation.
- **CIEDE2000 colour math** — `_shared/color_metrics.py`: sRGB→CIELAB + full ΔE00, verified against
  the canonical Sharma test pairs.
- **Colour-aware Divine Eye signals (report-only)** — `hue_zone_parity` (per-band CIEDE2000 along the
  axis; catches "purple rendered blue" that luma/structure signals miss) and `specular_wash`
  (saturation-decay + hue-drift-toward-cyan detector). Both ship report-only (no ensemble weight)
  until calibrated, so they never silently move a verdict.
- **InstancedMesh emission** — repetition systems now emit one `THREE.InstancedMesh` (single
  draw-call) instead of a per-instance `Mesh` clone loop; the `instanced-cluster` primitive resolves
  to its base geometry instead of failing.
- **`ground-blade` UV fix** — blade UVs now span the geometry's actual Y bounds instead of a
  hardcoded range, so an off-origin blade no longer clamps every face to the bright spine-rim row
  (the flat "one colour" / white-tip bug); the length gradient reads correctly.
- **Dep-free cutouts** — `extrude` supports `THREE.Shape.holes` + an `ovalLoop` helper (e.g. a
  wire-cutter oval hole) with no CSG dependency.

### Notes
- Pure Python 3.10+ stdlib in `forge/` (no pip installs). 20/20 forge test suites green.
- Grimoire lessons updated: shading realism (hue-survival under tone-mapping; reference beats prose),
  geometry patterns, self-correction.

## [1.2.0] - 2026-07-21

**Theme: Humanoid character generator.** Characters and hybrid subjects become
first-class citizens of the reconstruction pipeline, alongside a round of engine
and harness improvements to the underlying code generator.

### Added

- **Character / hybrid domain detection.** Assessment now recognizes character-like
  form language and routes the reconstruction through an anatomy-aware track instead
  of the hard-surface object path.
- **Humanoid component template.** A flattened humanoid template with measured
  head-unit proportions, facial landmark placement, and pose alignment is emitted
  from the assessment stage.
- **Proportion-lock build pass.** New gated pass that enforces anatomical proportion
  correctness before form/material work proceeds.
- **Feature-placement build pass.** New gated pass that places and validates facial
  and body landmarks against the reference.
- **Per-part character materials.** Skin, hair, cloth, and accessory materials
  integrate with the Track A detail machinery for stylized human figures with
  recognizable likeness.
- **Surface topology classification.** Parts are classified by surface topology to
  drive more accurate geometry choices.
- **Per-part color / RGBA recipes.** Explicit per-part color and RGBA material
  recipes for tighter reference matching.
- **Tier-1 diagnostics.** Diagnostic reporting layer for the generation harness.
- **Hash caching.** Content-hash caching to avoid redundant recompute across passes.
- **Real extrude / lathe / tube geometry.** Genuine extrude, lathe, and tube geometry
  generation replaces prior approximations.

### Changed

- Restructured the project layout ahead of the full harness rebuild, including
  stage-prefixed script names for clearer pipeline ordering.

### Docs

- Published a public ROADMAP (v1.0 → v1.5) and a token-cost document.
- README remake: 3D showcase, live-demo links, new logo, and animated GIF previews
  (shotgun, knife, war-hauler, Sony, Doraemon House, Crowned Loot Chest).
- Added LICENSE, CONTRIBUTING, and a community-outreach promotion playbook.
- Funding pointed to the VN donate page (MoMo / VietQR).

## [1.1.0] - 2026-07-15

**Theme: Detail-first analysis.**

### Added

- Required `detailInventory` artifact enumerating identity-defining micro-details
  (gloss zones, bevels, fasteners, engraved/painted linework, contours, stains, wear).
- Strict-quality gate that blocks code generation until every detail maps to a real
  component or material entry, preventing shallow specs from reaching the renderer.

## [1.0.0] - 2026-07-15

**Theme: Object pipeline.** Initial release.

### Added

- Staged sculpt pipeline: blockout → structure → form → material → lighting →
  interaction → optimization, with a visual gate on each pass.
- Image suitability validation and `ObjectSculptSpec` authoring (components + materials).
- Render-vs-reference review loop using side-by-side comparison sheets.
- Action-ready runtime hierarchy exposing pivots, sockets, and colliders.
- Token-efficient, code-only output (diffable TypeScript + JSON spec, no binaries).

[2.6.1]: https://github.com/img2threejs/img2threejs/compare/v2.6.0...v2.6.1
[2.6.0]: https://github.com/img2threejs/img2threejs/compare/v2.5.1...v2.6.0
[2.5.1]: https://github.com/img2threejs/img2threejs/compare/v2.5.0...v2.5.1
[1.5.1]: https://github.com/img2threejs/img2threejs/compare/v1.5.0...v1.5.1
[1.5.0]: https://github.com/img2threejs/img2threejs/compare/v1.4.3...v1.5.0
[1.4.1]: https://github.com/hoainho/img2threejs/compare/v1.4.0...4e9fbecae0e63b370581737c89991d4dca84c287
[1.4.0]: https://github.com/hoainho/img2threejs/releases/tag/v1.4.0
[1.3.0]: https://github.com/hoainho/img2threejs/releases/tag/v1.3
[1.2.0]: https://github.com/hoainho/img2threejs/releases/tag/v1.2.0
[1.1.0]: https://github.com/hoainho/img2threejs/releases/tag/v1.1.0
[1.0.0]: https://github.com/hoainho/img2threejs/releases/tag/v1.0.0
[1.4.3]: https://github.com/img2threejs/img2threejs/releases/tag/v1.4.3
