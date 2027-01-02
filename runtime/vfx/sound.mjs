import { createRandom } from './core.mjs';

const SLICE = 4; // milliseconds of background synthesis before the page gets a turn

// Layer entries are [source, onset in seconds, linear gain]. MIDI/musical samples are not used.
const RECIPES = {
  'electric-charge': [['electric-charge', 0, 1], ['air-rip', 0.27, 0.16]],
  'air-rip': [['air-rip', 0, 1]],
  'metal-impact': [['transient', 0, 0.65], ['metal-impact', 0.004, 0.78], ['body', 0.009, 0.29]],
  'stone-break': [['transient', 0, 0.42], ['stone-break', 0.007, 0.95], ['debris', 0.068, 0.42]],
  'sub-bass': [['sub-bass', 0, 0.9], ['body', 0.012, 0.25]],
  thunder: [['transient', 0, 0.40], ['thunder', 0.014, 0.95], ['sub-bass', 0.021, 0.32]],
  debris: [['debris', 0, 1]],
  slash: [['slash', 0, 1], ['metal-impact', 0.105, 0.30]],
  'roar-swell': [['roar-swell', 0, 1], ['air-rip', 0.18, 0.25]],
  'heavy-impact': [['transient', 0, 1.46], ['body', 0.010, 0.91], ['sub-bass', 0.021, 0.43],
    ['stone-break', 0.041, 0.30], ['thunder', 0.078, 1.08], ['debris', 0.321, 0.30]],
  'wind-whirl': [['wind-whirl', 0, 1]],
};
export const PRESETS = Object.freeze(Object.keys(RECIPES));
export const META = {
  id: 'sound',
  params: {
    duration: { type: 'number', min: 0.06, max: 4, default: 1.5 },
    preset: { type: 'enum', values: PRESETS, default: 'heavy-impact' },
    gain: { type: 'number', min: 0, max: 2, default: 0.86 },
    pitch: { type: 'number', min: 0.25, max: 4, default: 1 },
  },
};

