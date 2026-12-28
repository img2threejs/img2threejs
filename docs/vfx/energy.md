# Energy

Tapered ribbons carry traveling pulses `exp(-k * abs(u - crest))` along short surface lanes. For `hammer`, these hug the head faces and spiral along the handle. Motes move nonlinearly toward the socket between 59% and 71%, then the lanes flash and the motes disperse. There is no continuous shell or overlay on the weapon material.

```js
import { createEnergy } from '../../runtime/vfx/energy.mjs';
const charge = createEnergy(THREE, scene, { quality: 'mobile', seed: 42 });
const cues = [{ at: 0, anchor: weaponSocket, vfx: { energy: { shape: 'hammer', radius: 1.1, color: '#55baff' } } }];
charge.draw(cues, 0.8);
// At teardown: charge.dispose();
```

| Cue parameter | Default | Visual effect |
| --- | --- | --- |
| `duration` | 1.55 s | Scales the build, implosion, release and dissolve together. |
| `radius` | 1.42 | Socket scale. For `hammer`, use about half the head length. |
| `intensity` | 1 | Arc, mote and release-flash brightness. |
| `flow` | 1.25 | Pulse speed along each lane; zero freezes those pulses, not the cue envelope. |
| `shape` | `socket` | Short sparks around a generic socket, or a fitted `hammer` layout. |
| `color` | `#8466ff` | Arc and mote tint; hot cores approach white. |

| Tier | Max live cues | Draws / triangles | Particles / lights |
| --- | ---: | ---: | ---: |
| Mobile | 2 | 4 / 288 | 36 / 0 |
| Desktop | 3 | 6 / 1,248 | 129 / 0 |
| Cinematic | 4 | 8 / 3,456 | 312 / 0 |

Default `maxActive` is one; larger positive integers are capped by tier. Each slot has one arc mesh and one point pass. `clear()` retains the pool and `dispose()` releases it.

**Common mistake:** Using the ground impact anchor for the charge. Place a socket at the head center, with local X along its length and +Y toward the handle. The fitted layout assumes head half-depth and half-height near `0.46 * radius`, with a handle radius near `0.15 * radius`; use `socket` for other shapes. This does not sample the weapon mesh.
