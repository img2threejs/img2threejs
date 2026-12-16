# Construction studies

A lens and a pocket radio, built as editable Three.js geometry. These are independent worked examples, not the single-image reconstruction workflow, a new build gate, or claims of fidelity. They use spec units: the lens barrel radius and radio enclosure width define relative scale; millimeters per unit are unknown. The references informed visible proportions, material regions, and part layout. Hidden surfaces, mechanics, markings, and finishes are original design choices or inferences.

## Run in a disposable local copy

Use Python 3.10+, a local Three.js project (Three r169 or r186) with `three` in its `node_modules`, and a
WebGL browser. No package install, companion showcase, image or mesh download, provider, or CDN is needed.
Set the two folders as absolute paths: `IMG2THREEJS_ROOT` is the published skill checkout and
`THREE_PROJECT` is your project.

```sh
export IMG2THREEJS_ROOT=/absolute/path/to/img2threejs
export THREE_PROJECT=/absolute/path/to/your/three-project
```

Paste the next block as one piece. Each step needs the one before it, so the first failure stops the
rest, and nothing is written where your terminal started. It makes a new temporary copy, links your
local `three` into it and generates both descriptors there. It prints the copy's path; keep it.

```sh
three=$(cd "${THREE_PROJECT:?set THREE_PROJECT}/node_modules/three" && pwd -P) &&
test -f "$three/build/three.module.js" &&
test -f "${IMG2THREEJS_ROOT:?set IMG2THREEJS_ROOT}/forge/stage2_spec/detail_shapes.py" &&
studio=$(mktemp -d) &&
cp -R "$IMG2THREEJS_ROOT/grimoire/build/studies/." "$studio/" &&
mkdir "$studio/node_modules" &&
ln -s "$three" "$studio/node_modules/three" &&
PYTHONPATH="$IMG2THREEJS_ROOT/forge/stage2_spec" python3 -B "$studio/lens_parts.py" > "$studio/lens-parts.mjs" &&
PYTHONPATH="$IMG2THREEJS_ROOT/forge/stage2_spec" python3 -B "$studio/radio_parts.py" > "$studio/radio-parts.mjs" &&
echo "Studies copied to $studio"
```

Then serve only that copy, on this computer only:

```sh
python3 -B -m http.server 8000 --bind 127.0.0.1 --directory "${studio:?run the copy block first}"
```

Open <http://127.0.0.1:8000/>. If the port is taken, use another number in both places. Press Ctrl-C to
stop; delete the copy when you are done. Pick the object in the page, then use the views and controls
below.

## Look around

| Control | What it does |
| --- | --- |
| Fixed | A pose estimated from the public photo. The other four angles (Front, Right, Rear, Left) frame the whole object. |
| Close-up | Side-on, near the rims, ribs and flutes. |
| Optics (lens) | Lifts the cap so the glass and iris are in view. The detail slider moves to 1 and a note says so. Drag to orbit and the cap stays lifted with its note. Pick another named view and the slider returns to where it was, unless you moved it yourself meanwhile. |
| Grille (radio) | Looks straight at the speaker panel. It does not move the detail slider. |
| Clay | One neutral surface for every part: colour and printed marks are hidden, glass turns faint and the ambient light drops, so the key light can model the relief. Geometry and camera stay put. |
| **Lift the cap** or **Turn the tuner** | Poses the model's own moving part. Zero is rest. |
| **Move the key light** | Swings the light. Geometry, camera and printed marks stay put. |

Open `?model=radio&view=inspect` to land on the Grille. `model` is `lens` or `radio`, and `view` is
`fixed`, `front`, `right`, `rear`, `left`, `macro` or `inspect`. Anything else falls back to the lens
and Fixed. `?model=lens&view=fixed&clean=1` fills the window with just the canvas.

