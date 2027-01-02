import { countSubmittedTriangles, createDetailBudget } from '../../runtime/scripts/detail-budget.mjs';
import { createActionAudio, createActionClock, createRingVisuals } from '../../runtime/scripts/action-fx.mjs';

export function mountActionRuntime(THREE, host, { width = 720, height = 480 } = {}) {
  const controls = document.createElement('div');
  controls.innerHTML = `
    <button type="button">Play</button> <button type="button">Pause</button> <button type="button">Stop</button>
    <button type="button">Enable sound</button> <button type="button" disabled>Mute</button>
    <label>Seek <input type="range" min="0" max="2" value="0" step="0.01"></label>
    <label>View <select><option>Near</option><option>Far</option><option>Orbit</option></select></label>
    <label><input type="checkbox" checked> Triangle budget</label><br>
    <output></output>`;
  const [play, pause, stop, enable, mute] = controls.querySelectorAll('button');
  const [seek, optIn] = controls.querySelectorAll('input');
  const out = controls.querySelector('output');
  const view = controls.querySelector('select');
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.setSize(width, height);
  host.append(renderer.domElement, controls);
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x0d141d);
  const camera = new THREE.PerspectiveCamera(38, width / height, 0.1, 60);
  const key = new THREE.DirectionalLight(0xc4ecff, 3);
  key.position.set(2, 4, 4);
  // Keep the teal prop's contrast when the fill contributes specular light (r188+).
  const fill = parseInt(THREE.REVISION, 10) >= 188 ? 0.66 : 1.2;
  scene.add(key, new THREE.HemisphereLight(0xe3f1ff, 0x5d3b2f, fill));
  const original = new THREE.TorusKnotGeometry(0.79, 0.25, 192, 24);
  const material = new THREE.MeshStandardMaterial({ color: 0x57b5c7, metalness: 0.37, roughness: 0.32 });
  const prop = new THREE.Mesh(original, material);
  const socket = new THREE.Object3D();
  socket.position.set(0.85, 0.3, 0.55);
  prop.add(socket);
  scene.add(prop);
  const bounds = { width, height };
  const options = { nearPixels: 155, segments: 48, maxTriangles: 1152,
    build: n => new THREE.TorusKnotGeometry(0.79, 0.25, n, n / 4) };
  let budget = createDetailBudget(THREE, prop, options);
  const visual = createRingVisuals(THREE, scene, { maxActive: 2 });
  let context, sound;
  const clock = createActionClock({ duration: 2, cues: [
    { at: 0.5, anchor: socket, visual: { size: 0.5, duration: 0.55, color: 0xffbd68 }, sound: { gain: 0.6 } },
    { at: 1.3, anchor: socket, visual: { size: 0.31, duration: 0.4, color: 0x83f1fd }, sound: { gain: 0.4 } },
  ] }, {
    visual: {
      draw(cues, position) {
        pose(position);
        visual.draw(cues, position);
      },
      clear: () => visual.clear(),
      dispose: () => visual.dispose(),
    },
    audio: {
      trigger: (cue, lateBy) => sound?.trigger(cue, lateBy),
      cancel: () => sound?.cancel(),
      dispose: () => sound?.dispose(),
    },
  });

  const now = () => performance.now() / 1000;
  let raf, disposed = false;
  function pose(position) { prop.rotation.set(-0.24, 0.35 + Math.sin(position * Math.PI) * 0.85, 0.15); }
  function draw() {
    if (view.value === 'Orbit') camera.position.set(18, 8, -10);
    else if (view.value === 'Far') camera.position.set(5.4, 4.8, 20.4);
    else camera.position.set(1.8, 1.6, 6.8);
    camera.lookAt(0, 0, 0);
    const tier = budget?.update(camera, bounds) ?? 'off';
    renderer.render(scene, camera);
    const label = `${clock.state} · ${tier} · ${countSubmittedTriangles(scene)} triangles`;
    if (out.textContent !== label) out.textContent = label;
    if (clock.state === 'playing') seek.value = clock.position;
    else if (clock.state === 'ended') seek.value = 0;
    const pauseLabel = clock.state === 'paused' ? 'Resume' : 'Pause';
    if (pause.textContent !== pauseLabel) pause.textContent = pauseLabel;
  }
  function frame() {
    // The rAF timestamp predates callbacks that can start/seek during the same frame.
    clock.advance(now());
    draw();
    raf = requestAnimationFrame(frame);
  }
  function begin() {
    if (clock.state !== 'playing') clock.play(now());
  }
  play.onclick = begin;
  pause.onclick = () => {
    if (clock.state === 'paused') begin();
    else if (clock.state === 'playing') clock.pause(now());
  };
  stop.onclick = () => { clock.stop(); pose(0); seek.value = 0; };
  seek.oninput = () => clock.seek(seek.valueAsNumber, now());
  optIn.onchange = () => {
    budget?.dispose();
    budget = optIn.checked ? createDetailBudget(THREE, prop, options) : null;
  };
  enable.onclick = async () => {
    try {
      if (!sound) {
        context = new AudioContext();
        sound = createActionAudio({ context, maxVoices: 2 });
      }
      if (await sound.unlock() && !disposed) {
        enable.textContent = 'Sound enabled';
        mute.disabled = false;
      }
    } catch (error) {
      enable.textContent = `Sound unavailable: ${error.message}`;
    }
  };
  mute.onclick = () => {
    sound.setMuted(!sound.muted);
    mute.textContent = sound.muted ? 'Unmute' : 'Mute';
  };
  pose(0);
  draw();
  raf = requestAnimationFrame(frame);
  return {
    renderer, scene, camera, clock, prop,
    dispose() {
      if (disposed) return;
      disposed = true;
      cancelAnimationFrame(raf);
      clock.dispose();
      budget?.dispose();
      original.dispose();
      material.dispose();
      renderer.dispose();
      if (context) void context.close();
      renderer.domElement.remove();
      controls.remove();
    },
  };
}
