# Camera FX

With normalized age `u`, translation and seeded rotational shake use `(1 − u)² exp(−3u) (1 − exp(−225 × age))`. The FOV punch adds another `(1 − u)` for a faster recovery. Contributions sum, then clamp, and are applied to the camera's unmodified pose, not the previous effect sample. Kicks use camera-local axes; FOV applies only to perspective cameras.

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
| `frequency` | 9 Hz | Base shake frequency, with lower yaw and faster roll components. |
| `fov` | 3.5° | Positive widens and negative narrows the field of view. |

All tiers: zero draws/triangles/particles/lights; CPU transform and projection updates only. Mobile scales shake to 75%. `maxActive` defaults to 4 (1–8); `seed` changes shake phase. `reducedMotion` disables rotation/FOV and keeps 35% of translation. This effect does not implement hit-stop.

Common mistake: feeding the shaken camera back into tracking controls as their input pose. Call `restore()` before authoring the base each frame; then run the effect after controls and before render. Repeated direct draws clear the previous impulse automatically.
