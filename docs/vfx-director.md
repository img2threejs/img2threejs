# Weapon VFX director

This optional loop plans and checks the action on an existing procedural weapon. It takes the
sculpt spec, the user's request, module metadata and local captures. The host model looks, directs
and records decisions. The Python 3.10+ commands use only the standard library; no API key, judge,
network, image upload or package install. This loop does not replace reconstruction, reference
admission or the existing Forge gates. It does not render frames or implement the action for you.

## 1. Brief the weapon and resolve sockets

Read [the craft notes](../grimoire/vfx/craft.md). View the admitted reference if permitted, then
write any visual observations not already carried by the sculpt spec. The examples below are one
worked example for the Forge fixture catalogue. The sculpt input below is complete for the
director exercise, not a complete reconstruction spec. For a real weapon, use its own sculpt spec
and replace all example ids, estimates and observations with evidence from that weapon.

`object-sculpt-spec.json`:

```json
{
  "preSpecAssessment": {"objectClass": {"primaryType": "warhammer"}},
  "componentTree": [
    {"id": "head", "role": "head", "actionProfile": {"sockets": [
      {"id": "strike", "localPosition": [0, -0.3, 0]},
      {"id": "inlay", "localPosition": [0, 0, 0.2]},
      {"id": "neck", "localPosition": [0, 0, 0]},
      {"id": "crown", "localPosition": [0, 0.3, 0]}
    ]}},
    {"id": "handle", "role": "grip", "actionProfile": {"sockets": [
      {"id": "grip", "localPosition": [0, -0.7, 0]}
    ]}}
  ],
  "materials": [{"id": "steel", "name": "Dark steel", "baseColor": "#33373a"}]
}
```

`observations.json`:

```json
{
  "massFeel": {"value": "Head-heavy, slow to redirect", "source": "inferred", "evidence": "Head silhouette is much wider than the shaft"},
  "motifs": [{"value": "Zigzag etching", "source": "observed", "evidence": "Face center, visible in the reference"}],
  "bindings": {"grip": "handle:grip", "strike": "head:strike"},
  "requiredSockets": {"head:inlay": "Emit the first branches from the etched channel"}
}
```

`class`, `strikingPart` and `grip` accept the same `value`/`source`/`evidence` shape. Use `observed`
only for details you actually see. `massFeel` must use `"source": "inferred"`: you can see the
head-to-shaft proportions, not the actual weight. With no observations, class and roles are taken
from sculpt data as inferences, unresolved claims stay `unknown`, and no visual motifs are
asserted. Materials are sculpt estimates, not reference photometry. `bindings` disambiguates
grip/strike sockets. Use `requiredSockets` for any other weapon mounts. Both require
`component-id:socket-id` with an existing component id. The brief inventories actual
`componentTree[].actionProfile.sockets[]` with a local position; a different model's `head` or
`handle` id is not automatically valid.

Set `REQUEST` to the original user request. For this exercise, use
`REQUEST='Create a detailed thunder warhammer with a readable windup and a heavy impact.'`.

```sh
python3 forge/vfx/brief.py object-sculpt-spec.json --request "$REQUEST" \
  --evidence observations.json --out weapon-brief.json
```

Each `socketTasks` item is work to do, not a socket you can target. Place these mounts in the sculpt
spec and generated runtime, confirm their orientation and movement, then regenerate the brief.
Bind a floor or scene landmark separately: scene mounts are not weapon sockets.

## 2. Write and validate the plan

For the worked example, use the [fixture catalogue](../forge/tests/fixtures/vfx/catalogue.json):

```sh
cp forge/tests/fixtures/vfx/catalogue.json vfx-catalogue.json
```

For a real weapon, export the catalogue from the trusted local integrated checkout instead
(Node.js 18+, no dependencies). This needs the action runtime in `runtime/vfx`; without it the
exporter stops with `missing runtime module core.mjs`:

```sh
node forge/vfx/export_catalogue.mjs runtime/vfx --out vfx-catalogue.json
```

