# Weapon trail

A ribbon sweeps the blade between past poses sampled over `min(age, history)`. Its cutting edge passes through the sampled tips. Inward width is `blade length × width × (0.29 + 0.71 √min(1, speed/referenceSpeed)) × (1 − 0.43 ageInHistory)`. The shader adds a short hot leading edge, cooler longitudinal filaments, and a seeded uneven extinction at the tail. At a cusp or folded quad only one connected run is drawn; a small recoil leaves the previous slash to fade instead of bridging the fold.

```js
import { createWeaponTrail } from '../../runtime/vfx/weapon-trail.mjs';
const trail = createWeaponTrail(THREE, scene, { quality: 'mobile', seed: 3 });
const cues = [{
  at: 0,
  sampleBlade(t, base, tip) {
    const angle = 7 * t;
    base.set(Math.cos(angle), 1.5 + Math.sin(angle), 0);
    tip.set(2 * Math.cos(angle), 1.5 + 2 * Math.sin(angle), 0);
  },
  vfx: { 'weapon-trail': { color: '#ff9c50', duration: 0.52 } },
}];
trail.draw(cues, 0.23); // Call in the render loop, or pass trail as the clock's visual adapter.
// On teardown: trail.dispose();
```

| Cue parameter | Default | Visible change |
| --- | --- | --- |
| `duration` | 0.55 s | Ends and clears this cue; shorter values extinguish sooner. |
| `history` | 0.23 s | Look-back window; longer sweeps farther back along the stroke. |
| `width` | 1 | Fraction of blade length extending inward from the cutting edge, before speed taper. |
| `referenceSpeed` | 8 units/s | Speed needed for full width; higher makes slow swings narrower. |
| `tear` | 0.68 | Zero keeps a smooth tail; larger values increase ragged extinction. |
| `opacity` | 0.95 | Additive visibility before the lifetime envelope. |
| `color` | `#6fc8ff` | Trail tint; the leading edge is mixed toward a warm white. |

Each slot owns one geometry/material and draws once: mobile 20 sample rows / 38 triangles, desktop 42 / 82, cinematic 72 / 142. `maxActive` defaults to 2 (1–8; newest live cues take slots). No lights or particles. `seed` changes the filament pattern, not the sweep.

Common mistake: using the blade's current `matrixWorld` in `sampleBlade`. The callback must evaluate both endpoints at its supplied time, in **world** space, without changing the live pose. A stationary or edge-on sweep legitimately yields no surface.
