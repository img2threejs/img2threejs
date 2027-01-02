# Construct and Join Parts from One Image

Use [geometry patterns](geometry_patterns.md) and the existing
[detail inventory](../intake/detail_inventory.md) in the current spec and build pass. Choose each
part's method yourself; the user need not ask for a lathe, bevel or loft. Use only the authorized
image and original local authoring, not another object's measurements, meshes or artwork. Explicit
procedural work stays generator-free even when a provider is configured; Jev is not required.

Two setup stops come before step 1. If the skill tree is read-only and the search cache is cold or
stale, the mandatory local spec search cannot write `.cache/spec-search/` and exits non-zero; a
current cached hit still works. With the user's permission, make a writable
copy of the same commit in another allowed directory and run later commands from it, with the same
reference, project, profile, search and evidence; never edit the original tree, change selectors,
unlock files or ignore the failure. If reference admission refuses the photo, for example on
foreground coverage, review the original image, give the tool the time it needs, and supply an
admissible input through the existing gates. A manual trace never overrules a refusal.

## Design the sections and seats

1. **Anchor the assembly in the locked view.** Start at the clearest stable contact: a flat foot,
   mount face or centerline. Mark the dominant outline, one opening or gap, and where one surface
   hides another. Use the existing intake observations. Name a scale (e.g. foot width = 1 spec unit);
   record `MM_PER_UNIT` as unknown unless calibrated in `coordinateFrame.scaleReference`. Author in
   the declared spec units; a guessed mm scale is a label, not a measured quantity. For each
   important part, write one line: *visible cue → method instead of alternative → mating datum →
   what would disprove it*. Keep hidden depth, rear marks and travel as inference or unknown. Mirror
   only where the image supports symmetry.
2. **Build the simplest section that survives a second view.** Apply the camera lesson to a fabric
   instrument case: draw the bezel as flat stock with a cut contour and a rounded 2D outline; a side
   view should show the reveal, not black ink. Sketch the circular socket's radial profile out along
   the outer wall and back along the bore, keeping its seat separate. Where the bag shoulder changes
   width and depth, draw aligned section loops at the pinch, swell and attachment. Offset loops to
   follow the sag; a revolved profile would erase it. Sweep piping along the folded edge, leaving
   the buckle and cloth layers distinct. The same choice applies to a plant: sweep the tapering stalk
   but loft a thin blade with asymmetrical curl where it turns away. Don't stamp rigid repeats over it.
   If a soft subject comes out as thin panels, rebuild it from a local datum: place section loops,
   e.g. at local y = 0, 0.5 and 1, give each a depth, and let volume and sag change coherently where
   the image supports it. Keep a fold, seam or contact as a boundary between volumes, not an empty
   sheet; a truly flat object may stay flat. Show material response by section and finish, not a
   repeated ripple.
3. **Join at the interface.** Put each contact and axis in the shell's named frame; carry the child
   pivot, seat depth and clearance into its local frame. Check both sides against the shell datum
   independently, so two parts shifted together still fail. Keep intentional air gaps; rotate joints,
   not unrelated geometry. Use observed stops or state conservative inferred travel, then check at
   rest, through the move and at both limits (sample more closely where clearance shrinks). A joint
   attached in the locked view can float: confirm contact from a second view or measure the gap in
   the shell frame. Build a missing rear support only as labelled inference, or report the gap.
4. **Finish by light and depth.** If an edge breaks the outline, occludes the next part or separates
   under parallax, build it. Use a local bevel or rounded surface to produce a moving edge highlight.
   Match textile and plastic with different roughness and fine normal response, not displaced noise.
   Check clay, an oblique view and a key-only relight before blaming the camera or adding detail.

Before the final finish, place named edge anchors (outline corners, opening rims, part boundaries)
and fix the worst visible discrepancy first, including apertures and boundaries, not only outline
area. Make one correction, recheck at the same fixed camera, and keep or revert it. Then deliver
editable source and label the unknowns.

