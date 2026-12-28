import { createWeaponSkill, PRESETS } from '../../runtime/vfx/index.mjs';
import { createRandom } from '../../runtime/vfx/core.mjs';

const SHOTS = {
  'thunder-judgment': ['Thunder Judgment', 'Charge the runes. Break the stone.', 1.5, .43],
  'soul-reaper': ['Soul Reaper', 'Two cuts clear the way for the third.', 1.76, .32],
  'phoenix-rebirth': ['Phoenix Rebirth', 'A low ember becomes an ascending firebird.', 1.36, .66],
  'frost-shatter': ['Frost Shatter', 'Still air, then a brittle fracture.', 1.57, .55],
  'void-collapse': ['Void Collapse', 'A long pull into a single implosion.', 1.96, .85],
  'solar-eruption': ['Solar Eruption', 'A warning pulse before the main blast.', 1.37, .48],
};
export const ULTIMATE_BEATS = Object.fromEntries(Object.entries(SHOTS).map(([name, [, , hit, anticipation]]) =>
  [name, { anticipation, commitment: hit - .033, contact: hit, 'contact-050': hit + .05,
    'contact-150': hit + .15, 'contact-400': hit + .4, 'contact-1000': hit + 1, 'contact-3000': hit + 3 }]));

const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const smooth = x => x * x * (3 - 2 * x);
const mix = (a, b, x) => a + (b - a) * x;
const REST = [.24, 2.83, .04, .62, -.27, .06];
const HOME_DISTANCE = 9.65;
// [time, head X/Y/Z, roll, yaw, pitch]. Head-space tracks keep the strike point authored.
const SOUL = [
  [0, ...REST], [.68, -.43, 2.83, -.22, -.62, -.53, .05],
  [.85, .64, 2.48, .23, 1.6, .6, .38], [1.04, .86, 2.52, -.21, 1.75, .56, .35],
  [1.25, -.69, 2.81, .24, -.90, -.58, -.31], [1.53, .87, 2.91, .14, 1.14, -.29, -.10],
  [1.76, -.67, 2.33, .53, 1.47, -.31, .13], [1.95, -1.05, 1.49, .42, 2.12, .31, .29],
  [2.3, -.67, 1.45, .09, 2.26, .2, .22], [3.62, ...REST],
];

function sampleTrack(keys, t, position, rotation) {
  let index = 1;
  while (index < keys.length - 1 && t > keys[index][0]) index++;
  const a = keys[index - 1], b = keys[index];
  const x = clamp((t - a[0]) / (b[0] - a[0]), 0, 1);
  const k = b[0] - a[0] < .4 ? x : smooth(x);
  position.set(mix(a[1], b[1], k), mix(a[2], b[2], k), mix(a[3], b[3], k));
  rotation.set(mix(a[6], b[6], k), mix(a[5], b[5], k), mix(a[4], b[4], k), 'ZXY');
}

function trackFor(preset) {
  const hit = SHOTS[preset][2];
  if (preset === 'soul-reaper') return SOUL;
  if (preset === 'phoenix-rebirth') return [[0, ...REST], [.82, -.45, 2.04, .09, 1.02, -.5, .14],
    [hit, .34, 3.12, .18, .76, .17, -.22], [2.1, .9, 3.22, -.15, .37, .55, -.12], [3.9, ...REST]];
  if (preset === 'void-collapse') return [[0, ...REST], [.58, .7, 3.35, .13, .92, .29, .21],
    [1.73, .36, 3.73, .11, .37, -.45, .35], [hit, -.22, 1.69, -.36, 1.77, .3, -.33],
    [hit + .23, -.16, 1.59, -.22, 1.82, .26, -.39], [3.83, ...REST]];
  const thunder = preset === 'thunder-judgment', frost = preset === 'frost-shatter';
  const charge = thunder ? 1.24 : hit - (frost ? .15 : .22);
  const windup = frost ? [.27, 3.50, -.12, .58, -.55, .2] : [.67, 3.53, -.28, 1.01, -.42, -.18];
  return [[0, ...REST], [charge * .61, -.02, 3.16, -.18, .22, -.54, .17], [charge, ...windup],
    [hit - .045, -.28, 1.23, .02, 2.18, -.11, .02], [hit, -.49, 1.02, .08, 2.42, -.18, -.03],
    [hit + .115, -.48, 1.10, .08, 2.35, -.20, -.03], [hit + .46, -.41, 1.03, .08, 2.4, -.22, -.04],
    [hit + 1.22, -.13, 1.98, .05, 1.67, -.32, -.01], [hit + 2.55, ...REST]];
}