// Source duration (s), target peak, and seeded exciter/modal response. High-mid body is
// independent of the sub, so a high-passed speaker retains the strike and its weight.
const LAYERS = {
  transient: [0.041, 0.78, (t, u, n, band, lo) => Math.exp(-t * 169) *
    (band * 0.81 + n * 0.15 + lo * 0.69 + sweep(t, 1240, 310, 0.0037) * 0.35)],
  body: [0.85, 0.59, (t, u, n, band, lo, ph, events, ground) => {
    const front = Math.min(1, t*142) * Math.exp(-t*5.3);
    const drag = 0.65 + 0.22*Math.sin(42*t + ph) + 0.13*Math.sin(113*t - 0.4*ph);
    const metal = 0.21*mode(t, 347, 18, ph) + 0.16*mode(t, 585, 19, ph*0.4) +
      0.14*mode(t, 924, 25, 0) + 0.065*mode(t, 1493, 35, ph);
    // Mids fracture as separate contacts rather than an even spray of bright noise.
    const stone = drag * (6.4*ground + 1.3*lo + 0.28*band);
    const chunks = scatter(t, ground, ground, events, 0.61, 51, 0.65);
    return Math.tanh(1.08 * (front * stone + metal + 0.81 * chunks));
  }],
  'sub-bass': [1.04, 0.61, t => (1 - Math.exp(-t * 150)) * Math.exp(-t * 3.8) *
    (0.90 * sweep(t, 98, 29, 0.148) + 0.17 * sweep(t, 177, 63, 0.13))],
  'metal-impact': [0.61, 0.70, (t, u, n, band, lo, ph) => 0.38 * mode(t, 485, 14, ph) +
    0.31 * mode(t, 841, 15, ph/2) + 0.34 * mode(t, 1637, 22, ph/4) + 0.29 * mode(t, 2879, 34, 0) +
    (0.16 * n + 0.41 * band) * Math.exp(-t * 91)],
  'stone-break': [0.55, 0.65, (t, u, n, band, lo, ph, events) =>
    Math.exp(-t * 12) * (0.63 * band + 1.12 * lo + 0.34 * sweep(t, 288, 120, 0.059)) +
    scatter(t, n, band, events, 0.30, 126, 0.27)],
  thunder: [2.12, 0.53, (t, u, n, band, lo, ph, events, ground) => {
    const roll = Math.exp(-t*1.55) * (0.60 + 0.23*Math.sin(t*17 + ph) + 0.17*Math.cos(t*27 - ph))
      + 0.46 * Math.exp(-Math.abs(t-0.43) * 6.4) + 0.25 * Math.exp(-Math.abs(t-0.96) * 4.8);
    const pressure = 3.7*lo + 1.9*ground + 0.22*sweep(t, 83, 24, 0.34) + 0.083*sweep(t, 163, 49, 0.24);
    const road = 0.11 * scatter(t, lo, ground, events, 1.44, 55, 1.2);
    return Math.tanh((1 - Math.exp(-18*t)) * (roll * pressure + road) + ground * 0.67 * Math.exp(-t * 38));
  }],
  debris: [1.04, 0.64, (t, u, n, band, lo, ph, events) => scatter(t, n, band, events, 0.94, 169, 0.36)],
  'air-rip': [0.48, 0.49, (t, u, n, band, lo, ph) => {
    const apex = u < 0.27 ? (u/0.27) ** 2 : Math.exp(-(u-0.27)*6.2);
    return apex * (band * 1.18 + lo * 0.68 + n * (0.03 + 0.28 * (1-u)**3)) * (0.81 + 0.19*Math.sin(u*25 + ph));
  }],
  slash: [0.32, 0.63, (t, u, n, band, lo) => {
    const edge = Math.exp(-((u-0.26)**2) / 0.022);
    return edge * (n * 0.73 + band * 0.83 + lo * 0.30) + 0.17 * sweep(t, 1140, 183, 0.062) * edge;
  }],
  'electric-charge': [0.91, 0.55, (t, u, n, band, lo, ph) => {
    const rise = Math.sin(Math.PI * u / 2) ** 1.5;
    const arc = Math.max(0, Math.sin(t * (112 + 83*u) + ph)) ** 6;
    return rise * (arc * (0.35 * n + 1.03 * band) + 0.28 * sweep(t, 155, 480, 0.25) * (0.75 + 0.25*Math.sin(t*34)) + 0.46 * lo);
  }],
  'roar-swell': [1.26, 0.58, (t, u, n, band, lo, ph) => {
    const breath = Math.sin(Math.PI * u) ** 1.4;
    const pulse = 0.53 + 0.47 * Math.sin(2*Math.PI*(17*t + 5*t*t) + ph) ** 2;
    return breath * (pulse * (2.25 * lo + 1.21 * band) + 0.22 * sweep(t, 129, 51, 0.31) + 0.11 * n);
  }],
  'wind-whirl': [1.26, 0.49, (t, u, n, band, lo, ph, events, smooth) => {
    const breath = (1 - Math.exp(-t*12)) * (1-u)**1.35;
    // Two overlapping passes accelerate into the funnel and then slow as it opens.
    const turn = TAU * (3.2*t + 4.1*t*t - 2*t*t*t);
    const near = .64 + .23*Math.sin(turn + ph) + .13*Math.sin(turn*1.61 + 2*ph);
    const upper = Math.sin(Math.PI*u)**1.4;
    return breath * (3.5*lo + (1.9+.9*near)*smooth + near*((.72+1.2*upper)*band + .085*upper*n));
  }],
};

const TAU = 2 * Math.PI;
const limit = (x, lo, hi) => Math.min(hi, Math.max(lo, x));
const sweep = (t, from, to, glide) => Math.sin(TAU * (to*t + (from-to)*glide * -Math.expm1(-t/glide)));
const mode = (t, hz, decay, phase) => Math.sin(TAU*hz*t + phase) * Math.exp(-t*decay);
function scatter(t, n, band, events, window, decay, density) {
  let out = 0;
  for (const event of events) {
    const age = t - window * event.at;
    if (age >= 0 && age < 0.075) {
      out += event.gain * Math.min(1, age*1600) * (density * n + band + 0.33 * Math.sin(TAU * event.hz * age)) *
        Math.exp(-age * decay * event.speed);
    }
  }
  return out;
}


