# Weapon VFX director

This optional loop plans and checks the action on an existing procedural weapon. It takes the
sculpt spec, the user's request, module metadata and local captures. The host model looks, directs
and records decisions. The Python 3.10+ commands use only the standard library; no API key, judge,
network, image upload or package install. This loop does not replace reconstruction, reference
admission or the existing Forge gates. It does not render frames or implement the action for you.

## 1. Brief the weapon and resolve sockets

Read [the craft notes](../grimoire/vfx/craft.md). View the admitted reference if permitted, then
write any visual observations not already carried by the sculpt spec. Example `observations.json`:

```json
{
  "massFeel": {"value": "Head-heavy, slow to redirect", "source": "inferred", "evidence": "Head silhouette is much wider than the shaft"},
  "motifs": [{"value": "Zigzag etching", "source": "observed", "evidence": "Face center, visible in the reference"}],
  "bindings": {"grip": "handle:grip", "strike": "head:strike"},
  "requiredSockets": {"head:inlay": "Emit the first branches from the etched channel"}
}
```

`class`, `strikingPart` and `grip` accept the same `value`/`source`/`evidence` shape. Use `observed`
only for details you actually see. Physical weight is inferred; unobserved motifs are not invented.
With no observation input, class and roles are taken from sculpt data as inferences, unresolved
claims stay `unknown`, and no visual motifs are asserted. Materials are sculpt estimates, not
reference photometry. `bindings` disambiguates automatically recognized semantic grip/strike
sockets. Use `requiredSockets` for any other mounts the action needs. The brief inventories actual
`componentTree[].actionProfile.sockets[]` with a local position, as `component-id:socket-id`.

```sh
python3 forge/vfx/brief.py object-sculpt-spec.json --request "$REQUEST" \
  --evidence observations.json --out weapon-brief.json
```

Each `socketTasks` item is work to do, not a socket you can target. Place these mounts in the sculpt
spec and generated runtime, confirm their orientation and movement, then regenerate the brief.
Bind a floor or scene landmark separately: scene mounts are not weapon sockets.

## 2. Write and validate the plan

Author a draft JSON using the module catalogue exported by the integrated runtime. The catalogue
file is `{ "modules": [META, ...], "quality": QUALITY }`: all twelve module `META` objects,
unmodified; quality caps come from `runtime/vfx/core.mjs`. The supported modules are `lightning`,
`fire`, `smoke`, `weapon-trail`, `shockwave`, `destruction`, `energy`, `particles`, `atmosphere`,
`spirit`, `camera-fx` and `sound`. The Forge test [plan](../forge/tests/fixtures/vfx/thunder-hammer.json)
and [catalogue](../forge/tests/fixtures/vfx/catalogue.json) are synthetic contracts to copy for
shape, not the production parameter catalogue. Select only effects that serve this weapon.

| Field | Version 1 plan contract |
| --- | --- |
| `version`, `duration` | `1`, positive total action seconds. |
| `beats[]` | Exactly `anticipation`, `commitment`, `contact`, `consequence`, `aftermath`, in that order. Each row has `id`, `at` (strictly increasing window start, first at `0`), `intent` and optional `sample` (inside the window, defaults to `at`). Choose `sample` for a readable pose, not necessarily the first tick. |
| `sceneAnchors` | Map a name like `ground` to a placement description. In the runtime this name must resolve to a real, independently placed Object3D. |
| `cues[]` | `id`, `at`, `module`, `anchor` and `params`. `anchor` must exist in the brief or the scene map. Parameters must be in that module's `META`; omitted parameters use its own defaults. A `weapon-trail` row also needs `trailSockets: {base, tip}` naming distinct weapon sockets. Use distinct starts across visual cues, with a visible cue in anticipation and contact. |
| `hits[]` | All earlier hits in chronological order, ending at the contact beat's start. Each has `at` and planned `strength` in `(0,1]`. The finisher must strictly exceed every earlier hit. This is direction intent, not a judgment based on the rendered output. |
| `camera` | A framing/motion intent keyed by each beat id. |
| `hitStop` | `{at, duration}`; starts at contact, lasts at most 250 ms and ends before or at consequence. `0` is valid for a reduced-motion action. |
| `soundLayers[]` | `{cue, role}` for every `sound` cue exactly once: `charge`, `foley`, `transient`, `body`, `debris`, `tail` or `air`. Use `[]` for deliberate silence. Runtime SFX only, not a music score. |
| `budgets`, cue `cost` | Each has `mobile`, `desktop`, `cinematic`. Budgets specify `particles`, `lights`, `debris`, `postScale`; visual cues estimate the same resources (omit zero fields). Sound cues have no visual cost. |