function buildHammer(T, parent) {
  const iron = new T.MeshStandardMaterial({ color: 0x526577, metalness: .79, roughness: .37, envMapIntensity: 1.34 });
  const edge = new T.MeshStandardMaterial({ color: 0xa5b6c3, metalness: .85, roughness: .31 });
  const brass = new T.MeshStandardMaterial({ color: 0xb48951, metalness: .77, roughness: .37 });
  const socket = new T.MeshStandardMaterial({ color: 0x243039, metalness: .75, roughness: .45 });
  const leather = new T.MeshStandardMaterial({ color: 0x33231f, roughness: .82 });
  const leatherEdge = new T.MeshStandardMaterial({ color: 0x593b2e, roughness: .74 });
  const rune = new T.MeshStandardMaterial({ color: 0x79a7ba, emissive: 0x64b5e4, emissiveIntensity: .12,
    metalness: .52, roughness: .28 });
  const hammer = new T.Group();
  hammer.name = 'Stormforged warhammer';
  parent.add(hammer);
  function mesh(geometry, material, x = 0, y = 0, z = 0) {
    const part = new T.Mesh(geometry, material);
    part.position.set(x, y, z);
    hammer.add(part);
    return part;
  }
  function block(w, h, d, corner, bevel, material, x = 0, y = 0, z = 0) {
    const u = w / 2 - bevel, v = h / 2 - bevel, c = corner;
    const points = [[-u + c, -v], [u - c, -v], [u, -v + c], [u, v - c], [u - c, v],
      [-u + c, v], [-u, v - c], [-u, -v + c]];
    const shape = new T.Shape(points.map(([a, b]) => new T.Vector2(a, b)));
    const geometry = new T.ExtrudeGeometry(shape, { depth: d - 2 * bevel, bevelEnabled: true,
      bevelSegments: 2, bevelThickness: bevel, bevelSize: bevel, curveSegments: 1, steps: 1 });
    geometry.translate(0, 0, -d / 2 + bevel);
    return mesh(geometry, material, x, y, z);
  }
  const torus = (r, width, mat, x, y, z) => mesh(new T.TorusGeometry(r, width, 7, 32), mat, x, y, z);
  const cylinder = (a, b, h, mat, y) => mesh(new T.CylinderGeometry(a, b, h, 16), mat, 0, y);
  block(2.15, .92, .85, .17, .07, iron);
  for (const s of [-1, 1]) {
    block(.5, 1.06, .97, .15, .053, socket, s * .9);
    block(.26, 1.15, 1.05, .13, .047, edge, s * 1.14);
    block(.095, .89, .76, .11, .024, iron, s * 1.304);
    block(.054, .99, .91, .09, .019, brass, s * 1.024);
    block(1.47, .71, .078, .11, .025, brass, 0, 0, s * .422);
    block(1.37, .61, .064, .10, .018, socket, 0, 0, s * .468);
    block(1.10, .46, .047, .078, .012, iron, 0, 0, s * .502);
    torus(.233, .019, brass, 0, 0, s * .540);
    torus(.177, .012, rune, 0, 0, s * .548);
    const sigil = [[-.12, -.16], [.028, -.035], [-.035, -.015], [.109, .152], [.052, .023], [.12, .002]];
    for (const [cx, pattern, scale] of [[0, sigil, 1], [-.414, sigil, .62], [.414, sigil, .62]]) {
      const spine = new T.CurvePath();
      for (let i = 1; i < pattern.length; i++) {
        const v = k => new T.Vector3(cx + pattern[k][0] * scale, pattern[k][1] * scale, s * .554);
        spine.add(new T.LineCurve3(v(i - 1), v(i)));
      }
      mesh(new T.TubeGeometry(spine, 28, .014, 5, false), rune);
    }
    for (const x of [-.59, .59]) for (const y of [-.17, .17]) {
      const rivet = mesh(new T.CylinderGeometry(.058, .058, .042, 6), brass, x, y, s * .517);
      rivet.rotation.x = Math.PI / 2;
    }
  }
  block(.62, .29, .66, .07, .047, iron, 0, -.54);
  block(.51, .19, .52, .06, .035, edge, 0, .53);
  cylinder(.23, .22, .3, brass, -.73);
  cylinder(.166, .137, 1.96, socket, -1.73);
  cylinder(.151, .133, 1.43, leather, -1.99);
  const points = [];
  for (let i = 0; i <= 288; i++) {
    const u = i / 288, a = u * Math.PI * 32, r = .155 - .017 * u;
    points.push(new T.Vector3(Math.cos(a) * r, -1.27 - 1.43 * u, Math.sin(a) * r));
  }
  mesh(new T.TubeGeometry(new T.CatmullRomCurve3(points), 288, .022, 5, false), leatherEdge);
  for (const [y, r, length] of [[-.63, .255, .08], [-.88, .188, .09], [-1.20, .169, .10], [-2.73, .167, .10], [-2.86, .229, .11]]) {
    cylinder(r, r * .96, length, brass, y);
    cylinder(r * 1.035, r * 1.035, .026, edge, y + length * .25);
  }
  block(.4, .22, .42, .07, .042, iron, 0, -3.0);
  return { hammer, rune };
}

