# Textured build path

img2threejs turns a reference image into a **textured, realistic 3D model (GLB)**. An image-to-3D
generator makes the mesh and baked PBR textures; Blender (bpy) inspects, normalizes and renders it;
the host model reviews the render against the reference. Jev is optional. The model is generated,
not code-built. Select the procedural pipeline with `--profile procedural-<domain>` or start
without a configured generator (including with `--domain D`).

Manual Vesper asset inspection/normalization/rendering observations motivate these tools; they do not
qualify automatic generation, routing, native child completion or the full self-correction loop.

## Requirements

| Need | Why | Without it |
|---|---|---|
| A Tripo MCP tool in the host (`mcp__tripo_make`), account and credits | generator, paid per generation | automatic profile selection starts procedural for the selected domain; `IMG2_TEXTURED_GENERATOR=off` forces that |
| A bpy runtime: `img2 provision`, or `IMG2_CHARACTER_BPY_PYTHON` / `IMG2_BLENDER_PYTHON` | inspect, normalize, render, sheet | the tool exits 2 naming both variables; nothing is installed |
| User attestation for the named host model | likeness scores, defect checks, candidate pick | local preparation is possible, but host review and delivery need live authority; no Jev account or plugin is required |

Presence of a Tripo MCP server is detected from host configuration (`~/.omp/agent/mcp.json`,
`~/.claude.json`, `~/.codex/config.toml`, ...) or `IMG2_TEXTURED_GENERATOR`. It is not proof of an
account or credits.

## Checklist rows (profile `textured`)

`reference-admission` → `generate` → `inspect` → `normalize` → `render` → `likeness` → `decide` → `deliver`

| Row | Who | What |
|---|---|---|
| reference-admission | script | `check_reference_admission.py` on the reference |
| generate | **agent** | call the generator MCP tool (image path, scenario `film`/`game-pc`/..., model `tripo-v3.1`/`tripo-p1`/`tripo-p2`, optional chain), then `forge/textured/generate.py record` stores the raw model under `.img2threejs/textured/gen-N/raw/` with task id, credits, model, scenario, prompt and the input sha256 |
| inspect | script (bpy) | facts: triangles, vertices, meshes, materials, textures and sizes, bbox, islands, non-manifold edges (raw and welded), skeleton |
| normalize | script (bpy) | +Z up, facing -Y, target height (`--height`, default 1.8), feet at the origin, XY centred, speck islands removed, textures kept, GLB export |
| render | script (bpy) | front, left34, right34, left_side, back and optional `--closeup head|torso|feet`; Cycles CPU with denoise (or `--engine eevee`); default 1024x1536; neutral studio light |
| likeness | script + host model | `sheet.py` builds `[reference : render]` (each side 280..1568 px); prepare `likeness.py questions`, obtain user attestation, then record typed host answers |
| decide | script | accept SAME or SIMILAR (mean >= 2.4) only without flagged defects; regenerate with changed inputs if no pass yet; at the cap (1..8, default 4), choose the best passing generation or stop without delivery |
| deliver | script | `.img2threejs/textured/final/`: `model.glb`, renders, `comparison.png`, receipts, `REPORT.md` |

A regeneration must change model, scenario, prompt or input image. Every attempt, including every
superseded overwrite, consumes the original cap bound to canonical `.img2threejs/state.json`.
Historical signatures cannot be reused and changing the state cannot raise the original cap.
`decide` is recorded only by `decide.py`, never `state.py mark`; explicit `deliver --gen` must match
its accepted generation and fresh source/receipt bindings. Legacy textured receipts lacking cap
or hash authority fail closed for owner reconciliation, not silent promotion.

Receipts live under `.img2threejs/textured/gen-N/`. Likeness binds the reference,
raw asset tree, inspection, normalization, normalized GLB, render bytes and comparison sheet.
Both decision and delivery revalidate that chain. Delivery stages all confined, collision-free
copies and its report before activating the replacement; preflight/copy/report/activation failure
preserves the previous final. The loop retains `journal.jsonl`, `jev-tokens.jsonl` and sanitized
`jev-transport.jsonl` facts under `.img2threejs/textured/`.

## Likeness

Question set (`likeness.py`), by object kind (`character`, `creature`, `vehicle`, `prop`, `furniture`,
`building`, `generic`; add features with `--feature id="what to rate"`):

- one `choice` `overall`: `same` / `similar` / `different`;
- one 0..4 `score:<feature>` per feature (for `character`: silhouette and proportions, costume colours
  and layers, face/head, hair, hands, held props and accessories, footwear/legwear, texture realism);
- `noul:<defect>` P(defect) checks (extra or missing parts, melted geometry, wrong hands, floating
  parts, unintended text).

### Host-model review (default)

