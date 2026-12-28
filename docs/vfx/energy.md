# Energy

A warped shell uses Fresnel rim intensity `(1 - N·V)^2.6`. Two interrupted engraving bands carry a moving current; seeded noise in shell space separates the dissolve edge from the transparent gaps behind it. The radius builds with unequal surges, collapses to a small fraction between 59% and 71%, flashes, then expands as the shell erodes.

```js
import { createEnergy } from '../../runtime/vfx/energy.mjs';
const charge = createEnergy(THREE, scene, { quality: 'mobile', seed: 42 });
const cues = [{ at: 0, anchor: weaponSocket, vfx: { energy: { color: '#55baff' } } }];
charge.draw(cues, 0.8);
// At teardown: charge.dispose();
```

| Cue parameter | Default | Visual effect |
| --- | --- | --- |
| `duration` | 1.55 s | Scales the build, implosion, release and dissolve together. |
| `radius` | 1.42 | Shell scale in the effect parent's units. |
| `intensity` | 1 | Fresnel, engraving and dissolve-edge strength. |
| `flow` | 1.25 | Relative movement of the current and noise; zero freezes advection, not the charge. |
| `color` | `#8466ff` | Base shell tint; bright engraving ridges remain cooler and near white. |

| Tier | Max live cues | Draws / triangles | Particles / lights |
| --- | ---: | ---: | ---: |
| Mobile | 2 | 2 / 1,248 | 0 / 0 |
| Desktop | 3 | 3 / 7,776 | 0 / 0 |
| Cinematic | 4 | 4 / 19,968 | 0 / 0 |

Default `maxActive` is one; larger positive integers are capped by tier. Each instance shares one sphere geometry across slots, with one material per slot. Mobile removes one noise octave. `clear()` retains the pool and `dispose()` releases it.

**Common mistake:** Using the ground impact anchor for the charge. Place its own socket inside or just above the hammer head so the sphere preserves the ground silhouette.