function buildArena(T, parent) {
  const random = createRandom(51), layout = new T.Object3D();
  const stone = new T.MeshStandardMaterial({ color: 0x777b7d, roughness: .94 });
  const ring = new T.MeshStandardMaterial({ color: 0x6f7d84, roughness: .93 });
  const outer = new T.MeshStandardMaterial({ color: 0x4f535c, roughness: .98 });
  function weather(material) {
    material.onBeforeCompile = shader => {
      shader.vertexShader = shader.vertexShader
        .replace('#include <common>', '#include <common>\nvarying vec3 pStone;')
        .replace('#include <project_vertex>', `vec4 placement = vec4(transformed, 1.);
          #ifdef USE_INSTANCING
            placement = instanceMatrix * placement;
          #endif
          pStone = (modelMatrix * placement).xyz;
          #include <project_vertex>`);
      shader.fragmentShader = shader.fragmentShader
        .replace('#include <common>', `#include <common>
          varying vec3 pStone;
          float pebble(vec3 p) {
            return fract(sin(dot(p, vec3(111.7, 223.1, 71.9))) * 43758.54);
          }
          float mottled(vec3 p) {
            vec3 i = floor(p), f = smoothstep(vec3(0.),vec3(1.),fract(p));
            return mix(mix(mix(pebble(i),pebble(i+vec3(1,0,0)),f.x),
              mix(pebble(i+vec3(0,1,0)),pebble(i+vec3(1,1,0)),f.x),f.y),
              mix(mix(pebble(i+vec3(0,0,1)),pebble(i+vec3(1,0,1)),f.x),
              mix(pebble(i+vec3(0,1,1)),pebble(i+vec3(1,1,1)),f.x),f.y),f.z);
          }`)
        .replace('#include <color_fragment>', `#include <color_fragment>
          float mineral = .73*mottled(pStone*vec3(2.4,2.4,4.1)) + .27*mottled(pStone*12.);
          float grit = .22*mottled(pStone*48.);
          float seam = smoothstep(.02,.14,abs(fract(pStone.y*13. + 2.*mineral)-.5));
          diffuseColor.rgb *= (.53+.56*mineral+grit)*(.88+.12*seam);`);
    };
  }
  weather(stone); weather(outer);
  const deck = new T.Mesh(new T.CylinderGeometry(7.6, 7.9, .43, 64), outer);
  deck.position.y = -.244;
  parent.add(deck);
  const ground = new T.Mesh(new T.PlaneGeometry(180, 180), outer);
  ground.rotation.x = -Math.PI / 2;
  ground.position.y = -.49;
  parent.add(ground);
  const positions = [];
  for (let i = -6; i <= 6; i++) for (let j = -6; j <= 6; j++) if (Math.hypot(i, j) < 6.0) positions.push([i, j]);
  const tileShape = new T.Shape([[-.56,-.58], [.47,-.58], [.582,-.49], [.576,.43], [.45,.575],
    [-.455,.592], [-.585,.505], [-.591,-.48]].map(([x, y]) => new T.Vector2(x, y)));
  const tileGeometry = new T.ExtrudeGeometry(tileShape, { depth: .105, bevelSize: .022, bevelThickness: .019,
    bevelEnabled: true, bevelSegments: 1, steps: 1 });
  tileGeometry.translate(0, 0, -.0525);
  tileGeometry.rotateX(-Math.PI / 2);
  const floor = new T.InstancedMesh(tileGeometry, stone, positions.length);
  const tint = new T.Color();
  positions.forEach(([i, j], k) => {
    layout.position.set(i * 1.247, -.086 - random() * .009, j * 1.247);
    layout.rotation.set((random() - .5) * .019, Math.floor(random() * 4) * Math.PI / 2, (random() - .5) * .019);
    layout.updateMatrix(); floor.setMatrixAt(k, layout.matrix);
    const s = .39 + random() * .28;
    floor.setColorAt(k, tint.setRGB(s * (.95 + .14 * random()), s * .99, s * .96));
  });
  parent.add(floor);
  for (const [radius, thickness] of [[2.92, .03], [3.07, .018], [6.62, .033]]) {
    const line = new T.Mesh(new T.RingGeometry(radius, radius + thickness, 80), ring);
    line.rotation.x = -Math.PI / 2; line.position.y = -.003; parent.add(line);
  }
  const ruins = new T.InstancedMesh(new T.DodecahedronGeometry(1, 0), outer, 38);
  for (let i = 0; i < ruins.count; i++) {
    const theta = i * 2.39996, distance = 8.6 + random() * 3.8;
    const h = i % 4 === 0 ? 1.35 + random() * 1.5 : .31 + random() * .6;
    layout.position.set(Math.cos(theta) * distance, h * .43 - .4, Math.sin(theta) * distance);
    layout.rotation.set(random() * .44, theta, random() * .44);
    layout.scale.set(.45 + random() * .66, h, .47 + random() * .83);
    layout.updateMatrix(); ruins.setMatrixAt(i, layout.matrix);
    ruins.setColorAt(i, tint.setScalar(.37 + random() * .5));
  }
  parent.add(ruins);
}