function* synthesize(context, [seconds, target, response], random) {
  // Cap synth buffers at 48 kHz; Web Audio resamples for other output rates.
  const rate = Math.min(48000, context.sampleRate);
  const buffer = context.createBuffer(1, Math.ceil(rate*seconds), rate);
  const data = buffer.getChannelData(0);
  const phase = TAU * random();
  const events = Array.from({ length: 14 }, (_, i) => ({ at: (i + random()) / 14, gain: (1 - i/18) * (0.28 + 0.72*random()),
    speed: 0.5 + random(), hz: 240 + 1400*random() ** 2 }));
  let mid = 0, low = 0, smooth = 0, peak = 0;
  const midPole = -Math.expm1(-TAU * 1300 / rate), lowPole = -Math.expm1(-TAU * 135 / rate);
  const groundPole = -Math.expm1(-TAU * 920 / rate);
  for (let i = 0; i < data.length; i++) {
    if (i % 2048 === 2047) yield;
    const t = i/rate, u = i / (data.length - 1);
    const noise = 2*random()-1;
    mid += midPole * (noise - mid);
    low += lowPole * (noise - low);
    smooth += groundPole * (mid - smooth);
    const edge = Math.min(1, t/0.0012, (1-u)/0.043);
    const x = edge * response(t, u, noise, mid-low, low, phase, events, smooth-low);
    data[i] = x;
    peak = Math.max(peak, Math.abs(x));
  }
  const normalization = target / peak;
  for (let i = 0; i < data.length; i++) data[i] *= normalization;
  return buffer;
}