Use Clay for shape, not as proof of a hole. It hides print and keeps glass faint, so a dark disk may
read as an opening whether or not it is cut through. Settle that with the ray probe in
[the construction guide](../detail_construction.md#when-a-real-opening-looks-filled).

To compare the lit and clay views of one pose, keep the window size and do not orbit between captures.
The clean page has no buttons, but the browser console reaches the same controls through
`window.__IMG2THREEJS_VIEWER__`, which exposes `setView`, `setDetail`, `setLight`, `setClay`, `select`
and `render`, plus `model`, `scene`, `camera` and `renderer`:

```js
const viewer = window.__IMG2THREEJS_VIEWER__;
viewer.setLight(0.35); viewer.setDetail(0); viewer.setView('fixed');
viewer.setClay(false);  // capture the lit view
viewer.setClay(true);   // capture the clay view
```

What to look for:

- Lens, Fixed: an asymmetric silhouette and distinct stepped rings, each rim bevelled.
- Lens, Close-up: the highlight running along a rim and across ribs that start at the same phase.
- Lens, Optics: stacked glass and swept iris leaves, with no opaque disc where the optics belong.
- Radio, Grille: round bores in the sheet with a recessed dark backing seen through them. At a steep
  angle the bores can close and show only sheet. That is the bore walls and the sheet depth at work.
- Both, Clay: relief that survives with the print gone. A feature that vanishes was painted on.

To reuse a study in a local project, import its named `createLensModel` or `createRadioModel` factory
with its prepared descriptor and `geometry.mjs`. The viewer is optional. The factories return ordinary
Three.js groups, with +Y up and +Z forward. The shared adapter uses the Python fragments as authored:
sleeves and grip rings are about +Y (rotate by +π/2 around X for +Z), and plates extrude from zero
along +Z. `userData.setDetail(0)` restores the rest position; `setDetail(1)` exposes the optics or
turns the tuner.

## What to try

Change one thing, then check that only that thing changed. Each script's `--help` states the accepted
range of its count. Run these in the copy. A failed run leaves your earlier descriptor untouched, and
the `.next.mjs` file it may leave behind is overwritten by the next run.

```sh
cd "${studio:?set studio to the copy path printed above}" && test -f lens_parts.py &&
PYTHONPATH="${IMG2THREEJS_ROOT:?set IMG2THREEJS_ROOT}/forge/stage2_spec" python3 -B lens_parts.py --grip-count 72 > lens-parts.next.mjs &&
mv lens-parts.next.mjs lens-parts.mjs

cd "${studio:?set studio to the copy path printed above}" && test -f radio_parts.py &&
PYTHONPATH="${IMG2THREEJS_ROOT:?set IMG2THREEJS_ROOT}/forge/stage2_spec" python3 -B radio_parts.py --flutes 28 > radio-parts.next.mjs &&
mv radio-parts.next.mjs radio-parts.mjs
```

The server keeps running, so use a second terminal. There, set `IMG2THREEJS_ROOT` again and set `studio`
to the path printed earlier. Reload the page, and hard-reload if the old count is still showing.

| Do this | What should change | What should stay fixed |
| --- | --- | --- |
| Regenerate with `--grip-count 72` (48 to 108) | Rib count of the lens grip ring | Barrel section, other rings, cap, optics, the radio |
| Regenerate with `--flutes 28` (20 to 56) | Flute count on the tuner | Cabinet, grille, dial glazing, the lens |
| Slide **Lift the cap** or **Turn the tuner**, then return it to zero | The cap clears the optics, or the tuner turns with its pointer | Model origin, barrel, cabinet and seats; zero restores rest |
| Slide **Move the key light** | Highlights travel over rims, steps and grip ridges | Geometry, camera and printed marks |
| Press **Clay**, then press it again | Colour and print drop out, then return | Every outline, step, cutout and the camera |

`lens.mjs` (`createLensModel`) and `radio.mjs` (`createRadioModel`) place the parts. Each root sits at
the origin, parts have stable English names, and a moving part has its own local origin. Shared sleeve
and plate sections are constructor arguments in `lens_parts.py` and `radio_parts.py`; shapes specific
to one model are written in its factory. Move a part origin and the whole part should follow. Change a
section value, regenerate, and check that the edited rim moved while neighbouring parts still meet it.

Move the key light first: a real rim or step catches a highlight that travels along its edge, while a
printed mark only brightens or dims with the surface around it. That alone does not prove depth,
because a normal or bump map also shifts its highlight, so orbit as well. A real step or cutout has
parallax: its side wall appears from one side and hides from the other, and whatever is behind an
opening slides against the rim. A printed mark stays on its surface from every angle and never gains a
side wall. The viewer casts no shadows, so judge by highlights, side walls and occlusion.

## Carry it to your own object

Use your own photo or design, not these models' shapes. For example:

> Build this desk lamp from my photo as editable procedural Three.js, no mesh providers. Give the
> shade a real turned lip, cut the cord opening through the base and let the dimmer turn on its own
> axis. Show a grazing-light close-up and an orbit, and list what you observed and what you inferred.

Name a datum and an origin for each moving part. Then choose by form: a lathe section for turned
parts, an outline with holes for flat openings, a budgeted repeat for regular grips, and a loft, sweep
or explicit mesh for the rest. A plush seal is the counterexample: it sags, creases and has no axis of
revolution, so a revolved profile would be wrong. Build it as one welded body with
[implicit SDF modeling](../implicit_sdf_modeling.md) and model the seams that break its outline.
[Close-up detail construction](../detail_construction.md) covers each step.

Borrow the habits of each study, not its shapes:

- From the lens, build an inspect pose for any part that hides something. The cap lifts away and the
  glass stack and iris stay real geometry behind it, with no opaque plug standing in. A hinged lid
  opened to its pin and seat, a battery hatch removed to show its contacts, or a lamp shade lifted off
  its bulb and socket follows the same pattern: the moving part has its own origin, one value from 0 to
  1 poses it, and rest comes back at zero. Give any other light a raking angle along the feature you
  care about, then hold it still while you compare.
- From the radio, make a flat panel with a field of real bores and put the recessed backing in as
  separate geometry. A vent, mesh, fan guard or slotted cover works the same. Check it straight on,
  then at an angle, and compare Clay with the lit view.

## Studies versus your own model

The prepared studies need only Python 3.10+, a local Three.js project and a WebGL browser: no mesh
generator, account, Jev, reference photo or skill state.

A skill run on your own object is a different job. It needs a reference image you may use, the local
checklist started with `--profile procedural-generic`, a sculpt spec that passes strict validation,
and saved screenshots reviewed pass by pass. It needs no mesh provider or Jev. Running a study
completes none of those steps. If `spec-authoring` stops on a missing augmentation file, read
[the known limitation](../detail_construction.md#if-the-generic-spec-authoring-command-stops).

## Public photo acknowledgements

Observed on 2026-12-14. Links are for attribution; the photos are not loaded by the viewer or shipped as assets.

- Lens: [Canon EF-S 18–55 mm Lens](https://commons.wikimedia.org/wiki/File:Canon_EF-S_18-55mm_Lens.png), Jonathan Zander, public domain.
- Radio: [Transistor radio TR-55 by Sony](https://commons.wikimedia.org/wiki/File:Transistor_radio_TR-55_by_sony.jpg), ブルーノ・プラス, CC0.