The exporter imports thirteen named `.mjs` modules, verifies each `META.id`, and writes
`{ "modules": [META, ...], "quality": QUALITY }` using `QUALITY` from `core.mjs`. The output must be
outside the runtime folder, also when a folder link leads into it. An output that is itself a
symbolic link, even a broken one, or a file with more than one hard link is refused. The modules
are `lightning`, `fire`, `smoke`, `weapon-trail`, `shockwave`, `destruction`, `energy`, `particles`,
`atmosphere`, `spirit`, `camera-fx`, `sound` and `wind`.

Select only effects that serve the actual weapon; do not use fixture parameters in production.

| Field | Version 1 plan contract |
| --- | --- |
| `version`, `duration` | `1`, positive total action seconds. |
| `beats[]` | Exactly `anticipation`, `commitment`, `contact`, `consequence`, `aftermath`, in order. Each row has `id`, `at` (first at `0`; every window at least 1/30 s), `intent` and optional `sample` (inside the window, defaults to `at`). Choose `sample` for a readable pose. |
| `sceneAnchors` | Map a name like `ground` to `{"space":"world","placement":"Static floor point at impact"}`. Bind it to a real independently placed Object3D. A mount that moves with the weapon belongs in the brief as a socket, never in this map. |
| `cues[]` | `id`, `at`, `module`, `anchor` and `params`. Use a brief socket or world-space anchor and parameters from the module's `META`. Omitted parameters use its defaults. A `weapon-trail` row also needs `trailSockets: {base, tip}` naming distinct weapon sockets. Start a visible cue in anticipation. On each tier, a cue with nonzero estimated cost must start in the contact window or start earlier and still be live at contact, by more than 0.0001 s. From contact onward, cues with nonzero cost on any tier must spread over at least 1/30 s. A cue live across contact counts as starting at contact; zero-cost cues do not count. |
| `hits[]` | All earlier hits in chronological order, ending at the contact beat's start. Each has `at` and planned `strength` in `(0,1]`. The finisher must strictly exceed every earlier hit. This is direction intent, not a judgment based on the rendered output. |
| `camera` | A framing/motion intent keyed by each beat id. |
| `hitStop` | `{at, duration}`; starts at contact, lasts at most 250 ms and ends before or at consequence (0.0001 s late is allowed there, but never more than 250 ms in total). `0` is valid for a reduced-motion action. |
| `soundLayers[]` | `{cue, role}` for every `sound` cue exactly once: `charge`, `foley`, `transient`, `body`, `debris`, `tail` or `air`. Use `[]` for deliberate silence. Runtime SFX only, not a music score. |
| `budgets`, cue `cost` | Each has `mobile`, `desktop`, `cinematic`. Budgets specify `particles`, `lights`, `debris`, `postScale`; visual cues estimate the same resources (omit zero fields). Sound cues have no visual cost. |

The planner sweeps cue lifetimes `[at, at + duration)` (clipped to action end). Concurrent
particles/lights/debris add, while `postScale`, a resolution ratio, takes the largest active value.
Peak estimates must fit within the authored budget, and authored budgets within exported QUALITY.
Beat windows, the stagger and the end of the hit-stop allow 0.0001 s for rounded times. Costs are your own
estimates: the planner cannot tell that a one-particle finisher is too weak, and the frame review
only measures what was rendered.
An estimate is not a device measurement: check live counters and draw calls/triangles in the
integrated viewer, especially with overlapping effects. Do not infer FPS.

`draft.json`:

```json
{
  "version": 1,
  "duration": 1.5,
  "beats": [
    {"id":"anticipation","at":0,"sample":0.27,"intent":"Charge travels uphill through the etched face"},
    {"id":"commitment","at":0.4,"sample":0.5,"intent":"Grip leads a short arc; the head catches up"},
    {"id":"contact","at":0.6,"sample":0.64,"intent":"The flat face lands square on the floor"},
    {"id":"consequence","at":0.68,"sample":0.84,"intent":"The floor breaks first, dust follows"},
    {"id":"aftermath","at":1.15,"sample":1.28,"intent":"The tail falls away and reveals the head"}
  ],
  "sceneAnchors": {"ground":{"space":"world","placement":"Floor point touched by the striking socket"}},
  "hits": [{"at":0.6,"strength":1}],
  "cues": [
    {"id":"charge","at":0.1,"module":"energy","anchor":"head:inlay","params":{"shape":"vein"},"cost":{"mobile":{"particles":180},"desktop":{"particles":480},"cinematic":{"particles":900}}},
    {"id":"branch","at":0.6,"module":"lightning","anchor":"ground","params":{"branches":6,"color":"#aaddff"},"cost":{"mobile":{"particles":1000,"lights":1},"desktop":{"particles":2600,"lights":2},"cinematic":{"particles":7000,"lights":3}}},
    {"id":"fracture","at":0.68,"module":"destruction","anchor":"ground","params":{},"cost":{"mobile":{"particles":100,"debris":30},"desktop":{"particles":500,"debris":130},"cinematic":{"particles":1800,"debris":300}}},
    {"id":"dust","at":0.74,"module":"smoke","anchor":"ground","params":{"duration":0.65},"cost":{"mobile":{"particles":500},"desktop":{"particles":2200},"cinematic":{"particles":5500}}},
    {"id":"crack","at":0.6,"module":"sound","anchor":"ground","params":{"gain":0.62}},
    {"id":"thunder","at":0.73,"module":"sound","anchor":"ground","params":{"duration":0.5,"gain":0.48}},
    {"id":"swing","at":0.45,"module":"weapon-trail","anchor":"head:strike","trailSockets":{"base":"head:neck","tip":"head:crown"},"params":{"duration":0.15},"cost":{"mobile":{},"desktop":{},"cinematic":{}}}
  ],
  "soundLayers": [{"cue":"crack","role":"transient"},{"cue":"thunder","role":"tail"}],
  "camera": {
    "anticipation":"Hold a three-quarter silhouette",
    "commitment":"Follow the grip and keep the head in frame",
    "contact":"Keep the strike point steady",
    "consequence":"One short decay away from the strike",
    "aftermath":"Return to the home shot"
  },
  "hitStop": {"at":0.6,"duration":0.045},
  "budgets": {
    "mobile":{"particles":1600,"lights":2,"debris":30,"postScale":0.25},
    "desktop":{"particles":7200,"lights":4,"debris":135,"postScale":0.5},
    "cinematic":{"particles":21000,"lights":7,"debris":400,"postScale":1}
  }
}
```

```sh
python3 forge/vfx/plan.py create draft.json --brief weapon-brief.json \
  --catalogue vfx-catalogue.json --out vfx-plan.json
python3 forge/vfx/plan.py validate vfx-plan.json --brief weapon-brief.json \
  --catalogue vfx-catalogue.json
```

Create writes only a passing draft; it never makes aesthetic decisions. Both commands print peak
estimates and `keyTimes` (the exact beat samples and `end`). At runtime, resolve `anchor` to its
Object3D and map each row to `{at, anchor, vfx: {[module]: params}}`, or the audio adapter's
`{at, anchor, sound}` event. Preserve equal-time author order and supply `sampleBlade` from the two
named weapon sockets at the requested absolute time, not the last drawn pose. For a travelling
[wind blade](vfx/wind.md), bind a static launch point or supply `sampleWind` from its socket at
the cue time. Author pose, camera and hit-stop on the same clock, and test random seek, replay,
stop, reduced motion and sound unlock.

## 3. Review frames, then review the action

Capture the exact action directly at each time for each delivered tier (mobile at 390 CSS pixels
wide, including the controls; record renderer/device and viewport). Use opaque, noninterlaced
8-bit PNGs, with overlays outside the cropped measurement view. Save files in the run workspace.
The manifest is `{ "quality": "mobile", "frames": [...] }`. Include `0`, exact action duration,
and samples with at most a 1/24-second gap (plus 0.0001 s for rounding) across the full sequence. A 30 Hz sequence with the five
exact `keyTimes` inserted is sufficient. Each row is `{ "at": 0.64, "beauty": "0640.png" }`.
For every beat sample and at the end also supply:

