# Destruction

Seeded fissures fork and narrow as their front advances. Near the origin the crack lips form V-grooves; farther out a dark strip gives the same cross-section in the shader. The glow falls off separately from the stone. Irregular slabs tilt over a shadowed basin and expose broken sides. This is depth above an intact floor, not a cut to the caller's terrain. Three rock scales follow up to three ballistic arcs, `y(t) = v₀t − ½gt²`, with restitution on landing. Hero rocks launch higher, finer debris travels faster, and selected trajectories leave short dust wakes. At rest, each rock is supported by its lowest rotated vertex.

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
| `duration` | 4.4 s (0.25–10) | Motion and fade window. Rock and non-lasting ground damage fade over its last 42%. |
| `radius` | 5.6 (0.25–16) | Overall fracture reach, footprint and rock size. |
| `lift` | 0.52 (0–2) | Slab displacement and hinge tilt, in effect-layer units. |
| `pieces` | 70 (0–140) | Desired solid rocks, clamped by the tier; zero retains the ground fracture only. |
| `force` | 1 (0–2) | Launch energy and plate kick. Zero suppresses flight and powered lift. |
| `bounce` | 0.28 (0–0.55) | Fraction of outgoing vertical speed retained on each bounce. |
| `color` | `#465269` | Base stone/debris color. |
| `crackColor` | `#82b7ff` | Hot fissure cores and debris rim light. |
| `lastingDamage` | `false` | Keeps the cooled basin, slabs and seams after expiry; never retains flying or settled rocks. |

| Quality | Rocks per cue / shared across cues | Triangles per rock | Ground triangles | Trail puffs per cue | Draws / lights per cue |
| --- | --- | --- | --- | --- | --- |
| Mobile | 24 / 30 | 24 | 228 | 20 | 5 / 0 |
| Desktop | 70 / 150 | 30 | 600 | 62 | 5 / 0 |
| Cinematic | 140 / 500 | 36 | 845 | 118 | 5 / 0 |

The active cues divide the tier's aggregate rock limit. `maxActive` (integer, default 4, range 1–8) gives slots to active impacts first; the newest cooled scars can occupy spare slots. Each dust puff is two triangles and counts toward `stats().particles`, not the solid rock cap. `clear()` hides all slots; a later draw of the same cue and time produces the same result, including residue. `dispose()` removes the slots and releases their resources. An action clock clears its visual adapter at the end of the action; a caller that wants residue beyond that boundary should sample destruction separately.

Common mistake: following a weapon bone with the ground anchor. Put the anchor on the actual contact plane and leave it there; the module assumes horizontal ground in the effect layer's local space and does not query a terrain collider.
