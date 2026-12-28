# Optional Three.js action runtime

These ES modules are independent of the reconstruction pipeline. Import them from a checkout or
from `img2threejs/runtime/scripts/detail-budget.mjs` and `img2threejs/runtime/scripts/action-fx.mjs`
in the npm package that includes them. Supply your application's Three.js instance and, for sound,
its own `AudioContext`. Neither module imports Three.js, accesses browser globals on import, or
loads assets. The example and checks use Three.js 0.188.0 (r188) and Chromium/WebGL 2.
The example was also checked against the previous pin, 0.186.1 (r186).

## Count and reduce detail

```js
import { countSubmittedTriangles, createDetailBudget } from 'img2threejs/runtime/scripts/detail-budget.mjs';

// mesh.geometry is the original full-detail LatheGeometry; profile is its authored profile.
const detail = createDetailBudget(THREE, mesh, {
  nearPixels: 160, hysteresis: 0.2, segments: 12, maxTriangles: 800,
  build: segments => new THREE.LatheGeometry(profile, segments),
});

// After updating the camera and animation; before render.
detail.update(camera, { width: viewportCssWidth, height: viewportCssHeight });
const triangles = countSubmittedTriangles(scene);
// On opt-out or teardown:
detail.dispose();
```

`countSubmittedTriangles(root)` uses actual index/position counts and intersects the draw range
with each visible material group. It counts complete triangles independently per draw (including
re-submission by overlapping groups) and multiplies by an `InstancedMesh`'s draw count. Single
materials ignore groups; material visibility is not inherited by children. Hidden branches,
non-mesh objects, wireframe draws, `BatchedMesh` and `InstancedBufferGeometry` are excluded.
This is normal mesh topology submission **before** camera layer/frustum filtering, not
`renderer.info.render.triangles`: it does not predict culling, shadow or transmission passes,
transparent double-side passes, alternate-camera views, custom render hooks or fragment cost.
Compare the counted root with actual renderer draws under a controlled camera and pass setup.
A `THREE.LOD` can have all levels visible before its first selection. Before counting, refresh
the camera and scene world matrices, then call `lod.update(camera)` on each LOD to select its
visible level for that camera. The counter reads visibility; it does not update LODs.

`update` projects the original local bounding box into the supplied perspective or orthographic
camera's viewport. The larger CSS-pixel span controls the switch: reduce at or below
`nearPixels * (1 - hysteresis)` (and strictly below `nearPixels`), restore at or above `nearPixels`.
Invalid projections, the near plane and objects behind the camera retain or restore the original.
One lazy alternate is cached; `segments` must be an integer in `1..256`. The alternate must actually
be lighter, fit `maxTriangles` and use at most `3 * maxTriangles` vertices. The runtime cannot
bound work **inside** the caller's factory; pass `segments` through to bounded procedural builders.
`update` returns `original`, `reduced`, `external` (app replaced `mesh.geometry`) or `disposed`;
`detail.reason` reports unsupported topology or the first rejected alternate without retrying.

Use static ungrouped, full-range BufferGeometry on one ordinary mesh with one material. Skinning,
morphs, instancing, batched meshes, grouped/range-limited surfaces, and instanced/interleaved
attributes are not swap targets. Use the same local-space shape/scale, attributes and material
semantics. Attribute layout and basic buffers are validated, not UV correspondence or silhouette
quality. `build` must hand over **fresh, unshared** geometry: the controller disposes its alternate
or a rejected transferred result, never the borrowed original, mesh, animation, or materials.
Do not hand a geometry already used elsewhere to `build` or share the controller-owned alternate.
The exact original is restored on dispose if the alternate is still installed.

