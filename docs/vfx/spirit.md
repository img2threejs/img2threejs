# Spirit

The input is a caller-owned Three.js mesh or group of meshes, including `SkinnedMesh`; no spirit model is bundled. Seeded barycentric samples evaluate the caller's current pose. If the cue has an anchor, samples stream upward from its world position, spiral into the posed surface, then shed again at release. Without an anchor they gather around the model in place. A bottom-up reveal crosses the translucent shell; its moving depth pattern, Fresnel rim and intermittent holes keep the shape in motion after it has formed. Animated smoke wisps share the particle draw.

With `flame: true` the form is made of fire. The shell burns from quill to tip along the model's `uv.y`, so each feather or limb needs `v` running outward; sparks and torn tongues stream back along their motion. The release starts at the outer ends: pieces fly off as streaking embers and burning feathers, and some embers sink slowly and go out last.

```js
import { createSpirit } from '../../runtime/vfx/spirit.mjs';
const model = new THREE.Mesh(new THREE.OctahedronGeometry(0.8),
  new THREE.MeshStandardMaterial({ color: '#639ddf' }));
model.position.y = 1.2;
model.visible = false; // Caller wants the model hidden outside the effect.
scene.add(model);
const spirit = createSpirit(THREE, scene, { model, seed: 5 });
const origin = new THREE.Object3D(); // Place at the impact point, or attach to a weapon socket.
scene.add(origin);
const cues = [{ at: 0, anchor: origin, vfx: { spirit: { duration: 1.7, spread: 1.3 } } }];
spirit.draw(cues, 0.48); // Update the model/bones to this time before the draw.
// On teardown: spirit.dispose(); the model, original materials and maps remain the caller's.
```

| Cue parameter | Default | Visible change |
| --- | --- | --- |
| `duration` | 1.85 s | Total birth, hold and dissolve lifetime. |
| `assembly` | 0.24 | Fraction of the lifetime allocated to convergence. |
| `release` | 0.38 | Final fraction allocated to dispersal. |
| `spread` | 1.45 units | Stream curl and drift radius; not the distance from anchor to model. |
| `particleSize` | 0.075 units | Billboard radius scale for luminous particles. |
| `smokeSize` | 0.48 units | Billboard radius scale for the soft smoke lobes. |
| `opacity` | 0.82 | Peak shell and cloud transparency multiplier. |
| `flame` | `false` | Draws the form and its release as fire. `color` then has little effect. |
| `color` | `#85beff` | Tint for the streaming particles, wisps and shell emission; source coloring remains underneath. |

The cloud adds one instanced draw and no lights: mobile 320 particles + 24 smoke puffs (688 triangles), desktop 1,000 + 64 (2,128), cinematic 2,400 + 144 (5,088). The shell adds the caller model's draws/triangles during the hold; choose a mobile-safe model yourself. One material clone per distinct source is allocated at construction. One model belongs to one adapter; only its newest live cue is displayed. `seed` changes surface sampling and drift. With no model there is nothing to assemble.

Common mistake: recreating or sharing the model or changing its material assignments while borrowed. Keep its topology and materials stable and update its pose before sampling. Material arrays and visibility are restored on clear, expiry and dispose. Standard mesh shaders get the shell treatment on their clones; a custom shader without Three.js's project/opaque chunks retains its own shading. The caller's original visibility determines what remains outside the effect.
