// Shared contract for the opt-in weapon VFX modules. Three.js is supplied by the caller.
export const QUALITY = Object.freeze({
  mobile: Object.freeze({ particles: 2000, lights: 2, debris: 30, postScale: 0.25 }),
  desktop: Object.freeze({ particles: 15000, lights: 4, debris: 150, postScale: 0.5 }),
  cinematic: Object.freeze({ particles: 50000, lights: 8, debris: 500, postScale: 1 }),
});

export function qualityOf(name) {
  if (!Object.hasOwn(QUALITY, name)) throw new RangeError(`Unknown quality: ${name}`);
  return QUALITY[name];
}

// Random access to the same stream as createRandom; index starts at 1.
export function randomAt(seed, index) {
  let t = (seed + Math.imul(index, 0x6d2b79f5)) >>> 0;
  t = Math.imul(t ^ (t >>> 15), t | 1);
  t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
}

export function createRandom(seed) {
  const start = seed >>> 0;
  let index = 0;
  return () => randomAt(start, ++index);
}

function checkParam(id, name, rule, value) {
  const fail = () => { throw new RangeError(`${id}.${name}: invalid value ${String(value)}`); };
  if (rule.type === 'number' || rule.type === 'int') {
    if (!Number.isFinite(value) || value < rule.min || value > rule.max) fail();
    if (rule.type === 'int' && !Number.isInteger(value)) fail();
  } else if (rule.type === 'boolean') {
    if (typeof value !== 'boolean') fail();
  } else if (rule.type === 'enum') {
    if (!rule.values.includes(value)) fail();
  } else if (rule.type === 'color') {
    if (typeof value !== 'string' || !/^#[0-9a-f]{6}$/i.test(value)) fail();
  } else fail();
  return value;
}

// Applies defaults and rejects unknown names or out-of-range values.
export function readParams(meta, input = {}) {
  for (const name of Object.keys(input)) {
    if (!Object.hasOwn(meta.params, name)) throw new RangeError(`${meta.id}: unknown parameter ${name}`);
  }
  const out = {};
  for (const [name, rule] of Object.entries(meta.params)) {
    out[name] = checkParam(meta.id, name, rule, input[name] === undefined ? rule.default : input[name]);
  }
  return Object.freeze(out);
}

const cache = new WeakMap();
export function cachedParams(meta, input) {
  let byMeta = cache.get(input);
  if (!byMeta) cache.set(input, byMeta = new Map());
  let params = byMeta.get(meta);
  if (!params) byMeta.set(meta, params = readParams(meta, input));
  return params;
}

// Live uses of one effect at `position`, oldest first; the newest `maxActive` win.
export function activeUses(meta, cues, position, maxActive) {
  const live = [];
  for (let index = 0; index < cues.length; index++) {
    const cue = cues[index];
    if (cue.at > position) break;
    const input = cue.vfx?.[meta.id];
    if (!input) continue;
    const params = cachedParams(meta, input);
    const age = position - cue.at;
    if (age < params.duration) live.push({ cue, params, age, index });
  }
  return live.length > maxActive ? live.slice(-maxActive) : live;
}

// Uniform world scale of an updated object: view-space sizes, light reach and camera kicks follow the parent.
export function worldScale(object) {
  const e = object.matrixWorld.elements;
  return Math.hypot(e[0], e[1], e[2]);
}

// An effect light stays in the scene at zero intensity while idle. Toggling `visible` would change the
// scene's light count, and Three.js would then rebuild every lit material the host owns.
export function restLight(light) {
  light.intensity = light.distance = 0;
  light.position.set(0, 0, 0);
}
