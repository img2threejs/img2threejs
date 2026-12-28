// Action seconds, not wall time. Anchors are names; the composer binds scene objects.
export const PRESETS = {
  'thunder-judgment': {
    duration: 5.45,
    cues: [
      { id: 'engraving-charge', at: 0, anchor: 'engraving', vfx: { energy: { duration: 1.25, intensity: 0.64, color: '#8abfff' } } },
      { id: 'dust-lift', at: 0, anchor: 'ground', vfx: { smoke: { duration: 1.36, intensity: 0.28 } } },
      { id: 'converge', at: 0.7, anchor: 'engraving', vfx: { lightning: { duration: 0.54, intensity: 0.62, color: '#b4d9ff' } } },
      { id: 'fall', at: 1.24, anchor: 'weapon', vfx: { 'weapon-trail': { duration: 0.34, intensity: 0.84, color: '#c9e9ff' } } },
      { id: 'contact', at: 1.5, anchor: 'ground', hitStop: 0.09, vfx: {
        lightning: { duration: 0.36, intensity: 1, color: '#e0f1ff' },
        destruction: { duration: 0.55, intensity: 0.94 },
        'camera-fx': { duration: 0.32, intensity: 1 },
        sound: { duration: 0.28 },
      } },
      { id: 'rock-wave', at: 1.55, anchor: 'ground', vfx: {
        shockwave: { duration: 0.72, intensity: 1, color: '#98c8ff' },
        destruction: { duration: 1.4, intensity: 0.86 },
      } },
      { id: 'debris-dust', at: 1.65, anchor: 'ground', vfx: {
        particles: { duration: 1.04, intensity: 0.64 }, smoke: { duration: 2.2, intensity: 0.76 },
      } },
      { id: 'crack-crawl', at: 2, anchor: 'ground', vfx: { lightning: { duration: 0.87, intensity: 0.46, color: '#7eaaff' } } },
      { id: 'storm-spirit', at: 3, anchor: 'spirit', vfx: {
        spirit: { duration: 1.36, intensity: 0.77, color: '#c3d9ff' }, atmosphere: { duration: 1.72, intensity: 0.52 },
      } },
      { id: 'settle', at: 4.5, anchor: 'ground', vfx: { smoke: { duration: 0.9, intensity: 0.24 } } },
    ],
  },
  'soul-reaper': {
    duration: 3.8,
    cues: [
      { id: 'draw-in', at: 0.08, anchor: 'weapon', vfx: { energy: { duration: 0.55, intensity: 0.45, color: '#7945c2' } } },
      { id: 'slash-1', at: 0.68, anchor: 'weapon', vfx: {
        'weapon-trail': { duration: 0.26, intensity: 0.42, color: '#ac78ef' }, sound: { duration: 0.12 },
      } },
      { id: 'slash-2', at: 1.04, anchor: 'weapon', vfx: {
        'weapon-trail': { duration: 0.33, intensity: 0.54, color: '#be94f7' }, sound: { duration: 0.15 },
      } },
      { id: 'slash-3', at: 1.76, anchor: 'weapon', hitStop: 0.12, vfx: {
        'weapon-trail': { duration: 0.61, intensity: 1, color: '#e9c8ff' }, 'camera-fx': { duration: 0.36, intensity: 0.92 },
        sound: { duration: 0.35 },
      } },
      { id: 'rupture', at: 1.85, anchor: 'ground', vfx: { shockwave: { duration: 0.61, intensity: 0.86, color: '#8458db' } } },
      { id: 'reap', at: 2.18, anchor: 'spirit', vfx: { spirit: { duration: 1.48, intensity: 0.87, color: '#b790ff' } } },
    ],
  },
  'phoenix-rebirth': {
    duration: 4.25,
    cues: [
      { id: 'embers', at: 0, anchor: 'ground', vfx: { particles: { duration: 1.42, intensity: 0.35, color: '#ffb454' } } },
      { id: 'kindle', at: 0.46, anchor: 'weapon', vfx: { fire: { duration: 1.04, intensity: 0.52, color: '#ff8e42' } } },
      { id: 'take-flight', at: 1.36, anchor: 'spirit', vfx: {
        spirit: { duration: 1.73, intensity: 1, color: '#ffd269' }, sound: { duration: 0.32 },
      } },
      { id: 'wing-flare', at: 1.61, anchor: 'ground', vfx: { shockwave: { duration: 1.06, intensity: 0.67, color: '#ff813c' } } },
      { id: 'ashfall', at: 2.17, anchor: 'ground', vfx: { smoke: { duration: 1.94, intensity: 0.39 } } },
    ],
  },
  'frost-shatter': {
    duration: 3.55,
    cues: [
      { id: 'freeze-over', at: 0, anchor: 'ground', vfx: { atmosphere: { duration: 2.3, intensity: 0.53, color: '#92dcec' } } },
      { id: 'brittle-edge', at: 0.15, anchor: 'engraving', vfx: { energy: { duration: 1.17, intensity: 0.48, color: '#b0f1ff' } } },
      { id: 'fracture', at: 1.57, anchor: 'ground', hitStop: 0.06, vfx: {
        destruction: { duration: 1.32, intensity: 1, color: '#a9ebff' }, sound: { duration: 0.23 },
      } },
      { id: 'shard-flash', at: 1.61, anchor: 'ground', vfx: { particles: { duration: 0.83, intensity: 0.83, color: '#d9faff' } } },
      { id: 'ice-mist', at: 1.83, anchor: 'ground', vfx: { smoke: { duration: 1.6, intensity: 0.44, color: '#aed9ff' } } },
    ],
  },
  'void-collapse': {
    duration: 4.05,
    cues: [
      { id: 'singularity', at: 0.06, anchor: 'ground', vfx: { energy: { duration: 1.79, intensity: 0.68, color: '#6a69bf' } } },
      { id: 'draw-atmosphere', at: 0.52, anchor: 'ground', vfx: { atmosphere: { duration: 1.25, intensity: 0.79, color: '#56508f' } } },
      { id: 'collapse', at: 1.96, anchor: 'ground', hitStop: 0.15, vfx: {
        shockwave: { duration: 0.32, intensity: 0.92, color: '#bfb2ff' }, 'camera-fx': { duration: 0.42, intensity: 0.82 },
        sound: { duration: 0.38 },
      } },
      { id: 'after-image', at: 2.43, anchor: 'ground', vfx: { energy: { duration: 1.41, intensity: 0.28, color: '#615687' } } },
    ],
  },
  'solar-eruption': {
    duration: 4.65,
    cues: [
      { id: 'flare-edge', at: 0, anchor: 'weapon', vfx: { fire: { duration: 0.96, intensity: 0.75, color: '#ffac3b' } } },
      { id: 'first-ejecta', at: 0.43, anchor: 'ground', vfx: { shockwave: { duration: 0.58, intensity: 0.52, color: '#ff952e' } } },
      { id: 'corona', at: 0.92, anchor: 'weapon', vfx: { energy: { duration: 0.66, intensity: 0.84, color: '#ffe03a' } } },
      { id: 'main-eruption', at: 1.37, anchor: 'ground', vfx: {
        fire: { duration: 1.54, intensity: 1, color: '#ffd83f' }, sound: { duration: 0.36 },
      } },
      { id: 'second-ejecta', at: 1.65, anchor: 'ground', vfx: { shockwave: { duration: 0.84, intensity: 1, color: '#ffcf5c' } } },
      { id: 'falling-cinders', at: 2.03, anchor: 'ground', vfx: { particles: { duration: 2.45, intensity: 0.67, color: '#ff972a' } } },
    ],
  },
};
