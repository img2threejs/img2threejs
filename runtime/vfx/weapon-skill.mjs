import { createActionClock } from '../scripts/action-fx.mjs';
import { qualityOf, readParams } from './core.mjs';
import { PRESETS } from './presets.mjs';

const TIERS = ['mobile', 'desktop', 'cinematic'];
const SLOW_FRAME = 0.025;
const FAST_FRAME = 0.019;
const SLOW_SAMPLES = 4;
// A frame callback carries the time its frame began, which can precede the click that started playback.
const LATE_FRAME = 1;
// Admit legible contact, motion and consequence before the supporting layers.
const PRIORITY = ['lightning', 'destruction', 'weapon-trail', 'wind', 'shockwave', 'spirit',
  'fire', 'energy', 'particles', 'smoke', 'atmosphere', 'camera-fx'];

function checkTime(value) {
  if (!Number.isFinite(value) || value < 0) throw new RangeError('Expected a finite, nonnegative time in seconds');
}

function readPreset(preset) {
  if (typeof preset === 'string') {
    if (!Object.hasOwn(PRESETS, preset)) throw new RangeError(`Unknown weapon VFX preset: ${preset}`);
    return PRESETS[preset];
  }
  if (!(Number.isFinite(preset?.duration) && preset.duration > 0)) throw new RangeError('A custom preset needs a positive duration in seconds');
  if (!Array.isArray(preset.cues)) throw new TypeError('A custom preset needs an array of cues');
  const ids = new Set();
  for (const { id, at, hitStop = 0, vfx, optional = [] } of preset.cues) {
    if (typeof id !== 'string' || !id || ids.has(id)) throw new RangeError(`Preset cue ids must be unique, nonempty strings: ${id}`);
    ids.add(id);
    if (![at, hitStop].every(x => Number.isFinite(x) && x >= 0) || at > preset.duration) throw new RangeError(`Preset cue ${id} has an invalid at or hitStop`);
    if (!vfx || typeof vfx !== 'object') throw new TypeError(`Preset cue ${id} needs a vfx object`);
    if (!Array.isArray(optional) || optional.some(name => !Object.hasOwn(vfx, name))) throw new RangeError(`Preset cue ${id} can only list its own effects as optional`);
  }
  return preset;
}

function effectParams(meta, params, intensity) {
  const scaled = { ...readParams(meta, params) };
  for (const [name, factor] of Object.entries({ intensity, force: intensity, opacity: intensity,
    density: intensity, gain: intensity, haze: intensity, mist: intensity,
    kick: intensity, shake: intensity, radius: Math.sqrt(intensity) })) {
    const rule = meta.params[name];
    if (rule?.type !== 'number' && rule?.type !== 'int') continue;
    const value = scaled[name] === 0 ? 0 : scaled[name] * factor;
    scaled[name] = Math.max(rule.min, Math.min(rule.max, rule.type === 'int' ? Math.round(value) : value));
  }
  return Object.freeze(scaled);
}

