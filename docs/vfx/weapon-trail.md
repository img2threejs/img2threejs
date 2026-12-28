# Weapon trail

A ribbon sweeps the blade between past poses sampled since the cue began. The cutting edge follows the sampled tips; inward width is proportional to `width × (0.32 + 0.68 √min(1, speed/referenceSpeed)) × (1 − 0.36 ageInHistory)`. Position along the history and local blade speed control the hot edge and its glow. Seeded advecting patches break up the colored body, and up to three tapered streaks peel off the older edge. At a cusp or folded quad only one connected run is drawn; small recoil leaves the previous slash to fade instead of bridging the fold.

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
  vfx: { 'weapon-trail': { style: 'heavy', color: '#ff9c50', duration: 0.52 } },
}];
trail.draw(cues, 0.23); // Call in the render loop, or pass trail as the clock's visual adapter.
// On teardown: trail.dispose();
```

| Cue parameter | Default | Visible change |
| --- | --- | --- |
| `duration` | 0.55 s | Ends and clears this cue; shorter values extinguish sooner. |
| `history` | 0.23 s | Slash look-back window; heavy extends this by 65%, capped at one second. |
| `width` | 1 | Inward reach as a fraction of blade length, before style and speed taper. |
| `referenceSpeed` | 8 units/s | Speed needed for full width; higher makes slow swings narrower. |
| `tear` | 0.68 | Zero keeps a smooth tail; larger values increase ragged extinction. |
| `opacity` | 0.95 | Additive visibility before the lifetime envelope. |
| `glow` | 1 | Brightness gain (0.1–4). It fills in coverage before it raises colour, so a tinted cut stays tinted. |
| `taper` | 0 | 1 closes both ends of the ribbon onto the sampled tip, like a crescent; 0 keeps the open leading edge. |
| `color` | `#6fc8ff` | Energy body tint; the fastest cutting edge tends toward white. |
| `style` | `slash` | `slash` gives a narrow, quickly shed wake. `heavy` gives a wider, patchier body with a longer reach. |

Each slot owns one geometry/material and draws once: mobile 20 sample rows / 38 triangles, desktop 42 / 82, cinematic 72 / 142. `maxActive` defaults to 2 (1–8; newest live cues take slots). No lights or particle draws. `seed` changes the energy breakup, not the sweep.

Common mistake: starting the trail cue at contact or sampling a point hidden inside the weapon. Start it at the beginning of the swing and evaluate both endpoints at the supplied time, in **world** space, without changing the live pose. For a hammer, sample its trailing outer edge. A stationary or edge-on sweep legitimately yields no surface.
