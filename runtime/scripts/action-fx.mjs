const MAX_CUES = 1024;
const MAX_RING_SECONDS = 2;
const RING_SEGMENTS = 24;
const MAX_SOUND_SECONDS = 0.5;

function checkTime(value) {
  if (!Number.isFinite(value) || value < 0) throw new RangeError('Expected a finite, nonnegative time in seconds');
}

// First cue strictly after the sample time. Equal-time cues retain author order.
function after(cues, position) {
  let lo = 0, hi = cues.length;
  while (lo < hi) {
    const mid = (lo + hi) >>> 1;
    if (cues[mid].at <= position) lo = mid + 1;
    else hi = mid;
  }
  return lo;
}

export function createActionClock({ duration, cues }, { visual, audio } = {}) {
  if (!Number.isFinite(duration) || duration <= 0 || !Array.isArray(cues) || cues.length > MAX_CUES) {
    throw new RangeError(`Expected a positive duration and at most ${MAX_CUES} cues`);
  }
  const timeline = Object.freeze(Array.from(cues, cue => {
    if (!Number.isFinite(cue?.at) || cue.at < 0 || cue.at >= duration) throw new RangeError('Cue time must be in [0, duration)');
    return Object.freeze({ ...cue });
  }).sort((a, b) => a.at - b.at));
  let state = 'stopped', position = 0, nextCue = 0;
  let epochTime = 0, epochPosition = 0, lastTime = 0;

  function at(now) {
    checkTime(now);
    if (now < lastTime) throw new RangeError('Advance and pause require a monotonic timestamp; use seek for discontinuities');
    lastTime = now;
    const sampled = epochPosition + (now - epochTime);
    // Subtracting and rebasing timestamps can land one ULP below an authored boundary.
    const tolerance = 2 * Number.EPSILON * Math.max(1, now, sampled);
    if (duration - sampled <= tolerance) return duration;
    const boundary = timeline[after(timeline, sampled)]?.at;
    return boundary - sampled <= tolerance ? boundary : sampled;
  }

  function rebase(now) {
    epochTime = lastTime = now;
    epochPosition = position;
  }

  function draw() {
    if (position === duration) visual?.clear();
    else visual?.draw(timeline, position);
  }

  function advance(now) {
    if (state !== 'playing') return position;
    position = at(now);
    if (position === duration) {
      state = 'ended';
      audio?.cancel();
    } else {
      while (nextCue < timeline.length && timeline[nextCue].at <= position) {
        const cue = timeline[nextCue++];
        audio?.trigger(cue, position - cue.at);
      }
    }
    draw();
    return position;
  }

  function stop() {
    state = 'stopped';
    position = nextCue = 0;
    audio?.cancel();
    visual?.clear();
  }

  return {
    get state() { return state; },
    get position() { return position; },
    play(now) {
      if (state === 'playing' || state === 'disposed') return;
      checkTime(now);
      if (state === 'ended') position = nextCue = 0;
      state = 'playing';
      rebase(now);
      advance(now);
    },
    advance,
    pause(now) {
      if (state !== 'playing') return;
      position = at(now);
      nextCue = after(timeline, position);
      state = position === duration ? 'ended' : 'paused';
      audio?.cancel();
      draw();
    },
    seek(target, now) {
      if (state === 'disposed') return;
      checkTime(target);
      checkTime(now);
      if (target > duration) throw new RangeError('Seek target must be in [0, duration]');
      position = target;
      nextCue = after(timeline, position);
      if (target === duration) state = 'ended';
      else if (state !== 'playing') state = 'paused';
      rebase(now);
      audio?.cancel();
      draw();
    },
    stop() { if (state !== 'disposed') stop(); },
    dispose() {
      if (state === 'disposed') return;
      stop();
      state = 'disposed';
      visual?.dispose();
      audio?.dispose();
    },
  };
}

function boundedInteger(value, max, label) {
  if (!Number.isInteger(value) || value < 1 || value > max) throw new RangeError(`${label} must be in [1, ${max}]`);
}

