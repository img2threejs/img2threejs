# Directing a cinematic weapon action

A high-impact action reads from pose and timing first. If it fails with the effects hidden and the
sound muted, adding particles will not give it weight. Stay in the user's reference lane: a
visible shape or motif can drive the effect, but never invent an engraved symbol or animal as
reference evidence. The [director](../../docs/vfx-director.md) packages the decisions and rounds.

| Beat | Direction | Look for in the capture |
| --- | --- | --- |
| Anticipation | Start legible and quiet. Let the grip move first, shoulders/shaft load, and the head lag. Charge a specific inlay or edge, not the whole frame. Hold a short breath before release. | The silhouette still identifies the weapon. Eye follows the charge to the upcoming strike. |
| Commitment | Fast fall or cut, not a linear speed ramp. A narrow trail follows the swept edge; it never leads the steel. Make early hits distinct and smaller than the finisher. | The direction reads in one frame; the head is traveling toward the actual contact plane. |
| Contact | A short pose hold at the exact contact plane. Concentrate the hot core around the face or point. One strong transient and one small camera impulse; keep the subject readable. | No floating face, local clipping only, and a stronger image than the preceding beat. |
| Consequence | Propagate outward from the stationary impact point. First pressure front and close chips, then flying stones, then broad rolling dust, then settling grit. Separate fast expansion from slow falloff. | Layers have visibly different speeds and size ranges; ground damage is centered at contact. |
| Aftermath | Withdraw the strongest light first, then quiet the air. Reveal the original silhouette before returning to idle. Let only the intentional trace linger within the beat. | No halo, shake, debris or sound hanging into the reset; replay starts clean. |

## Weight and timing

Use the correct grip pivot, a definite point of resistance, and follow-through. A heavy hammer
can have a long load and a fast fall; no need to slow the entire sequence. A slim edge may carry
through the hit instead of stopping dead. Author hit-stop for the weapon pose, not a paused clock:
contact sparks and the audio transient must still start on the contact sample. Floor debris,
dust and spreading cracks use the sampled world contact point, not a socket that moves away.
Pin trails to motion sampled at absolute time, so scrubbing does not make streaks jump.

## Layers and contrast

Give one effect visual priority at a time. Make a primary form, a short interface layer (grit,
forks, material bounce), and a slower secondary tail. Vary direction, clump density and lifetime;
one strong branch on the silhouette beats a dense, uniform screen of white forks. Use a compact
bright core, secondary cooler color and dark negative space. Darken the windup by subtracting FX
light and excess fill, not by taking the frame to black. Do not use full-frame white, repeated
alternating flashes or camera shake to cover a weak contact pose. Inspect the effect isolation at
identical poses/cameras so a change in lighting is not mistaken for stronger geometry.

## Sound

Use SFX tied to the same cue clock as the pose: short dry transient on contact, rounded body a
little behind it, separated debris events, distant tail last. Remove layers before boosting gain.
Leave space before contact rather than stacking every layer at peak. Compare muted and audible
playback; the pose must sell the hit on its own. On a small speaker, keep an audible midrange cue
instead of relying on sub-bass. Unlock with a user gesture and confirm pause, seek, mute and replay
do not leave old voices. Use original or cleared SFX; the local review scripts do not listen or
license assets.

## Mobile

Keep the exact timing, strike anchor, primary silhouette and a few close chips. Cut secondary forks,
far debris, overlapping translucent layers and post resolution first. Use a camera and bloom profile
that avoids flashes and square artifacts on the actual device; a missing effect is preferable to
an unreadable hit. Check pause/seek/replay with touch controls at 390 CSS pixels, take measured
peak counts on the overlapping beat, and state device/renderer limits instead of promising FPS.

The owner's Tiger Hammer cue sheet informed staged inlay charge, a held breath, and the
contact → stone → dust split. The Raven Scythe cue sheet informed unequal combo strengths,
pre-contact contrast and a tail that returns to the source. The M4 WarHauler pair informed the
same-camera, same-pose FX-on/off comparison; the director's clean pass also removes added FX lights
so it can detect their residue. These are craft precedents, not reusable assets or evidence for a
new weapon.
