# Fire

Far-to-near view-aligned slices sample an advected, domain-warped 3D value-noise field. The flame tapers by radius and height; density accumulates by alpha compositing. A black-body-inspired ramp grades dull red through orange into a pale hot core. Seeded embers fan out and rise with staggered birth and cooling, independently of frame history.

```js
import { createFire } from '../../runtime/vfx/fire.mjs';
const fire = createFire(THREE, scene, { quality: 'mobile', seed: 42 });
const cues = [{ at: 0.2, anchor: impact, vfx: { fire: { height: 2.1, radius: 0.8 } } }];
fire.draw(cues, 0.73);
// At teardown: fire.dispose();
```

| Cue parameter | Default | Visual effect |
| --- | --- | --- |
| `duration` | 2 s | Flame and ember lifetime in seconds. |
| `height` | 3.2 | Flame and ember height in FX parent units. |
| `radius` | 1.04 | Core and ember spread in FX parent units. |
| `intensity` | 1 | Slice opacity and ember brightness. |
| `turbulence` | 1 | Domain warp, breakup and lateral movement; zero gives an orderly plume. |
| `embers` | `true` | Enables the separate rising point pass. |

| Tier | Slices / slot | Max live cues | Draws / triangles | Max particles / lights |
| --- | ---: | ---: | ---: | ---: |
| Mobile | 4 | 2 | 4 / 16 | 68 / 0 |
| Desktop | 7 | 3 | 6 / 42 | 288 / 0 |
| Cinematic | 11 | 4 | 8 / 88 | 840 / 0 |

Default `maxActive` is one; larger positive integers are capped by tier. Slices share one geometry, each slot has a slice material and point buffer, and slots share the ember material. Mobile also omits the highest-frequency noise octave. `clear()` retains the pool and `dispose()` releases it.

**Common mistake:** Setting a huge radius to make a burst more powerful. That increases transparent overdraw and flattens the plume. Keep a compact base, then tune height and use the shockwave for lateral scale.
