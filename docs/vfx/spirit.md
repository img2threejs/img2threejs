# Spirit

The input is a caller-owned Three.js mesh or group of meshes, including `SkinnedMesh`; no spirit model is bundled. Seeded samples pick rest triangles by surface area and use square-root barycentric sampling. Each frame, the three vertices are evaluated at the current pose. For each sample the position is `posedSurface + drift × spread × (gather + 0.9 × release + residual)`. Gather and release use staggered smoothsteps; a translucent shell crossfades to preserve the silhouette during the hold. Broad low-contrast billboards supply smoke behind the brighter particle cores.

```js
import { createSpirit } from '../../runtime/vfx/spirit.mjs';
const model = new THREE.Mesh(new THREE.OctahedronGeometry(0.8),
  new THREE.MeshStandardMaterial({ color: '#639ddf' }));
model.position.y = 1.2;
model.visible = false; // Caller wants the model hidden outside the effect.
scene.add(model);
const spirit = createSpirit(THREE, scene, { model, seed: 5 });
const cues = [{ at: 0, vfx: { spirit: { duration: 1.7, spread: 1.3 } } }];
spirit.draw(cues, 0.48); // Update the model/bones to this time before the draw.
// On teardown: spirit.dispose(); the model, original materials and maps remain the caller's.
```

| Cue parameter | Default | Visible change |
| --- | --- | --- |
| `duration` | 1.85 s | Total birth, hold and dissolve lifetime. |
| `assembly` | 0.24 | Fraction of the lifetime allocated to convergence. |
| `release` | 0.38 | Final fraction allocated to dispersal. |
| `spread` | 1.45 units | Travel away from the posed model during birth and release. |
| `particleSize` | 0.075 units | Billboard radius scale for luminous particles. |
| `smokeSize` | 0.48 units | Billboard radius scale for the soft smoke lobes. |
| `opacity` | 0.82 | Peak shell and cloud transparency multiplier. |
| `color` | `#85beff` | Smoke and particle tint; shell retains source material colors. |

The cloud adds one instanced draw and no lights: mobile 320 particles + 24 smoke puffs (688 triangles), desktop 1,000 + 64 (2,128), cinematic 2,400 + 144 (5,088). The shell adds the caller model's draws/triangles during the hold; choose a mobile-safe model yourself. One material clone per distinct source is allocated at construction. One model belongs to one adapter; only its newest live cue is displayed. `seed` changes surface sampling and drift. With no model there is nothing to assemble.

Common mistake: recreating/replacing geometry, sharing the same model between adapters or changing its material assignments while it is borrowed. Keep the model, topology and materials stable for the adapter lifetime, and update its pose before sampling. Material arrays and visibility are restored on clear, expiry and dispose. Use ordinary fadeable Three.js materials; custom shader injection is not cloned. The caller's original visibility determines what remains outside the effect.
