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
      { id: 'contact', at: 1.5, anchor: 'ground', hitStop: .09, vfx: {
        lightning: { duration: .35, height: 6.4, reach: 3.1, width: .036, intensity: .91, mass: .86, leadIn: false, color: '#72b8ff' },
        destruction: { duration: 2.35, radius: 3.35, lift: .53, force: 1.1, pieces: 0, color: '#545c68', crackColor: '#5ca7ff' },
        'camera-fx': { duration: .33, kick: .27, lift: .48, yaw: -36, fov: 2.5, shake: 2.5 },
        sound: sound('heavy-impact', 1.46, 1.3, .87),
      } },
      { id: 'rock-wave', at: 1.55, anchor: 'ground', vfx: {
        shockwave: { duration: .79, radius: 5.5, height: .8, dust: .79, intensity: .8, color: '#91a9c4' },
        destruction: { duration: 1.92, radius: 4.1, force: 1.45, lift: .37, pieces: 95, bounce: .24, color: '#656871', crackColor: '#578bc5' },
        fire: { duration: .37, radius: .81, height: .32, intensity: .26, embers: false, mode: 'burst' },
      } },
      { id: 'debris-dust', at: 1.65, anchor: 'ground', vfx: {
        particles: { duration: 1.05, count: 330, speed: 7.8, gravity: 19, spread: .58, size: .02, color: '#8abae8', dustColor: '#9a938d' },
        smoke: { duration: 2.35, radius: 4.4, height: 1.45, density: .44, light: .66, color: '#797b84', lightColor: '#92b7dc', heading: 94 },
      } },
      { id: 'crack-crawl', at: 2, anchor: 'ground', vfx: { lightning: {
        duration: .85, mode: 'crawl', reach: 3.3, width: .022, intensity: .62, color: '#659fea',
      } } },
      { id: 'storm-spirit', at: 3, anchor: 'spirit', vfx: {
        spirit: { duration: 1.58, assembly: .27, release: .38, opacity: .68, spread: 1.25, particleSize: .041, smokeSize: .37, color: '#91bffe' },
        atmosphere: { duration: 1.64, radius: 4.5, height: 4.2, haze: .46, mist: .12, shafts: .25, flash: .32, flashAt: .25, color: '#526886' },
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
        'weapon-trail': trail(.31, .36, .40, '#a76de3'), sound: sound('slash', .3, .49, 1.27),
      } },
      { id: 'slash-2', at: .95, anchor: 'weapon', vfx: {
        'weapon-trail': trail(.36, .49, .53, '#c88af2'), sound: sound('slash', .38, .63, 1.09),
      } },
      { id: 'slash-3', at: 1.53, anchor: 'weapon', vfx: {
        'weapon-trail': { ...trail(.73, 1.5, .98, '#df9bff', 'heavy'), history: .45, tear: .64, referenceSpeed: 5 },
      } },
      { id: 'finisher-contact', at: 1.76, anchor: 'weapon', hitStop: .12, vfx: {
        energy: { duration: .24, radius: 1.44, intensity: 1.45, flow: 4.1, shape: 'hammer', color: '#cf7bff' },
        'camera-fx': { duration: .36, kick: .22, shake: 2.65, yaw: 139, fov: 2.3 }, sound: sound('heavy-impact', 1.03, 1.17, 1.12),
      } },
      { id: 'rupture', at: 1.85, anchor: 'ground', vfx: {
        shockwave: { duration: .61, radius: 3.35, height: .46, dust: .17, intensity: 1, color: '#a04bea' },
        particles: { duration: .98, count: 250, spread: .42, speed: 10, gravity: 5, color: '#ce92f4', dustColor: '#51425e' },
      } },
      { id: 'reap', at: 2.18, anchor: 'spirit', vfx: { spirit: { duration: 1.48, opacity: .54, assembly: .13, release: .43, spread: 2.15, color: '#c594ff' } } },
    ],
  },
  'phoenix-rebirth': {
    duration: 4.45,
    cues: [
      { id: 'embers', at: .04, anchor: 'ground', vfx: { particles: {
        duration: 1.42, count: 120, speed: 2.2, gravity: .85, drag: .32, spread: .18, color: '#ffad4e', dustColor: '#ad7154',
      } } },
      { id: 'kindle', at: .46, anchor: 'ground', vfx: { fire: {
        duration: 1.11, mode: 'plume', radius: .84, height: 2.5, intensity: .73, turbulence: .67,
      }, sound: sound('roar-swell', .83, .51, 1.24) } },
      { id: 'take-flight', at: 1.36, anchor: 'spirit', vfx: {
        spirit: { duration: 2.01, opacity: .95, release: .33, assembly: .13, spread: 1.22, color: '#ffad48' }, sound: sound('air-rip', .74, .83, .76),
      } },
      { id: 'wing-flare', at: 1.61, anchor: 'ground', vfx: { shockwave: { duration: 1.05, radius: 4.1, height: .7, dust: .38, intensity: .55, color: '#ffb168' } } },
      { id: 'ashfall', at: 2.17, anchor: 'ground', vfx: { smoke: { duration: 1.94, radius: 3, height: 2.8, density: .35, light: .35, color: '#8b665c', lightColor: '#ffac67', heading: 75 } } },
    ],
  },
  'frost-shatter': {
    duration: 4.68,
    cues: [
      { id: 'freeze-over', at: 0, anchor: 'ground', vfx: { atmosphere: { duration: 2.15, radius: 3.3, height: 1.6, mist: .88, haze: .17, flash: .32, flashAt: 1.57, drift: -.14, color: '#789da9', lightColor: '#b3f8ff' } } },
      { id: 'brittle-edge', at: .15, anchor: 'engraving', vfx: {
        energy: { duration: 1.24, shape: 'hammer', radius: .9, intensity: .58, flow: .65, color: '#a1f1ff' }, sound: sound('electric-charge', .89, .24, 1.49),
      } },
      { id: 'fracture', at: 1.57, anchor: 'ground', hitStop: .06, vfx: {
        destruction: { duration: 1.67, radius: 3.64, force: .91, lift: .63, pieces: 100, bounce: .12, color: '#80aeca', crackColor: '#c6ffff' },
        sound: sound('stone-break', .79, .97, 1.37),
      } },
      { id: 'shard-flash', at: 1.61, anchor: 'ground', vfx: { particles: { duration: 1.1, count: 530, speed: 13, spread: .84, drag: 1.4, size: .043, color: '#bffaff', dustColor: '#81afcd' } } },
      { id: 'ice-mist', at: 1.83, anchor: 'ground', vfx: { smoke: { duration: 1.92, radius: 4, height: .58, density: .51, light: .41, softness: .27, color: '#bacede', lightColor: '#b4f7ff' } } },
    ],
  },
  'void-collapse': {
    duration: 5.05,
    cues: [
      { id: 'singularity', at: .06, anchor: 'ground', vfx: {
        energy: { duration: 1.91, radius: 3.65, shape: 'vortex', intensity: 1.25, flow: 6, color: '#7954d9' }, sound: sound('roar-swell', 1.61, .47, .55),
      } },
      { id: 'draw-atmosphere', at: .52, anchor: 'ground', vfx: { atmosphere: { duration: 1.41, radius: 4.65, height: 2.1, mist: .51, haze: .75, drift: -1.22, flash: 0, color: '#4a326d' } } },
      { id: 'collapse', at: 1.96, anchor: 'ground', hitStop: .15, vfx: {
        shockwave: { duration: .49, radius: 3.9, height: 1.04, dust: .37, intensity: 1.43, color: '#bb88fa' },
        particles: { duration: .58, count: 135, speed: 5.3, spread: .24, gravity: 7.5, color: '#a26ef3', dustColor: '#553b68' },
        'camera-fx': { duration: .43, kick: .24, fov: -5.1, yaw: 165, lift: -.51, shake: 1.14 }, sound: sound('sub-bass', 1.16, 1.1, .71),
      } },
      { id: 'after-image', at: 2.43, anchor: 'ground', vfx: { energy: { duration: 1.13, radius: .42, intensity: .46, flow: .8, color: '#ac9aec' } } },
    ],
  },
  'solar-eruption': {
    duration: 4.65,
    cues: [
      { id: 'flare-edge', at: .02, anchor: 'ground', vfx: { fire: { duration: .96, mode: 'plume', radius: .76, height: .98, intensity: .74 } } },
      { id: 'first-ejecta', at: .43, anchor: 'ground', vfx: { shockwave: { duration: .58, radius: 2.22, height: .52, dust: .35, intensity: .62, color: '#f39144' }, sound: sound('metal-impact', .4, .47, 1.11) } },
      { id: 'corona', at: .92, anchor: 'engraving', vfx: { energy: { duration: .66, radius: 1.34, intensity: .92, flow: 3.2, shape: 'hammer', color: '#ffe185' } } },
      { id: 'main-eruption', at: 1.37, anchor: 'ground', vfx: {
        fire: { duration: 1.45, mode: 'burst', radius: 2.24, height: 2.05, clearance: .78, intensity: 1.19, turbulence: 1.43 },
        'camera-fx': { duration: .32, kick: .13, fov: 2.9, yaw: -7, shake: 1.5 }, sound: sound('thunder', 1.08, .98, 1.25),
      } },
      { id: 'second-ejecta', at: 1.65, anchor: 'ground', vfx: { shockwave: { duration: .84, radius: 5.45, height: 1.02, dust: .4, intensity: 1.12, color: '#ffc868' }, sound: sound('air-rip', .67, .40, .8) } },
      { id: 'falling-cinders', at: 2.03, anchor: 'ground', vfx: { particles: { duration: 2.45, count: 420, speed: 4.5, gravity: 2.6, spread: .65, drag: .85, size: .029, color: '#ffac4c', dustColor: '#9d6b52' } } },
    ],
  },
};