export function createRingVisuals(THREE, parent, { maxActive = 4 } = {}) {
  boundedInteger(maxActive, 16, 'maxActive');
  const geometry = new THREE.RingGeometry(0.84, 1, RING_SEGMENTS);
  const pool = Array.from({ length: maxActive }, () => {
    const material = new THREE.MeshBasicMaterial({ blending: THREE.AdditiveBlending, transparent: true,
      depthWrite: false, side: THREE.DoubleSide, forceSinglePass: true, toneMapped: false });
    const ring = new THREE.Mesh(geometry, material);
    ring.visible = false;
    parent.add(ring);
    return ring;
  });
  const toLocal = new THREE.Matrix4();
  let active = 0, disposed = false;

  function hideFrom(index) {
    for (let i = index; i < active; i++) pool[i].visible = false;
    active = index;
  }

  return {
    draw(cues, position) {
      if (disposed) return;
      let used = 0;
      for (let i = after(cues, position) - 1; i >= 0 && used < pool.length; i--) {
        const cue = cues[i];
        const age = position - cue.at;
        if (age >= MAX_RING_SECONDS) break;
        if (!cue.visual || !cue.anchor?.isObject3D) continue;
        const { duration = 0.35, size = 1, color = 0x71e9ff } = cue.visual;
        if (!(duration > 0 && duration <= MAX_RING_SECONDS && position < cue.at + duration) || !Number.isFinite(size) || size <= 0) continue;
        if (used === 0) {
          parent.updateWorldMatrix(true, false);
          toLocal.copy(parent.matrixWorld).invert();
        }
        const ring = pool[used++];
        const phase = age / duration;
        cue.anchor.getWorldPosition(ring.position).applyMatrix4(toLocal);
        ring.scale.setScalar(size * (0.65 + 1.6 * phase));
        ring.material.color.set(color);
        ring.material.opacity = (1 - phase) ** 2;
        ring.visible = true;
      }
      hideFrom(used);
    },
    clear() { hideFrom(0); },
    dispose() {
      if (disposed) return;
      disposed = true;
      hideFrom(0);
      for (const ring of pool) {
        ring.removeFromParent();
        ring.material.dispose();
      }
      pool.length = 0;
      geometry.dispose();
    },
  };
}

function noiseTransient(context) {
  const buffer = context.createBuffer(1, Math.ceil(context.sampleRate * 0.09), context.sampleRate);
  const data = buffer.getChannelData(0);
  let seed = 0x91a3c045, filtered = 0;
  for (let i = 0; i < data.length; i++) {
    seed ^= seed << 13;
    seed ^= seed >>> 17;
    seed ^= seed << 5;
    filtered += 0.35 * ((seed >>> 0) / 0x80000000 - 1 - filtered);
    const envelope = Math.min(1, i / (context.sampleRate * 0.001)) * (1 - i / (data.length - 1)) ** 4;
    data[i] = filtered * envelope;
  }
  return buffer;
}

export function createActionAudio({ context, destination = context.destination, maxVoices = 4 }) {
  boundedInteger(maxVoices, 8, 'maxVoices');
  const offline = typeof context.startRendering === 'function';
  const voices = new Set();
  let transient, unlocking;
  let unlocked = false, muted = false, disposed = false;

  function release(voice, cancel) {
    if (!voices.delete(voice)) return;
    voice.source.onended = null;
    if (cancel && context.state !== 'closed') voice.source.stop();
    voice.source.disconnect();
    voice.gain.disconnect();
  }

  function cancel() { for (const voice of voices) release(voice, true); }

  function onStateChange() {
    if (context.state !== 'running') {
      unlocked = false;
      cancel();
    }
  }

  if (!offline) context.addEventListener('statechange', onStateChange);

  return {
    get unlocked() { return unlocked; },
    get muted() { return muted; },
    async unlock() {
      if (disposed) return false;
      if (offline || context.state === 'running') return unlocked = true;
      if (!unlocking) unlocking = context.resume().finally(() => { unlocking = undefined; });
      await unlocking;
      return unlocked = !disposed && context.state === 'running';
    },
    setMuted(value) {
      if (disposed) return;
      muted = Boolean(value);
      if (muted) cancel();
    },
    trigger(cue, lateBy) {
      if (!unlocked || muted || disposed || !cue.sound || (offline ? context.state === 'closed' : context.state !== 'running')) return;
      const now = context.currentTime;
      for (const voice of voices) if (voice.end <= now) release(voice, false);
      if (voices.size >= maxVoices) return;
      const { gain = 0.35, buffer } = cue.sound;
      if (!Number.isFinite(gain) || gain <= 0 || lateBy >= MAX_SOUND_SECONDS) return;
      const data = buffer ?? (transient ??= noiseTransient(context));
      const remaining = Math.min(MAX_SOUND_SECONDS, data.duration) - lateBy;
      if (!(remaining > 0)) return;
      const source = context.createBufferSource();
      const volume = context.createGain();
      source.buffer = data;
      volume.gain.value = Math.min(1, gain) / maxVoices;
      source.connect(volume).connect(destination);
      const voice = { source, gain: volume, end: now + remaining };
      voices.add(voice);
      source.onended = () => release(voice, false);
      source.start(now, lateBy, remaining);
    },
    cancel,
    dispose() {
      if (disposed) return;
      disposed = true;
      unlocked = false;
      cancel();
      if (!offline) context.removeEventListener('statechange', onStateChange);
      transient = undefined;
    },
  };
}
