# Shockwave

The front radius follows `0.042 + 0.958 * (1 - (1 - t)^3.9)` times the authored radius. A shrinking annular band combines a torn leading crest with a rolling, ground-hugging dust lip. A faster-fading pressure dome uses Fresnel and light/dark bands around a procedural reflected horizon. It resembles refractive shimmer without sampling the scene or using post-processing, on any tier.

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
| `intensity` | 1 | Strength of the bright crest, dust and dome shimmer. |
| `height` | 1.8 | Pressure-dome height in parent units; lip height is derived from radius and dust. |
| `dust` | 0.74 | Warm dust opacity and raised lip; zero leaves only the pressure crest. |
| `color` | `#93c8ff` | Pressure crest and dome tint. |

| Tier | Max live cues | Draws / triangles at peak | Particles / lights |
| --- | ---: | ---: | ---: |
| Mobile | 2 | 4 / 1,260 | 0 / 0 |
| Desktop | 3 | 6 / 6,216 | 0 / 0 |
| Cinematic | 4 | 8 / 16,960 | 0 / 0 |

Default `maxActive` is one; larger positive integers are capped by tier. Two geometries are shared across slots and each slot owns two materials. The dome stops submitting after 58% of the cue; `clear()` retains the pool and `dispose()` releases it.

**Common mistake:** Attaching the wave to a moving weapon socket. Use a static impact anchor on a surface in the FX parent's XZ plane; the lip does not sample uneven terrain.
