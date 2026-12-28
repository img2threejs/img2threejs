# Destruction

Seeded jagged spokes split into shorter branches; each fragment of a crack reveals at `0.29 s × normalized path length`. Broken rim plates rise in a radial sequence and relax to a damaged pose. The center is a shaded basin decal and the lifted rim is solid geometry; this does not cut or displace the host terrain. Pebbles use up to three exact ballistic arcs: `y(t) = v₀t − ½gt²`, then flight velocity after each impact is multiplied by restitution. Horizontal drift and spin stop after the final arc. For support, center height subtracts the lowest rotated vertex, so even uneven pieces sit on the local ground without floating.

```js
import { createDestruction } from './runtime/vfx/destruction.mjs';
const rubble = createDestruction(THREE, scene, { quality: 'mobile', seed: 35 });
const anchor = new THREE.Object3D();
scene.add(anchor); // set to the stationary point where the weapon contacts the ground
const cues = [{ at: 0.55, anchor, vfx: { destruction: { radius: 3.5, pieces: 24 } } }];
rubble.draw(cues, 0.72);
// rubble.dispose() on teardown
```

| Cue parameter | Default (range) | Visual effect |
| --- | --- | --- |
| `duration` | 4.4 s (0.25–10) | Visibility window; shorter values trim motion and busy ground. |
| `radius` | 4.4 (0.25–16) | Overall fracture reach, footprint and rock size. |
| `lift` | 0.36 (0–2) | Plate displacement, in effect-layer units. |
| `pieces` | 70 (0–140) | Desired solid rocks, clamped by the tier; zero retains the ground fracture only. |
| `force` | 1 (0–2) | Launch energy and plate kick. Zero suppresses flight and powered lift. |
| `bounce` | 0.28 (0–0.55) | Fraction of outgoing vertical speed retained on each bounce. |
| `color` | `#465269` | Base stone/debris color. |
| `crackColor` | `#82b7ff` | Hot crack cores and reflected flash; they cool to dark seams. |

| Quality | Rock cap per cue / shared across cues | Triangles per rock | Ground geometry (max) | Draws / lights per cue |
| --- | --- | --- | --- | --- |
| Mobile | 24 / 30 | 24 | 232 triangles | 4 / 0 |
| Desktop | 70 / 150 | 30 | 612 triangles | 4 / 0 |
| Cinematic | 140 / 500 | 36 | 867 triangles | 4 / 0 |

The active cues divide the tier's aggregate rock limit. `maxActive` (integer, default 4, range 1–8) caps overlapping cues, newest first. `quality` changes fracture count and rock meshes; `seed` changes the static fracture topology and trajectories.

Common mistake: following a weapon bone with the ground anchor. Put the anchor on the actual contact plane and leave it there; the module assumes horizontal ground in the effect layer's local space and does not query a terrain collider.