function buildSpirit(T, parent) {
  // One borrowed model with pointed feathers, hooked beak and an unmistakable wing outline.
  const bird = new T.Group();
  bird.position.set(-.9, 2.83, -1.9);
  bird.visible = false;
  parent.add(bird);
  const material = new T.MeshStandardMaterial({ color: 0xc4d4e1, roughness: .57, metalness: .21 });
  const shared = new T.IcosahedronGeometry(1, 1);
  function body(x, y, z, sx, sy, sz) {
    const part = new T.Mesh(shared, material);
    part.position.set(x, y, z); part.scale.set(sx, sy, sz); bird.add(part);
    return part;
  }
  function plume(outline, z, depth) {
    const shape = new T.Shape(outline.map(([x, y]) => new T.Vector2(x, y)));
    const geo = new T.ExtrudeGeometry(shape, { depth, bevelEnabled: true, bevelSize: .029, bevelThickness: .026, bevelSegments: 1 });
    const m = new T.Mesh(geo, material); m.position.z = z; bird.add(m);
  }
  body(0, 0, 0, .29, .59, .31).rotation.x = .22;
  body(.14, .50, .18, .26, .24, .29);
  plume([[.26, .63], [.65, .48], [.56, .32], [.49, .42], [.26, .4]], .11, .22);
  for (const s of [-1, 1]) {
    const flip = ([x, y]) => [s * x, y];
    plume([[.10, .12], [.67, .57], [1.36, .68], [1.94, .33], [1.32, .16], [.76, -.23], [.32, -.36]].map(flip), -.16, .11);
    for (let i = 0; i < 5; i++) {
      const x = .59 + i * .237, y = .30 + .09 * i;
      plume([[x, y], [x + .29, y + .13], [x + .61 + i * .055, y - .37 + i * .086],
        [x + .23, y - .25], [x + .03, y - .15]].map(flip), -.16 - i * .035, .08);
    }
    plume([[.02, -.3], [.23, -.33], [.54, -1.19], [.23, -.99], [.06, -.62]].map(flip), -.27, .12);
  }
  return bird;
}

