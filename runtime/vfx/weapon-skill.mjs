import { createActionClock } from '../scripts/action-fx.mjs';
import { qualityOf, readParams } from './core.mjs';
import { PRESETS } from './presets.mjs';

const TIERS = ['mobile', 'desktop', 'cinematic'];
const SLOW_FRAME = 0.025;
const FAST_FRAME = 0.019;
const SLOW_SAMPLES = 4;
// Admit legible contact, motion and consequence before the supporting layers.
const PRIORITY = ['lightning', 'destruction', 'weapon-trail', 'shockwave', 'spirit',
  'fire', 'energy', 'particles', 'smoke', 'atmosphere', 'camera-fx'];

function checkTime(value) {
  if (!Number.isFinite(value) || value < 0) throw new RangeError('Expected a finite, nonnegative time in seconds');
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

function compile(preset, { modules, metadata, weapon, anchors, effects, intensity, audio, camera, spiritModel }) {
  const factories = new Map();
  const cueIds = new Set(preset.cues.map(cue => cue.id));
  const effectIds = new Set(preset.cues.flatMap(cue => Object.keys(cue.vfx)));
  for (const [id, override] of Object.entries(effects)) {
    if (cueIds.has(id)) {
      const cue = preset.cues.find(cue => cue.id === id);
      for (const name of Object.keys(override)) {
        if (!Object.hasOwn(cue.vfx, name)) throw new RangeError(`Cue ${id} does not use weapon VFX module ${name}`);
      }
    } else if (!effectIds.has(id)) throw new RangeError(`Unknown effect or cue override: ${id}`);
  }
  let duration = preset.duration;
  const cues = preset.cues.map(({ id, at, anchor, vfx, hitStop }) => {
    const params = {};
    for (const [name, defaults] of Object.entries(vfx)) {
      const global = effects[name], local = effects[id]?.[name];
      if (global === false || local === false || (name === 'sound' && !audio) || (name === 'camera-fx' && !camera)
        || (name === 'spirit' && metadata && !spiritModel)) continue;
      const create = Object.hasOwn(modules, name) ? modules[name] : undefined;
      if (typeof create !== 'function') throw new Error(`Missing weapon VFX module: ${name} (cue ${id})`);
      const meta = create.META ?? modules.META?.[name] ?? metadata?.[name];
      if (meta?.id !== name || meta.params?.duration?.type !== 'number') {
        throw new Error(`Missing or invalid META for weapon VFX module: ${name} (cue ${id})`);
      }
      params[name] = effectParams(meta, { ...defaults, ...global, ...local }, intensity);
      duration = Math.max(duration, at + params[name].duration);
      factories.set(name, create);
    }
    const cue = { id, at, hitStop, vfx: Object.freeze(params) };
    if (Object.keys(params).length) {
      cue.anchor = anchors[id] ?? (anchor === 'ground' ? anchors.ground : anchors[anchor] ?? anchors.weapon ?? weapon);
      if (!cue.anchor) throw new Error(`Missing weapon VFX anchor: ${anchor} (cue ${id})`);
    }
    if (params.sound) cue.sound = params.sound;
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
  if (!Object.hasOwn(PRESETS, preset)) throw new RangeError(`Unknown weapon VFX preset: ${preset}`);
  if (!Number.isFinite(intensity) || intensity < 0) throw new RangeError('Intensity must be finite and nonnegative');
  const adaptive = quality === 'adaptive';
  let tier = adaptive ? qualityHint : quality;
  let budget = qualityOf(tier);
  const { cues, duration, factories } = compile(PRESETS[preset], {
    modules, metadata, weapon, anchors, effects, intensity, audio, camera, spiritModel,
  });
  const timing = hitStops(cues);
  const createSound = factories.get('sound');
  function createVisuals(quality) {
    const instances = [];
    try {
      for (const id of PRIORITY) {
        const create = factories.get(id);
        if (!create) continue;
        instances.push(create(THREE, parent, { quality, seed, weapon, camera, model: spiritModel, reducedMotion, depthTexture }));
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
  let baseNow = 0, baseHost = 0, hostPosition = 0, lastNow = 0, slow = 0;
  let drawCalls = 0, triangles = 0, particles = 0, lights = 0, debris = 0;
  const visual = {
    draw(timeline, position) {
      // Real camera adapter restores its own delta before the caller writes an authored pose.
      for (const instance of visuals) instance.restore?.();
      anchors.samplePose?.(position, timeline);
      drawCalls = triangles = particles = lights = debris = 0;
      for (const instance of visuals) {
        instance.draw(timeline, position);
        const stats = instance.stats(), pieces = stats.debris ?? 0;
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
        sound.trigger(cue, difference <= tolerance ? 0 : difference);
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
    if (now < lastNow) throw new RangeError('Advance and pause require a monotonic timestamp; use seek for discontinuities');
    lastNow = now;
    hostPosition = baseHost + (now - baseNow);
    const tolerance = 2 * Number.EPSILON * Math.max(1, now, hostPosition);
    const position = timing.toAction(hostPosition, tolerance);
    return duration - position <= tolerance ? duration : position;
  }

  function adapt(frameSeconds) {
    if (!adaptive || tier === 'mobile' || frameSeconds === undefined) return;
    if (frameSeconds >= SLOW_FRAME) slow++;
    else if (frameSeconds <= FAST_FRAME) slow = Math.max(0, slow - 2);
    if (slow < SLOW_SAMPLES) return;
    const nextTier = TIERS[TIERS.indexOf(tier) - 1];
    const next = createVisuals(nextTier);
    for (const instance of visuals) {
      instance.clear();
      instance.dispose();
    }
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
    unlockSound() { return sound?.unlock?.() ?? Promise.resolve(false); },
    setMuted(value) { sound?.setMuted?.(value); },
    play(now) {
      if (clock.state === 'playing' || clock.state === 'disposed') return;
      checkTime(now);
      if (clock.state === 'ended') hostPosition = 0;
      rebase(now);
      clock.play(clock.state === 'ended' ? 0 : clock.position);
    },
    pause(now) {
      if (clock.state === 'playing') clock.pause(updatePosition(now));
    },
    seek(position, now) {
      if (clock.state === 'disposed') return;
      checkTime(now);
      checkTime(position);
      if (position > duration) throw new RangeError('Seek target must be in [0, duration]');
      hostPosition = timing.toHost(position);
      rebase(now);
      clock.seek(position, position);
    },
    stop() {
      hostPosition = 0;
      clock.stop();
    },
    advance(now, frameSeconds) {
      if (clock.state !== 'playing') return clock.position;
      if (frameSeconds !== undefined) checkTime(frameSeconds);
      const position = updatePosition(now);
      if (position < duration) adapt(frameSeconds);
      return clock.advance(position);
    },
    dispose() { clock.dispose(); },
    stats() {
      return { drawCalls, triangles, particles, lights, debris, quality: tier, state: clock.state, position: clock.position };
    },
  };
}