The [construction studies](studies/README.md) illustrate the controls. The public EOS M6 example
([optional provenance](https://github.com/img2threejs/img2threejs-showcase/blob/8f79d4fe6bfe1af02e44bff94e25b62f629b6111/src/eos-m6-lens-studio/README.md))
combines measured surfaces and procedural machining; learn its datums, layered optics and light-safe
markings, not its assets. This guide is complete without it: you never need its code, meshes, data
or a network connection. It is not evidence that one image alone recovers that camera.

## Native choices and when to change method

| Cue | First choice | If it does not fit |
|---|---|---|
| Turned shoulder and an open bore | `lathe` with `geometryDescriptor.latheProfile`: draw the return wall and close the section. | Use an explicit shaped wall if it is off-axis; never cap an opening with a dark disk. |
| Flat stock with a through-cut | `extrude` with `geometryDescriptor.profile2D`; the emitter does not bevel the front/back rims. | Shape a rolled edge in product TypeScript; a blind recess needs its own real floor and walls, not a through-cut. |
| Changing elliptical section that tapers | `tapered-sweep` with `geometryDescriptor.taperedSweep.stations`: `{position, rx, rz, twist}` (`twist` in degrees, optional). | Strict rejects "stations barely taper" if `min(max(rx,rz))/max(max(rx,rz))` over all stations exceeds 0.55. Don't force a taper: use a `tube` for a constant circular section, a TS loft for other sections, or [SDF smooth union](implicit_sdf_modeling.md) for one welded soft volume, not thin layers or sliding joints. |
| Softened built-in solid | `geometryDescriptor.subdivide` on supported box, sphere, ellipsoid, cylinder, cone or capsule. | There is no spec-native cage. Loft/lathe/extrude cannot be statically budgeted for subdivision; don't stack it on SDF. Shape an explicit TS surface or inspect a local Blender cage first. |
| Repeated details | `repetitionSystems` builds a ring about the parent's pivot; `placement.radius` is twice a copy's distance from it. The repeat waits for the pass that builds its parent. | Use explicit named components or a TS array for a straight row, a grid, a path or a mirrored pair. A `placement.mode` label does not change the emitter; strict quality names a repeat that is not built as written. |
| Pressed flutes in a turned wall | [Form the relief in one continuous wall](geometry_patterns.md#continuous-relief-on-a-turned-wall). | Use separate repeats for real attachments with gaps; leave grain and paint to the finish. |

If the generator reports `BLOCKED`, correct the cited spec issue and rebuild the unlocked pass; do
not disable strict checks or repurpose a pass to fit this part. Keep Python for local measurements
and repeatable spec authoring; use Three.js and TypeScript directly for a shape the spec cannot
express. When that pass already has a valid representation, a small product-source refinement can
replace its intended geometry on the factory result: align corresponding section vertices, connect
rings with consistent winding, close only the intended ends, then check normals and sections. Keep
the same pivot, `sculptRuntime.nodes` IDs, material assignments and feature links. Don't layer a
second near-coincident skin or edit only disposable generated TS. If there is no honest supported
representation for the pass, report the stop.

Use [InstancedMesh](https://threejs.org/docs/pages/InstancedMesh.html) for fixed repetitions sharing
geometry and material. Ray hits can identify an `instanceId`, but use separate named nodes for
articulation, a distinct runtime part/joint ID, or an independent material. Merge static stock only
when it keeps ownership and seams intact. Use a BVH only when measured picking on large geometry
justifies its build/memory cost; it will not improve the silhouette or the material.

## Author a kitchen timer in local units

Original design dimensions, not photo measurements: 1 mm per spec unit. The faceplate outline has
mixed corner radii, an off-center dial aperture and a separate indicator slot. The sleeve leaves
its center clear for a separately seated hub. From the skill checkout root, run
`PYTHONPATH="$PWD/forge/stage2_spec" python3 -B` and paste this into the Python prompt. The
constructors return spec data in memory; this example writes no files. `shoulder_plate` cuts the
circular dial aperture as a regular polygon: with the default `hole_steps=16`, its centered clear
radius is `19 * cos(π/16) ≈ 18.635` before float32 rounding (a regular circular hole only, not the
elliptical slot). Check the emitted clearance; don't oversize blindly.

```python
from detail_shapes import radial_grip, shoulder_plate, stepped_sleeve
sleeve = stepped_sleeve(y0=-7, bands=((3, 15), (8, 17), (3, 16)),
                        bore=10, chamfer=0.4, segments=64)
plate = shoulder_plate(corners=((-43, -28), (42, -28), (39, 22), (-33, 30)),
                       radii=(4, 6, 3, 7), depth=5,
                       holes=((3, 0, 19, 19), (-27, 3, 3, 5)))
grip = radial_grip(id="timer-dial-grip", parent="timer-dial", material="grip-rubber",
                   level="micro", count=48, pitch_radius=17.1, radial_depth=0.8,
                   axial_length=7, tangential_width=1.1, phase_deg=3.75,  # half the 360/48 pitch
                   box_segments=4, max_triangles=10_000)
```

- On the existing dial part, set `primitive` to `lathe` and put `sleeve` under
  `geometryDescriptor.latheProfile`. Set the faceplate to `extrude` and put `plate` under
  `geometryDescriptor.profile2D`. Use `transform.scale: [1, 1, 1]` for these finished-unit shapes.
  Retain authored `parent`, `material`, sockets, attachments and inventory links. The plate spans
  local Z=0 to 5. Align the dial's +Y pivot with the aperture's +Z normal (a +π/2 X rotation in
  the plate frame); put its origin at the chosen seat offset and center it on `(3, 0)` in that frame.
- Insert `grip` once in top-level `repetitionSystems`, not in the part descriptor. Check unique IDs
  and existing parent/material IDs: an unknown parent puts the repeat on the root, an unknown material
  makes it grey, and strict quality reports both. Before the pass that builds the parent, the repeat is
  left out. Instance
  dimensions and pitch are absolute parent-local units, not multipliers of baked mesh scale. The
  helper writes `placement.radius` as twice the physical pitch radius; phase zero starts at +X,
  advancing toward −Z about +Y. Register the index and detents to that datum. One named cluster has
  no per-tooth joint nodes; all-realized `elementComponentIds` make a repeat descriptive, not new mesh.
- `stepped_sleeve` takes `bore` as the inner **radius**, like each band's outer radius: halve an
  inner diameter, so a diameter of 20 gives `bore=10` as here. That radius sits at the ring's
  vertices, with flat facets between. A straight, unobstructed regular n-sided bore passes a
  centered round gauge only up to diameter `2*bore*cos(pi/n)` before float rounding: 12 segments →
  19.32 and 64 segments → 19.98, not 20. A 20-unit gauge needs `bore` of about 10.013 at 64 segments;
  then measure the actual world clearance on the emitted assembly, including seats, offsets and
  realistic motion. Don't enlarge a part blindly or call it a physical fit. This is for that case,
  not for arbitrary holes, bevels or scale.
- Bound the bevel on both rims and at each step. Keep the bore above the emitter clamp; keep valid
  spans, clearances, material webs and grip gaps. The helpers use a minimum feature size of
  `max(1e-4, 0.001 * greatest local physical extent)` in spec units, independent of translation.
  Author each part near its own pivot and keep large offsets in the placement transform: at 100,000
  units from the origin float32 steps are 0.0078 units, enough to distort the 0.4 chamfer before
  coordinates collapse. Read the emitted vertex values to confirm thin features survive. This is
  not physical accuracy or a visibility guarantee. The plate helper takes convex corners and up to
  96 separated elliptical holes, with `hole_steps` of 8–32 and at most 1,536 hole vertices total.
  For a concave outline or non-ellipse cutouts, author the simple `profile2D` loops directly (clockwise outside, counterclockwise holes
  viewed from +Z, no duplicate closure vertex).
- Seat the grip slightly in the crown, with its valleys open. Choose lathe segments and instance
  count at the nearest review camera: inspect projected chord error, pitch and gaps, then count
  emitted triangles. Use an editable Three.js refinement if the ridges need tapered or curved crowns.
  Use `segments_for_spec(spec)['BOX_SEGMENTS']` from `forge/_shared/subdivision.py` for the actual
  tier: `4` here assumes a whole-spec target above 6,000 and at most 60,000. Above 60,000 or with no
  target it is `12`; at most 6,000 with a positive target it is `1`. The repeat alone costs
  `count * 12 * box_segments**2` triangles; use its own allocation, not the whole-model budget.

## Optional Blender shape bench: evaluate and transfer a section

Stay in Three for a straightforward profile. Use an already-installed, trusted Blender to inspect
curvature, pinch or bevel width when numbers alone hide the problem. In a **fresh self-authored**
scene in your run directory, add an empty named `Datum` at the chosen origin. Leave its world
orientation and scale at identity. Add an unfilled 8-vertex XY circle, name the mesh `ShellCage`,
and apply its object transforms so its world matrix is identity. Move and shape the vertices in
Edit Mode. Treat one Blender coordinate unit as one spec unit regardless of display units.

Put the first loop at the seat and select it. Scale in X and Y, then extrude the selected loop
along Z at each section break; scale each new loop independently. For this exercise keep loop
centers on one vertical axis and add a closed cap at each end. Recalculate normals outward and
add a level-1 Subdivision Surface modifier. Inspect wireframe and solid under a grazing studio
light. If subdivision pulls the seat inward, add support loops near the seat rather than scaling
the whole object. For an asymmetric sag use offset loops, but preserve the actual contours in a
TS loft when elliptical sections would erase the shape. A Blender material preview can help pick
a roughness range; neither its node graph nor color management transfers to Three.

Save as `bench.blend` in the run directory. Copy the following into `section_bench.py` there.
Choose strictly increasing heights **relative to `Datum`**, inside the surface you want to sample,
e.g. `0.75 2 3.25` for a cage running from 0 to 4. Set `BLENDER` to your Blender executable
(use its absolute path if it is not on PATH). Run only against the file you just authored:

```sh
"$BLENDER" -b --factory-startup -Y --offline-mode -t 1 bench.blend \
  --python-exit-code 1 --python section_bench.py -- 0.75 2 3.25
```

```python
# section_bench.py
import json
import sys
from math import isfinite

IDENTITY = ((1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))


def bench_datum(cage_world, datum_world):
    if tuple(map(tuple, cage_world)) != IDENTITY:
        raise ValueError("ShellCage must have an identity world matrix")
    if any(datum_world[i][j] != IDENTITY[i][j]
           for i in range(4) for j in range(4) if i == 3 or j < 3):
        raise ValueError("Datum may translate but cannot rotate or scale")
    return tuple(datum_world[i][3] for i in range(3))


def to_three(point, datum):
    x, y, z = (p - d for p, d in zip(point, datum))
    return x, z, -y


def section_station(points, edges, y):
    # Points are already in the Three-local frame. Intersect edges with Y=y.
    section = set()
    for i, j in edges:
        ax, ay, az = points[i]
        bx, by, bz = points[j]
        if ay == y:
            section.add((ax, az))
        if by == y:
            section.add((bx, bz))
        if ay < y < by or by < y < ay:
            t = (y - ay) / (by - ay)
            section.add((ax + t * (bx - ax), az + t * (bz - az)))
    if len(section) < 3:
        raise ValueError(f"Missing or collapsed section at Y={y}")
    xs, zs = zip(*section)
    x0, x1, z0, z1 = min(xs), max(xs), min(zs), max(zs)
    if x0 == x1 or z0 == z1:
        raise ValueError(f"Collapsed section at Y={y}")
    return {"position": [(x0 + x1) / 2, y, (z0 + z1) / 2],
            "rx": (z1 - z0) / 2, "rz": (x1 - x0) / 2, "twist": 0}


if __name__ == "__main__":
    import bpy

    heights = [float(h) for h in sys.argv[sys.argv.index("--") + 1:]]
    if (len(heights) < 2 or not all(map(isfinite, heights))
            or any(a >= b for a, b in zip(heights, heights[1:]))):
        raise ValueError("Supply two or more finite, increasing section heights")
    graph = bpy.context.evaluated_depsgraph_get()
    cage = bpy.data.objects["ShellCage"].evaluated_get(graph)
    frame = bpy.data.objects["Datum"].evaluated_get(graph)
    datum = bench_datum(cage.matrix_world, frame.matrix_world)
    points = [to_three(v.co, datum) for v in cage.data.vertices]
    edges = [tuple(e.vertices) for e in cage.data.edges]
    print(json.dumps([section_station(points, edges, y) for y in heights]))
```

- This samples the [evaluated mesh](https://docs.blender.org/api/5.0/bpy.types.Depsgraph.html), not
  the unsmoothed cage. Compare both before accepting a seat; a whole-object bounding box or nearby
  vertex count can miss a narrowed section. The slice width is **max minus min**, not a radius.
- Apply the right-handed map once: Blender `(+X,+Z,−Y)` is Three `(+X,+Y,+Z)`. Subtract the datum first:
  `(5,−7,10) − (4,−5,7) = (1,−2,3)` maps to `(1,3,2)`. No exporter or second conversion. The
  current sweep seeds its first radial axis at +Z for a straight local +Y spine with no twist:
  Blender X-width/2 → `rz` along Three +X; Blender Y-width/2 → `rx` along Three +Z.
- Use the printed stations only for single, axis-aligned elliptical sections with a shared X/Z
  center and increasing local Y. Widths alone cannot tell you the shape of a pinched, rotated,
  hollow or disconnected contour; inspect the section, and keep full authored section loops in
  product TS if the ellipse fails. If center differences are only numerical noise within your
  tolerance, use one X/Z center for the straight spine; don't erase a real sag. For a fitting taper,
  copy the stations into `taperedSweep`, using `transform.scale: [1, 1, 1]`. Choose `radialSegments`
  divisible by four to sample both principal axes. A parent rotation places the local sweep in
  world space once; don't bake it or parent mesh scale into the stations. After rebuilding, check
  the actual section widths, axes and seat in local and world space.
- Without Blender, author sections directly in local TS where the method fits, or report the
  inspection missing. The `.blend` and its printout are scratch, not the deliverable, evidence
  for a pass, or a substitute for the strict TS factory and browser review.

## Build the finish and prove it on the emitted part

- Seat optics as separate geometry where visible: outer rim, retaining shoulder, recessed curved
  glass and a separate matte baffle. Use roughness and normal/bump for fine grain; those don't
  change the actual silhouette or depth. Start with Three's physical materials; use a shader only
  for a response the material cannot express, not to fake a wall. An authorized photo projection
  can carry visible color onto the modeled face; it cannot supply unseen artwork or replace relief.
  Keep printed indices flat in albedo (e.g. an original UV-aligned stencil in editable TypeScript).
  Check stroke and gap widths at 1:1 texel scale, then registration and legibility at the render
  footprint. Move the key at fixed intensity: the highlight should move, the print should not.
  Crop one recognizable fine feature, such as an engraved line, beside the reference at the same
  display scale, then relight: relief changes shading, while reflectance or a stamped highlight
  stays put. If it vanishes, cut it as relief or keep it as deliberate print. Preserve high
  contrast where the input shows it.
- Link each authored feature back to an intake crop (or mark it inferred/designed) and its real spec or
  source realization. Use the existing strict validator, authorized build pass and review commands;
  never mark a pass from the authoring data. Where a local Three project already exists, preview the
  compiled factory there. A browser import map at that project root can point `three` to
  `./node_modules/three/build/three.module.js`, and both `three/addons/` and `three/examples/jsm/`
  to `./node_modules/three/examples/jsm/`. No CDN, companion showcase or new renderer is needed
  for this authoring method. If local preview is unavailable, report visual checks unmeasured.
- Inspect the actual emitted geometry after updating world matrices. For an isolated through-cut,
  cast off-edge rays from both ends through the opening (miss) and nearby stock (hit). In assembly,
  verify ordered hit IDs and depths, e.g. air through the rim and glass at its seat. `FrontSide`
  culls exit hits: use opposed rays or a probe-only `DoubleSide` clone, not altered emitted
  materials. Check winding using `intersection.face.normal` in the probe's frame or signed
  triangles, not interpolated shader normals. A dark disk and a true void must test differently.
- Save and reopen the fixed-reference and four orbit captures, plus a neutral clay and grazing macro,
  under the existing screenshot and comparison gates. At the fixed view compare visible identity;
  in orbit check continuity, seats and parallax, not likeness of the hidden side. One good angle
  or a section measurement is not a likeness score. If the subject mask fell back to whole-frame
  or a diagnosis reports low confidence, that run is diagnosis only and never a pass; keep the
  original image and the failed official results. Before tuning geometry or materials, check the
  actual outline and one known opening or part edge at fixed pixel coordinates in both images.
  Marked anchors, an annotated contour and saved crops serve diagnosis only. For example, if a
  hole's left rim sits at x=412 on row 300 in the reference but x=431 in the render, move the hole
  or recheck the camera before touching the finish. A silhouette fitted to this view is disproved
  when another view shows a side wall, gap or opening it cannot produce.
- A shoulder that reads too flat in clay and in side view points to section depth, not roughness.
  Change one local station depth in the authoring source; rebuild, measure that section and
  recapture without changing camera, scale or exposure. Adjacent seat bounds, material and joint
  IDs should stay put. If only the grazing highlight is wrong, adjust the finish instead. If tuning
  a detail shifts the locked-view projection or breaks a verified connection, revert it.
  Deliver the editable spec and TS refinements with a rebuild command and the evidence you read
  back. Label inferred depth, rear and pose; don't promise unmeasured motion or performance.
  If essential evidence is missing or the correction limit is reached, report the limit rather
  than claiming the result.

## When a real opening looks filled

A thick punched sheet seen at an angle can look solid even though every bore goes through. The bore
walls block the line of sight to whatever sits behind. Settle it before editing geometry:

1. Capture the same opening straight-on and oblique, with the same light and scale. Expect the backing
   straight-on and a closed look when the stock is deep and the view is steep.
2. Take a grazing macro at the near and far edges of the panel. Perspective tilts the line of sight
   differently across the sheet.
3. Cast rays at the backing, not at the ink. Aim through a bore centre and through nearby stock, and
   check the ordered hits: bore then backing, versus sheet face first. A dark print answers nothing.
4. Change the stock depth or aperture only when the evidence disagrees, such as a reference that shows
   the backing at an angle where yours is closed. Otherwise the geometry is right.

For a straight round bore with parallel faces, radius `r`, plate depth `d` and parallel rays tilted
by `theta` from the face normal (`0 <= theta < 90` degrees), the clear width along the tilt is at
most `max(0, 2*r - d*tan(theta))` in face coordinates. Keep `r` and `d` in the same unit, and use
the radius: the diameter is `2*r`. With `r = 1.5` and `d = 3`, the straight-on width is 3. Then
30° → 1.27 and 45° → 0, so a 45° view of that sheet shows only sheet. This is a bound for this simple
case, not a prediction for bevelled, polygonal or perspective holes, and not a pass threshold.

The lens study applies the same idea to a joint: pose the cap away with `setDetail(1)` and check that
the glass stack and iris are real geometry, with no opaque plug behind. Use that with a hinge, hatch or
lamp shade, and move the key light to a grazing angle along the part you want to read.

## If the generic spec-authoring command stops

Release 2.0.1 prints the `spec-authoring` command of a generic checklist with
`--augmentation spec-augmentation.json --domain generic`. No plugin publishes that file for a
generic object, so the command exits with `augmentation artifact ... does not exist` and writes no
spec. Do not create a stand-in file, and do not mark the step while there is no spec. Only when the
printed domain is `generic`, the run stopped with exactly that error and `forge/next.py` still
prints `status=active step=spec-authoring`, run the same command without those two flags, tell the
user you did, and mark the step with the spec it wrote as evidence. If the printed command already
omits them, run it as printed. A `forge/next.py` exit 3 or `status=stopped` is a real stop, even
with `spec-authoring` still pending: never override it. Strict validation still applies. For any
other domain or any other failure the stop is correct: for a plugin domain, run that plugin's emit
step; otherwise fix the cited cause.
