# Wind

Three cues share an action-time flow for bright air, grounded dust and tumbling debris. `blade` launches a thick crescent with a bright lip, shadowed inner edge and a score on the floor; `whirl` raises a hollow funnel with a narrow foot and a wide mouth: long strands wind up its wall at one pitch, dust and debris ride the same wall, and the far side is darker than the near one. It builds from the floor, peaks, then opens and lets its load fall. `gust` bursts out at contact, drives a fan-shaped wall over the floor and leaves billows of dust and pieces in its wake. On desktop and cinematic the billows in the middle thin out soon after contact, so a weapon behind them stays readable; the ones at the sides stay. Dust is dark underneath and lit on the side that faces the impact. Translucent petals or leaves bend and tumble as the load lifts and falls.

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
| `radius` | 1.35 (0.2–6) | Base lateral extent in effect-parent units; for the whirl, the radius of the mouth. |
| `height` | 2.65 (0.12–7) | Whirl height; the gust uses a fraction for the height of the rolling front. The blade is shaped by `radius` and `roll`. |
| `speed` | 6.8 (0.2–22) | Forward travel for blade/gust, angular flow for whirl. |
| `heading` | 0° (−360–360) | Turns +Z toward +X around the effect parent's up axis. The whirl mainly uses it to rotate the seeded pattern. |
| `roll` | 0° (−180–180) | Tilts the blade cross section around its direction of travel. |
| `floor` | 0 (−20–20) | Settling plane in effect-parent Y units. For whirl and gust, place the launch anchor itself on the floor. |
| `density` | 0.76 (0–1) | Coverage by count, not opacity. Zero draws nothing. |
| `size` | 1 (0.2–3) | Multiplier on streak thickness and carried piece size. |
| `opacity` | 0.84 (0–1) | Strength before the lifetime envelope. |
| `body` | 1 (0.2–2) | Cross-section multiplier for air and dust without changing the path. |
| `grit` | 0.72 (0–1) | Fraction of stone chips. Zero leaves the selected petals or leaves intact. |
| `color` | `#a9f4ed` | Air and highlight tint. |
| `carriedColor` | `#f5c1ae` | Petal or leaf pigment. The base stays darker and the rim catches light from either side. |
| `dustColor` | `#ad9685` | Dust and rock pigment independently of the air and carried pieces. |

| Tier | Ribbons + dust + fine streamers + petals/leaves + stone / cue (capacity) | Debris across all cues | Draws / lights per cue |
| --- | --- | --- | --- |
| Mobile | 28 + 108 + 560 + 178 + 21 | ≤30 | ≤2 / 0 |
| Desktop | 56 + 272 + 3150 + 510 + 78 | ≤150 | ≤2 / 0 |
| Cinematic | 76 + 410 + 5150 + 760 + 136 | ≤500 | ≤2 / 0 |

The factory takes `{ quality, seed, maxActive }` (`maxActive` defaults to 4, range 1–8). When more winds are live than the pool holds, the newest are drawn: the oldest fades as a whole in the 0.15 s before a newer one takes its place, and returns in the same way if it is still live when a place is free again. Raise `maxActive` if they all have to stay. Streaks, dust and pieces are charged as particles; carried pieces with a half-length of at least 0.104 effect units also count as debris. A whirl stores its 6 to 16 strands twice, for the far and the near side, so they count twice.

All winds together use at most 45 % of the tier's particles, which leaves every bundled preset room for its other layers. One wind fits in that share. When several overlap, those that are drawn split it in whole pieces, and each keeps the same part of its dust, streamers, petals and stones; pieces that have to go fade out in the 0.15 s before the next wind starts. No piece outlives its cue, so nothing vanishes when a cue ends. No textures, post pass or lights are needed.

Which pieces may be big enough to count as debris is settled for the whole cue, not frame by frame. The others are drawn just below the size that counts, and a piece only changes between the two sizes during that same 0.15 s. If a `destruction` cue overlaps the wind, up to 24, 70 or 140 pieces of debris (mobile, desktop, cinematic) are left to it from the start. A custom module that takes debris in the middle of a wind is not foreseen, and can still make big pieces shrink at once.

For a moving weapon, pass `anchors.sampleWind(at, anchor, out)` to `createWeaponSkill`, or `cue.sampleWind` to the standalone adapter. Write the blade's launch socket in **world** space at its cue time without changing the live pose. A composed blade mounted at `weapon` also accepts the historical tip from `anchors.sampleBlade` if no `sampleWind` is given. With neither sampler, `createWeaponSkill` calls `anchors.samplePose` for the release time, reads the anchor and puts the current pose back; the pose must then depend on time alone. Without `samplePose` either, or in the standalone adapter, wind uses the anchor's current world position: use a static launch anchor rather than a child that keeps moving after release. Headings, size and floor stay in the uniformly scaled effect parent's space. Position and cue index define the picture; draw in either direction and clear or dispose without modifying a borrowed anchor.

The wind meshes place their pieces in the shader, so their geometry has a fixed bounding sphere around the origin. If your page recomputes bounds for a whole scene, skip these meshes: a call to `computeBoundingSphere()` makes the drawing order depend on the first frame again. Leave effect meshes out of picking too, because a raycast sees the flat source geometry and not what is on screen. Keep the effect parent out of the list you pass to the raycaster.

Leave the funnel hollow and keep the weapon small or folded inside it, so the wall stays readable. Give the whirl more height than mouth radius. Use separate blade cues with independent roll, radius and timing rather than stretching one blade over several cuts.
