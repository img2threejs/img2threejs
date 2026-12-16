# Procedural Evidence Review

How to read what a single-image reconstruction actually shows. This guide adds checks to the existing
review contracts, which still apply in full: read
[`gates_reference.md`](gates_reference.md) and [`self_correction.md`](self_correction.md) before any
`continue` decision, and keep the bounded correction loop (3 per pass, 6 per run). Commands run from
the run directory through the quoted skill root (`"$SKILL/forge/..."`, `"$SKILL/runtime/..."`);
captures and reports stay relative to the run directory.
For an authorized local-only measurement, keep the inputs, readbacks, actual commands, exit codes
and scope of each result in the [run note](../intake/procedural_decisions.md#run-folder-mode-note).
In the [measure-only lane](../intake/procedural_decisions.md#measure-only-private-image), choose
the lane before any access; run only the tools the user individually named for the permitted
reads, with no pixels or derivatives exposed to the agent or reviewer. Do not run the visual
instructions below on that input. A missing, unsupported or unimplemented check is `unmeasured`,
never a pass.

## Evidence classes

- **observed**: a mark or measurement on the supplied image, with coordinates and an error bound.
- **inferred**: derived from observed rows by a stated method and assumption, with an interval.
- **unknown**: not determinable from the image (hidden faces, interior, absolute size, true colour
  under unknown light, text that cannot be read). Carry no number.

A retrieved method card, a formula, an object name or a recalled specification is none of these
classes. It can justify a check; it cannot fill a value. Estimating from a method needs at least one
directly relevant observed row on the same image; a method with only inferred or unknown support
is abstained or rejected.

## Captured views

**Use when:** any render is compared with the photo or with another render.

**Do not use when:** nothing was captured yet; build the unlocked pass first.

**Measure:** for each capture note the source file hash, the camera, the framing, the light and
exposure, and the PNG actually written. Open the PNGs. Compare the photographed pose only against
the photo; every other pose is a plausibility check of the model, never a recovered ground truth.

**Fallback:** a missing, blank or stale capture is repaired at the capture step, never by
editing the model; report the gate `unmeasured` until it exists.

**Run:** `forge/stage4_review/render_bridge.py` for capture manifests, then
`python3 "$SKILL/forge/stage4_review/turntable_gate.py" --capture 0=front.png --capture 90=right.png --capture 180=rear.png --capture 270=left.png --json`
and `forge/stage4_review/diagnose_render.py` / `diagnose_render_multi_angle.py` as
[`gates_reference.md`](gates_reference.md) specifies.

**Check:** the stock turntable gate does not detect copied captures: one PNG under four azimuth
labels passes it. Compare the file hashes yourself and reject a repeated image as pose evidence unless
each capture has its own recorded camera transform; identical pixels from a truly symmetric part are
acceptable only with that record. Never change exposure, light or framing to rescue a candidate. If
every landmark shifts the same way, fix the crop or pose before the geometry.

## Thin solids

**Use when:** a plate, board or panel nearly vanishes in a side or edge-on view, or a silhouette
check reports a collapsed view.

**Do not use when:** a flat decorative face is intended. A scene-wide mask or mesh extent cannot
say whether a named board is solid.

**Measure:** distinguish the projected side width from the physical thickness. Thickness requires
part-isolated evidence of a closed solid, matched captures and an independent source-derived
thickness interval excluding zero. Neither the render under test nor a thick detached pin
supplies that evidence. Without it, thickness is `unmeasured`.

**Fallback:** if the edge projects to fewer than 3 px, capture at higher resolution with the same
camera if authorized. If still unresolved, keep any assumed thickness labelled as such. A narrow
edge alone does not distinguish a sheet from a solid.

**Run:** `forge/stage4_review/diagnose_render_multi_angle.py`
(`python3 "$SKILL/forge/stage4_review/diagnose_render_multi_angle.py" --reference front.png --orbit side.png --json`)
uses a default collapse ratio of 0.15 for the whole view: segmented foreground area in the orbit
divided by that in the reference view. It is not a per-part threshold. A closed 160 × 160 × 9
plate's projected side/front ratio of 0.05625 can fail like a sheet; a matched 160 × 160 × 80
block projects 0.50. Report the actual frame results, keep failures and report a draft if a
required gate fails. Do not change the threshold, excuse this part, or bypass missing-angle or
hole checks. Exporting world geometry or testing self-intersection does not measure thickness.

**Check:** the future calibrated plate-versus-sheet diagnostic would also require separate entry
and exit faces and connected side walls over at least 80% of the sampled central footprint of the
isolated solid. It is not implemented here. Manual section inspection may inform an inference in
the run note; it cannot certify thickness or replace the stock verdict. Record photographed and
orbit poses separately, named part and evidence examined, legacy output and unmeasured checks.

## Printed details

**Use when:** lettering, a logo, tick marks or printed graphics define identity, or the artwork
warps on a curved housing. A pinched glyph, bowed baseline or broken stripe across a UV seam
can reveal a mapping problem even when the silhouette is right.

**Do not use when:** the marks cannot be read at the source's native resolution; then they stay
unread. Never invent a label, brand or number.

**Measure:** compare baseline, spacing and stroke proportions with the native crop at the matched
pose first: perspective can compress both the print and the surrounding surface. Then inspect
oblique views to separate UV stretch or seam discontinuity from decal lift or depth fighting.
Check reuse rights before any external artwork.

**Fallback:** a neutral, unlabelled mark of the same area, reported as unread.

**Run:** [`divine_eye_microscope.md`](divine_eye_microscope.md) and
`forge/stage1_intake/build_detail_inventory.py`
(`python3 "$SKILL/forge/stage1_intake/build_detail_inventory.py" <image> --mode grid-3x3 --out-dir detail-inventory --out di.json`)
for the crops, never in the measure-only lane; render two oblique views of the print.

**Check:** the print follows the surface and stays seated in both oblique views, and neighbouring
shading is unchanged when the print is toggled. Fix the UVs or decal placement before changing
geometry. Do not bend or dent the host to fix ink; only model relief where source evidence
supports it.

## Reporting

Say, in the report's own words: what was observed, what was inferred (with its method and interval),
what is unknown, and what was not measured. A passing gate is not proof of the hidden side; a
novel view is not a match against anything. If every required gate holds on the same revision for the
views that were checked, say "verified for the checked views". If a loadable model exists but a
required check failed, is stale or was not run, say "draft" and list it. If an essential input or
a safe, strict-valid model is missing, say "blocked". These words describe the report; they never
replace the pipeline's own gate results.
