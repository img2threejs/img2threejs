# Optional weapon VFX library

The library adds authored actions to an existing Three.js weapon. It does not create a model,
choose mounts or animate an unknown rig. No assets are fetched, no renderer is imported, and no
sound plays without an explicit unlock. Individual factory imports such as
`img2threejs/runtime/vfx/lightning.mjs` load only that effect and the shared core. The all-in-one
`index.mjs` exports thirteen factories, `META` by module ID, `CATALOGUE`, `QUALITY`, `PRESETS`,
`WEAPON_VFX_MODULES` and `createWeaponSkill`.

The minimum supported Three.js is r160. The six hammer presets were drawn on r160, r164, r165, r170,
r186 and r188 with Chromium/WebGL 2, and Gale Dance on r160, r164, r170, r186 and r188. The demo uses the pinned 0.188.0 dev dependency.
r158 and older lack a buffer method the library needs.
From r188, hemisphere and ambient lights also reflect on standard and physical materials, so metal in
your scene may look brighter; lower that light if needed. The effects' own shaders are unchanged.
`logarithmicDepthBuffer: true` is not supported: the floor would hide every ground effect.

## Try the warhammer or folding fan

The demo page needs a source checkout; it cannot find Three.js from inside an installed npm
package. From the checkout, run `npm install --ignore-scripts --no-package-lock` and
`python3 -m http.server --bind 127.0.0.1 8080`. Open
[`http://127.0.0.1:8080/docs/examples/weapon-ultimate.html`](examples/weapon-ultimate.html).
Drag to orbit, choose a preset, and use Play, Pause, Replay or the seek bar. Audio is off until
**Enable sound**; **Mute** is independent of playback. Adaptive quality starts lower on narrower
views. **Reduced motion** uses the device preference by default and suppresses camera rotation
and zoom while keeping the authored weapon motion. The hammer, fan, arena and bird are procedural.
`Gale Dance` is the only preset that switches the demo to the nine-rib fan.

The line under the title says when a preset is ready. After a preset is chosen, the demo builds its
shaders in the background, whenever the player is at rest: stopped, paused or at the end. **Play** and the
seek bar work before that, but the first run may then stutter. While an early run plays, the line says that
the effects are not ready yet; the preparation continues when the action stops. It draws with a second set
of effects, so it changes neither the picture nor the moment at which a paused action goes on. If the browser
drops the WebGL context, the effects are no longer ready; when it comes back, the preparation starts again
from the first cue. In adaptive quality on a wide view it also prepares the mobile tier, so an automatic
drop builds no shaders during play. The drop still creates that tier's meshes, which can cost one long frame.
`weaponUltimate.ready` gives the same answer to a script. This preparation belongs to the demo: in your own
page, compile and draw the skill once before the first play.

Known limit: some older transparent effects (lightning, weapon trails, energy, fire and destruction) keep
the drawing order they got on their first frame. After a different first frame, their layers can blend
slightly differently at the same moment of the action. The demo's preparation does not count as a first
frame. Wind does not have this limit.

## Connect your weapon

```js
import { createWeaponSkill } from 'img2threejs/runtime/vfx/index.mjs';

const skill = createWeaponSkill(THREE, {
  parent: effectLayer,
  weapon: hammer,
  anchors: {
    ground: impactAnchor,          // world-static, not a child of the weapon
    engraving: inlaySocket,        // optional, defaults to weapon
    spirit: apparitionSource,     // optional, defaults to weapon
    samplePose: poseAt,            // apply the authored pose at actionSeconds
    sampleBlade: sampleSocketsAt, // (actionSeconds, baseOut, tipOut) writes world endpoints
    sampleWind: launchSocketAt,   // optional: (cueSeconds, anchor, out) writes a world launch point
  },
  spiritModel: hiddenBird,         // optional borrowed mesh/group
  camera,
  audio: { context: audioContext }, // optional borrowed Web Audio context
  preset: 'thunder-judgment',
  quality: 'adaptive',
  qualityHint: 'mobile',
  intensity: 1,
  seed: 17,
  effects: { contact: { lightning: { intensity: 0.8 } } },
  reducedMotion: matchMedia('(prefers-reduced-motion: reduce)').matches,
});

playButton.onclick = () => skill.play(performance.now() / 1000);
enableSoundButton.onclick = async () => {
  playButton.disabled = true;           // wait for the mixes, so the first hit cannot stall
  try { if (await skill.unlockSound()) await skill.prepareSound(); }
  catch (error) {
    // Tell the user. This button stays enabled to try again, and Play works without the missing sounds.
    console.warn('Sound is not ready', error);
  } finally { playButton.disabled = false; }
};
muteButton.onclick = () => skill.setMuted(true);
let last = performance.now() / 1000;
function frame() {
  const now = performance.now() / 1000;
  controls?.update();                   // optional, for example OrbitControls
  skill.advance(now, now - last);       // every frame, also while paused: it applies the camera kick
  renderer.render(scene, camera);
  skill.restoreCamera();                // hand the camera back before anything else reads it
  last = now;
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);
// When leaving the scene: skill.dispose();
```

