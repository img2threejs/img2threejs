# Sound

`createSound` implements the action clock's audio adapter contract. Each SFX preset sums weighted, delayed mono layers made from band-limited seeded noise, decaying resonant modes, chirps and irregular debris pulses. Heavy impact combines a sharp contact, a mid-band crush of inharmonic metal resonances and rock contacts, a sustained falling sub, and separate stone, rolling thunder and late debris. The mid-band body stays present on small speakers. At cue time, `sourceOffset = max(0, late × playbackRate − authoredLayerDelay)`; expired layers are discarded. A soft-knee sample limiter preserves headroom even when callers overlap recordings.

```js
import { createActionClock } from '../../runtime/scripts/action-fx.mjs';
import { createSound } from '../../runtime/vfx/sound.mjs';
const audio = createSound({ context: audioContext, seed: 7, maxVoices: 3 });
const clock = createActionClock({ duration: 3, cues: [{ at: 0.35,
  sound: { preset: 'heavy-impact', gain: 0.85, position: { x: 0, y: 0, z: -2 } } },
] }, { audio });
playButton.onclick = async () => {
  await audio.unlock(); // Unlock from a user gesture.
  clock.play(performance.now() / 1000);
};
// In the render loop: clock.advance(performance.now() / 1000);
// On teardown: clock.dispose(); the AudioContext remains yours.
```

| Cue field | Default | Audible change |
| --- | --- | --- |
| `preset` | `heavy-impact` | Selects one of `electric-charge`, `air-rip`, `metal-impact`, `stone-break`, `sub-bass`, `thunder`, `debris`, `slash`, `roar-swell`, `heavy-impact`, `wind-whirl`. |
| `gain` | 0.86 | Linear cue gain (0 suppresses; caps at 2 before the limiter). |
| `pitch` | 1 | Playback rate (0.25–4) before a small seeded variation; also changes duration. |
| `position` | omitted | Scene/listener coordinates `{ x, y, z }`; equal-power panning and distance attenuation. Omit it or set adapter option `spatial: false` for non-spatial playback. |
| `buffer` | omitted | Whole caller `AudioBuffer`, or a partial map from layer name to caller `AudioBuffer`. Layers use the same names as presets except `heavy-impact`; its extra layer names are `transient` and `body`. The existing layer delay/gain remains. No network lookup or buffer ownership transfer. |

All visual tiers use the same audio defaults: four concurrent cues (1–8 via `maxVoices`), one source and gain per stock cue (up to six of each when substituting layers), an optional panner per cue, and one shared limiter. Up to 11 mono synth buffers and eight additional preset mixes are cached lazily per adapter, at up to 48 kHz. The longest stock layer is 2.12 s before pitch adjustment; replaced recordings are not trimmed to the old adapter's 0.5 s cap. `prepare(presets)` builds mixes ahead of time in short slices and resolves when they are ready. A preset used earlier finishes what is missing at once, on the calling frame; no layer is ever started twice. After an interruption the adapter plays again when the context returns to `running`, provided `unlock()` had succeeded. Saturation drops new cues, not old ones. `cancel()`, mute and dispose cut outstanding layers. `seed` controls synthesis and detune; the context and optional destination are borrowed.

Common mistake: setting the action clock's duration to the moment of impact. The clock cancels audio on action end; leave time for the tail or trigger a separately owned ambient adapter. For a three-cut combo, raise the final slash gain, lower its pitch, and place a separate `heavy-impact` at the finisher contact. The browser probe in `tests/vfx-motion-browser.mjs` renders both that combo and a charge → air rip → strike → stone break → debris → thunder timeline when `IMG2_VFX_MOTION_EVIDENCE` is set. No human has listened to the offline validation renders.