The user chooses the named host model even if a Jev key is present. The user must run the
attestation themselves before sending the reference or derived comparison images to that model.
Choose the kind that matches the subject and use it in both likeness commands (here, `vehicle`).
Run from the skill checkout (with `IMG2_HOME` outside `WS` and the skill checkout):

```bash
python3 forge/textured/likeness.py questions --workspace WS --gen 1 --kind vehicle
python3 forge/route.py attest-host-model --workspace WS --run-id RUN --image ref.png \
  --model-id provider:model --token-budget 64000 --purpose quality-review --accept-image-disclosure
```

The attestation states the image path and SHA-256, recipient, scope and expiry. Type
`attest RUN provider:model` on `/dev/tty`; piped stdin is not consent. The default expiry is 1800
seconds (`--expires-in` permits at most 3600). Revoke with
`python3 forge/route.py revoke-host-model --workspace WS --run-id RUN` and type `revoke RUN`.
After attesting, the host inspects the questions and bound sheet, writes a JSON object keyed by
question id, then records it:

```bash
python3 forge/textured/likeness.py record-model-answers --workspace WS --gen 1 --kind vehicle \
  --answers answers.json --model-id provider:model --run-id RUN --reference ref.png
```

`--answers` and the attested `--reference` are workspace-relative or absolute within the workspace.
Record, decide and deliver revalidate the reference, pipeline bytes, run, generation, model and
live grant. Expiry, revocation or re-attestation invalidates cached authority. V1 grants need
personal re-attestation. A grant is user consent, not isolation from other programs running as
the same OS user. Core makes no model call, cannot measure host spending, and cannot authenticate
the named model. Receipts say `model:<id>` and `presentedAsJev: false`. Host scores are opinions,
not independent measurements or comparable Jev scores. After expiry or revocation, a fresh user
attestation for the same run enables an explicit `record-model-answers --re-review` of the unchanged
pipeline and questions. Submit fresh answers; prior verdict files and decision history stay intact,
and Jev verdicts cannot be replaced. If a decision was already recorded, reopen it with
`state.py mark decide --status pending` before rerunning `decide.py`. A new decision reopens delivery
and its dependent rig checks. The old package stays on disk until a new delivery succeeds.

For a head-to-head comparison, run `likeness.py pick --workspace WS --gens 1,2 --reference ref.png`
to prepare an ordered comparison sheet and a typed question. Answer the same question under the live
`quality-review` attestation and copy the question receipt's `requestId` into the answer envelope,
e.g. `{"requestId":"<from pick-questions.json>","answers":{"closest_overall":"B"}}`. Repeat the pick
command with `--answers pick-answers.json --model-id provider:model --run-id RUN`. An unchanged, currently
authorized pick can break a close tie among passing candidates reviewed by that decider; it cannot
clear a defect or promote a failed generation.

### Optional Jev review

The installed Jev plugin's typed `decision-quality-review` edge cannot carry this set: it builds its own
fixed questions (seven fixed score axes, pass/fail/uncertain feature choices) and accepts neither a
same/similar/different verdict, nor defect probabilities, nor caller-authored instructions. So
`likeness.py run` uses the same two plugin helpers the manual run used (`jev_auth` for the key and
`jev_decision_transport` for the wire), but **only behind the plugin's own per-run decision consent
and durable budget ledger**:

1. the Jev plugin files imported are verified against `forge/_shared/jev_release_lock.json`;
2. a credential must be present (`img2-jev login`); the key is read only inside the plugin call and is never
   stored, logged or put in a receipt;
3. `jev.py consent decision-status --workspace W --run-id R` must report a live grant that covers the
   `quality-review` purpose, with a token budget (grant it yourself:
   `jev.py consent authorize-decisions --workspace W --run-id R --token-budget N --accept-image-disclosure --accept-paid-calls`);
4. `decision_session` reserves 64,000 tokens before sending; invalid or missing usage retains that
   full reservation and is never retried automatically. Identical requests are never resent.
5. valid usage is accounted and logged before semantic answer validation; malformed answers cannot
   erase known cost or create a likeness. `jev-transport.jsonl` retains hashes/outcomes, never raw replies or keys.

Explicit `likeness.py pick --gens 1,2,3 --reference ref.png --run-id RUN --decider jev`
uses the same Jev consent and budget gate; the default `pick` makes no provider call.
Only passing likenesses are ranked at the cap; when both providers have passing results, Jev
scores take precedence rather than being compared to host scores.

## Not done

No rig, skin weights or animation (a domain's rig track runs afterwards: `state.py init --profile textured --domain animated-character` appends the installed character plugin's nine rig rows after `deliver`; the in-repo `character` domain has no rig rows, so `--domain character` adds none and says so); no
retopology or LOD; back and sides are invented by the generator; Jev is noisy (differences below
about 0.15 are noise) and advisory, never acceptance authority. Selecting a profile does not waive
the repository's screenshot and visual gates. Integrated routed completion is unavailable for everyone in this release.
