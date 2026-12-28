# Optional weapon VFX library

The library adds authored actions to an existing Three.js weapon. It does not create a model,
choose mounts or animate an unknown rig. No assets are fetched, no renderer is imported, and no
sound plays without an explicit unlock. Individual factory imports such as
`img2threejs/runtime/vfx/lightning.mjs` load only that effect and the shared core. The all-in-one
`index.mjs` exports the twelve factories, `META` by module ID, `CATALOGUE`, `QUALITY`, `PRESETS`,
`WEAPON_VFX_MODULES` and `createWeaponSkill`.

## Try the warhammer

From a checkout, run `npm install --ignore-scripts --no-package-lock` and
`python3 -m http.server --bind 127.0.0.1 8080`. Open
[`http://127.0.0.1:8080/docs/examples/weapon-ultimate.html`](examples/weapon-ultimate.html).
Drag to orbit, choose a preset, and use Play, Pause, Replay or the seek bar. Audio is off until
**Enable sound**; **Mute** is independent of playback. Adaptive quality starts lower on narrower
views. **Reduced motion** uses the device preference by default and suppresses camera rotation
and zoom while keeping the authored weapon motion. The hammer, arena and bird are procedural.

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
});

playButton.onclick = () => skill.play(performance.now() / 1000);
enableSoundButton.onclick = () => skill.unlockSound();
muteButton.onclick = () => skill.setMuted(true);
function frame(nowInSeconds, frameSeconds) {
  skill.advance(nowInSeconds, frameSeconds);
  renderer.render(scene, camera);
}
// When leaving the scene: skill.dispose();
```

Use the same monotonic host clock for transport commands and `advance`. `pause(now)` freezes the
sampled pose and cuts voices; `seek(actionSeconds, now)` draws the exact pose without replaying
sounds. `stop()` rewinds and clears; play after natural completion restarts. Hit-stop freezes the
visual position without delaying the contact sound. `duration` is in action seconds;
`hostTime(actionSeconds)` includes preceding holds and maps exact contact to the start of its hold.
Clock dispatch is not a hardware audio-latency guarantee. The built-in sound module synthesizes
original effects and respects the authored `duration`, `preset`, `gain` and `pitch`.

The trail needs a deterministic `sampleBlade` whenever it is enabled: sample both real endpoints
at the requested time without moving the current render pose. `samplePose` runs before FX and
on clear. `anchors[cueId]` can override a cue's default mount. Without a camera, audio context,
or spirit model, the corresponding optional adapter is omitted. The camera delta is additive;
disposal leaves the borrowed models, anchors, camera and audio context intact. A supplied
`depthTexture` can enable smoke's soft opaque-depth intersection; the caller must provide the
opaque prepass matching the current camera and framebuffer viewport.

## Presets

| Preset | Signature |
|---|---|
| `thunder-judgment` | Charge and lifting dust at −1.5 s, convergence at −0.8 s, falling ribbon at −0.26 s; bolt, fissures and hold at contact; rock wave at +0.05 s, grit at +0.15 s, ground arcs at +0.5 s, apparition at +1.5 s, settling at +3 s. |
| `soul-reaper` | Two quick purple cuts, a pause, then the broad final sweep with much heavier sound, rupture and a spirit. |
| `phoenix-rebirth` | Low embers build into an orange rising bird, a wing pulse and ashfall. |
| `frost-shatter` | A cold, low bank with a brittle icy break, fast shards and lingering ground mist. |
| `void-collapse` | A rotating violet field contracts into a short collapse, a deep transient and a residual afterimage. |
| `solar-eruption` | Small flare, first ejection, then a wide ground-level eruption and warm cinders. |

## Shared budgets

| Tier | Particles | Effect lights | Flying debris | Post scale ceiling |
|---|---:|---:|---:|---:|
| `mobile` | 2,000 | 2 | 30 | 0.25 |
| `desktop` | 15,000 | 4 | 150 | 0.50 |
| `cinematic` | 50,000 | 8 | 500 | 1.00 |

`stats()` reports current visual `drawCalls`, `triangles`, `particles`, `lights` and `debris`
plus `quality`, `state` and `position`. Debris is a subset of particles. Before render the composer
clears any layer that cannot fit after higher-priority layers; it does not multiply the budget by
effect count. World lighting, weapon/arena topology and post passes are not in these counts. The
example uses no post pass; the post scale ceiling is for hosts that add one. These are resource
budgets, not FPS. Adaptive mode drops a tier after four samples ≥25 ms; each sample ≤19 ms cancels
two slow samples. It stays in the current action and does not restart audio or upgrade quality.

## Author a preset

1. Copy a definition in [`runtime/vfx/presets.mjs`](../runtime/vfx/presets.mjs) under a new name.
   Place charge, commitment, contact, consequence and recovery at separate action times. Attach
   bounded `hitStop` to contact only where a hold serves the action. Give each cue a stable `id` and
   named `anchor`; `ground` must be world-static. Keep the loudest cue distinct.
2. Fill `vfx` with module IDs and only parameters in their `META.params`. `effects[moduleId]`
   overrides a layer, and `effects[cueId][moduleId]` overrides one cue; either can be `false`.
   Explicit inputs are validated first; strength, opacity, density, gain, mist, haze, camera
   kick/shake and square-root radius then scale within META bounds. Long cues extend the action.
   A custom registry can attach `META` to each factory or supply `modules.META[id]`.
3. For a new weapon, follow the offline [director](vfx-director.md) from the checkout:
   export the real catalogue, bind the planned sockets, record the exact beat times on desktop
   and at 390 px, and verify seek/replay and shared budgets. Look at the saved frames and review
   the mix rather than treating catalogue validation as a visual or audio verdict.