function lighting(T, renderer, scene) {
  const studio = new T.Scene();
  studio.background = new T.Color(0x303b4b);
  for (const [x, y, z, width, height, base, intensity] of [
    [3, 5, 5, 4, 4, 0xdbe9f8, 3.1], [-4, 2, 1, 2.8, 5, 0x779ec9, 1.75],
    [2, 2, -6, 4, 2.6, 0xffb775, 2], [0, -5, 0, 6, 5, 0x687582, .58],
  ]) {
    const material = new T.MeshBasicMaterial({ color: new T.Color(base).multiplyScalar(intensity), side: T.DoubleSide });
    const light = new T.Mesh(new T.PlaneGeometry(width, height), material);
    light.position.set(x, y, z); light.lookAt(0, 0, 0); studio.add(light);
  }
  const pmrem = new T.PMREMGenerator(renderer);
  const environment = pmrem.fromScene(studio, .035);
  pmrem.dispose();
  for (const part of studio.children) { part.material.dispose(); part.geometry.dispose(); }
  scene.environment = environment.texture;
  for (const [x, y, z, color, strength] of [[-4, 8, 4, 0xc9deff, 2.8], [3, 4, -6, 0xffc68d, 1.7], [3.4, 2.7, 6, 0xc1d9f5, .66]]) {
    const light = new T.DirectionalLight(color, strength);
    light.position.set(x, y, z); scene.add(light);
  }
  scene.add(new T.HemisphereLight(0xb8ccdf, 0x635857, 1.33));
  return environment;
}

