# Mechanical Fits

Procedures for decisions one photograph can only partly settle: camera and scale, the length of a
revolved part, fastener registration and joint travel. Only supported source measurements are
`observed`. Axial ratios from them are `inferred`; world geometry readback measures the running
model, not the object in the image. A method hit, formula or example is not object evidence.

Use only the checks this checkout supplies. A manual estimate is conditional reasoning, not a
measurement receipt. A check without a runnable instrument or adequate evidence is `unmeasured`,
never a pass. Keep the existing [gates and evidence review](../review/procedural_evidence.md).

Use only authorized local evidence. In the
[measure-only lane](../intake/procedural_decisions.md#measure-only-private-image), record the lane
before any access. Run only individually named tools authorized for the exact reads; no image or
derivative pixels go to the agent or a reviewer, including through previews, crops or logs. Leave
every unsupported measurement `unmeasured`.

For the ordinary authorized lane, run from the run directory with the quoted skill root (`"$SKILL"`)
and keep artifacts run-relative. Use already provisioned local Playwright/Chromium for world
exports. Before invoking the exporter, set `IMG2THREEJS_PLAYWRIGHT` to the driver and
`IMG2THREEJS_CHROMIUM` to the browser executable if needed, or pass `--driver` and `--browser`.
Serve only authorized local assets. If a prerequisite or export fails, stop the measurement without
installing or substituting. In the [run note](../intake/procedural_decisions.md#run-folder-mode-note), record the
method, source and observation IDs, mark uncertainty, assumptions, checked revision, artifacts,
actual commands and exit codes (if run), outcomes and reasons for any abstention.

## Camera pose and scale

**Use when:** the entire render looks too head-on, tilted or foreshortened against the photo.
Converging edges, corners and seams can distinguish camera orientation and field of view from a
change in shape. This is the camera that took the photograph, not an optical device in the picture.

**Do not use when:** the only cues are shading, highlights or shadow; or fewer than six well-spread,
non-coplanar landmarks can be marked. Scale in millimetres needs a ruler or a source-given
dimension; image metadata and the object's name are not one.

**Measure:** in the measure-only lane, `forge/stage1_intake/probe_image.py` reads file bytes for
technical metadata, not landmarks or a hash. Run it only if named permission covers that read.
Record the hash `unmeasured` unless a separately named tool and its hash read were approved.
Metadata alone leaves pose and scale unmeasured.

For an ordinary authorized image, hash the original, record the crop and orientation transform,
and mark landmarks in original pixels (origin top left, +x right, +y down) with a pixel uncertainty.
Use a right-handed frame (+Y up, name the front) and one isotropic scale. Keep at least two
well-defined landmarks out of the fit as reserved checks.

**Fallback:** state proportions as ratios against a named dimension, keep the default field of
view as a prior, and leave absolute size `unknown`.

**Run:** `forge/stage1_intake/solve_camera_pose.py` emits a starting `referenceCamera` and is not a
fit. A fit uses `fit_camera_to_correspondences` in that module: it needs at least six 2D-3D
correspondences, an initial camera and a vertical field of view of 10°-120°, and its convention
differs from a look-at renderer, so compare projected pixels after converting. Report the residual
per landmark.

**Check:** reproject the reserved landmarks. A plausible silhouette, a returned descriptor or a field
of view stuck at a bound is not a solved camera. Lock the view for every later comparison; if
everything shifts together, correct crop and pose before touching geometry.

## Axial length of a revolved part

**Use when:** two visible elliptical rims on a barrel, ring stack or stepped cylinder support
considering a circular, coaxial model and the length-to-diameter ratio is unknown.

**Do not use when:** only one rim or a short arc is visible, the model's premises lack support,
the part is an [asymmetric grip](#asymmetric-grips), or the view is too near-front. A single view
can reject some models but cannot establish a shared axis from agreement. A compatible fit can
give the wrong interval; hidden geometry stays unknown.

**Measure:** outside measure-only, mark near and far arcs, outline and independent reserved
points in upright original pixels. Choose fit and check marks before fitting, without overlap
within their uncertainty. Each rim needs 6–96 distinct samples over at least 120° of supported
arc, a major diameter of at least 32 px at 512, unrounded `b/a` in [0.20, 0.90], and ellipse RMS
at most 2 px at 512. Scale pixel thresholds by `max(original width, original height) / 512`.
In the run note record the original digest, crop/orientation, part and mark IDs, coordinates and
the basis of each error bound (e.g. repeated edge marks). Map annotation coordinates and errors
back to the original; a missing error bound is not zero. In measure-only the axial estimate is
`unmeasured`; a metadata or hash read is not permission to obtain marks.

**Fallback:** abstain and keep the prior if a limit fails, an assumption or independent check is
unsupported, or the `L/D` interval is unbounded or wider than 0.20. Leave unsupported axial length
`unknown`. If that length is essential, report the blocker instead of adding another view to this lane.

**Run:** no bundled axial interval estimator. For supported scaled orthography with independently
supported equal true diameters, use the near rim diameter as the scale basis. With its major/minor
diameters `a,b` and signed center separation `s` along the projected axis,
`L/D ≈ |s| / sqrt(a² − b²)`. For synthetic `a=200, b=100, s=180` the ratio is 1.039. Record the
inputs, assumptions and interval as an inference, not millimetres, focal length or glass geometry.
`forge/stage2_spec/derive_geometry.py` proposes a silhouette profile only, never axial evidence.

**Check:** a fitted ratio never authorizes automatic application. Compare a separately justified
candidate with the prior at identical crop, camera, light and exposure. Keep a simpler prior at
reserved RMS ≤2 px at 512; otherwise require RMS improvement both ≥1 px at 512 and ≥20%, IoU loss
≤0.01 and no previously passing gate broken. Without independent held marks, keep the prior.
Pin the near end when testing an axial change; check the rebuilt world landmarks and dependent
sockets. Any `attachment` object on a non-implicit cylinder, cone or capsule, or on a tube or
curve-sweep without its own `tubePath`/`curveSweep`, selects endpoint handling: height alone is not a
length edit. Abstain on absent, malformed or
degenerate `localStart`/`localEnd`. Do not scale both lathe stations and height for the same edit.
Keep both spec hashes, renders, world dimensions, held-point errors and the decision in the run
note. If the check fails or cannot run, keep the unchanged prior.

## Weak versus perspective projection

**Use when:** deciding whether the formula above is allowed, i.e. before any axial length is quoted.

**Do not use when:** the camera and radii are already fixed by independent evidence; then project
the model forward and compare instead.

**Measure:** propagate actual source-mark uncertainty through the two separate ellipse fits.
Bound **both** major and minor diameters, major-axis orientation (modulo 180°, including wrapped
intervals), and the signed projected centre separation `s`. For marked points, refit or bound the
fits over the supported positional errors, then propagate the resulting centres and axis through
`s` and the ratio. For already bounded diameters `a±e, b±e`, the ratio interval is
`[(b−e)/(a+e), (b+e)/(a−e)]` when the bounds are safe. Require positive diameters and
`a_low > b_high` before using `sqrt(a² − b²)`; unbounded fits, unsafe denominator or a separation
of unresolved sign mean abstain or `unmeasured`. ±1 px is **only** the public calibration example,
not a fallback or an uncertainty bound for a supplied image.

Disjoint ratio/orientation intervals or a failed shared-shape residual reject the affine hypothesis.
Overlap does not prove weak perspective or coaxiality. Only after the separate tests, constrain the
far center/size fit to the near shape under a supported affine hypothesis. A >5% apparent-diameter
discrepancy is a secondary trigger only for independently supported equal true diameters. A smaller
discrepancy does not establish orthography or true diameter equality.

**Fallback:** if perspective matters or true diameter equality is uncertain, reason from circular
arcs forward-projected at a bounded camera, not from ellipse centers treated as projected 3D
centers. With independent pose support, anchor the near circle and vary only bounded length and
supported far radius; otherwise see [bare coaxial parts](#reserved-points-and-bare-coaxial-parts).

**Run:** the separately supported shapes and error bounds are the manual comparison. The
[`forge/stage1_intake/solve_camera_pose.py`](../../forge/stage1_intake/solve_camera_pose.py) CLI
only supplies a starting pose, not a rim test. `forge/stage4_review/fit_params.py` as a CLI fits a
quadratic to a known target (`initial`, `bounds`, `target`, `config`), not image marks.
Record a perspective fit as `unmeasured` if no suitable check ran.

**Check:** if the projection is unsupported, or uncertainty prevents a fit independent of the
held checks, keep the prior even when the silhouette looks right.

## Reserved points and bare coaxial parts

**Use when:** a part is a bare coaxial object with no labelled independent anchors, so a landmark
solver has nothing to correspond.

**Do not use when:** anchors exist (then use Camera pose and scale) or only one rim is visible.

**Measure:** use the near diameter as the unit and the visible near-rim orientation and occlusion
order to resolve the axis sign. Before fitting, declare the assumed projection (including principal
point) and the evidence for bounds on pose, axial length and far radius. Profile vertical field
of view only within 10°–120°: at each fixed FoV jointly fit pose, length and far radius to both
forward-projected arcs, not to their ellipse centres as 3D correspondences. Keep all front-facing
solutions within 2 px joint reprojection RMS at 512 px, including alternatives under marking
uncertainty. Check conditioning and start from distinct admissible poses to look for competing
solutions. Report the `L/D` interval across the admissible set, conditional on the declared bounds.
Never use reserved points to select the fit or seed it from external object data.

**Fallback:** one rim, unsupported bounds or sign, an empty set, unresolved pose/shape ambiguity
or interval width >0.20 means abstain and keep the prior. A single optimum or a hit at a bound
does not establish identifiability. The landmark solver does not apply here: a bare coaxial part
gives it no correspondences.

**Run:** the bounded FoV profile above describes the test, not an installed measurement. The
30° public stress case is a counterexample, not a default camera; orthographic calibration and
perspective stress are separate from an object result. If the two rims cannot support an
independent test, record the fit as `unmeasured` and keep the prior.

**Check:** excluding the reserved marks from the profile is necessary but not sufficient. If a
fit is independently testable, use the held-point rule under
[Axial length](#axial-length-of-a-revolved-part). Its own residual cannot justify an update.

## Asymmetric grips

**Use when:** a handle, grip or body is offset, tapered or not rotationally symmetric, so a revolve
would invent symmetry the photo does not show.

**Do not use when:** the outline is a true solid of revolution about a visible axis.

**Measure:** mark the outline, shoulder and visible T-junctions; use these to constrain section
widths and offsets at named stations along the long axis, as ratios of one body dimension.
Separate visible measurements from inferred cross-sections.

**Fallback:** a loft through those stations, with the unseen face closed by the least assumption and
marked `unknown`; two different rears consistent with the same photo are both unknown.

**Run:** use a loft, not the revolved silhouette helper. For sections follow
[`grimoire/build/geometry_patterns.md`](geometry_patterns.md) (variable-thickness loft) and
[`surface_topology.md`](../intake/surface_topology.md).

**Check:** inspect cross-section silhouettes from the side and end for plausibility, not likeness
to an unseen view. The axial formula never applies to a grip.

## Fastener seat registration

**Use when:** a screw head, bolt or retaining ring sits off-centre in its hole, stands proud, sits
too deep or is visibly cocked at rest. A countersink (conical seat) and a counterbore
(flat-bottomed pocket) have different bearing faces. Identify the supported shape first; a head
that is meant to stand proud is not a failed fit.

**Do not use when:** the "recess" is only a dark dot; a seat cannot be placed against a landmark on
the host; or the part is decorative surface print.

**Limits:** **pose registration only**, not fit. A shaft of radius 1.5 through a bore of radius 1
registers just like one of radius 0.5. Vertex centroids are not mating surfaces; bearing contact and
mating clearance remain `unmeasured` without separate checks on the actual cross-section.
Penetration can falsify clearance, but its absence does not prove seating.

**Measure:** identify the fastener, bore/seat and an independent fixed host datum (e.g. a seam pin)
on actual world meshes. Require distinct IDs/names, a supported datum and complete, identifiable
rim geometry. A merged bore, incomplete ring or spec center cannot stand in for a readback.
Before comparing, declare the intended bore offset from the datum, outward axis, signed axial
seat offset and radial/axial/placement/angle tolerances from independent evidence.

**Fallback:** no independent datum means relative placement only. Missing, ambiguous, skipped
or unsupported evidence is `unmeasured`.

**Run:** export the actual seated pose using `runtime/scripts/export_mesh_geometry.mjs`:
`node "$SKILL/runtime/scripts/export_mesh_geometry.mjs" --url "$PREVIEW" --out 'mesh readback.json'`
with `PREVIEW` the authorized loopback viewer. This returns world vertices and indices, not
registration. Review the export for omissions. `forge/stage4_review/attachment_anchor.py`
measures proximity for declared worn/held attachments, not fastener seating.

**Check:** compare the fastener and bore ring centers and axes in a common frame and compare
both with the independent datum. For offset vector `v` and bore unit axis `n`, use `v·n` for
signed axial displacement and `‖v − n(v·n)‖` for lateral displacement. A shared shift can leave
the mutual offset zero while both parts are misplaced. Correct the fastener if only it moved,
or the bore/socket placement when both shifted; never move the datum. Record readbacks,
tolerances and measured residuals in the run note. No standalone registration verifier is
bundled; a missing comparison is `unmeasured`, not a registration pass.

## Hinge travel

**Use when:** motion is requested: a lid, door, dial, folding arm or button must open, turn, press or
slide without dragging the body, or a moving part binds before it reaches its stop. This is motion
relative to the support, not fastener alignment at rest.

**Do not use when:** the model is static. A visible panel moving does not establish the mechanism
that drives it; unseen links and stops are never observed.

**Limits:** a hinge turns about a pivot; a press or slide follows a guide. Springs, detents,
unseen links and return force are design assumptions. Static penetration samples are vertices,
edge midpoints and face centroids, in both directions. They do not establish bearing,
clearance, return behavior or continuity between poses. Reported penetration depth is an
axis-aligned bounding-box estimate, not a distance to the surface. Flush contact and entirely
undecided samples do not establish that a pose is clear.

**Measure:** declare ordered commands, fixed host and moving IDs, axis/pivot, stops, latch order,
sampling resolution and tolerance before exporting. Test one degree of freedom at a time.
Include stops, intermediate poses near transitions and contact, and return. Use distinct,
closed, connected meshes and never exempt the studied pair: `--allow` omits both directions.
Missing, aliased, unsupported or skipped meshes leave the check `unmeasured`.

**Fallback:** use a rigid child with a declared socket and report motion unmodelled. A screenshot
or reload of the same resting scene does not give a new pose.

**Run:** use `runtime/scripts/export_mesh_geometry.mjs` for one actual initialized pose per
command on the same build, with the host fixed. Bind each command to its world readback; check
host and moving landmarks to catch copied rests. At each pose run the existing static sampler:
`python3 "$SKILL/forge/stage4_review/pairwise_penetration.py" 'pose meshes.json' --json`.
That command takes one exporter JSON and does not drive motion or verify the ordered sweep.

**Check:** read `pairs`, `failures`, `skippedMeshes` and the directed sample/undecided counts.
Exit 0 means no sampled penetration was reported, not that the named pair was checked. Verify
both meshes exist; disjoint bounds only exclude overlap at that pose. For overlapping bounds,
missing directions or entirely undecided samples leave the pair `unmeasured`. Keep the command
IDs, readbacks, poses, coverage, and failed pairs in the run note. Correct the pivot/socket or
interfering geometry as the evidence warrants and repeat affected samples within the correction
budget. Even matching home/return snapshots cannot verify the return path or controls. Sweep,
latch order, reversal and continuous clearance stay `unmeasured` without their own checks; the
[joint attachment](../readiness/joint_attachment.md) and
[action rigging](../readiness/action_rigging.md) contracts still apply.