export function createSound({ context, destination = context.destination, maxVoices = 4, seed = 1, spatial = true } = {}) {
  if (!Number.isInteger(maxVoices) || maxVoices < 1 || maxVoices > 8) throw new RangeError('sound maxVoices must be in [1, 8]');
  const offline = typeof context.startRendering === 'function';
  const cache = new Map(), building = new Map(), mixes = new Map(), voices = new Set();
  const limiter = context.createWaveShaper();
  const curve = new Float32Array(2049);
  for (let i = 0; i < curve.length; i++) {
    const x = (i - 1024)/1024, a = Math.abs(x);
    curve[i] = Math.sign(x) * (a <= 0.53 ? a : 0.53 + 0.30 * -Math.expm1((0.53-a)/0.21));
  }
  limiter.curve = curve;
  limiter.connect(destination);
  let disposed = false, allowed = false, unlocked = false, muted = false, unlocking;

  function disconnect(voice, stop) {
    if (!voices.delete(voice)) return;
    for (const { source, gain } of voice.nodes) {
      source.onended = null;
      if (stop && context.state !== 'closed') source.stop();
      source.disconnect();
      gain.disconnect();
    }
    voice.panner?.disconnect();
  }
  function cancel() { for (const voice of voices) disconnect(voice, true); }
  function stateChanged() {
    // A call or a screen lock interrupts the context; the user's permission outlives it.
    unlocked = allowed && context.state === 'running';
    if (!unlocked) cancel();
  }
  if (!offline) context.addEventListener('statechange', stateChanged);

  // Everyone who needs a layer steps the same work, so a cue that arrives early finishes it instead of starting over.
  function stepLayer(name) {
    let work = building.get(name);
    if (!work) {
      work = synthesize(context, LAYERS[name], createRandom(seed ^ Math.imul(Object.keys(LAYERS).indexOf(name) + 1, 0x9e3779b1)));
      building.set(name, work);
    }
    let step;
    try { step = work.next(); }
    catch (error) {
      building.delete(name); // a generator that threw is spent; the next attempt starts this layer again
      throw error;
    }
    if (step.done) {
      cache.set(name, step.value);
      building.delete(name);
    }
  }
  function layer(name, substitute) {
    if (Object.hasOwn(substitute ?? {}, name) && substitute[name]?.getChannelData) return substitute[name];
    while (!cache.has(name)) stepLayer(name);
    return cache.get(name);
  }

  function presetMix(preset) {
    if (mixes.has(preset)) return mixes.get(preset);
    const recipe = RECIPES[preset];
    const rate = Math.min(48000, context.sampleRate);
    const parts = recipe.map(([name, at, gain]) => ({ data: layer(name), start: Math.round(at*rate), gain }));
    if (parts.length === 1 && parts[0].gain === 1 && !parts[0].start) return parts[0].data;
    const length = Math.max(...parts.map(part => part.start + part.data.length));
    const buffer = context.createBuffer(1, length, rate), data = buffer.getChannelData(0);
    // Mix in recipe order rather than leaving floating-point summation order to the audio graph.
    for (const part of parts) {
      const source = part.data.getChannelData(0);
      for (let i = 0; i < source.length; i++) data[part.start+i] += source[i] * part.gain;
    }
    mixes.set(preset, buffer);
    return buffer;
  }

  return {
    get unlocked() { return unlocked; },
    get muted() { return muted; },
    async unlock() {
      if (disposed || context.state === 'closed') return false;
      if (offline || context.state === 'running') return allowed = unlocked = true;
      if (!unlocking) unlocking = context.resume().finally(() => { unlocking = undefined; });
      await unlocking;
      return allowed = unlocked = !disposed && context.state === 'running';
    },
    // Builds the mixes these presets need in short slices. A cue that arrives first finishes its own at once.
    async prepare(presets = PRESETS) {
      let since = performance.now();
      const pause = async () => {
        if (performance.now() - since < SLICE) return;
        await new Promise(resolve => setTimeout(resolve));
        since = performance.now();
      };
      for (const preset of new Set(presets)) {
        for (const [name] of RECIPES[preset]) {
          while (!disposed && !cache.has(name)) {
            stepLayer(name);
            await pause();
          }
        }
        if (disposed) return;
        presetMix(preset);
        await pause();
      }
    },
    setMuted(value) {
      if (disposed) return;
      muted = Boolean(value);
      if (muted) cancel();
    },
    trigger(cue, late = 0) {
      if (!unlocked || muted || disposed || !cue.sound || (offline ? context.state === 'closed' : context.state !== 'running')) return;
      if (!(Number.isFinite(late) && late >= 0)) return;
      const now = context.currentTime;
      for (const voice of voices) if (voice.end <= now) disconnect(voice, false);
      if (voices.size >= maxVoices) return;
      const { preset = 'heavy-impact', gain = 0.86, pitch = 1, duration = Infinity, position, buffer } = cue.sound;
      const windowEnd = now + duration - late;
      if (windowEnd <= now) return;
      if (!(Number.isFinite(gain) && gain > 0 && Number.isFinite(pitch) && pitch > 0)) return;
      const fullRecording = typeof buffer?.getChannelData === 'function';
      if (!fullRecording && !Object.hasOwn(RECIPES, preset)) return;
      const cueKey = Math.round((cue.at ?? 0) * 48000) ^ Math.imul(PRESETS.indexOf(preset) + 1, 0x45d9f3b);
      const random = createRandom(seed ^ cueKey);
      const rate = limit(pitch, 0.25, 4) * (0.964 + 0.072 * random());
      const layers = [];
      if (fullRecording || !buffer) {
        const offset = late * rate;
        if (!fullRecording && RECIPES[preset].every(([name, at]) => at + LAYERS[name][0] <= offset)) return;
        const data = fullRecording ? buffer : presetMix(preset);
        if (offset < data.duration) layers.push({ data, when: now, offset, mix: 1 });
      } else for (const [name, at, mix] of RECIPES[preset]) {
        const delay = at / rate;
        const offset = Math.max(0, late-delay) * rate;
        const data = layer(name, buffer);
        if (offset < data.duration) layers.push({ data, when: now + Math.max(0, delay-late), offset, mix });
      }
      if (!layers.some(({ when }) => when < windowEnd)) return;
      let out = limiter, panner;
      if (spatial && position && Number.isFinite(position.x) && Number.isFinite(position.y) && Number.isFinite(position.z)) {
        panner = context.createPanner();
        panner.positionX.value = position.x;
        panner.positionY.value = position.y;
        panner.positionZ.value = position.z;
        panner.connect(out);
        out = panner;
      }
      const voice = { nodes: [], panner, end: 0, playing: 0 };
      voices.add(voice);
      const amplitude = limit(gain, 0, 2);
      for (const { data, when, offset, mix } of layers) {
        if (when >= windowEnd) continue;
        const length = Math.min(data.duration - offset, (windowEnd - when) * rate);
        const source = context.createBufferSource(), volume = context.createGain();
        source.buffer = data;
        source.playbackRate.value = rate;
        const level = amplitude * mix;
        volume.gain.value = level;
        if (length < data.duration - offset) {
          const end = when + length/rate;
          volume.gain.setValueAtTime(level, Math.max(when, end - .018));
          volume.gain.linearRampToValueAtTime(0, end);
        }
        source.connect(volume).connect(out);
        source.start(when, offset, length);
        voice.nodes.push({ source, gain: volume }); // only started sources may be stopped
        voice.end = Math.max(voice.end, when + length/rate);
        voice.playing++;
        source.onended = () => { if (--voice.playing === 0) disconnect(voice, false); };
      }
    },
    cancel,
    dispose() {
      if (disposed) return;
      disposed = true;
      allowed = unlocked = false;
      cancel();
      limiter.disconnect();
      cache.clear();
      building.clear();
      mixes.clear();
      if (!offline) context.removeEventListener('statechange', stateChanged);
    },
  };
}