Use the same monotonic host clock for transport commands and `advance`. A frame up to one second
older than the last command, such as a `requestAnimationFrame` timestamp taken just before a click,
holds the current position; anything older is treated as a different clock and throws. Commands can
come straight from input events, between frames: they never move the camera, and the next `advance`
shows their kick. Call `advance` before every render, also while paused or stopped; it then only
repeats the kick of the frozen frame. `pause(now)` freezes the sampled pose and cuts voices;
`seek(actionSeconds, now)` draws the exact pose without replaying sounds. A `seek` during play keeps
playing from the new position; a `seek` while paused stays paused. If you draw several passes per
animation frame, pass the frame duration to `advance` once per animation frame and leave it out of
any further call: adaptive quality counts every duration it gets as one more frame. `stop()` rewinds and
clears; play after natural completion restarts. Hit-stop freezes the visual position without
delaying the contact sound. `duration` is in action seconds; `hostTime(actionSeconds)` includes
preceding holds and maps exact contact to the start of its hold. Clock dispatch is not a hardware
audio-latency guarantee. The built-in sound module synthesizes original effects and respects the
authored `duration`, `preset`, `gain` and `pitch`.

The trail needs a deterministic `sampleBlade` whenever it is enabled: sample both real endpoints at
the requested time without moving the current render pose. For wind blades launched from a moving
weapon, `sampleWind` evaluates the specified socket at the cue's release time, not the current time.
The ordinary weapon mount can use the tip from `sampleBlade` instead. With neither, the skill calls
`samplePose` for the release time and then puts the current pose back. Use a world-static launch
anchor if none of the three is available. `samplePose` runs before FX and on clear.
`anchors[cueId]` can override a cue's default mount. Without a camera, audio context, or spirit
model, the corresponding optional adapter is omitted. The camera kick is added to your pose for the
frame being drawn. Call `restoreCamera()` after rendering: controls that read the kicked camera
would otherwise adopt the kick as their own position. It also refreshes the camera's world matrix,
so a raycast can follow. Several skills may share one camera, in any order: advance them all,
render, then restore. `reducedMotion` drops camera rotation and zoom and most of the kick; it is
`false` unless you pass it. Disposal leaves the borrowed models, anchors, camera and audio context
intact. A supplied `depthTexture` enables smoke's soft opaque-depth intersection and keeps the black
hole from repeating objects that stand in front of it, down to one pixel wide; the background right
around such an object's bent image stays unbent. The caller must provide the opaque prepass
matching the current camera and framebuffer viewport, at the same resolution. Without it, turn the bending off with
`effects: { energy: { bend: false } }` if such copies show.

Presets are authored for a weapon about three units long. To fit another size, scale `parent`
uniformly: sprites, light reach and the camera kick follow it. Non-uniform world scale, including
from an ancestor, is not supported. The effect lights stay in the scene at zero intensity between
uses, so the first flash does not make Three.js rebuild your materials. The renderer computes them
for every lit material from creation until disposal, dark or not: one for lightning, plus one for
each lit fire cue that burns at the same time, and never more than the tier's limit below. When
fires outnumber lamps, the timeline decides which fire has one: the brighter over the time they burn
together, or the first of two similar ones. The other then burns without lighting the floor. A lamp
that changes to a fire on another anchor fades out first, moves while dark and fades in again. A lamp
that passes to a new fire on the same anchor stays lit and crosses from the old light to the new one,
so a second strike on one spot does not darken the floor. A fire that had to wait until another burnt
out fades in only then. Known limit: with three or more overlapping fires on one anchor, a fire that
a newer one hid and that returns when another burns out can light the floor from two lamps for about
half a second, so the floor is briefly too bright. The bundled presets do not do this.
`stats().lamps` counts them; `stats().lights` counts the lit ones.

`unlockSound()` must follow a user gesture. It then prepares the preset's sounds in short background
slices, and `prepareSound()` returns that same work as a promise. It resolves to `true` when every
mix is ready, or `false` without sound or after disposal. A `play` that does not wait still sounds
right, but synthesizes what is missing on that frame. If the browser refuses memory for a sound,
`prepareSound()` rejects; what is finished is kept, and the next `prepareSound`, `unlockSound` or
`play` tries the rest again. A sound that fails during play is skipped with a console warning, and
the picture goes on. `prepareSound()` may also run before the
gesture if the context already exists. After a phone call or screen lock, sound resumes when the
browser returns the context to `running`; if it leaves the context suspended, call `unlockSound()`
from the next gesture.

