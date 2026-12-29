# Lightning

Camera-facing ribbons follow multi-octave displaced midpoints, with tapered tips and a narrow hot core inside a soft shader halo. Midpoints move only sideways, by an amount relative to their segment, and the resulting slopes are bounded: no segment runs backwards and no turn between segments exceeds 0.8 rad (46°), whatever the seed or `jitter`. Branches leave inside a cone of 22° to 50° around their parent's heading, start only when the front reaches them, and get thinner and dimmer by depth. As a stroke cools, channels narrow, shift to the halo color and break into pieces instead of fading as solid tubes. Contact at 22% sends the return stroke back along the leader path; three irregular, weaker re-strikes follow. The optional heavy strike adds nearby contacts, low twigs and fire-colored ground crawlers. Its inverse-square contact light reaches a larger patch and decays faster than the visible arcs. No bloom is required.

```js
import { createLightning } from '../../runtime/vfx/lightning.mjs';
const bolts = createLightning(THREE, scene, { quality: 'mobile', seed: 42 });
const cues = [{ at: 0, anchor: impact, vfx: { lightning: { mode: 'strike', mass: 1 } } }];
bolts.draw(cues, 0.26); // supply the current action time, not delta time
// At teardown: bolts.dispose();
```

| Cue parameter | Default | Visual effect |
| --- | --- | --- |
| `duration` | 1.1 s | Scales the leader, return and re-strike schedule. |
| `mode` | `strike` | `strike`: channel from above; `crawl`: three outgoing ground paths; `converge`: three incoming channels. |
| `height` | 5.8 | Source height for aerial channels; unused by `crawl`. |
| `reach` | 3.5 | Ground spread or aerial source offset; also scales the light cutoff. |
| `width` | 0.063 | Half-width scale for the hot trunk; the halo extends farther. |
| `jitter` | 0.85 | Midpoint displacement relative to local segment length. Higher values bend more often, within the fixed turn limit. |
| `intensity` | 1 | Stroke and local-light strength. |
| `mass` | 0 | Strike-only weight. Adds nearby strikes, contact twigs, ground crawlers and stronger short-lived lighting. |
| `color` | `#579dff` | Halo and light tint; the fresh core stays near white. |

| Tier | Max live cues | Draws / triangles | Visible particles / lights |
| --- | ---: | ---: | ---: |
| Mobile | 2 | 2 / 1,776 | 0 / 1 |
| Desktop | 3 | 3 / 9,744 | 0 / 2 |
| Cinematic | 4 | 4 / 24,576 | 0 / 3 |

Default `maxActive` is one; larger positive integers are capped by tier. The point lights join the scene at creation and stay until disposal, dark between uses, one per slot up to the number above; `lamps` counts them and `maxLights` lowers the cap. Long channels get more segments than twigs. Each slot owns one geometry/material. `clear()` hides the pool for reuse; `dispose()` frees it. Distances use the FX parent's local units.

**Common mistake:** Scheduling the cue at impact rather than before it. To land a strike at T, start it at `T - 0.22 * duration`.
