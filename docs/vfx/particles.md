# Particles

A hot core and biased lanes of sparks ignite at contact. Each spark, ember, dust mote or chip follows `p(t) = p₀ + v₀ I(t) + g (t − I(t))/k`, where `I(t) = (1 − exp(−kt))/k` for drag `k > 0`. Zero drag uses the ballistic parabola. At the first floor crossing a spark rebounds once with lower vertical speed and heat, then slides and burns out. The crossing is analytic at zero drag and solved within a bounded time bracket otherwise. Streaks taper behind projected velocity and shorten as they cool. Chips are faceted billboards; use [destruction](destruction.md) for bouncing solid rocks.

```js
import { createParticles } from './runtime/vfx/particles.mjs';
const particles = createParticles(THREE, scene, { quality: 'desktop', seed: 842 });
const anchor = new THREE.Object3D();
scene.add(anchor);
const cues = [{ at: 0.5, anchor, vfx: { particles: { speed: 12, color: '#ffb270' } } }];
particles.draw(cues, 0.73);
// particles.dispose() on teardown
```

| Cue parameter | Default (range) | Visual effect |
| --- | --- | --- |
| `duration` | 2.8 s (0.15–5) | Lifetime ceiling; sparks burn out earlier than embers. |
| `count` | 640 (1–1200) | Desired instance count, clamped to the tier. One slot is reserved for the hot core when at least 16 are available. |
| `speed` | 9.5 (0.2–24) | Initial burst speed, in layer units/second. |
| `spread` | 0.67 (0–1) | Low makes an upright burst; high sprays across the floor. |
| `gravity` | 11 (0–40) | Downward acceleration; less pronounced for ashes. |
| `drag` | 1.65 (0–10) | Higher values hang near the origin instead of outrunning the camera. |
| `size` | 0.038 (0.003–0.25) | Base half-width for individual silhouettes. |
| `color` | `#ffab58` | Spark and ember color as they cool. |
| `dustColor` | `#9f9bac` | Dust and chip pigment. |

| Quality | Instances / triangles per cue (max) | Draws / lights |
| --- | --- | --- |
| Mobile | 176 / 352 | 1 / 0 |
| Desktop | 560 / 1,120 | 1 / 0 |
| Cinematic | 1,200 / 2,400 | 1 / 0 |

`quality` sets the cap; integer `maxActive` selects slots (default 4, range 1–8). `seed` varies the size, lifetime and trajectory distribution. Cues overlap until the pool fills; newest win. No GPU allocations in sampling and no actual lights.

Common mistake: scaling `speed` up to make the contact powerful. At a close framing this sends sparks off-screen in the expansion frame. Start with faster early sparks and only increase `speed` alongside `drag`, or lower `spread`.
