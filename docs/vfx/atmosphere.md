# Atmosphere

A soft storm bank sits behind the subject, with a separate low mist drifting in the layer's X direction. The volume darkens locally before contact and lights from inside at the flash. Ground mist pushes outward with `(1 − exp(−9t)) exp(−1.1t)` afterward. Optional feathered, noise-broken shafts are dark before contact and follow the same two-stage light decay. Every card fades out before it reaches the anchor's ground plane, so the floor never cuts a straight line through it, and a fixed sub-step grain hides contour bands in the dark gradients. These are local, depth-tested effects, not a screen overlay or global fog change.

```js
import { createAtmosphere } from './runtime/vfx/atmosphere.mjs';
const air = createAtmosphere(THREE, scene, { quality: 'mobile', seed: 621 });
const anchor = new THREE.Object3D();
scene.add(anchor);
const cues = [{ at: 0.2, anchor, vfx: { atmosphere: { flashAt: 0.65, drift: -0.6 } } }];
air.draw(cues, 0.85); // flashAt is relative to the cue, so this is the contact
// air.dispose() on teardown
```

| Cue parameter | Default (range) | Visual effect |
| --- | --- | --- |
| `duration` | 4.8 s (0.25–14) | Tail and exact disappearance time. |
| `radius` | 8 (0.5–40) | Horizontal coverage and shaft widths. |
| `height` | 6 (0.25–30) | Vertical bank/shaft reach and mist height. |
| `haze` | 0.65 (0–1) | Opacity of the elevated patches. |
| `mist` | 0.64 (0–1) | Opacity of the ground drifts. |
| `shafts` | 0.04 (0–1) | Strength of soft shafts during the flash; deliberately faint by default. Set `0` to turn them off. |
| `drift` | 0.48 (−8–8) | Layer-local wind speed; negative reverses direction. |
| `flashAt` | 0.06 s (0–14) | Flash offset relative to cue birth; set it outside duration to leave the bed mostly unlit. |
| `flash` | 1.55 (0–3) | Internal illumination and mist displacement; zero disables both. |
| `color` | `#62799d` | Unlit cloud and mist color. |
| `lightColor` | `#8cb5f4` | Shaft and flash tint. |

| Quality | Patches / triangles per cue | Draws / lights |
| --- | --- | --- |
| Mobile | 13 / 26, one fewer noise octave | 1 / 0 |
| Desktop | 27 / 54 | 1 / 0 |
| Cinematic | 43 / 86 | 1 / 0 |

`quality` selects the fixed patch budget. `maxActive` (integer, default 4, range 1–8) bounds cue slots; `seed` varies patch placement and density. No renderer post-process or actual lights.

Common mistake: setting the cue's `at` to impact when the scene needs a storm buildup. Place the cue ahead of contact and align `at + flashAt` to the hit frame.
