# Fire

Far-to-near view-aligned slices sample an advected, domain-warped 3D value-noise field. A feathered envelope suppresses card borders and fades density inside an optional clearance around the weapon. A black-body-inspired ramp grades dull red through orange into a pale hot core, with cooler soot at the edges. In burst mode every slice samples one explosion measured from the blast point: heat falls with distance, so the base is hottest and torn tongues of different length end in dark, smoke-tinged tips. Erosion grows with distance and age, and short ember streaks fan outward and rise before cooling.

```js
import { createFire } from '../../runtime/vfx/fire.mjs';
const fire = createFire(THREE, scene, { quality: 'mobile', seed: 42 });
const cues = [{ at: 0.2, anchor: impact, vfx: { fire: { mode: 'burst', height: 2.1, radius: 0.8, clearance: 0.4 } } }];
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
| `mode` | `plume` | Rising flame, or one fast torn blast with outward embers in `burst`. |
| `clearance` | 0 | Radius around the anchor where the lower flame is feathered away, in FX parent units. |
| `light` | 0 | Peak strength of a warm point light above the base; zero adds no light. |

| Tier | Slices / slot | Max live cues | Draws / triangles | Max particles / lights |
| --- | ---: | ---: | ---: | ---: |
| Mobile | 4 | 2 | 4 / 16 | 68 / 2 |
| Desktop | 7 | 3 | 6 / 42 | 288 / 3 |
| Cinematic | 11 | 4 | 8 / 88 | 840 / 4 |

Default `maxActive` is two; larger positive integers are capped by tier. The table shows the tier maximum, with `maxActive` raised to it. Point lights are created only for a timeline with a `light` above zero. Pass that timeline as `cues` at creation to get only as many as it burns at once, and `maxLights` to cap them; with more burning cues than lights, the ones that are brighter over the time they burn together get them, and similar ones do not take turns. This is read once from each timeline array, so pass a new array after a change instead of editing it. A light that changes to a cue on another `anchor` object fades to zero, moves, and fades in. One that passes to a new cue on the same `anchor` stays lit and crosses from the old light to the new one as that flame catches. A cue that had to wait until another burnt out fades in only then. Known limit: with three or more overlapping cues on one `anchor`, one that returns after a newer cue hid it can light the floor from two lamps for about half a second. Lights stay in the scene until disposal, dark between uses, and the renderer computes them all that time: `stats().lights` counts lit ones, `lamps` all of them. Slices share one geometry, each slot has a slice material and point buffer, and slots share the ember material. Mobile uses two noise octaves instead of three. `clear()` retains the pool and `dispose()` releases it.

**Common mistake:** Placing the anchor in the weapon and leaving clearance at zero. Center the anchor near the base and set clearance to the footprint you want to protect. It is an analytic envelope, not a scene-depth collision test.