function compile(preset, { modules, metadata, weapon, anchors, effects, intensity, audio, camera, spiritModel, sampleLaunch }) {
  const factories = new Map();
  const cueIds = new Set(preset.cues.map(cue => cue.id));
  const effectIds = new Set(preset.cues.flatMap(cue => Object.keys(cue.vfx)));
  for (const [id, override] of Object.entries(effects)) {
    if (override !== false && (!override || typeof override !== 'object')) throw new TypeError(`Override ${id} must be an object or false`);
    if (cueIds.has(id)) {
      const cue = preset.cues.find(cue => cue.id === id);
      for (const name of Object.keys(override)) {
        if (!Object.hasOwn(cue.vfx, name)) throw new RangeError(`Cue ${id} does not use weapon VFX module ${name}`);
      }
    } else if (!effectIds.has(id)) throw new RangeError(`Unknown effect or cue override: ${id}`);
  }
  let duration = preset.duration;
  let bladeBase;
  const sampleWind = anchors.sampleWind ?? (typeof anchors.sampleBlade === 'function'
    ? (at, _anchor, out) => anchors.sampleBlade(at, bladeBase, out) : undefined);
  const cues = preset.cues.map(({ id, at, anchor, vfx, hitStop, optional = [] }) => {
    const params = {};
    for (const [name, defaults] of Object.entries(vfx)) {
      const global = effects[name], local = effects[id] === false ? false : effects[id]?.[name];
      if (global === false || local === false || (name === 'sound' && !audio) || (name === 'camera-fx' && !camera)
        || (name === 'spirit' && metadata && !spiritModel)) continue;
      const create = Object.hasOwn(modules, name) ? modules[name] : undefined;
      if (typeof create !== 'function') throw new Error(`Missing weapon VFX module: ${name} (cue ${id})`);
      const meta = create.META ?? modules.META?.[name] ?? metadata?.[name];
      if (meta?.id !== name || meta.params?.duration?.type !== 'number') {
        throw new Error(`Missing or invalid META for weapon VFX module: ${name} (cue ${id})`);
      }
      const checked = effectParams(meta, { ...defaults, ...global, ...local }, intensity);
      // A sweep needs weapon history. An optional one is left out, once its values are known to be valid.
      if (name === 'weapon-trail' && anchors.sampleBlade === undefined && optional.includes(name)) continue;
      params[name] = checked;
      duration = Math.max(duration, at + params[name].duration);
      factories.set(name, create);
    }
    const cue = { id, at, hitStop, vfx: Object.freeze(params) };
    if (Object.keys(params).length) {
      cue.anchor = anchors[id] ?? (anchor === 'ground' ? anchors.ground : anchors[anchor] ?? anchors.weapon ?? weapon);
      if (!cue.anchor) throw new Error(`Missing weapon VFX anchor: ${anchor} (cue ${id})`);
    }
    if (params.sound) cue.sound = params.sound;
    if (params.wind?.look === 'blade') {
      if (anchors.sampleWind !== undefined && typeof anchors.sampleWind !== 'function') throw new TypeError('anchors.sampleWind must be a function');
      cue.sampleWind = anchors.sampleWind || (cue.anchor === (anchors.weapon ?? weapon) ? sampleWind : undefined);
      if (cue.sampleWind && !anchors.sampleWind) bladeBase ??= cue.anchor.position?.clone();
      // Without a sampler the authored pose still tells where the weapon was at release.
      if (typeof anchors.samplePose === 'function') cue.sampleWind ??= sampleLaunch;
    }
    if (params['weapon-trail']) {
      if (typeof anchors.sampleBlade !== 'function') throw new Error(`Missing anchors.sampleBlade (cue ${id})`);
      cue.sampleBlade = anchors.sampleBlade;
    }
    return cue;
  }).sort((a, b) => a.at - b.at);
  return { cues, duration, factories };
}

// A flat segment at each contact. Inversion chooses the start of the segment, so a
// direct seek to contact behaves the same as arrival on the first frame of the hold.
function hitStops(cues) {
  const holds = [];
  let total = 0;
  for (const { at, hitStop } of cues) {
    if (!hitStop) continue;
    const start = at + total;
    total += hitStop;
    holds.push({ at, start, end: at + total, total });
  }
  function toHost(position) {
    let delay = 0;
    for (const hold of holds) {
      if (position <= hold.at) break;
      delay = hold.total;
    }
    return position + delay;
  }
  const boundaries = cues.map(({ at }) => ({ at, host: toHost(at) }));
  function toAction(host, tolerance) {
    let delay = 0;
    for (const hold of holds) {
      if (host < hold.start - tolerance) break;
      if (host <= hold.end + tolerance) return hold.at;
      delay = hold.total;
    }
    for (const { at, host: boundary } of boundaries) {
      if (boundary > host + tolerance) break;
      if (Math.abs(host - boundary) <= tolerance) return at;
    }
    return Math.max(0, host - delay);
  }
  return { toHost, toAction };
}

