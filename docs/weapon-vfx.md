# Optional weapon VFX composer

`createWeaponSkill` schedules a cinematic action using the [action runtime](action-runtime.md).
It does not create a weapon mesh, infer blade anchors, or animate an unknown rig. Supply your own
procedural weapon, a layer in the scene, and the effect factories needed for the selected preset.
The composer imports no renderer, fetches no assets, and does not start an audio context.

```js
import { createWeaponSkill } from 'img2threejs/runtime/vfx/weapon-skill.mjs';

const skill = createWeaponSkill(THREE, {
  parent: effectLayer,
  weapon: hammer,
  anchors: {
    ground: impactAnchor,          // fixed at the impact point, not a child of the hammer
    engraving: hammerInlaySocket,  // optional; defaults to the weapon
    spirit: apparitionSocket,      // optional; defaults to the weapon
    samplePose: poseHammerAt,      // (actionSeconds, cues) -> apply the authored pose
    sampleBlade: sampleHammerAt,   // (actionSeconds, baseOut, tipOut) -> world endpoints
  },
  camera,
  preset: 'thunder-judgment',
  quality: 'adaptive',
  qualityHint: 'mobile',
  intensity: 1,
  seed: 17,
  effects: { contact: { lightning: { intensity: 0.8 } } },
  modules,
});

// Use one host clock in seconds for commands and frames; frameSeconds is optional.
playButton.onclick = () => skill.play(performance.now() / 1000);
function frame(now, frameSeconds) {
  skill.advance(now, frameSeconds);
  renderer.render(scene, camera);
}
// On teardown: skill.dispose();
```

`modules` maps effect IDs to factories. Provide plain-data `META` alongside the factories as
`modules.META[id]`, or attach it to a local wrapper as `factory.META`. The composer checks
`META.id`, fills defaults, and rejects unknown parameters and invalid values before allocating
adapters. `effects[id]` overrides an effect across the preset, `effects[cueId][id]` overrides
one cue, and `false` omits an effect at that scope. A globally disabled effect stays disabled.
Overrides apply first. The global `intensity` multiplier scales numeric `intensity` linearly and
numeric `radius` by its square root, clamped to each parameter's META bounds. Duration, color and
other controls are not scaled. Longer durations extend the action rather than clipping its last cue.

`anchors.sampleBlade` is required when the trail is enabled. It must sample world-space endpoints
at the requested time without disturbing the current render pose. `anchors.samplePose`, if present,
is called before each visual sample and with the reset/end time on clear. Use the cue IDs to align
a pose track to its beats (for example, `fall` to `contact`). Use `anchors.ground` for static
impacts and `anchors.weapon` to replace the default weapon socket. Without a camera, `camera-fx`
is omitted; the camera adapter must apply only its additive offset and remove it on clear or disposal.

## Playback and performance

- `play(now)` starts or resumes. Play after natural completion starts again at zero.
- `pause(now)` freezes the sampled pose, cancels voices, and preserves any remaining contact hold.
- `seek(actionSeconds, now)` samples directly without triggering prior sounds. A seek exactly to
  contact selects the start of the hold. `stop()` clears and rewinds; `dispose()` releases the
  adapters without disposing the borrowed weapon, effect layer, scene anchors or camera.
- `advance(now, frameSeconds?)` returns the current action position. During a hit-stop, action
  time is constant even though host time keeps moving. Sound cues dispatch on the frame crossing
  their host-time boundary, with elapsed host time as the late offset. This is not a hardware
  audio-latency guarantee. `duration` is in action seconds and excludes the extra hold time.
- Fixed tiers are `mobile`, `desktop` and `cinematic`. Adaptive mode starts at `qualityHint`
  (default `desktop`). Four slow samples of at least 25 ms drop one tier; each sample up to 19 ms
  cancels two slow samples, with a dead band between. Progress resets on transport rebase or a tier
  change. It never upgrades or uses user-agent detection. Adaptation changes visual pools only;
  the action and sound do not restart. Callers may choose a lower fixed tier instead.
- `stats()` returns `quality`, `state`, `position`, and total visible `drawCalls`, `triangles`,
  `particles` and `lights` reported by the current adapters. These are effect counts, not FPS.

Sound is opt-in: provide `audio` to the registered `sound` factory. That factory receives it as
an option alongside the initial quality and seed, and returns the clock-style `trigger`, `cancel`
and `dispose` methods. Wire any context resume or adapter unlock to an explicit user gesture.
There is no sound allocation or playback without `audio`.

## Presets

| Preset | Action rhythm |
|---|---|
| `thunder-judgment` | Engraving charge and dust lift, converging bolts, falling trail, contact hold, 50 ms rock wave, 150 ms dust and grit, 500 ms crack crawl, 1.5 s spirit, 3 s settle (offsets from contact). |
| `soul-reaper` | Two quick cuts, a longer gap, then a heavier third cut with a trail, camera kick, hold, and spirit reveal. |
| `phoenix-rebirth` | Embers gather, the weapon kindles, the spirit rises, a wing flare spreads, and ash falls. |
| `frost-shatter` | A long freeze builds into a brief fracture, shard burst and drifting cold mist. |
| `void-collapse` | A sustained draw-in, an isolated collapse and hold, then a subdued afterimage. |
| `solar-eruption` | An opening flare, staggered ejecta around the main eruption, then falling cinders. |

The presets are plain data in `runtime/vfx/presets.mjs`; the injected modules determine how their
beats look and sound. Composer tests use small adapters, not production VFX or a device benchmark.