Use `performanceBudget.targetTriangles` and `geometryDescriptor.decimate` for the offline/base
triangle budget ([skill step 6a](https://github.com/img2threejs/img2threejs/blob/main/SKILL.md#the-loop-scripts-do-enforcement-agent-vision-does-judgment)).
Runtime LOD is an optional additional reduction for shrinking screen footprints, not a spec gate or
a general simplifier. Keep mesh transforms and sockets animated as usual. For CPU vertex deformation
using external rest-position/normal/weight arrays, the runtime cannot detect or rebind them:
leave the mesh opted out, or dispose the controller **before** updating those buffers or drawing
an active deformation. Only freeze into a static, topology-compatible original and alternate before
opting back in. Merely pausing the animation without changing the renderer's vertex-buffer reads
is not a safe swap.

## Drive one action with two adapters

```js
import { createActionAudio, createActionClock, createRingVisuals } from 'img2threejs/runtime/scripts/action-fx.mjs';

const visual = createRingVisuals(THREE, scene, { maxActive: 2 });
const audio = createActionAudio({ context: audioContext, maxVoices: 2 });
const clock = createActionClock({ duration: 1.6, cues: [
  { at: 0.5, anchor: socket, visual: { size: 0.35, duration: 0.35 }, sound: { gain: 0.4 } },
] }, { visual, audio });

// Supply the same host clock in seconds on user commands and each frame.
const now = () => performance.now() / 1000;
enableSoundButton.onclick = () => audio.unlock(); // explicit gesture, never on mount
muteButton.onclick = () => audio.setMuted(!audio.muted);
playButton.onclick = () => clock.play(now());
// In the frame loop, update the anchor's pose for this sample, then sample and draw.
function sampleFrame() { clock.advance(now()); renderer.render(scene, camera); }
```

The clock takes up to 1,024 authored cues in seconds (`0 <= at < duration`); it snapshots cue
entries and preserves author order for equal times. Nested payloads and Three.js references are
borrowed; don't mutate cue configuration during playback. Use an existing socket/bone, not a hidden
fixed-world coordinate. The provided ring follows the socket's **position**; its plane comes from
its parent effect layer. After pose changes, the adapter resolves the anchor into that layer.

- `play(now)` starts at zero (including a zero-time cue) or resumes the paused position. At the
  end of the action it starts a fresh run. `advance(now)` is monotonic during playback.
- `pause(now)` freezes the exact visual pose and cuts voices; it does not dispatch a crossed cue
  on the way to pause. Resume does not repeat the paused boundary. `seek(position, now)` updates
  the visual sample without replaying passed cues, including at the destination; it cuts voices and
  preserves playing/paused state unless seeking to the end. `stop()` clears visible FX, cuts voices
  and rewinds. `dispose()` releases the adapters and is idempotent.
- For externally authored action timings, map markers to `{ at, ...payload }`. Custom adapters use
  `visual.draw(sortedCues, position)`, `visual.clear()`, `audio.trigger(cue, lateBySeconds)`,
  `audio.cancel()` and `dispose()` on each adapter. A visual adapter can sample the character pose
  at exactly `position` before posing its effects. The clock owns each supplied adapter; the built-in
  adapters borrow the parent, context and audio destination.
- The shared cue time is deterministic, not a sample-accurate display/driver guarantee. Audio is
  dispatched on the first frame that crosses a cue and starts at its elapsed offset; expired sounds
  are dropped, never played late from the start. End, seek, pause, stop, mute and disposal cut
  outstanding sound. Locked, muted, unavailable or full voices are discarded, not queued.
- `sound: {}` uses a short seeded noise transient. `{ buffer, gain }` accepts a caller-owned
  `AudioBuffer`; files, loading and licensing are the caller's responsibility. No sound is started
  without `unlock()`; call it in a user gesture and handle a rejected resume. The adapter never
  closes the context. Real context suspension cancels outstanding voices and requires a fresh unlock.

### Resource bounds

| Resource | Default | Hard bound |
| --- | --- | --- |
| Reduced geometries | 1 per budget | 1 owned alternate; `segments` 256 max; caller sets triangle/vertex cap |
| Ring slots | 4 | 16, with one shared geometry and one material per slot |
| Submitted ring triangles | 192 | 48 per ring (24 fixed radial segments, one draw); 768 at 16 slots |
| Sound voices | 4 | 8 simultaneous, two audio nodes per voice, at most 0.5 s per cue |

Slots are reused; newest active rings win at saturation. Voices already playing get priority over
new ones. Per-voice linear gain is clamped to 1 then divided by `maxVoices` for headroom on
normalized sources. These are resource and topology counts, not FPS or audio latency claims.

## Run the minimal local example

From a checkout at a revision containing these sources, install the existing dev dependencies with
`npm install --ignore-scripts --no-package-lock`. Save this as `action-demo.html` at the checkout root
(not part of the example source), run `python3 -m http.server --bind 127.0.0.1 8080`, and open
`http://127.0.0.1:8080/action-demo.html`:

```html
<!doctype html>
<meta charset="utf-8">
<title>Action runtime</title>
<main></main>
<script type="module">
  import * as THREE from './node_modules/three/build/three.module.js';
  import { mountActionRuntime } from './docs/examples/action-runtime.mjs';
  const demo = mountActionRuntime(THREE, document.querySelector('main'));
  addEventListener('pagehide', () => demo.dispose(), { once: true });
</script>
```

Play the action to see the ring follow the moving object. Enable sound first to hear the same cue.
Use Far or Orbit and toggle Triangle budget to compare 9,216 and 1,152 prop triangles; Near restores
9,216 exactly. Each visible ring adds 48 triangles. `npm run test:mesh-export` exercises this example
and the runtime in the installed-dependency job. Run the focused browser test with
`IMG2_ACTION_EVIDENCE=/absolute/output/path node --test tests/action-runtime-browser.mjs` to save the
720 × 480 comparison frames, synchronous draw+`gl.finish()` sample summaries and offline audio
peak/timing data. For a local CloakBrowser install, also set `IMG2_ACTION_CLOAK_MODULE` to the absolute
entry module. Do not treat headless draw timings as production FPS; record the renderer/driver,
timer precision and load conditions with the sample set.