export function mountWeaponUltimate(T, host, { autoFrame = true, initialQuality = 'adaptive' } = {}) {
  const abort = new AbortController();
  const listen = (target, event, handler) => target.addEventListener(event, handler, { signal: abort.signal });
  const deck = document.createElement('section');
  deck.className = 'ultimate';
  deck.innerHTML = `<div class="ultimate-stage" aria-label="Interactive warhammer view">
    <header><p>Stormforged warhammer</p><h1></h1><p class="ultimate-note"></p></header>
    <button type="button" class="ultimate-reset">Reset view</button></div>
    <div class="ultimate-controls">
      <div class="ultimate-presets" role="group" aria-label="Weapon presets"></div>
      <div class="ultimate-transport">
        <div class="ultimate-buttons"><button type="button" class="ultimate-play">Play</button><button type="button">Pause</button><button type="button">Replay</button></div>
        <label class="ultimate-seek">Seek <input type="range" min="0" value="0" step="any" aria-label="Seek"><output>0.00 s</output></label>
      </div>
      <div class="ultimate-options"><button type="button">Enable sound</button><button type="button" aria-pressed="false" disabled>Mute</button>
        <label>Quality <select aria-label="Quality"><option value="adaptive">Adaptive</option><option value="mobile">Mobile</option><option value="desktop">Desktop</option><option value="cinematic">Cinematic</option></select></label>
        <label><input type="checkbox"> Reduced motion</label></div>
      <p class="ultimate-audio-status" role="status" hidden></p>
    </div>`;
  const stage = deck.querySelector('.ultimate-stage');
  const presetButtons = deck.querySelector('.ultimate-presets');
  const [play, pause, replay] = deck.querySelectorAll('.ultimate-buttons button');
  const [enableSound, mute] = deck.querySelectorAll('.ultimate-options button');
  const [seek, reduce] = deck.querySelectorAll('input');
  const quality = deck.querySelector('select');
  const readout = deck.querySelector('output');
  const status = deck.querySelector('.ultimate-audio-status');
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  reduce.checked = motion.matches;
  quality.value = initialQuality;
  const renderer = new T.WebGLRenderer({ antialias: true });
  renderer.toneMapping = T.ACESFilmicToneMapping;
  renderer.toneMappingExposure = .94;
  renderer.domElement.setAttribute('aria-label', 'Drag to orbit the procedural warhammer');
  stage.prepend(renderer.domElement);
  host.append(deck);

  const scene = new T.Scene(), effects = new T.Group(), world = new T.Group();
  const camera = new T.PerspectiveCamera(37, 1, .08, 86);
  scene.background = new T.Color(0x182638);
  scene.fog = new T.FogExp2(0x182638, .058);
  scene.add(world, effects);
  buildArena(T, world);
  const environment = lighting(T, renderer, scene);
  const { hammer, rune } = buildHammer(T, world);
  const bird = buildSpirit(T, scene);
  const engraving = new T.Object3D(), ground = new T.Object3D();
  engraving.position.set(0, 0, .24); hammer.add(engraving);
  ground.position.set(-.69, .018, .55); scene.add(ground);
  const spirit = new T.Object3D(), singularity = new T.Object3D();
  spirit.position.set(-.82, 1.48, -1.3);
  singularity.position.set(-.43, .72, .24);
  scene.add(spirit, singularity);
  const tempPosition = new T.Vector3(), tempRotation = new T.Euler(), tempMatrix = new T.Quaternion();
  const az0 = .32, el0 = .24;
  let azimuth = az0, elevation = el0, distance = HOME_DISTANCE, preset = '', keys, skill, audioContext, muted = false, raf;
  let disposed = false, needsDraw = true, audioReady = false, width = 0, height = 0, last = 0, drag;
  const now = () => performance.now() * .001;
  function pose(t) {
    sampleTrack(keys, t, hammer.position, hammer.rotation);
    const hit = SHOTS[preset][2];
    const charge = t < hit ? Math.sin(Math.PI * clamp((t + .05) / (hit + .08), 0, 1)) : Math.exp(-(t - hit) * 5.2);
    rune.emissiveIntensity = .14 + charge * (preset === 'thunder-judgment' ? .79 : .38);
    const phase = preset === 'phoenix-rebirth' ? clamp((t - 1.36) / 1.6, 0, 1) : 0;
    bird.position.set(-1.22 - .51 * phase, 2.95 + 1.10 * phase, -2.1 - phase * .6);
    bird.rotation.set(.12 - phase * .31, -.15 + phase * .51, -.08 + phase * .22);
    const narrow = width < 580;
    const r = distance * (narrow ? 1.09 : 1);
    const y = narrow ? 2.21 : 2.28;
    camera.position.set(Math.sin(azimuth) * Math.cos(elevation) * r,
      y + Math.sin(elevation) * r, Math.cos(azimuth) * Math.cos(elevation) * r);
    camera.lookAt(.03, y, -.06);
  }
  function sampleBlade(t, base, tip) {
    sampleTrack(keys, t, tempPosition, tempRotation);
    tempMatrix.setFromEuler(tempRotation);
    const slash = preset === 'soul-reaper';
    base.set(slash ? .4 : -.34, .20, slash ? .58 : .39).applyQuaternion(tempMatrix).add(tempPosition);
    tip.set(-1.36, .38, slash ? .62 : .43).applyQuaternion(tempMatrix).add(tempPosition);
  }
  const anchors = { engraving, weapon: hammer, ground, spirit, singularity, samplePose: pose, sampleBlade };
  function resize() {
    const w = stage.clientWidth, h = stage.clientHeight;
    if (!w || !h || (w === width && h === height)) return;
    width = w; height = h;
    renderer.setPixelRatio(Math.min(devicePixelRatio || 1, w < 580 ? 1.25 : 1.5));
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.fov = w / h < .95 ? 42 : 37;
    camera.updateProjectionMatrix();
    needsDraw = true;
  }
  function configure(next, preserve = false) {
    const previous = preserve ? skill?.stats() : null;
    skill?.dispose();
    preset = next; keys = trackFor(preset);
    skill = createWeaponSkill(T, { parent: effects, weapon: hammer, anchors, camera, spiritModel: bird,
      preset, quality: quality.value, qualityHint: width < 580 ? 'mobile' : 'desktop', reducedMotion: reduce.checked,
      audio: audioContext && { context: audioContext, spatial: false }, seed: 76 });
    skill.setMuted(muted);
    if (audioReady) void skill.unlockSound(); // The borrowed context is already running.
    const p = Math.min(previous?.position ?? 0, skill.duration);
    const t = stamp();
    if (!previous || previous.state === 'stopped') skill.stop();
    else skill.seek(p, t);
    if (previous?.state === 'playing') skill.play(t);
    seek.max = skill.duration; seek.value = p;
    const [title, note] = SHOTS[preset];
    deck.querySelector('h1').textContent = title;
    deck.querySelector('.ultimate-note').textContent = note;
    for (const button of presetButtons.children) button.setAttribute('aria-pressed', String(button.dataset.preset === preset));
    render();
  }
  function render() {
    const stats = skill.stats();
    seek.value = stats.position;
    readout.value = `${stats.position.toFixed(2)} / ${skill.duration.toFixed(2)} s`;
    play.disabled = stats.state === 'playing';
    pause.disabled = stats.state !== 'playing';
    renderer.render(scene, camera);
    needsDraw = false;
    return stats;
  }
  function refresh() {
    if (skill.stats().state === 'playing') return;
    skill.seek(skill.stats().position, stamp()); render();
  }
  function frame(ms) {
    if (disposed) return;
    const t = ms * .001;
    if (skill.stats().state === 'playing') {
      skill.advance(Math.max(t, last, transportTime), last ? Math.max(0, t - last) : undefined);
      render();
    } else if (needsDraw) refresh();
    last = t;
    raf = requestAnimationFrame(frame);
  }
  let transportTime = 0;
  const stamp = () => transportTime = Math.max(now(), last, transportTime);
  for (const [key, [label]] of Object.entries(SHOTS)) {
    const button = document.createElement('button');
    button.type = 'button'; button.dataset.preset = key; button.textContent = label;
    listen(button, 'click', () => configure(key)); presetButtons.append(button);
  }
  listen(play, 'click', () => { skill.play(stamp()); render(); });
  listen(pause, 'click', () => { skill.pause(stamp()); render(); });
  listen(replay, 'click', () => { skill.stop(); skill.play(stamp()); render(); });
  listen(seek, 'input', () => { skill.seek(Number(seek.value), stamp()); render(); });
  listen(quality, 'change', () => configure(preset, true));
  listen(reduce, 'change', () => configure(preset, true));
  listen(motion, 'change', () => { reduce.checked = motion.matches; configure(preset, true); });
  listen(enableSound, 'click', async () => {
    try {
      if (!audioContext) {
        const Audio = globalThis.AudioContext ?? globalThis.webkitAudioContext;
        if (!Audio) throw new Error('Web Audio unavailable');
        audioContext = new Audio();
        listen(audioContext, 'statechange', () => {
          if (audioContext.state === 'running') return;
          audioReady = false;
          mute.disabled = true; enableSound.disabled = false; enableSound.textContent = 'Enable sound';
        });
        configure(preset, true);
      }
      if (!await skill.unlockSound() || disposed) return;
      audioReady = true;
      mute.disabled = false; enableSound.disabled = true; enableSound.textContent = 'Sound enabled'; status.hidden = true;
    } catch {
      status.textContent = 'Could not enable sound. Try again or continue silently.'; status.hidden = false;
    }
  });
  listen(mute, 'click', () => {
    muted = !muted; skill.setMuted(muted);
    mute.textContent = muted ? 'Unmute' : 'Mute'; mute.setAttribute('aria-pressed', String(muted));
  });
  listen(deck.querySelector('.ultimate-reset'), 'click', () => { azimuth = az0; elevation = el0; distance = HOME_DISTANCE; refresh(); });
  const canvas = renderer.domElement;
  listen(canvas, 'pointerdown', event => {
    if (!event.isPrimary || event.button !== 0) return;
    drag = [event.pointerId, event.clientX, event.clientY]; canvas.setPointerCapture(event.pointerId);
  });
  listen(canvas, 'pointermove', event => {
    if (event.pointerId !== drag?.[0]) return;
    azimuth -= (event.clientX - drag[1]) * .009;
    elevation = clamp(elevation + (event.clientY - drag[2]) * .008, .015, 1.16);
    drag[1] = event.clientX; drag[2] = event.clientY; refresh();
  });
  for (const until of ['pointerup', 'lostpointercapture', 'pointercancel']) listen(canvas, until, () => { drag = undefined; });
  listen(canvas, 'wheel', event => { event.preventDefault(); distance = clamp(distance + Math.sign(event.deltaY) * .57, 6.9, 13.9); refresh(); });
  const resized = new ResizeObserver(() => { resize(); if (!autoFrame) refresh(); });
  resize(); configure('thunder-judgment'); resized.observe(stage);
  if (autoFrame) raf = requestAnimationFrame(frame);

  return {
    renderer, scene, camera, hammer, effects,
    get preset() { return preset; },
    get duration() { return skill.duration; },
    get timeOnHost() { return skill.hostTime(skill.stats().position); },
    setPreset(name) { if (!Object.hasOwn(PRESETS, name)) throw new RangeError(`Unknown preset: ${name}`); configure(name); },
    seek(t) { skill.seek(t, stamp()); return render(); },
    stats() { return skill.stats(); },
    dispose() {
      if (disposed) return;
      disposed = true; cancelAnimationFrame(raf); abort.abort(); resized.disconnect(); skill.dispose();
      if (audioContext) void audioContext.close();
      const geometries = new Set(), materials = new Set();
      scene.traverse(object => {
        if (!object.isMesh) return;
        if (object.isInstancedMesh) object.dispose();
        geometries.add(object.geometry); materials.add(object.material);
      });
      for (const geometry of geometries) geometry.dispose();
      for (const material of materials) material.dispose();
      environment.dispose(); renderer.dispose(); deck.remove();
    },
  };
}