- `clean`: matching pose, camera, base lights and exposure, but all action-FX groups, added effect
  lights and post effects off. Don't remove base scene lighting.
- `subject`: binary white mask of the expected *visible, FX-off* weapon at that view, black elsewhere.
  Include the weapon only, preserve scene occlusion, disable antialiasing for this pass.

Paths are relative to the manifest and cannot leave its directory. `clean` and `subject` must not
be any beauty file in the manifest, directly or through a link. A byte copy of a beauty frame cannot
be detected, because an honest clean end frame looks the same. Keep the weapon sharp and in the same
pose in `beauty` and `clean`: motion blur, defocus or a camera offset at the outline reads as an
unclear weapon. All captures must share image dimensions and be opaque. Frame rendering
remains the application's responsibility. The end sample must come from the same clock's clear
path, not from an independently constructed idle shot.

Save this manifest as `round-0/frames.json` alongside the PNGs named in it:

`frames.json`:

```json
{
  "quality": "mobile",
  "frames": [
    {"at":0,"beauty":"b00.png"},
    {"at":0.03333333,"beauty":"b01.png"},
    {"at":0.06666667,"beauty":"b02.png"},
    {"at":0.1,"beauty":"b03.png"},
    {"at":0.13333333,"beauty":"b04.png"},
    {"at":0.16666667,"beauty":"b05.png"},
    {"at":0.2,"beauty":"b06.png"},
    {"at":0.23333333,"beauty":"b07.png"},
    {"at":0.26666667,"beauty":"b08.png"},
    {"at":0.27,"beauty":"b09.png","clean":"c09.png","subject":"m09.png"},
    {"at":0.3,"beauty":"b10.png"},
    {"at":0.33333333,"beauty":"b11.png"},
    {"at":0.36666667,"beauty":"b12.png"},
    {"at":0.4,"beauty":"b13.png"},
    {"at":0.43333333,"beauty":"b14.png"},
    {"at":0.46666667,"beauty":"b15.png"},
    {"at":0.5,"beauty":"b16.png","clean":"c16.png","subject":"m16.png"},
    {"at":0.53333333,"beauty":"b17.png"},
    {"at":0.56666667,"beauty":"b18.png"},
    {"at":0.6,"beauty":"b19.png"},
    {"at":0.63333333,"beauty":"b20.png"},
    {"at":0.64,"beauty":"b21.png","clean":"c21.png","subject":"m21.png"},
    {"at":0.66666667,"beauty":"b22.png"},
    {"at":0.7,"beauty":"b23.png"},
    {"at":0.73333333,"beauty":"b24.png"},
    {"at":0.76666667,"beauty":"b25.png"},
    {"at":0.8,"beauty":"b26.png"},
    {"at":0.83333333,"beauty":"b27.png"},
    {"at":0.84,"beauty":"b28.png","clean":"c28.png","subject":"m28.png"},
    {"at":0.86666667,"beauty":"b29.png"},
    {"at":0.9,"beauty":"b30.png"},
    {"at":0.93333333,"beauty":"b31.png"},
    {"at":0.96666667,"beauty":"b32.png"},
    {"at":1,"beauty":"b33.png"},
    {"at":1.03333333,"beauty":"b34.png"},
    {"at":1.06666667,"beauty":"b35.png"},
    {"at":1.1,"beauty":"b36.png"},
    {"at":1.13333333,"beauty":"b37.png"},
    {"at":1.16666667,"beauty":"b38.png"},
    {"at":1.2,"beauty":"b39.png"},
    {"at":1.23333333,"beauty":"b40.png"},
    {"at":1.26666667,"beauty":"b41.png"},
    {"at":1.28,"beauty":"b42.png","clean":"c42.png","subject":"m42.png"},
    {"at":1.3,"beauty":"b43.png"},
    {"at":1.33333333,"beauty":"b44.png"},
    {"at":1.36666667,"beauty":"b45.png"},
    {"at":1.4,"beauty":"b46.png"},
    {"at":1.43333333,"beauty":"b47.png"},
    {"at":1.46666667,"beauty":"b48.png"},
    {"at":1.5,"beauty":"b49.png","clean":"c49.png","subject":"m49.png"}
  ]
}
```

