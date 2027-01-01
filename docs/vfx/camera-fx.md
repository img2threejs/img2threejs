# Camera FX

Translation rises with a smoothstep to its peak at `min(18 ms, duration × 0.18)` and decays exponentially, with a time constant no longer than 42 ms and a taper at the cue boundary. The direction does not reverse. Rotation favors one pitch impulse with a small seeded ripple; FOV decays faster still. Contributions of one instance sum and clamp; instances on the same camera add up and lift off together, in any order. Kicks use camera-local axes; FOV applies only to perspective cameras.

```js
import { createCameraFx } from '../../runtime/vfx/camera-fx.mjs';
const cameraFx = createCameraFx(THREE, camera, { quality: 'mobile', seed: 9,
  reducedMotion: matchMedia('(prefers-reduced-motion: reduce)').matches });
const cues = [{ at: 0.32, vfx: { 'camera-fx': { kick: 0.21, yaw: -35, fov: 4 } } }];
function frame(t) {
  cameraFx.restore(); // Strip the previous effect before any orbit control or camera animation.
  controls.update();
  cameraFx.draw(cues, t);
  renderer.render(scene, camera);
}
// On teardown: cameraFx.dispose();
```

| Cue parameter | Default | Visible change |
| --- | --- | --- |
| `duration` | 0.52 s | Length of the decaying impulse; no effect remains at expiry. |
| `kick` | 0.16 units | Peak translation control before the impulse envelope. |
| `yaw` | −25° | Direction in camera-local XZ; 0 goes backward, +90° moves right. |
| `lift` | 0.25 | Upward component relative to horizontal kick. Negative values kick down. |
| `shake` | 1.65° | Rotation amplitude control; 0 leaves translation/FOV only. |
| `frequency` | 9 Hz | Frequency of the small rotational ripple inside the kick. |
| `fov` | 3.5° | Positive widens and negative narrows the field of view. |

All tiers: zero draws/triangles/particles/lights; CPU transform and projection updates only. Mobile uses less rotational amplitude than desktop or cinematic. `maxActive` defaults to 4 (1–8); `seed` changes the ripple phase. `reducedMotion` disables rotation/FOV and keeps 35% of translation. Pass `parent` to scale the kick with a scaled effect layer. This effect does not implement hit-stop.

Common mistake: feeding the shaken camera back into tracking controls as their input pose. Call `restore()` before authoring the base each frame; then run the effect after controls and before render. Repeated direct draws clear the previous impulse automatically. `restore()` ends the frame for every effect on that camera: each stays off until its own next `draw()`, or `show()` to repeat its last sample. Inside a composed skill, `advance()` and `restoreCamera()` do this for you.
