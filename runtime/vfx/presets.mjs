// Action seconds, not wall time. Named anchors bind to caller-owned scene objects.
const sound = (preset, duration, gain, pitch = 1) => ({ preset, duration, gain, pitch });
const trail = (duration, width, opacity, color, style = 'slash') => ({ duration, width, opacity, color, style });
export const PRESETS = {
  'thunder-judgment': {
    duration: 5.45,
    cues: [
      { id: 'engraving-charge', at: 0, anchor: 'engraving', vfx: {
        energy: { duration: 1.39, radius: .91, intensity: .65, flow: 2.1, shape: 'hammer', color: '#519bff' },
        sound: sound('electric-charge', 1.34, .42, .81),
      } },
      { id: 'dust-lift', at: 0, anchor: 'ground', vfx: { smoke: {
        duration: 1.39, radius: 2, height: .54, density: .23, light: .17, color: '#717a87', heading: 112,
      } } },
      { id: 'converge', at: .7, anchor: 'engraving', vfx: { lightning: {
        duration: .56, mode: 'converge', height: 2.35, reach: 2.05, width: .019, intensity: .52, color: '#559cff',
      } } },
      { id: 'fall', at: 1.24, anchor: 'weapon', vfx: {
        'weapon-trail': { ...trail(.47, .76, .69, '#75baff', 'heavy'), history: .31, referenceSpeed: 8, tear: .91 },
        sound: sound('air-rip', .35, .41, .75),
      } },
      { id: 'contact', at: 1.5, anchor: 'ground', hitStop: .07, vfx: {
        lightning: { duration: .50, height: 8.7, reach: 5.65, width: .098, intensity: 1.55, mass: 1, leadIn: false, color: '#4d96ff' },
        destruction: { duration: 2.85, radius: 6, lift: 1.02, force: 1.52, pieces: 115, bounce: .28,
          color: '#70655e', crackColor: '#67baff', impulse: .045, heatLife: .62 },
        particles: { duration: 1.5, count: 1040, speed: 15.5, gravity: 12.5, spread: .74, drag: 1.42, size: .030,
          color: '#ffcb83', dustColor: '#a19aae' },
        smoke: { duration: 2.73, radius: 6.65, height: 4.7, density: .77, light: 2.65,
          color: '#928281', lightColor: '#bdd6ff', heading: -132, afterlight: .72 },
        shockwave: { duration: .71, radius: 6.5, height: .67, dust: .64, intensity: 1.12, color: '#95bbed' },
        'camera-fx': { duration: .43, kick: .44, lift: .35, yaw: -36, fov: -3.2, shake: 2.65 },
        sound: sound('heavy-impact', 1.46, 1.3, .87),
      } },
      { id: 'rock-wave', at: 1.55, anchor: 'ground', vfx: {
        fire: { duration: .38, mode: 'burst', radius: .38, height: .31, intensity: .48, embers: false },
      } },
      { id: 'debris-dust', at: 1.65, anchor: 'ground', vfx: {
        smoke: { duration: 1.54, radius: 4.1, height: 1.16, light: .81, afterlight: .38, density: .18,
          color: '#a28873', lightColor: '#b4ceff', heading: 113 },
      } },
      { id: 'crack-crawl', at: 2, anchor: 'ground', vfx: { lightning: {
        duration: 1, mode: 'crawl', reach: 6.25, width: .057, intensity: 1.15, leadIn: false, color: '#598cff',
      } } },
      { id: 'storm-spirit', at: 3, anchor: 'spirit', vfx: {
        lightning: { duration: .59, height: 5.1, reach: 3.95, width: .052, intensity: .72, mass: .36, leadIn: false, color: '#748bff' },
        spirit: { duration: 1.38, opacity: .71, assembly: .15, release: .41, spread: 1.2, particleSize: .057, color: '#8aafff' },
        atmosphere: { duration: 1.48, radius: 5.5, height: 4.72, haze: .10, mist: .13, shafts: .74, flash: .75, flashAt: .18,
          color: '#3a5b92', lightColor: '#8aafff' },
      } },
      { id: 'settle', at: 4.5, anchor: 'ground', vfx: { smoke: {
        duration: .9, radius: 3.4, height: .42, density: .14, light: .04, color: '#707b88',
      } } },
    ],
  },
  'soul-reaper': {
    duration: 4.86,
    cues: [
      { id: 'draw-in', at: .08, anchor: 'weapon', vfx: { energy: { duration: .58, radius: .61, intensity: .42, flow: 2.2, color: '#8940bd' } } },
      { id: 'slash-1', at: .61, anchor: 'weapon', vfx: {
        'weapon-trail': { ...trail(.33, .60, .60, '#3f9cff', 'heavy'), glow: 2.0, taper: 1, history: .19, tear: .22 },
        sound: sound('slash', .3, .49, 1.27),
      } },
      { id: 'slash-2', at: .95, anchor: 'weapon', vfx: {
        'weapon-trail': { ...trail(.44, .62, .62, '#a268ff', 'heavy'), glow: 2.4, taper: 1, history: .21, tear: .28 },
        sound: sound('slash', .38, .63, 1.09),
      } },
      { id: 'slash-3', at: 1.51, anchor: 'weapon', vfx: {
        'weapon-trail': { ...trail(.83, 1, 1, '#e070ff', 'heavy'), glow: 2.1, taper: 1, history: .30, tear: .36, referenceSpeed: 6 },
      } },
      { id: 'finisher-contact', at: 1.76, anchor: 'weapon', hitStop: .12, vfx: {
        energy: { duration: .24, radius: 1.44, intensity: 1.45, flow: 4.1, shape: 'hammer', color: '#cf7bff' },
        'camera-fx': { duration: .36, kick: .22, shake: 2.65, yaw: 139, fov: 2.3 }, sound: sound('heavy-impact', 1.03, 1.17, 1.12),
      } },
      { id: 'rupture', at: 1.76, anchor: 'ground', vfx: {
        shockwave: { duration: .64, radius: 5.4, height: .60, dust: .31, intensity: 1.73, color: '#d17bff' },
        particles: { duration: 1.4, count: 780, spread: .81, speed: 13.7, gravity: 5, size: .025, color: '#da90ff', dustColor: '#6d5a93' },
        destruction: { duration: 1.68, radius: 4.5, impulse: .035, heatLife: .48, lift: .37, force: .97, pieces: 44,
          color: '#554655', crackColor: '#c97cff' },
      } },
      { id: 'reap', at: 1.89, anchor: 'spirit', vfx: { spirit: {
        duration: 1.84, opacity: .86, assembly: .11, release: .4, spread: 1.22, particleSize: .053, color: '#b797ff',
      } } },
    ],
  },
  'phoenix-rebirth': {
    duration: 4.45,
    cues: [
      { id: 'embers', at: .04, anchor: 'ground', vfx: { particles: {
        duration: 1.5, count: 130, speed: 2.2, gravity: .85, drag: .32, spread: .18, color: '#ffad4e', dustColor: '#ad7154',
      } } },
      // Kindling is still burning when the column takes over, and the column carries the bird.
      { id: 'kindle', at: .30, anchor: 'ground', vfx: { fire: {
        duration: 1.95, mode: 'plume', radius: 1.02, height: 2.5, intensity: 1.38, turbulence: 1.12, light: 30,
      }, sound: sound('roar-swell', .94, .51, 1.24) } },
      { id: 'phoenix-column', at: .88, anchor: 'ground', vfx: { fire: {
        duration: 2.25, mode: 'plume', radius: 1.72, height: 6.0, intensity: 2.04, turbulence: 1.67, light: 74,
      } } },
      { id: 'take-flight', at: 1.21, anchor: 'spirit', vfx: {
        spirit: { duration: 3.2, opacity: 1, release: .45, assembly: .08, spread: 1.15, flame: true,
          particleSize: .085, smokeSize: .52, color: '#ffa326' },
      } },
      // Sparks and wings need a few frames to open; this burst is already lit in the frame that the hit-stop holds.
      { id: 'strike-bloom', at: 1.345, anchor: 'ground', vfx: { fire: {
        duration: .7, mode: 'burst', radius: 2.2, height: 1.3, clearance: .42, intensity: 2, turbulence: 1.3, light: 90,
      } } },
      { id: 'wing-flare', at: 1.36, anchor: 'ground', hitStop: .05, vfx: {
        shockwave: { duration: .66, radius: 5.8, height: .51, dust: .22, intensity: 1.63, color: '#ff9d4b' },
        particles: { duration: 1.55, count: 830, speed: 11.5, gravity: 3.6, drag: 1.5, spread: .56, size: .026, color: '#ff9b49', dustColor: '#c7895e' },
        destruction: { duration: 2.7, radius: 3.7, impulse: .035, heatLife: 1.5, lift: .22, force: .7, pieces: 20,
          color: '#5b463c', crackColor: '#ff7a2c' },
        sound: sound('air-rip', .74, .83, .76),
      } },
      { id: 'cinders', at: 2.72, anchor: 'ground', vfx: { fire: {
        duration: 1.72, mode: 'plume', radius: 1.3, height: 1.05, intensity: 1.15, turbulence: 1.3, light: 19,
      }, sound: sound('roar-swell', 1.05, .30, 1.55) } },
      { id: 'last-embers', at: 3.02, anchor: 'ground', vfx: { particles: {
        duration: 1.42, count: 150, speed: 3.1, gravity: .35, drag: .55, spread: .34, size: .046, color: '#ff8a2e', dustColor: '#6b3a22',
      } } },
      { id: 'pull-free', at: 3.5, anchor: 'ground', vfx: { particles: {
        duration: .95, count: 170, speed: 4.2, gravity: 1.1, drag: .8, spread: .42, size: .044, color: '#ff8a2e', dustColor: '#6b3a22',
      } } },
    ],
  },
  'frost-shatter': {
    duration: 4.68,
    cues: [
      { id: 'freeze-over', at: 0, anchor: 'ground', vfx: { atmosphere: { duration: 2.15, radius: 3.3, height: 1.6, mist: .88, haze: .17, flash: .32, flashAt: 1.57, drift: -.14, color: '#789da9', lightColor: '#b3f8ff' } } },
      { id: 'brittle-edge', at: .15, anchor: 'engraving', vfx: {
        energy: { duration: 1.24, shape: 'hammer', radius: .9, intensity: .58, flow: .65, color: '#a1f1ff' }, sound: sound('electric-charge', .89, .24, 1.49),
      } },
      { id: 'ice-growth', at: .36, anchor: 'ground', vfx: { destruction: {
        motion: 'freeze', duration: 1.26, radius: 4.32, pieces: 45, color: '#4e9fbf', crackColor: '#8ff6ff',
      } } },
      { id: 'fracture', at: 1.57, anchor: 'ground', hitStop: .06, vfx: {
        destruction: { duration: 1.87, radius: 5.85, impulse: .031, heatLife: .48, force: 1.28, lift: .65,
          pieces: 100, bounce: .12, color: '#6298bc', crackColor: '#a5f7ff' },
        shockwave: { duration: .68, radius: 5.5, height: .51, dust: .27, intensity: 1.08, color: '#9bf5ff' },
        particles: { duration: 1.33, count: 920, speed: 14.5, gravity: 8, spread: .84, drag: 1.4, size: .031,
          color: '#bffaff', dustColor: '#81afcd' },
        sound: sound('stone-break', .79, .97, 1.37),
      } },
      { id: 'ice-mist', at: 1.63, anchor: 'ground', vfx: { smoke: { duration: 2.03, radius: 5.6, height: 1.45, density: .65,
        light: 1.45, afterlight: .34, softness: .27, color: '#a3c8e1', lightColor: '#b4f7ff' } } },
    ],
  },
  'void-collapse': {
    duration: 5.05,
    cues: [
      { id: 'singularity', at: .06, anchor: 'ground', vfx: {
        energy: { duration: 1.84, radius: 5.12, shape: 'vortex', intensity: 2.45, flow: 5.1, color: '#9b57ff' },
        sound: sound('roar-swell', 1.52, .47, .55),
      } },
      { id: 'draw-atmosphere', at: .26, anchor: 'ground', vfx: {
        atmosphere: { duration: 1.59, radius: 5.75, height: 2.4, mist: .68, haze: .76, drift: -1.39, flash: 0, color: '#51416d' },
        destruction: { motion: 'implode', duration: 1.62, radius: 5.8, lift: 1.03, pieces: 64, color: '#66586d', crackColor: '#965dff' },
      } },
      { id: 'collapse', at: 1.96, anchor: 'ground', hitStop: .055, vfx: {
        shockwave: { duration: .54, radius: 6.95, height: 1.27, dust: .73, intensity: 2.51, color: '#c487ff' },
        lightning: { duration: .50, mode: 'crawl', width: .067, reach: 7.0, leadIn: false, intensity: 1.54, color: '#a74dff' },
        destruction: { duration: 2.57, radius: 5.86, impulse: .047, heatLife: .62, force: 1.53, lift: .76, pieces: 94,
          color: '#524d64', crackColor: '#aa4fff' },
        particles: { duration: 1.28, count: 1080, speed: 17.9, spread: .73, gravity: 10, size: .036, color: '#c9a0ff', dustColor: '#775c93' },
        smoke: { duration: 2.08, radius: 5.88, height: 3.49, light: 2.17, afterlight: .41, density: .40,
          color: '#6c5c81', lightColor: '#af77ff', heading: 109 },
        'camera-fx': { duration: .49, kick: .43, fov: -3.4, yaw: 165, lift: -.18, shake: 2.5 }, sound: sound('sub-bass', 1.16, 1.1, .71),
      } },
      { id: 'after-image', at: 2.43, anchor: 'ground', vfx: { energy: { duration: 1.13, radius: .42, intensity: .46, flow: .8, color: '#ac9aec' } } },
    ],
  },
  'solar-eruption': {
    duration: 4.65,
    cues: [
      { id: 'flare-edge', at: .02, anchor: 'ground', vfx: { fire: { duration: .96, mode: 'plume', radius: .97, height: 1.6, intensity: 1.04, light: 18 } } },
      { id: 'first-ejecta', at: .43, anchor: 'ground', vfx: { shockwave: { duration: .58, radius: 2.22, height: .52, dust: .35, intensity: .62, color: '#f39144' }, sound: sound('metal-impact', .4, .47, 1.11) } },
      { id: 'corona', at: .92, anchor: 'engraving', vfx: { energy: { duration: .66, radius: 1.34, intensity: .92, flow: 3.2, shape: 'hammer', color: '#ffe185' } } },
      { id: 'solar-column', at: 1.25, anchor: 'ground', vfx: { fire: {
        duration: 1.65, radius: 2.53, height: 7.8, intensity: 2.7, turbulence: 1.57, light: 85,
      } } },
      { id: 'main-eruption', at: 1.37, anchor: 'ground', vfx: {
        fire: { duration: 1.39, mode: 'burst', radius: 3.61, height: 3.65, clearance: .48, intensity: 2.36, turbulence: 1.47, light: 54 },
        destruction: { duration: 2.42, radius: 6, impulse: .046, heatLife: .89, lift: .49, force: 1.26, pieces: 55,
          color: '#5d413b', crackColor: '#ff7436' },
        particles: { duration: 2.26, count: 910, speed: 12.7, gravity: 6.9, spread: .69, drag: 1.2, size: .028,
          color: '#ff9949', dustColor: '#b47d63' },
        'camera-fx': { duration: .41, kick: .33, fov: -.76, yaw: -7, shake: 1.9 }, sound: sound('thunder', 1.08, .98, 1.25),
      } },
      { id: 'second-ejecta', at: 1.39, anchor: 'ground', vfx: { shockwave: {
        duration: .84, radius: 6.55, height: 1.12, dust: .4, intensity: 1.49, color: '#ffc868',
      } } },
    ],
  },
  'gale-dance': {
    duration: 4.58,
    cues: [
      { id: 'gale-cut-1', at: .25, anchor: 'weapon', vfx: {
        wind: { look: 'blade', duration: .35, radius: 1.12, speed: 7.2, heading: -40, roll: 35, color: '#9df3e3' },
        sound: sound('air-rip', .24, .46, 1.64),
      } },
      { id: 'gale-cut-2', at: .65, anchor: 'weapon', vfx: {
        wind: { look: 'blade', duration: .36, radius: 1.25, speed: 8.5, heading: 42, roll: -51, color: '#89d8fa' },
        sound: sound('air-rip', .28, .55, 1.39),
      } },
      { id: 'gale-cut-3', at: 1.05, anchor: 'weapon', vfx: {
        wind: { look: 'blade', duration: .36, radius: 1.47, speed: 9.8, heading: -22, roll: 64, color: '#c7f8ee' },
        sound: sound('air-rip', .30, .63, 1.13),
      } },
      { id: 'gale-whirl', at: 1.42, anchor: 'ground', vfx: {
        wind: { look: 'whirl', duration: 1.22, radius: 1.57, height: 3.55, speed: 7.4, density: 1, color: '#8bd4ce' },
        sound: sound('wind-whirl', 1.10, .70, 1.11),
      } },
      { id: 'gale-gust', at: 2.82, anchor: 'ground', hitStop: .025, vfx: {
        wind: { look: 'gust', duration: 1.38, radius: 2.67, height: 1.20, speed: 12, heading: 40, density: 1,
          size: 1.48, color: '#b8fcdf', carriedColor: '#ffd0b2' },
        'camera-fx': { duration: .34, kick: .22, yaw: 20, lift: .10, shake: 1.44, fov: 1.20 },
        sound: sound('air-rip', .83, 1.55, .73),
      } },
      { id: 'gale-wake', at: 2.99, anchor: 'ground', vfx: {
        wind: { look: 'gust', duration: 1.42, radius: 2.88, height: .56, speed: 7.0, heading: 40, density: .32,
          opacity: .36, size: .75, color: '#a0bdb5' },
      } },
    ],
  },
};