```sh
python3 forge/vfx/review.py vfx-plan.json --brief weapon-brief.json --catalogue vfx-catalogue.json \
  --frames round-0/frames.json --sheet round-0/contact.png --out round-0/review.json
```

The first run above produces evidence and exits `1` even if the measurements are clean. Read the
saved sheet: two rows of three frames (beats left to right and top to bottom, then end), and below them
the weapon area at contact, enlarged, with `clean` on the left and `beauty` on the right. Check the
individual images and watch playback. Thresholds and measurements are in the report; don't retouch evidence or cut the
test window to hide a flag. Each flag has `code`, `at`, `value` and `where`: the beat name for beat
measurements, otherwise the time.

| Flag | Raised when | Can be accepted |
| --- | --- | --- |
| `clipped-white` | More than 18% of a frame has R, G and B all at 250 or above. | No |
| `black-frame` | At least 98% of a frame has luma 8 or below. | No |
| `strobing` | At least 60% of the frame changes at the same moment, back and forth at least seven times in under one second: three flashes and possibly a fourth. | No |
| `end-residue` | More than 2% of the end frame differs from `clean` by 20 levels in R, G or B. | No |
| `subject-obscured` | The weapon may be hard to see. `signs` lists why: `few-pixels-kept` (under 35% of its pixels stay within 48 luma levels of `clean`), `low-visibility` (`subjectVisibility` below 0.6), `low-contrast` (`edgeContrast` below 6 levels), `one-straight-edge` (all contrast left at the outline lies on one straight line). | Yes |
| `brief-flicker` | At least 60% of the frame changes at least five times in under one second, for example a triple stroke, or a charge flash and a double stroke. Not repeated for a burst that is already `strobing`. | Yes |
| `partial-flicker` | At least 25% of the frame is in places that each change at least seven times in under one second, but not together. Not repeated during `strobing`. | Yes |
| `weak-contact-contrast` | Contact differs from its clean frame by less than 2 points (of 100) more than commitment does. | Yes |
| `weak-motion` | Commitment or contact differs from the previous beat by under 1% on average. | Yes |

**Flicker.** The frame is divided into at most 24 × 24 blocks. Each block follows its average R, G and
B and its relative luminance (linear light from sRGB). A change counts when R, G or B moves 55 of 255
levels, or relative luminance moves 0.10, away from the last turning point, however many samples that
takes. A flash is two opposing changes. When several of the four move together, or one after the other
in the same direction, that is one change. Alternating red and cyan flashes are therefore one series,
red/blue and red/green swaps of equal luma are caught, and a white flash that fades through orange is
one flash.

The hard stop needs at least 60% of the frame to change at one moment, within one 24 Hz sample. Blocks
may go opposite ways, so two halves flashing in turn count. A small arc that sweeps across the frame
after a triple stroke does not become a fourth full-frame flash; it raises `partial-flicker` at most.
A slow exposure change (one that takes more than about 1/6 s to move one step) before or after three
strokes does not count as part of a fourth flash either; the strokes stay `brief-flicker`. That time is
sampled and allows for noise, so a sky that recovers in about 200 ms right after three strokes can still
count as fast; 300 ms or longer is safer. A single flash
and a double stroke raise nothing by themselves, but every change within the same second counts: a contact
flash followed by a full-frame triple stroke is four flashes.

Three flashes are six changes. The script does not wait for an eighth change to prove a fourth flash: it
treats seven fast changes conservatively as a possible fourth flash, because waiting would miss steady
flashing just above three per second. One case is exempt: an unmatched ramp, such as a sky that dims over
120 or 200 ms before exactly three strokes. It is unmatched when nothing in that place changed during the
second before it, and a ramp when it takes longer than one 24 Hz sample (about 0.04 s). The strokes then
stay `brief-flicker`, which you can accept with a reason. A jump cut in place of the ramp still counts. So
does the ramp if another fast change follows within a second of the third stroke, or a slow one after
strokes that did not go a full step past the level the ramp came from: that is a fourth flash fading out.
A fourth light that comes on and stays lit for over a second is only `brief-flicker`, because it looks the
same as a ramp and three dark strokes: check it yourself.