## Presets

| Preset | Signature |
|---|---|
| `thunder-judgment` | Charge and lifting dust at −1.5 s, convergence at −0.8 s, falling ribbon at −0.26 s; bolt, fissures and hold at contact; rocks, grit and rock wave from contact, a brief ground flash at +0.05 s, late dust at +0.15 s, ground arcs at +0.5 s, apparition at +1.5 s, settling at +3 s. |
| `soul-reaper` | A blue cut, a wider violet cut, a pause, then a full magenta crescent attached to the striking face that drives into the ground with much heavier sound, rupture and a spirit. |
| `phoenix-rebirth` | Embers, kindling and a fire column overlap without a gap; the strike throws a sheet of fire across the floor and the column opens into a flame bird behind and above the weapon; it burns off from the feather tips into streaking embers and burning feathers that sink around the hammer. |
| `frost-shatter` | Translucent, cracked ice crystals with rimed feet grow around the weapon, then a brittle break, fast shards and lingering ground mist. |
| `void-collapse` | A round black hole with a photon ring, tilted disc and bent background draws dust and stone in along smooth spirals, sinks into the strike point and collapses into the hammer's impact, with a residual afterimage. |
| `solar-eruption` | Small flare, first ejection, then a wide ground-level eruption and warm cinders. |
| `gale-dance` | Three scored [wind](vfx/wind.md) cuts, a rising funnel, then a quiet wind-up and an arena-wide dust front. Uses the ordinary weapon and ground anchors; pass `sampleBlade` to trace the fan through its sweeps. |

## Shared budgets

| Tier | Particles | Effect lights, lit or dark | Flying debris | Post scale ceiling |
|---|---:|---:|---:|---:|
| `mobile` | 2,000 | 2 | 30 | 0.25 |
| `desktop` | 15,000 | 4 | 150 | 0.50 |
| `cinematic` | 50,000 | 8 | 500 | 1.00 |

`stats()` reports current visual `drawCalls`, `triangles`, `particles`, `lights` and `debris`, the resident `lamps`,
plus `quality`, `state` and `position`. Debris is a subset of particles. Before render the composer
clears any layer that cannot fit after higher-priority layers; it does not multiply the budget by
effect count. World lighting, weapon/arena topology and post passes are not in these counts. The
example uses no post pass; the post scale ceiling is for hosts that add one. These are resource
budgets, not FPS. Adaptive mode drops a tier after four samples ≥25 ms; each sample ≤19 ms cancels
two slow samples, and frames in between slowly do the same. It stays in the current action and does not restart audio or upgrade quality.

## Author a preset

1. Copy a definition in [`runtime/vfx/presets.mjs`](../runtime/vfx/presets.mjs) into your
   own code and pass the object itself: `preset: { duration, cues }`.
   Place charge, commitment, contact, consequence and recovery at separate action times. Attach
   bounded `hitStop` to contact only where a hold serves the action. Give each cue a stable `id` and
   named `anchor`; `ground` must be world-static. Keep the loudest cue distinct. List a
   `weapon-trail` in the cue's `optional: ['weapon-trail']` if the action also works without it:
   it is then left out when the host has no `sampleBlade`. Its values and overrides are still checked.
   `optional` is a reserved field: it has to be a list of effects in the same cue, and today it only
   has a meaning for `weapon-trail`. Keep your own notes on a cue under another name.
2. Fill `vfx` with module IDs and only parameters in their `META.params`. `effects[moduleId]`
   overrides a layer, and `effects[cueId][moduleId]` overrides one cue; either can be `false`.
   `effects[cueId]: false` silences a whole cue and keeps its hit-stop, so the timing stays.
   Explicit inputs are validated first; strength, opacity, density, gain, mist, haze, camera
   kick/shake and square-root radius then scale within META bounds. Long cues extend the action.
   A custom registry can attach `META` to each factory or supply `modules.META[id]`.
   A module is called as `draw(cues, seconds)` and `stats()`. If its instance has `budgeted: true`, it
   is called as `draw(cues, seconds, remaining)`, with the `particles` and `debris` the layers before it
   left over, and as `stats(out)`, with an object to fill and return. Only the value `true` asks for
   this. Both objects are borrowed and reused: read `remaining` at once, fill `out` and return that same
   object, and do not keep or freeze either.
3. For a new weapon, follow the offline [director](vfx-director.md) from the checkout:
   export the real catalogue, bind the planned sockets, record the exact beat times on desktop
   and at 390 px, and verify seek/replay and shared budgets. Look at the saved frames and review
   the mix rather than treating catalogue validation as a visual or audio verdict.
