# Shockwave

The base pressure travel follows `0.04 + 0.91 * (1 - (1 - t)^3.85)` times the authored radius; seeded sectors travel at different speeds. A narrow, broken hot edge runs ahead and fades by 17% of the cue. Lifted dust bunches into torn puffs behind it, with gaps. Its noise has the same scale on both axes, so low, wide puffs do not look smeared, and it softens and thins as it spreads. It is a modest skirt; use a smoke effect for the main cloud. Dust uses normal alpha, not a reflective dome or post-processing.

```js
import { createShockwave } from '../../runtime/vfx/shockwave.mjs';
const wave = createShockwave(THREE, scene, { quality: 'mobile', seed: 42 });
const cues = [{ at: 0.5, anchor: impact, vfx: { shockwave: { radius: 4.5, dust: 0.8 } } }];
wave.draw(cues, 0.68);
// At teardown: wave.dispose();
```

| Cue parameter | Default | Visual effect |
| --- | --- | --- |
| `duration` | 1.35 s | Time for rapid expansion, slowdown and final thinning. |
| `radius` | 5.2 | Final front radius in the effect parent's units. |
| `intensity` | 1 | Hot edge and lofted dust strength. |
| `height` | 1.8 | Scales the dust lift in FX parent units. |
| `dust` | 0.74 | Dust opacity; zero leaves only the short-lived hot edge. |
| `color` | `#93c8ff` | Pressure crest and dust highlight tint. |

| Tier | Max live cues | Draws / triangles at peak | Particles / lights |
| --- | ---: | ---: | ---: |
| Mobile | 2 | 4 / 100 | 48 / 0 |
| Desktop | 3 | 6 / 348 | 171 / 0 |
| Cinematic | 4 | 8 / 776 | 384 / 0 |

Default `maxActive` is one; larger positive integers are capped by tier. Two geometries are shared across slots and each slot owns two materials. Dust is instanced; mobile draws fewer sheets and skips the fine noise octave. `clear()` retains the pool and `dispose()` releases it.

**Common mistake:** Attaching the wave to a moving weapon socket. Use a static impact anchor on a surface in the FX parent's XZ plane; the front does not sample uneven terrain.
