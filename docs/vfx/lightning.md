# Lightning

Camera-facing strips follow recursively displaced midpoints. Each child starts on its parent, inherits a fraction of its length and gets about half its width and brightness. A white core and wider tinted halo share one shader. The leader travels toward the anchor; contact at 22% sends a return stroke back along that path, followed by three seeded, irregular, weaker re-strikes. Contact lights are local, unshadowed and inverse-square.

```js
import { createLightning } from '../../runtime/vfx/lightning.mjs';
const bolts = createLightning(THREE, scene, { quality: 'mobile', seed: 42 });
const cues = [{ at: 0, anchor: impact, vfx: { lightning: { mode: 'strike' } } }];
bolts.draw(cues, 0.26); // supply the current action time, not delta time
// At teardown: bolts.dispose();
```

| Cue parameter | Default | Visual effect |
| --- | --- | --- |
| `duration` | 1.1 s | Scales the leader, return and re-strike schedule. |
| `mode` | `strike` | `strike`: one channel from above; `crawl`: three outgoing ground paths; `converge`: three incoming channels. |
| `height` | 5.8 | Source height for aerial channels; unused by `crawl`. |
| `reach` | 3.5 | Ground spread or aerial source offset; also scales the light cutoff. |
| `width` | 0.063 | Half-width scale for the hot trunk; the halo extends farther. |
| `jitter` | 0.85 | Midpoint displacement relative to local segment length. |
| `intensity` | 1 | Stroke and local-light strength. |
| `color` | `#579dff` | Halo and light tint; the fresh core stays near white. |

| Tier | Max live cues | Draws / triangles | Visible particles / lights |
| --- | ---: | ---: | ---: |
| Mobile | 2 | 2 / 224 | 0 / 1 |
| Desktop | 3 | 3 / 1,152 | 0 / 2 |
| Cinematic | 4 | 4 / 4,608 | 0 / 3 |

Default `maxActive` is one; larger positive integers are capped by tier. Each slot owns one geometry/material. `clear()` hides the pool for reuse; `dispose()` frees it. Distances use the FX parent's local units.

**Common mistake:** Scheduling the cue at impact rather than before it. To land a strike at T, start it at `T - 0.22 * duration`.
