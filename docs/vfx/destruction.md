# Destruction

One ground disc is fractured into Voronoi cells around jittered rings of sites, so breaks run roughly radially and concentrically and neighbouring slabs share the same line, including its small chips. Pieces are smaller near the center. Each slab keeps its flat original top, has real thickness and rough sides, and rises as a rigid body: the ring next to the pit stays low, the next forms the raised rim, and the outside settles unevenly. Skipped cells expose gravel. The pit is a bowl that the floor disc's shader traces below the ground plane along the eye ray, with torn walls and rubble at the bottom. It looks recessed from any side, but the caller's floor stays intact: nothing can fall into it, and geometry at ground level is not occluded by its walls.

Seeded fissures continue from the outer slab corners, then fork and narrow as their front advances. The glow falls off separately from the stone. Three rock scales follow up to three ballistic arcs, `y(t) = v₀t − ½gt²`, with restitution on landing. Hero rocks launch higher, finer debris travels faster, and selected trajectories leave short dust wakes. Each puff turns and offsets its value noise by its position, so neighbouring puffs rarely look alike. At rest, each rock is supported by its lowest rotated vertex, and larger rocks travel far enough out that a camera 20° above the ground still sees the contact point past them. A rock in flight can still cross in front of the weapon.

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
| `lift` | 0.52 (0–2) | Slab height and tilt, in effect-layer units. Tilt stops growing once `lift × force` passes about 16% of `radius`. |
| `pieces` | 70 (0–140) | Desired solid rocks, clamped by the tier; zero retains the ground fracture only. |
| `force` | 1 (0–2) | Launch energy and plate kick. Zero suppresses flight and powered lift. |
| `bounce` | 0.28 (0–0.55) | Fraction of outgoing vertical speed retained on each bounce. |
| `color` | `#465269` | Base stone/debris color. |
| `crackColor` | `#82b7ff` | Hot fissure cores and debris rim light. |
| `lastingDamage` | `false` | Keeps the cooled pit, slabs and seams after expiry; never retains flying or settled rocks. |

| Quality | Rocks per cue / shared across cues | Triangles per rock | Ground triangles | Trail puffs per cue | Draws / lights per cue |
| --- | --- | --- | --- | --- | --- |
| Mobile | 24 / 30 | 24 | up to 232 (9–11 slabs) | 20 | 5 / 0 |
| Desktop | 70 / 150 | 30 | up to 612 (about 23–30 slabs) | 62 | 5 / 0 |
| Cinematic | 140 / 500 | 36 | up to 867 (about 37–42 slabs) | 118 | 5 / 0 |

`motion: 'freeze'` grows clusters of pointed crystals out of the ground instead: see-through, with bright edges, inner cracks and rime at the foot, at the same triangle count. `motion: 'implode'` draws smoother stones to the anchor, where they shrink away.

The active cues divide the tier's aggregate rock limit. `maxActive` (integer, default 4, range 1–8) gives slots to active impacts first; the newest cooled scars can occupy spare slots. Each dust puff is two triangles and counts toward `stats().particles`, not the solid rock cap. `clear()` hides all slots; a later draw of the same cue and time produces the same result, including residue. `dispose()` removes the slots and releases their resources. An action clock clears its visual adapter at the end of the action; a caller that wants residue beyond that boundary should sample destruction separately.

Common mistake: following a weapon bone with the ground anchor. Put the anchor on the actual contact plane and leave it there; the module assumes horizontal ground in the effect layer's local space and does not query a terrain collider.