**Weapon visibility.** The script cannot tell whether a weapon is visible, so it asks you. Every visual
record must answer `weaponAtContact`, whatever the measurements say. `subject-obscured` only marks a
frame that needs a closer look and a reason of its own. `subjectVisibility` takes the contrast across the
mask edge, subtracts the contrast inside the weapon, and divides by the same number from `clean`. If
the weapon's own detail matches `clean` more strongly than its outline does, that match is used.
Contrast is the largest R, G or B difference, capped at 24 levels. The numbers are ratios of change,
not of readability: 1 means as clear as `clean`, which may itself be unreadable. A sharp weapon with a
glowing rim can score near 0, and a background edge behind a hidden weapon can score near 1.

After looking, write `round-0/visual.json`. Replace the example hash with `captureSha256` from
this capture's report, and write fresh observations: time, feature and location for every beat.
Use your own reviewer id and choose `pass` or `refine`. Beat names, numbers and words made of one
repeated character are ignored in notes. What remains needs three different words and 12 letters, or
8 characters (5 different) in scripts written without spaces, such as Chinese, Japanese or Thai. The
notes must differ from each other in more than the ignored parts.

Answer `weaponAtContact` from the enlarged pair on the sheet. Compare the two sides: is the weapon that
`clean` shows on the left still there in `beauty` on the right? Set `visible` to `true` or `false`, name
`where` in the crop you see it or miss it (at least one letter or number, in any language), and give
`evidence`, which follows the same length rule. A missing or empty answer blocks. So does `visible: false`: record it with `"decision": "refine"` and
fix the shot. `captureSha256` binds the answer to this capture, so a new capture needs a new answer.
Records made before this version need `weaponAtContact` and a fresh measurement (rerun `review.py`).
Keep old iteration archives unchanged, and start a new iteration record after measuring again.

The script does not judge whether your observations are true. Unknown fields and refused notes are named in the output and under
`visual.problems`. Inspect the idle reset and verify audible sync separately if the output has sound.

`visual.json`:

```json
{
  "captureSha256": "0000000000000000000000000000000000000000000000000000000000000000",
  "reviewer": "local-visual-reviewer",
  "decision": "pass",
  "beats": {
    "anticipation": "At 0.27s the head silhouette is readable above the darker shaft.",
    "commitment": "At 0.50s the grip leads the face through frame center.",
    "contact": "At 0.64s the lower edge reads against the bright floor strike.",
    "consequence": "At 0.84s the floor debris has cleared the front bevel.",
    "aftermath": "At 1.28s the hammer face is clear and the view holds steady."
  },
  "weaponAtContact": {
    "visible": true,
    "where": "Center of the right-hand crop, head on the floor line",
    "evidence": "Head corners and both haft edges stand clear of the strike light."
  },
  "acceptedFlags": {}
}
```

To accept a flag that the table allows, use its code as a key under `acceptedFlags` and write a
reason supported by the current evidence. One reason covers one flag. If a code was flagged once, a
sentence is enough: `"brief-flicker": "Three lightning strokes, then the sky stays dark."` If it was
flagged at several places, give each its own reason, keyed by the flag's `where`:

```text
"subject-obscured": {
  "contact": "The bolt relights the hammer, but the front and side bevels remain visible.",
  "consequence": "Dust crosses the lower bevel while the face stays clear."
}
```

Every reason must be different, also from the contact `evidence`, and follows the same length rule as the notes. A place left out
still blocks. The contrast proxy measures the boost over commitment and motion counts camera and
lighting too; explain why the effect still reads, not why a gate is inconvenient. Unmeasured codes or
places, too-short or repeated reasons and hard-stop acceptances are refused. A passing report
preserves the measured flags and lists accepted reasons.

