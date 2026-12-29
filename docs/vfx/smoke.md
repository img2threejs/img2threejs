# Smoke

The skirt and directional jets travel as `r₀ + v(1 − exp(−kt))/k` and spread into a broad ground wake. A separate eruption column rises and leans above them. Projected travel stretches the early dust; overlapping puffs, domain-warped erosion and a density sample toward the source soften the outlines as it expands. Desktop and cinematic add finer detail near the camera. The contact rim decays exponentially.

```js
import { createSmoke } from './runtime/vfx/smoke.mjs';
const smoke = createSmoke(THREE, scene, { quality: 'mobile', seed: 108 });
const anchor = new THREE.Object3D(); // position on the ground at contact
scene.add(anchor);
const cues = [{ at: 0.4, anchor, vfx: { smoke: { radius: 4, lightColor: '#bfccff' } } }];
smoke.draw(cues, 0.6); // sample again with the current action time before rendering
// smoke.dispose() when unloading the effect
```

| Cue parameter | Default (range) | Visual effect |
| --- | --- | --- |
| `duration` | 3.6 s (0.15–8) | Limits linger and the full fade. |
| `radius` | 4.6 (0.25–12) | Skirt/jet reach and billow size. |
| `height` | 5.2 (0.2–12) | Rise of the eruption column. |
| `density` | 0.76 (0–1) | Opacity and separation between puffs. Zero hides the cue. |
| `color` | `#7f7783` | Shadowed dust pigment. |
| `lightColor` | `#9fcbff` | Embedded contact light and rim tint. |
| `light` | 1.35 (0–3) | Strength of contact illumination before it cools. |
| `softness` | 0.36 (0.01–2) | Fade depth in view units at opaque intersections; only with depth input. |
| `heading` | 0° (−180–180) | Column lean in the effect layer's local XZ plane. `0` is +X, `90` is +Z. Aim behind the weapon in the hero view. |

| Quality | Puffs / triangles per cue | Draws / lights |
| --- | --- | --- |
| Mobile | 38 / 76, one fewer noise octave | 1 / 0 |
| Desktop | 96 / 192 | 1 / 0 |
| Cinematic | 168 / 336 | 1 / 0 |

`quality` selects these limits; integer `maxActive` (default 4, range 1–8) allocates that many slots and keeps newest active cues. `seed` changes the eddies and birth sequence. No depth texture by default: opaque depth testing and a low ground fade still apply. To soften other intersections, pass `{ depthTexture: opaquePass.depthTexture }` at creation. Render opaque geometry into that **separate** target before the smoke pass, with matching camera, depth range and viewport mapping. Use conventional WebGL depth, not logarithmic or reverse depth. The effect borrows the texture and never resizes or disposes it.

Common mistake: sampling the depth attachment currently being rendered. That creates framebuffer feedback; provide a separate opaque pass, or omit the texture.