export function createWeaponSkill(THREE, {
  parent, weapon, anchors = {}, camera, preset = 'thunder-judgment', intensity = 1,
  effects = {}, audio, quality = 'desktop', qualityHint = 'desktop', seed = 1, modules = {},
  metadata, spiritModel, reducedMotion = false, depthTexture,
} = {}) {
  if (!Number.isFinite(intensity) || intensity < 0) throw new RangeError('Intensity must be finite and nonnegative');
  const adaptive = quality === 'adaptive';
  let tier = adaptive ? qualityHint : quality;
  let budget = qualityOf(tier);
  let shown = 0;
  const { cues, duration, factories } = compile(readPreset(preset), {
    modules, metadata, weapon, anchors, effects, intensity, audio, camera, spiritModel, sampleLaunch(at, anchor, out) {
      anchors.samplePose(at, cues);
      anchor.getWorldPosition(out);
      anchors.samplePose(shown, cues);
    },
  });
  const timing = hitStops(cues);
  const createSound = factories.get('sound');
  function createVisuals(quality) {
    const instances = [];
    // Lamps cost the renderer even while dark, so all modules together get no more than the tier allows.
    let maxLights = qualityOf(quality).lights;
    try {
      for (const id of PRIORITY) {
        const create = factories.get(id);
        if (!create) continue;
        const instance = create(THREE, parent, { quality, seed, weapon, camera, model: spiritModel, reducedMotion, depthTexture, cues, maxLights });
        instances.push(instance);
        maxLights -= instance.lamps ?? 0;
      }
      return instances;
    } catch (error) {
      for (const instance of instances) instance.dispose();
      throw error;
    }
  }

  let visuals = createVisuals(tier), sound;
  try {
    sound = createSound?.(THREE, parent, { quality: tier, seed, weapon, camera, audio });
  } catch (error) {
    for (const instance of visuals) instance.dispose();
    throw error;
  }
  let preparing;
  // One preparation for every caller, so a host can wait for the one that unlocking started.
  function prepareSound() {
    if (!sound?.prepare || clock.state === 'disposed') return Promise.resolve(false);
    return preparing ??= (async () => {
      try {
        await sound.prepare(cues.flatMap(cue => cue.sound?.preset ?? []));
        return clock.state !== 'disposed';
      } catch (error) {
        preparing = undefined;
        throw error;
      }
    })();
  }
  let baseNow = 0, baseHost = 0, hostPosition = 0, lastNow = 0, slow = 0;
  let drawCalls = 0, triangles = 0, particles = 0, lights = 0, debris = 0;
  const countLamps = () => visuals.reduce((sum, { lamps = 0 }) => sum + lamps, 0);
  const remaining = { particles: 0, debris: 0 };
  const layerStats = {};
  const visual = {
    draw(timeline, position) {
      // The camera adapter takes its kick off before the caller writes an authored pose.
      for (const instance of visuals) instance.lift?.();
      anchors.samplePose?.(shown = position, timeline);
      drawCalls = triangles = particles = lights = debris = 0;
      for (const instance of visuals) {
        // Only a module that asks for them with exactly `true` gets the remaining budget and a reused stats object.
        const budgeted = instance.budgeted === true;
        if (budgeted) {
          remaining.particles = budget.particles - particles;
          remaining.debris = budget.debris - debris;
          layerStats.debris = 0; // a module that reports none must not inherit the previous one's
          instance.draw(timeline, position, remaining);
        } else instance.draw(timeline, position);
        const stats = budgeted ? instance.stats(layerStats) : instance.stats(), pieces = stats.debris ?? 0;
        if (particles + stats.particles > budget.particles || lights + stats.lights > budget.lights || debris + pieces > budget.debris) {
          instance.clear();
          continue;
        }
        particles += stats.particles; lights += stats.lights; debris += pieces;
        drawCalls += stats.drawCalls; triangles += stats.triangles;
      }
    },
    clear() {
      for (const instance of visuals) instance.clear();
      drawCalls = triangles = particles = lights = debris = 0;
      anchors.samplePose?.(clock.position, cues);
    },
    dispose() {
      for (const instance of visuals) instance.dispose();
      visuals = [];
      drawCalls = triangles = particles = lights = debris = 0;
    },
  };
  const clock = createActionClock({ duration, cues }, { visual, audio: sound && {
    trigger(cue) {
      if (cue.sound) {
        const difference = hostPosition - timing.toHost(cue.at);
        const tolerance = 2 * Number.EPSILON * Math.max(1, lastNow, hostPosition);
        // The picture goes on without a sound that fails, for example for want of memory; the next play tries it again.
        try { sound.trigger(cue, difference <= tolerance ? 0 : difference); }
        catch (error) { console.warn(`Weapon VFX: no sound for cue ${cue.id}`, error); }
      }
    },
    cancel() { sound.cancel(); },
    dispose() { sound.dispose(); },
  } });

  function rebase(now) {
    baseNow = lastNow = now;
    baseHost = hostPosition;
    slow = 0;
  }

  function updatePosition(now) {
    checkTime(now);
    if (now < lastNow - LATE_FRAME) throw new RangeError('Advance and pause require a monotonic timestamp; use seek for discontinuities');
    lastNow = now = Math.max(now, lastNow);
    hostPosition = baseHost + (now - baseNow);
    const tolerance = 2 * Number.EPSILON * Math.max(1, now, hostPosition);
    const position = timing.toAction(hostPosition, tolerance);
    return duration - position <= tolerance ? duration : position;
  }

  // Commands can come from an input event, between frames. Their kick waits for the next advance(),
  // because controls that run first would adopt it as the host's own pose.
  function holdKick() { for (const instance of visuals) instance.hide?.(); }

  function adapt(frameSeconds) {
    if (!adaptive || tier === 'mobile' || frameSeconds === undefined) return;
    if (frameSeconds >= SLOW_FRAME) slow++;
    else slow = Math.max(0, slow - (frameSeconds <= FAST_FRAME ? 2 : .25));
    if (slow < SLOW_SAMPLES) return;
    const nextTier = TIERS[TIERS.indexOf(tier) - 1];
    // Clear first: a new spirit must find the caller's own materials, not the old tier's ghost.
    for (const instance of visuals) instance.clear();
    const next = createVisuals(nextTier);
    for (const instance of visuals) instance.dispose();
    visuals = next;
    tier = nextTier;
    budget = qualityOf(tier);
    slow = 0;
  }

  return {
    duration,
    hostTime(position) {
      checkTime(position);
      if (position > duration) throw new RangeError('Sample target must be in [0, duration]');
      return timing.toHost(position);
    },
    async unlockSound() {
      const ready = await sound?.unlock?.() ?? false;
      // Mixes are built in the background; await prepareSound() before play() to keep synthesis out of the action.
      if (ready) prepareSound().catch(() => {}); // a host that waits gets the error from its own call
      return ready;
    },
    prepareSound,
    // Call after rendering: takes every kick off the camera before controls or other code read it.
    restoreCamera() { for (const instance of visuals) instance.restore?.(); },
    setMuted(value) { sound?.setMuted?.(value); },
    play(now) {
      if (clock.state === 'playing' || clock.state === 'disposed') return;
      checkTime(now);
      if (clock.state === 'ended') hostPosition = 0;
      rebase(now);
      clock.play(clock.state === 'ended' ? 0 : clock.position);
      holdKick();
    },
    pause(now) {
      if (clock.state !== 'playing') return;
      clock.pause(updatePosition(now));
      holdKick();
    },
    seek(position, now) {
      if (clock.state === 'disposed') return;
      checkTime(now);
      checkTime(position);
      if (position > duration) throw new RangeError('Seek target must be in [0, duration]');
      hostPosition = timing.toHost(position);
      rebase(now);
      clock.seek(position, position);
      holdKick();
    },
    stop() {
      hostPosition = 0;
      clock.stop();
    },
    // Call before every render, playing or not: only this puts the kick on the camera.
    advance(now, frameSeconds) {
      if (clock.state !== 'playing') {
        for (const instance of visuals) instance.show?.();
        return clock.position;
      }
      if (frameSeconds !== undefined) checkTime(frameSeconds);
      const position = updatePosition(now);
      if (position < duration) adapt(frameSeconds);
      return clock.advance(position);
    },
    dispose() { clock.dispose(); },
    stats() {
      return { drawCalls, triangles, particles, lights, lamps: countLamps(), debris, quality: tier, state: clock.state, position: clock.position };
    },
  };
}