Rerun the same command with `--visual-review round-0/visual.json`. Keep the same report and sheet
paths: the second call hashes the inputs and reuses verified measurements and sheet if unchanged,
without decoding PNGs again. On one local run with 50 synthetic 390 × 844 beauty frames and six
clean/mask pairs, cold measurement took 18 seconds; the unchanged review took 0.1 seconds. A 60 Hz
sequence cost the same per frame. PNG filters, CPU load and capture resolution affect cold time.
Exit `0` requires a capture-bound passing visual record and no unaccepted flags. Exit `1` is a
rejected plan or blocked review; exit `2` is invalid CLI/capture/read input. A stale or absent
visual file cannot confer a pass. No output may alias an input, including any source frame.

### What the script cannot detect

This is not a photosensitivity certification, and a run with no flags does not prove the action is
safe or readable. Watch playback for the following:

- **A weapon that is not there.** Smoke, a ledge or a weapon-shaped glow can produce outline contrast
  without a weapon and may raise no flag. Your answer about contact is a statement, not a measurement.
  A weapon hidden between the beat samples is not looked at by anyone unless you do.
- **Rates close to three flashes per second.** A steady 3 Hz is at the limit. From about 2.8 to 3.05 Hz
  the result depends on where the samples fall and on whether the flashing starts or stops part-way
  through a cycle, which adds a seventh change: the same effect may be `brief-flicker` or `strobing`.
  Changes that span one second to within 0.0001 s count as a full second. Add samples at each
  flash start and end if you are near the limit.
- **Small or local changes.** Changes below both steps, flashing under 25% of the frame, brief bursts
  under 60%, and patterns finer than a block that cancel out in its average. There is no separate,
  lower limit for saturated red.
- **Flashes that sweep.** Large areas that flash at different moments, more than one 24 Hz sample
  apart, are reviewable, not a hard stop.
- **Anything between samples,** such as a rate at or above half the capture rate. At 24 or 30 Hz a stroke
  that fades within about 0.04 s can lose its peak and go uncounted; 60 Hz samples are safer.
- **Repeats.** Flashes that only build up when the action loops or replays.

## 4. Bound the correction loop

Keep every round's captures/plan/review in a different directory. At a fixed tier, initialize from
a measured baseline that has a visual record (`refine` is valid while working). Strengthen one
specific cause in the weakest beat and recapture the whole action, not just the corrected still.

```sh
python3 forge/vfx/iterate.py init vfx-iterations.json --baseline round-0/review.json \
  --max-rounds 3 --weakness 'The head passes too high over the floor on contact'
python3 forge/vfx/iterate.py record vfx-iterations.json --after round-1/review.json \
  --beat contact --change 'Lower the strike pose around the grip pivot' \
  --before-evidence 'At 0.64s the contact edge floats above the cavity' \
  --after-evidence 'At 0.64s the face reaches the cavity; debris still hides the bevel' \
  --choice keep --weakness 'Debris still hides the lower bevel'
```

`before` is always the current best round. Each command checks the new report, and `record` also checks
the baseline and every earlier round, rejected ones included. Their files must be unchanged, their
measurements and contact sheet must match the checksum `review.py` wrote, and their visual record must be
one `review.py` accepts: reviewer, five notes, contact answer and reasons. Keep the folders of
rejected rounds until the loop ends. The checksum covers the measurements and the sheet, not the visual
record, and is not a signature: it catches stale or edited files, not a determined forgery. The source
frames are not read again. Each round needs a new report and a new capture: the same file, a link to it or
a copy of an earlier round is refused. The model chooses `keep` or `revert` after looking at
both; numeric metrics do not rank creative quality, but keep the passing round whenever only
one passes. At the round cap, stop, retain the best and report the exact remaining weakness. To finish
early, use `--weakness ''` only when the retained round passes and no issue remains in scope.
Report desktop/mobile separately; a desktop pass does not confer a mobile pass. Report playback,
audio and runtime measurements separately from the director's image checks.