The planner sweeps cue lifetimes `[at, at + duration)` (clipped to action end). Concurrent
particles/lights/debris add, while `postScale`, a resolution ratio, takes the largest active value.
Peak estimates must fit within the authored budget, and authored budgets within exported QUALITY.
An estimate is not a device measurement: check live counters and draw calls/triangles in the
integrated viewer, especially with overlapping effects. Do not infer FPS.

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
named weapon sockets at the requested absolute time, not the last drawn pose. Author pose, camera
and hit-stop on the same clock, and test random seek, replay, stop, reduced motion and sound unlock.

## 3. Review frames, then review the action

Capture the exact action directly at each time for each delivered tier (mobile at 390 CSS pixels
wide, including the controls; record renderer/device and viewport). Use opaque, noninterlaced
8-bit PNGs, with overlays outside the cropped measurement view. Save files in the run workspace.
The manifest is `{ "quality": "mobile", "frames": [...] }`. Include `0`, exact action duration,
and samples with at most a 1/24-second gap across the full sequence. A 30 Hz sequence with the five
exact `keyTimes` inserted is sufficient. Each row is `{ "at": 0.64, "beauty": "0640.png" }`.
For every beat sample and at the end also supply:

- `clean`: matching pose, camera, base lights and exposure, but all action-FX groups, added effect
  lights and post effects off. Don't remove base scene lighting.
- `subject`: binary white mask of the expected *visible, FX-off* weapon at that view, black elsewhere.
  Include the weapon only, preserve scene occlusion, disable antialiasing for this pass.

Paths are relative to the manifest and cannot leave its directory. All captures must share image
dimensions and be opaque. Frame rendering remains the application's responsibility. The end sample
must come from the same clock's clear path, not from an independently constructed idle shot.

```sh
python3 forge/vfx/review.py vfx-plan.json --brief weapon-brief.json --catalogue vfx-catalogue.json \
  --frames round-0/frames.json --sheet round-0/contact.png --out round-0/review.json
```

The first run above produces evidence and exits `1` even if the measurements are clean. Read the
saved 3×2 sheet (beats left to right and top to bottom, then end), check the individual images and
watch playback. The metrics are conservative proxies: clipped RGB highlights, near-black coverage,
large alternations within a short window, luma delta against the FX-off image, adjacent beat image
difference, luma retention inside the expected subject, and end residue against the FX-off end.
Contact contrast is the boost over the commitment beat, not raw whole-frame brightness. Bright
subject relighting can lower retention even without physical occlusion; motion counts camera and
lighting changes too. The strobe probe is not a photosensitivity certification. Thresholds and raw
measurements are in the report; do not retouch evidence or cut the test window to hide a flag.

After looking, write `round-0/visual.json`: `captureSha256` copied from the matching report;
`reviewer` (host model or human id); `decision: "pass"` or `"refine"`; and `beats` mapping **each**
of the five ids to a specific visual observation (time, feature and where). Inspect the idle reset
and verify audible sync separately if the output has sound. A prose superlative is not evidence.
Rerun the same command with `--visual-review round-0/visual.json`. Exit `0` requires no numeric
flags plus a complete passing visual record bound to the exact plan and capture bytes; it says
nothing about how epic the result is. Exit `1` is a rejected plan or blocked review; exit `2` is
invalid CLI/capture/read input. A stale or absent visual file cannot confer a pass.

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

`before` is always the current best round. The model chooses `keep` or `revert` after looking at
both; numeric metrics do not rank creative quality, and a blocked take cannot replace a passing
one. At the round cap, stop, retain the best and report the exact remaining weakness. To finish
early, use `--weakness ''` only when the retained round passes and no issue remains in scope.
Report desktop/mobile separately; a desktop pass does not confer a mobile pass. Report playback,
audio and runtime measurements separately from the director's image checks.
