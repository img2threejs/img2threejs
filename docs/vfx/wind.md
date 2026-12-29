# Wind

Three cues share one action-time displacement field for thin air streaks, lifted grit and tumbling pieces. `blade` launches a sharp crescent with torn wakes; `whirl` raises staggered streaks around an open axis and spins the inner lanes faster; `gust` spreads in one direction close to the floor. Pieces can be double-sided petals or leaves; they tumble in the same field and settle or fade on the way out.

```js
import { createWind } from '../../runtime/vfx/wind.mjs';
const wind = createWind(THREE, scene, { quality: 'mobile', seed: 17 });
const cues = [{ at: 0.2, anchor: floorSocket, vfx: { wind: {
  look: 'gust', duration: 1.25, radius: 2.4, heading: -35, carried: 'leaves', carriedColor: '#d1b47a',
} } }];
wind.draw(cues, 0.58);
// On teardown: wind.dispose();
```

| Cue parameter | Default (range) | Visible change |
| --- | --- | --- |
| `look` | `blade` (`blade`, `whirl`, `gust`) | Travelling crescent, rising funnel or directional floor push. |
| `carried` | `petals` (`petals`, `leaves`) | Rounded, notched silhouettes or narrow pointed silhouettes. |
| `duration` | 1.05 s (0.15–5) | Lifetime ceiling, including the breakdown and fade. |
| `radius` | 1.35 (0.2–6) | Base lateral extent in effect-parent units. |
| `height` | 2.65 (0.12–7) | Whirl height; the gust uses only a fraction for shallow lift. The blade is shaped by `radius` and `roll`. |
| `speed` | 6.8 (0.2–22) | Forward travel for blade/gust, angular flow for whirl. |
| `heading` | 0° (−360–360) | Turns +Z toward +X around the effect parent's up axis. The whirl mainly uses it to rotate the seeded pattern. |
| `roll` | 0° (−180–180) | Tilts the blade cross section around its direction of travel. |
| `floor` | 0 (−20–20) | Settling plane in effect-parent Y units. For whirl and gust, place the launch anchor itself on the floor. |
| `density` | 0.76 (0–1) | Coverage by count, not opacity. Zero draws nothing. |
| `size` | 1 (0.2–3) | Multiplier on streak thickness and carried piece size. |
| `opacity` | 0.84 (0–1) | Strength before the lifetime envelope. |
| `color` | `#a9f4ed` | Air and grit tint. |
| `carriedColor` | `#f5c1ae` | Petal or leaf pigment; both faces catch directional highlights without a scene light. |

| Tier | Streaks + dust + carried pieces / cue (capacity) | Debris across all cues | Draws / lights per cue |
| --- | --- | --- | --- |
| Mobile | 16 + 36 + 38 | ≤30 | ≤2 / 0 |
| Desktop | 30 + 92 + 84 | ≤150 | ≤2 / 0 |
| Cinematic | 46 + 174 + 150 | ≤500 | ≤2 / 0 |

The factory takes `{ quality, seed, maxActive }` (`maxActive` defaults to 4, range 1–8). Newest live cues win when the pool is full. Streaks, dust and pieces are charged as particles; carried pieces with a half-length of at least 0.104 effect units also count as debris. The composer admits only as much as remains after higher-priority layers; when no debris capacity remains, big pieces are skipped without dropping the fine air and dust. No textures, post pass or lights are needed.

For a moving weapon, pass `anchors.sampleWind(at, anchor, out)` to `createWeaponSkill`, or `cue.sampleWind` to the standalone adapter. Write the blade's launch socket in **world** space at its cue time without changing the live pose. A composed blade mounted at `weapon` also accepts the historical tip from `anchors.sampleBlade` if no `sampleWind` is given. With neither sampler, wind uses the anchor's current world position: use a static launch anchor rather than a child that keeps moving after release. Headings, size and floor stay in the uniformly scaled effect parent's space. Position and cue index define the picture; draw in either direction and clear or dispose without modifying a borrowed anchor.

Common mistake: turning the funnel into a solid white wall. Keep air thin and lift a few distinct pieces high enough to expose the layered turn. Use a fresh cue with time for the earlier leading edge to decay rather than stretching one blade over several cuts.
