import { createWeaponSkill, PRESETS } from '../../runtime/vfx/index.mjs';
import { createRandom } from '../../runtime/vfx/core.mjs';

const SHOTS = {
  'thunder-judgment': ['Thunder Judgment', 'Charge the runes. Break the stone.', 1.5, .43],
  'soul-reaper': ['Soul Reaper', 'Two cuts clear the way for the third.', 1.76, .8],
  'phoenix-rebirth': ['Phoenix Rebirth', 'A low ember becomes an ascending firebird.', 1.36, .66],
  'frost-shatter': ['Frost Shatter', 'Still air, then a brittle fracture.', 1.57, .55],
  'void-collapse': ['Void Collapse', 'A long pull into a single implosion.', 1.96, .85],
  'solar-eruption': ['Solar Eruption', 'A warning pulse before the main blast.', 1.37, .48],
  'gale-dance': ['Gale Dance', 'Three cuts, a rising funnel, then an arena-wide sweep.', 2.95, 2.76],
};
export const ULTIMATE_BEATS = Object.fromEntries(Object.entries(SHOTS).map(([name, [, , hit, anticipation]]) =>
  [name, { anticipation, commitment: name === 'soul-reaper' ? 1.15 : hit - .033, contact: hit, 'contact-050': hit + .05,
    'contact-150': hit + .15, 'contact-400': hit + .4, 'contact-1000': hit + 1, 'contact-3000': hit + 3 }]));

const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
const smooth = x => x * x * (3 - 2 * x);
const ease = (a,b,t) => smooth(clamp((t-a)/(b-a),0,1));
const mix = (a, b, x) => a + (b - a) * x;
const PREPARING = 'Preparing effects. You can play now, but it may stutter.';
const WAITING = 'Effects not ready yet. Preparation continues when the action stops.';
const LOST = 'The browser stopped the graphics. The effects are prepared again when they return.';
const REST = [.24, 2.83, .04, .62, -.27, .06];
const HOME_DISTANCE = 9.3;
const BIRD_ENVELOPE = [[-3.05,1.75,-.6], [3.05,1.75,-.6], [-3.3,.2,-.6], [3.3,.2,-.6], [0,-1.95,-.6]];
// Two boxes enclose the head and grip separately, so their empty diagonal does not drive the camera.
const WEAPON_BOXES = [
  [[-1.37,1.37],[-.69,.65],[-.58,.58]],
  [[-.24,.24],[-3.12,-.64],[-.24,.24]],
];
// Where every ground strike lands, and the hand position used as the pivot of a real swing.
export const IMPACT = [-.69, .018, .55];
const GRIP = 2.4, FACE = 1.34;
// Slash windows and the head face that leads each one.
const CUTS = [[.61, .88, -1], [.95, 1.25, 1], [1.51, 1.76, -1]];

function sampleTrack(keys, t, position, rotation) {
  let index = 1;
  while (index < keys.length - 1 && t > keys[index][0]) index++;
  const a = keys[index - 1], b = keys[index];
  const x = clamp((t - a[0]) / (b[0] - a[0]), 0, 1);
  const k = b[0] - a[0] < .4 ? x : smooth(x);
  position.set(mix(a[1], b[1], k), mix(a[2], b[2], k), mix(a[3], b[3], k));
  rotation.set(mix(a[6], b[6], k), mix(a[5], b[5], k), mix(a[4], b[4], k), 'ZXY');
}

// [time, head X/Y/Z, roll, yaw, pitch]. Head-space tracks keep the strike point authored.
function trackFor(preset) {
  const hit = SHOTS[preset][2];
  const thunder = preset === 'thunder-judgment', frost = preset === 'frost-shatter';
  const charge = thunder ? 1.24 : hit - (frost ? .15 : .22);
  const windup = frost ? [.27, 3.50, -.12, .58, -.55, .2] : [.67, 3.53, -.28, 1.01, -.42, -.18];
  return [[0, ...REST], [charge * .61, -.02, 3.16, -.18, .22, -.54, .17], [charge, ...windup],
    [hit - .045, -.28, 1.23, .02, 2.18, -.11, .02], [hit, -.49, 1.02, .08, 2.42, -.18, -.03],
    [hit + .115, -.48, 1.10, .08, 2.35, -.20, -.03], [hit + .46, -.41, 1.03, .08, 2.4, -.22, -.04],
    [hit + 1.22, -.13, 1.98, .05, 1.67, -.32, -.01], [hit + 2.55, ...REST]];
}

// Poses, slash edges and moving effect mounts as pure functions of action time.
export function createPoseSampler(T) {
  const euler = new T.Euler(), spin = new T.Quaternion(), plane = new T.Quaternion(), arm = new T.Vector3();
  const position = new T.Vector3(), quaternion = new T.Quaternion(), xAxis = new T.Vector3(1, 0, 0);
  const turn = (roll, yaw, pitch, tilt, out) =>
    out.setFromEuler(euler.set(pitch, yaw, roll, 'ZXY')).premultiply(plane.setFromAxisAngle(xAxis, tilt));
  // Swing keys: [time, grip X/Y/Z, roll, yaw, pitch, swing-plane tilt, ease-in exponent (0 = smooth)].
  const grip = (t, [x, y, z], angles, ease = 0) => [t, x, y, z, ...angles, ease];
  const from = (t, head, angles, ease = 0) => {
    arm.set(0, -GRIP, 0).applyQuaternion(turn(...angles, spin));
    return grip(t, [head[0] + arm.x, head[1] + arm.y, head[2] + arm.z], angles, ease);
  };
  const rest = t => from(t, REST.slice(0, 3), [...REST.slice(3), 0]);
  // Puts the leading face on the impact point, driven slightly into the stone.
  const strike = (t, angles, ease, sink = .07) => {
    arm.set(FACE, -GRIP, 0).applyQuaternion(turn(...angles, spin));
    return grip(t, [IMPACT[0] + arm.x, IMPACT[1] + arm.y - sink, IMPACT[2] + arm.z], angles, ease);
  };
  const swings = {
    'soul-reaper': [rest(0), grip(.50, [.28, 1.55, 0], [-1.02, -.16, .06, -.30]), grip(.61, [.30, 1.55, 0], [-1.06, -.16, .06, -.30]),
      grip(.88, [.45, 1.62, 0], [1.30, -.12, .04, -.30], 1.15), grip(.95, [.42, 1.66, 0], [1.40, -.10, .04, .30]),
      grip(1.25, [-.15, 1.78, -.2], [-1.32, -.20, .05, .82], 1.15), grip(1.42, [.95, 1.60, .2], [-.98, -.22, .05, .12]),
      grip(1.51, [1.12, 1.62, .3], [-.92, -.22, .05, 0]), strike(1.76, [1.66, -.14, .02, 0], 1.45),
      strike(1.95, [1.60, -.13, .02, 0], 0, .03), strike(2.4, [1.64, -.13, .02, 0], 0, .05), rest(3.62)],
    'void-collapse': [rest(0), from(.55, [1.36, 3.00, .62], [.80, -.24, .12, 0]), from(1.28, [1.14, 3.28, .58], [.62, -.34, .16, 0]),
      grip(1.72, [1.52, 1.98, .42], [.20, -.30, .12, 0]), grip(1.78, [1.52, 2.02, .42], [.16, -.30, .12, 0]),
      strike(1.96, [1.74, -.16, .02, 0], 1.6, .09), strike(2.19, [1.70, -.15, .02, 0], 0, .06), strike(2.75, [1.72, -.15, .02, 0], 0, .07), rest(3.95)],
    'phoenix-rebirth': [rest(0), from(.56, [-.20, 1.98, .42], [1.12, -.32, .08, 0]), from(.98, [-.16, 2.06, .40], [1.06, -.34, .10, 0]),
      grip(1.17, [1.38, 1.62, .36], [.24, -.28, .08, 0]), strike(1.36, [1.70, -.16, .02, 0], 1.5),
      strike(1.56, [1.66, -.15, .02, 0], 0, .04), strike(3.3, [1.68, -.15, .02, 0], 0, .05), rest(4.45)],
  };
  const tracks = {};
  function pose(preset, t, position, quaternion) {
    const keys = swings[preset];
    if (!keys) {
      sampleTrack(tracks[preset] ??= trackFor(preset), t, position, euler);
      quaternion.setFromEuler(euler);
      return;
    }
    let index = 1;
    while (index < keys.length - 1 && t > keys[index][0]) index++;
    const a = keys[index - 1], b = keys[index], x = clamp((t - a[0]) / (b[0] - a[0]), 0, 1);
    const k = b[8] ? x ** b[8] : smooth(x), at = i => mix(a[i], b[i], k);
    turn(at(4), at(5), at(6), at(7), quaternion);
    position.set(0, GRIP, 0).applyQuaternion(quaternion);
    position.x += at(1); position.y += at(2); position.z += at(3);
  }
  // The slash edge is the outer rim of the leading face, held at the end of its cut while the trail fades.
  function blade(preset, t, base, tip) {
    if (preset === 'soul-reaper') {
      const i = t < .95 ? 0 : t < 1.5 ? 1 : 2, [start, end, side] = CUTS[i];
      pose(preset, clamp(t, start, end), position, quaternion);
      base.set(side*FACE, i === 2 ? -1.05 : -.62, .05).applyQuaternion(quaternion).add(position);
      tip.set(side*FACE, i === 2 ? .86 : .74, .05).applyQuaternion(quaternion).add(position);
      return;
    }
    pose(preset, t, position, quaternion);
    base.set(-.34,.20,.39).applyQuaternion(quaternion).add(position);
    tip.set(-1.36,.38,.43).applyQuaternion(quaternion).add(position);
  }
  const ground = new T.Object3D(), spirit = new T.Object3D(), backfire = new T.Object3D(), well = new T.Object3D();
  ground.position.set(...IMPACT);
  function placeMounts(preset, t) {
    spirit.position.set(-.82, 1.48, -1.3);
    if (preset === 'phoenix-rebirth') {
      spirit.position.set(-.72, .5, -1.0);
      backfire.position.set(-.95, .05, -1.95);
    } else backfire.position.set(-2.34, .05, -1.15);
    // The hole opens behind the hammer, then is dragged to the point the hammer is about to hit.
    const drag = smooth(clamp((t - .80) / 1.0, 0, 1));
    well.position.set(mix(-1.75, IMPACT[0], drag), IMPACT[1], mix(-1.35, IMPACT[2], drag));
  }
  return { pose, blade, placeMounts, well, mounts: [ground, spirit, backfire, well],
    anchors: weapon => ({ weapon, ground, spirit, 'phoenix-column': backfire, 'solar-column': backfire,
      singularity: well, 'draw-atmosphere': well }) };
}

const GALE_CUTS = [.29,.69,1.20];
// [action seconds, pivot XYZ, bank/yaw/pitch, spread]. Angles are unwrapped through the spin.
const FAN_TRACK = [
  [0, .02, 1.17, .03, -.39, -.32, .12, .20],
  [.20, .64, 1.49, -.23, -1.43, -.67, .24, .59],
  [.29, .25, 1.55, .23, -.33, .03, .33, 1],
  [.40, .30, 1.58, .30, .99, .48, .08, .92],
  [.60, .10, 1.66, -.13, 1.37, .70, -.33, .56],
  [.69, -.28, 1.45, .23, .33, .16, -.46, 1],
  [.80, -.42, 1.40, .30, -1.05, -.27, -.21, .94],
  [1.07, .65, .92, .14, -1.14, -.39, .55, .45],
  [1.20, .14, 1.38, .32, -.15, .07, .15, 1],
  [1.34, -.49, 2.02, .01, .91, .48, -.44, .87],
  [1.52, -.29, 1.62, -.28, .64, 1.62, -.38, .66],
  [1.61, -.08, 1.37, -.24, .23, 2.42, -.13, .93],
  [1.82, -.20, 2.02, -.33, -.16, 4.90, .10, .34],
  [2.13, -.31, 2.31, -.31, .13, 6.44, -.08, .27],
  [2.55, .02, 1.36, -.20, -.36, 6.13, .39, .27],
  [2.80, -.17, 1.19, -.51, -.68, 5.64, .69, .17],
  [2.88, -.25, 1.11, -.56, -.73, 5.62, .72, .15],
  [2.95, -.26, 1.04, -.80, .10, 6.43, -.12, 1],
  [3.11, -.38, 1.13, -.70, .67, 6.72, -.48, 1],
  [3.30, -.15, 1.28, -.52, .25, 6.38, -.17, .95],
  [3.76, .07, 1.40, .02, -.15, 6.17, -.11, .78],
  [4.49, .02, 1.17, .03, -.39, 5.96, .12, .20],
];

function buildFan(T, world) {
  const root = new T.Group();
  root.name = 'Nine-rib folding fan';
  root.visible = false;
  world.add(root);
  const wood = new T.MeshStandardMaterial({ color: 0x302224, metalness: .34, roughness: .39 });
  const guard = new T.MeshStandardMaterial({ color: 0xe0ad6c, metalness: .67, roughness: .31 });
  const hinge = new T.Mesh(new T.CylinderGeometry(.125, .125, .16, 20), guard);
  hinge.rotation.x = Math.PI/2;
  root.add(hinge);
  for (const face of [-1, 1]) {
    const pin = new T.Mesh(new T.SphereGeometry(.076, 12, 6), wood);
    pin.scale.z = .38; pin.position.z = face*.087; root.add(pin);
  }
  const ribGeo = new T.BoxGeometry(.060, 1.61, .068);
  const ribs = Array.from({ length: 9 }, (_, i) => {
    const joint = new T.Group();
    const rib = new T.Mesh(ribGeo, i === 0 || i === 8 ? guard : wood);
    rib.position.y = .81;
    joint.position.z = (i%3 - 1) * .026;
    joint.add(rib); root.add(joint);
    return joint;
  });
  const paper = new T.BufferGeometry();
  const steps = 32, bands = [.45, .59, .62, 1.36, 1.43, 1.54, 1.57, 1.62];
  const tint = [0x263a3b, 0xa48054, 0x377778, 0xd6c499, 0x8dbaae, 0xcea772, 0x2d5253].map(c => new T.Color(c));
  const p = new T.BufferAttribute(new Float32Array(steps*(bands.length-1)*18), 3).setUsage(T.DynamicDrawUsage);
  const color = new T.BufferAttribute(new Float32Array(p.array.length), 3);
  const silk = new T.Color();
  for (let band = 0; band < bands.length-1; band++) for (let i = 0; i < steps; i++) {
    const panel = Math.floor(i/4), shade = i%4 < 2 ? 1.08 : .80;
    for (let j = 0; j < 6; j++) {
      silk.copy(tint[band]).multiplyScalar(shade * (.90 + .13*Math.sin(panel*2.28+j*.29)));
      color.setXYZ((band*steps+i)*6+j,silk.r,silk.g,silk.b);
    }
  }
  paper.setAttribute('position', p); paper.setAttribute('color', color);
  const leaf = new T.Mesh(paper, new T.MeshStandardMaterial({
    vertexColors: true, roughness: .50, metalness: .18, side: T.DoubleSide, flatShading: true,
  }));
  leaf.frustumCulled = false;
  root.add(leaf);

  function track(t, pos, rotation) {
    let i = 1;
    while (i < FAN_TRACK.length-1 && t > FAN_TRACK[i][0]) i++;
    const a = FAN_TRACK[i-1], b = FAN_TRACK[i];
    const u = smooth(clamp((t-a[0])/(b[0]-a[0]), 0, 1));
    pos.set(mix(a[1],b[1],u), mix(a[2],b[2],u), mix(a[3],b[3],u));
    rotation.set(mix(a[6],b[6],u),mix(a[5],b[5],u),mix(a[4],b[4],u),'ZXY');
    return mix(a[7],b[7],u);
  }
  function point(i, slot, r, opening) {
    const angle = (slot-4)*opening*.31;
    const pleat = Math.sin(Math.PI*(slot%1))**1.17;
    const fold = pleat*(.085+.14*(1-opening))*r/1.62;
    const scallop = (r > 1.3 ? .017*pleat : 0);
    p.setXYZ(i,-(r+scallop)*Math.sin(angle),(r+scallop)*Math.cos(angle),fold-.032);
  }
  const angles = new T.Euler(), release = new T.Quaternion(), local = new T.Vector3();
  return {
    root,
    pose(t) {
      const opening = track(t, root.position, root.rotation);
      for (let i = 0; i < ribs.length; i++) ribs[i].rotation.z = (i-4) * opening * .31;
      for (let band = 0; band < bands.length-1; band++) for (let i = 0; i < steps; i++) {
        const a = i*.25, b = a+.25, o = (band*steps+i)*6, r = bands[band], outer = bands[band+1];
        point(o,a,r,opening); point(o+1,a,outer,opening); point(o+2,b,r,opening);
        point(o+3,a,outer,opening); point(o+4,b,outer,opening); point(o+5,b,r,opening);
      }
      p.needsUpdate = true;
    },
    launch(t, _anchor, out) {
      track(t, out, angles);
      release.setFromEuler(angles);
      out.add(local.set(0, .59, .20).applyQuaternion(release));
      world.localToWorld(out);
    },
    blade(t, base, tip) {
      track(t,base,angles);
      release.setFromEuler(angles);
      tip.copy(base).add(local.set(0,1.63,.03).applyQuaternion(release));
      base.add(local.set(0,.27,.03).applyQuaternion(release));
      world.localToWorld(base); world.localToWorld(tip);
    },
  };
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
  const plate = iron.clone();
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
    block(1.10, .46, .047, .078, .012, plate, 0, 0, s * .502);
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
  return { hammer, rune, plate };
}

function buildStormSky(T, scene) {
  const uniforms = { clock: { value: 0 }, glow: { value: 0 }, tint: { value: new T.Color() } };
  const sky = new T.Mesh(new T.SphereGeometry(53, 24, 12), new T.ShaderMaterial({
    uniforms, side: T.BackSide, depthWrite: false,
    vertexShader: `varying vec3 ray;
      void main() { ray=position; gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
    fragmentShader: `varying vec3 ray;
      uniform float clock, glow;
      uniform vec3 tint;
      float hash(vec2 p) {
        vec3 q=fract(vec3(p.xyx)*.1031); q+=dot(q,q.yzx+19.19); return fract((q.x+q.y)*q.z);
      }
      float noise(vec2 p) {
        vec2 i=floor(p), f=fract(p); f=f*f*(3.-2.*f);
        return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);
      }
      float cloud(vec2 p) {
        return .53*noise(p)+.27*noise(p*2.07+4.)+.13*noise(p*4.57+9.)+.07*noise(p*9.3);
      }
      void main() {
        vec3 d=normalize(ray);
        vec2 p=d.xz/(.35+max(0.,d.y)) * vec2(4.8,3.2)+vec2(.055*clock, .21*clock);
        float bank=cloud(p+vec2(cloud(p*.63),cloud(p*.64+13.))*2.1);
        float near=cloud(p*1.52+3.+vec2(.12*clock,0.));
        float opening=pow(max(0.,dot(d,normalize(vec3(-.47,.29,-.85)))),9.);
        float horizon=exp(-12.*abs(d.y-.018));
        float veil=smoothstep(.36,.72,bank);
        float seam=max(0.,bank-cloud(p+vec2(.13,-.19)));
        vec3 col=vec3(.002,.004,.009)+vec3(.009,.014,.024)*horizon;
        col+=vec3(.022,.034,.057)*opening*(.26+.74*(1.-veil));
        col+=vec3(.024,.034,.054)*veil*(.12+.58*near)*smoothstep(-.045,.13,d.y);
        col+=vec3(.025,.048,.081)*opening*seam*3.4;
        col+=tint*glow*(.07+.21*seam)*opening*(.35+.65*veil);
        gl_FragColor=vec4(col,1.);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
      }`,
  }));
  sky.frustumCulled = false;
  sky.renderOrder = -10;
  scene.add(sky);
  return uniforms;
}

function buildArena(T, parent) {
  const random = createRandom(51), layout = new T.Object3D();
  const stone = new T.MeshStandardMaterial({ color: 0x535454, roughness: .94, envMapIntensity: .36 });
  const ring = new T.MeshStandardMaterial({ color: 0x687985, roughness: .93, envMapIntensity: .19 });
  const outer = new T.MeshStandardMaterial({ color: 0x363d44, roughness: .98, envMapIntensity: .27 });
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
  const farGround = outer.clone();
  farGround.transparent = true;
  farGround.depthWrite = false;
  weather(farGround);
  const shadeGround = farGround.onBeforeCompile;
  farGround.onBeforeCompile = shader => {
    shadeGround(shader);
    shader.fragmentShader = shader.fragmentShader.replace('#include <opaque_fragment>',
      'diffuseColor.a *= 1.-smoothstep(11.,36.,length(pStone.xz));\n#include <opaque_fragment>');
  };
  const ground = new T.Mesh(new T.PlaneGeometry(82, 82), farGround);
  ground.renderOrder = -9;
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
  const bird = new T.Group(), wings = [-1, 1].map(() => new T.Group());
  bird.name = 'Ultimate spirit';
  bird.visible = false;
  bird.add(...wings); parent.add(bird);
  const material = new T.MeshStandardMaterial({ color: 0x651b0b, roughness: .64 });
  const shared = new T.IcosahedronGeometry(1, 2);
  function body(x, y, z, sx, sy, sz) {
    const part = new T.Mesh(shared, material);
    part.position.set(x, y, z); part.scale.set(sx, sy, sz); bird.add(part);
    return part;
  }
  function feather(group, side, from, mid, to, width) {
    const coords = [], uv = [], index = [];
    for (let i=0; i<=12; i++) {
      const t=i/12, p=1-t;
      const x=p*p*from[0]+2*p*t*mid[0]+t*t*to[0];
      const y=p*p*from[1]+2*p*t*mid[1]+t*t*to[1];
      const z=p*p*from[2]+2*p*t*mid[2]+t*t*to[2];
      const dx=p*(mid[0]-from[0])+t*(to[0]-mid[0]), dy=p*(mid[1]-from[1])+t*(to[1]-mid[1]);
      const l=Math.hypot(dx,dy), w=width*(.028+Math.sin(Math.PI*t)**.74)*(1-.42*t);
      for (let j=0; j<4; j++) {
        const a=j*Math.PI/2;
        coords.push(side*(x+dy/l*w*Math.cos(a)),y-dx/l*w*Math.cos(a),z+w*Math.sin(a)*.64);
        uv.push(j/3,t);
        const k=i*4+j, next=i*4+(j+1)%4;
        if(i<12) index.push(k,next,k+4,next,next+4,k+4);
      }
    }
    if(side<0) for(let i=0;i<index.length;i+=3) [index[i+1],index[i+2]]=[index[i+2],index[i+1]];
    const g=new T.BufferGeometry();
    g.setIndex(index);
    g.setAttribute('position',new T.Float32BufferAttribute(coords,3));
    g.setAttribute('uv',new T.Float32BufferAttribute(uv,2));
    g.computeVertexNormals();
    group.add(new T.Mesh(g,material));
  }
  body(0, -.09, .07, .34, .66, .36).rotation.x = .32;
  body(.098, .47, .22, .235, .30, .23);
  feather(bird,1,[.07,.58,.31],[.39,.60,.36],[.47,.39,.35],.13);
  feather(bird,1,[.10,.61,.14],[.04,.89,-.14],[-.21,1.04,-.32],.11);
  for (const [j, side] of [-1,1].entries()) {
    const wing=wings[j];
    for (let i=0;i<8;i++) {
      const u=i/7;
      feather(wing,side,[.18+.84*u,.11+.53*u,.02-.14*u],
        [.54+1.40*u,.43+.61*u,.08-.15*u],
        [.65+2.59*u,-.68+1.56*u,-.30-.42*u], .17+.14*u);
    }
    for (let i=0;i<6;i++) {
      const u=i/5;
      feather(wing,side,[.16+.88*u,.24+.54*u,.12],
        [.38+1.18*u,.58+.52*u,.14],[.59+1.85*u,.26+.78*u,-.16],.135);
    }
    feather(bird,side,[.13,-.32,.025],[.47,-.83,-.18],[.54,-1.69,-.52],.17);
    feather(bird,side,[.06,-.39,.085],[.23,-.98,-.16],[.22,-1.94,-.71],.15);
  }
  return { bird, wings };
}

function buildSouls(T, parent) {
  const souls = new T.Group();
  souls.name = 'Reaped souls';
  souls.visible = false;
  parent.add(souls);
  const g = new T.SphereGeometry(1, 12, 9), p = g.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const y = p.getY(i);
    p.setXYZ(i, p.getX(i)*(.60+y*.39)+.47*Math.min(0,y)**2, y, p.getZ(i)*(.65+y*.22));
  }
  g.computeVertexNormals();
  const mat = new T.MeshStandardMaterial({ color: 0xb472fd, roughness: .75 });
  for (const [x,y,z,s] of [[-1.62,.77,.12,.70],[.25,1.53,-.51,1.05],[1.75,.82,.37,.72]]) {
    const soul = new T.Mesh(g, mat);
    soul.position.set(x,y,z); soul.scale.set(s*.4,s,s*.4); souls.add(soul);
  }
  return souls;
}

function buildStormCrown(T, parent) {
  const crown = new T.Group();
  crown.name = 'Storm crown';
  crown.visible = false;
  parent.add(crown);
  const metal = new T.MeshStandardMaterial({ color: 0x476fbe, roughness: .64 });
  for (const direction of [-1, 1]) {
    const g = new T.TorusGeometry(1.16, .037, 5, 58, Math.PI*1.83);
    const ring = new T.Mesh(g, metal);
    ring.rotation.set(direction*1.11,.45,direction*.12);
    crown.add(ring);
  }
  for (let i=0; i<5; i++) {
    const a=i*Math.PI*2/5;
    const shard = new T.Mesh(new T.OctahedronGeometry(.25), metal);
    shard.scale.set(.44,2.8,.44);
    shard.position.set(Math.cos(a)*1.27,.21+.32*Math.sin(a*3),Math.sin(a)*1.27);
    shard.rotation.z=-.33*Math.cos(a);
    crown.add(shard);
  }
  return crown;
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
  // r188 adds specular fill from the hemisphere light. Keep the authored metal and floor contrast.
  const reflectsFill = parseInt(T.REVISION, 10) >= 188;
  if (reflectsFill) scene.environmentIntensity = .90;
  for (const [x, y, z, color, strength] of [[-4, 8, 4, 0xc9deff, 1.07], [3, 4, -6, 0x9cceff, 3.1], [3.4, 2.7, 6, 0xffc38b, .39]]) {
    const light = new T.DirectionalLight(color, strength);
    light.position.set(x, y, z); scene.add(light);
  }
  scene.add(new T.HemisphereLight(0x9fbae0, 0x635857, reflectsFill ? .29 : .58));
  return environment;
}

export function mountWeaponUltimate(T, host, { autoFrame = true, initialQuality = 'adaptive' } = {}) {
  const abort = new AbortController();
  const listen = (target, event, handler) => target.addEventListener(event, handler, { signal: abort.signal });
  const deck = document.createElement('section');
  deck.className = 'ultimate';
  deck.innerHTML = `<div class="ultimate-stage" aria-label="Interactive warhammer view">
    <header><p>Stormforged warhammer</p><h1></h1><p class="ultimate-note"></p><p class="ultimate-ready" role="status"></p></header>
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
  const readiness = deck.querySelector('.ultimate-ready');
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  reduce.checked = motion.matches;
  quality.value = initialQuality;
  const renderer = new T.WebGLRenderer({ antialias: true });
  renderer.toneMapping = T.ACESFilmicToneMapping;
  renderer.toneMappingExposure = .94;
  renderer.domElement.setAttribute('aria-label', 'Drag to orbit the procedural warhammer');
  stage.prepend(renderer.domElement);
  host.append(deck);

  const scene = new T.Scene(), effects = new T.Group(), shown = new T.Group(), world = new T.Group();
  const camera = new T.PerspectiveCamera(37, 1, .08, 86);
  scene.background = new T.Color(0x080d18);
  scene.fog = new T.FogExp2(0x101a2a, .034);
  shown.add(effects); // holds the effects of one tier at a time, so their lamps are never counted twice
  scene.add(world, shown);
  const sky = buildStormSky(T, scene);
  buildArena(T, world);
  const environment = lighting(T, renderer, scene);
  const { hammer, rune, plate } = buildHammer(T, world);
  const { bird, wings } = buildSpirit(T, scene);
  const souls = buildSouls(T, scene), crown = buildStormCrown(T, scene);
  const engraving = new T.Object3D(), sampler = createPoseSampler(T);
  const windGround = new T.Object3D(), whirlGround = new T.Object3D();
  windGround.position.set(-.66, .024, -1.69);
  whirlGround.position.set(-.27, .024, -.32);
  const galeLamp = new T.PointLight(0xb2f6d6,0,7,2);
  galeLamp.visible = false;
  const dustSockets = {};
  for (const [id,x,z] of [['gale-dust-1',-.36,.33],['gale-dust-2',.63,.49],['gale-dust-3',-.23,.89]]) {
    const socket = new T.Object3D();
    socket.position.set(x,.024,z); scene.add(socket); dustSockets[id] = socket;
  }
  scene.add(windGround, whirlGround, galeLamp);
  engraving.position.set(0, 0, .24); hammer.add(engraving);
  // The energy layout runs up +Y along a handle; this handle hangs down -Y.
  const haft = new T.Object3D();
  haft.rotation.z = Math.PI; hammer.add(haft);
  scene.add(...sampler.mounts);
  const corner = new T.Vector3(), inner = new T.Vector3(), coldRune = rune.emissive.clone(), hotRune = new T.Color(0xff5006), hotPlate = new T.Color(0xff8a1c);
  const az0 = .32, el0 = .24;
  let azimuth = az0, elevation = el0, distance = HOME_DISTANCE, preset = '', skill, standIn, standIns = [], warming = 0, ready = false, audioContext, muted = false, raf, fan;
  let disposed = false, needsDraw = true, audioReady = false, width = 0, height = 0, last = 0, drag;
  const now = () => performance.now() * .001;
  function pose(t) {
    if (preset === 'gale-dance') {
      fan.pose(t);
      const narrow = width < 580;
      const funnel = ease(1.43,1.81,t)*(1-ease(2.20,2.67,t));
      const load = ease(2.57,2.90,t)*(1-ease(2.96,3.16,t));
      const sweep = ease(2.97,3.18,t)*(1-ease(3.44,4.22,t));
      const cut = ease(.24,.43,t)*(1-ease(1.39,1.63,t));
      const r = distance*((narrow ? .91 : .77) + (narrow ? .115 : .07)*cut + .14*funnel + .10*sweep - .086*load);
      const x = -.17 + .22*sweep, y = 1.73 + .16*cut + .87*funnel + (narrow ? -.18 : .30)*sweep - .27*load, z = -.36 + .55*sweep;
      const e = elevation + .087*sweep - .048*funnel;
      const ce = Math.cos(e), ca = Math.cos(azimuth), sa = Math.sin(azimuth);
      camera.position.set(x+sa*ce*r,y+Math.sin(e)*r,z+ca*ce*r);
      camera.lookAt(x,y,z);
      const flare = t < 2.95 ? 0 : Math.exp(-6.6*(t-2.95));
      let spark = 0;
      for (const hit of GALE_CUTS) if (t >= hit) spark += Math.exp(-9.2*(t-hit));
      galeLamp.position.set(fan.root.position.x-.33,fan.root.position.y+.48,fan.root.position.z+.78);
      galeLamp.intensity = 2.2+6*spark+8*funnel+9*load+21*flare;
      sky.clock.value = t;
      sky.tint.value.set('#69c8b4');
      sky.glow.value = .055+.13*funnel+.13*load+.46*flare;
      return;
    }
    sampler.pose(preset, t, hammer.position, hammer.quaternion);
    sampler.placeMounts(preset, t);
    const hit = SHOTS[preset][2];
    const charge = t < hit ? Math.sin(Math.PI * clamp((t + .05) / (hit + .08), 0, 1)) : Math.exp(-(t - hit) * 5.2);
    rune.emissiveIntensity = .14 + charge * (preset === 'thunder-judgment' ? .79 : .38);
    const phase = clamp((t - 1.24) / 1.7, 0, 1);
    rune.emissive.copy(coldRune);
    plate.emissive.setScalar(0);
    if (preset === 'phoenix-rebirth') {
      const lift = 1-(1-phase)**2.2;
      bird.position.set(-.50-.12*phase, 2.55+1.72*lift, -1.75-.55*lift);
      bird.scale.setScalar(1.18);
      bird.rotation.set(.16-.20*phase,.20+.10*phase,-.07+.12*phase);
      const flap=.31*Math.sin(phase*13.2-1.2)+.10;
      wings[0].rotation.set(.12*flap,-.38*flap,-flap);
      wings[1].rotation.set(.12*flap,.38*flap,flap);
      // The fire stays in the metal after the bird has gone.
      const soak = smooth(clamp((t-.42)/.85,0,1)), cool = 1-.35*smooth(clamp((t-1.6)/2.8,0,1));
      rune.emissive.lerp(hotRune, soak);
      rune.emissiveIntensity = mix(.14, 2.3*cool*(1+.10*Math.sin(t*9.7)*Math.sin(t*4.1)), soak);
      plate.emissive.copy(hotPlate).multiplyScalar(.022*cool*soak);
    } else if (preset === 'soul-reaper') {
      const raise = clamp((t-1.84)/1.5,0,1);
      souls.position.set(-.32,.10+raise*1.72,-.52);
      souls.rotation.y=raise*.65;
    } else if (preset === 'thunder-judgment') {
      const swell = smooth(clamp((t-3)/1.3,0,1));
      crown.position.set(-1.24,2.22+2.18*swell,-1.05);
      crown.rotation.set(.12,1.85*swell,-.29+.48*swell);
    }
    const narrow = width < 580;
    const age = t - hit;
    const push = smooth(clamp((age+.78)/.74, 0, 1)) * (1-smooth(clamp((age-.13)/1.16, 0, 1)));
    const tension = reduce.checked ? .58 : 1;
    const phoenix = preset === 'phoenix-rebirth';
    const flight = phoenix ? smooth(clamp((t-1.02)/.52,0,1))*(1-smooth(clamp((t-3.45)/.95,0,1))) : 0;
    const scale = narrow ? 1.16 - (phoenix ? .09 : .15)*push*tension : 1 - (phoenix ? .16 : .28)*push*tension;
    const sweep = preset === 'soul-reaper' ? smooth(clamp((t-1.28)/.30,0,1))*(1-smooth(clamp((t-2.15)/1.1,0,1))) : 0;
    let r = distance * scale;
    const followDown = smooth(clamp((age+.10)/.14, 0, 1)) * (1-smooth(clamp((age-.45)/1.05, 0, 1)));
    const low = preset === 'thunder-judgment' || preset === 'frost-shatter' || preset === 'solar-eruption';
    const y = (narrow ? 2.2 : 2.34) - followDown*(low ? .69 : .25)
      + (phoenix ? 1.02*flight : 0) + .34*sweep;
    const steerGrip = narrow && (preset === 'soul-reaper' || preset === 'void-collapse') ? .47 : 0;
    // A wide swing must not drag the view after the head.
    const x = .04 + (preset === 'soul-reaper' ? .30 : hammer.position.x*.27) + steerGrip;
    const sa = Math.sin(azimuth), ca = Math.cos(azimuth), se = Math.sin(elevation), ce = Math.cos(elevation);
    const halfY = .89*Math.tan(camera.fov*Math.PI/360), halfX = halfY*camera.aspect;
    const reach = () => {
      const dx=corner.x-x, dy=corner.y-y, dz=corner.z+.06;
      const along=sa*dx+ca*dz, depth=ce*along+se*dy;
      return depth+Math.max(Math.abs(ca*dx-sa*dz)/halfX,Math.abs(ce*dy-se*along)/halfY);
    };
    for (const [xs, ys, zs] of WEAPON_BOXES) for (const i of xs) for (const j of ys) for (const k of zs) {
      corner.set(i,j,k).applyQuaternion(hammer.quaternion).add(hammer.position);
      r=Math.max(r, reach());
    }
    // The third arc is the widest shape of its action; keep all of its bright edge in view.
    if (sweep > 0) {
      let wide = r;
      for (let i=0; i<=6; i++) {
        sampler.blade(preset, mix(1.55,1.76,i/6), inner, corner);
        wide=Math.max(wide, reach());
      }
      r = mix(r, wide, sweep);
    }
    // A narrow view also makes room for the hole beside the hammer.
    if (preset === 'void-collapse') {
      const room = smooth(clamp((t-.05)/.5,0,1))*(1-smooth(clamp((t-1.05)/.6,0,1)));
      let wide = r;
      for (const dy of [1.2, 2.9]) {
        corner.copy(sampler.well.position); corner.x -= 1.85; corner.y += dy;
        wide=Math.max(wide, reach());
      }
      r = mix(r, wide, room);
    }
    // Pull back for the whole wingspan; a fixed envelope keeps the wing beat out of the camera.
    if (flight > 0) {
      let wide = r;
      for (const point of BIRD_ENVELOPE) {
        corner.set(...point).multiplyScalar(bird.scale.x).add(bird.position);
        wide=Math.max(wide, reach());
      }
      r = mix(r, wide, flight);
    }
    camera.position.set(x + sa*ce*r, y + se*r, -.06 + ca*ce*r);
    camera.lookAt(x, y, -.06);
    sky.clock.value = t;
    sky.tint.value.set(preset === 'phoenix-rebirth' || preset === 'solar-eruption' ? '#ff793a' :
      preset === 'soul-reaper' || preset === 'void-collapse' ? '#9562ff' : '#6798ff');
    sky.glow.value = age < 0 ? .09*charge : .79*Math.exp(-age*3.2);
  }
  const anchors = { ...sampler.anchors(hammer), engraving, 'draw-in': haft, 'finisher-contact': haft, 'brittle-edge': haft, samplePose: pose,
    sampleBlade: (t, base, tip) => sampler.blade(preset, t, base, tip) };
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
  // Once the player has been at rest for a moment, builds the shaders of its preset in the background and
  // draws each cue into one pixel, a cue per task. Any command goes ahead; the work then waits for the next
  // rest, and every task puts the resting frame back before the browser can show anything else.
  // Stand-ins do the drawing: the skill on screen is never stopped, moved or drawn at another time. Adaptive
  // quality can drop a tier during play, so that tier gets a stand-in too. They stay, to hold the shaders.
  async function warm() {
    const run = ++warming; // a later run, or a lost context, ends this one at its next step
    const say = text => { if (readiness.textContent !== text) readiness.textContent = text; };
    const lost = () => renderer.getContext().isContextLost();
    ready = false;
    for (const old of standIns.splice(0)) old.dispose();
    say(lost() ? LOST : PREPARING);
    const rest = async (ms = 0) => {
      for (;; ms = 250) {
        await new Promise(done => setTimeout(done, ms));
        if (disposed || run !== warming || lost()) return false;
        const playing = skill.stats().state === 'playing';
        say(playing ? WAITING : PREPARING);
        if (!playing && now() - transportTime > .2) return true;
      }
    };
    const staged = (group, work) => {
      shown.clear(); shown.add(group);
      try { work(); } finally { shown.clear(); shown.add(effects); }
    };
    if (!await rest()) return;
    for (const tier of new Set([skill.stats().quality, ...(quality.value === 'adaptive' ? ['mobile'] : [])])) {
      const group = new T.Group(), actor = standIn(group, tier);
      standIns.push(actor);
      group.traverse(part => { part.frustumCulled = false; }); // the resting camera may look elsewhere
      staged(group, () => renderer.compile(scene, camera));
      do { if (!await rest(16)) return; } while (!renderer.info.programs.every(program => program.isReady()));
      for (const { at, vfx } of PRESETS[preset].cues) {
        const longest = Math.max(...Object.values(vfx).map(({ duration = 0 }) => duration));
        actor.seek(Math.min(at + .3*longest, actor.duration), transportTime);
        staged(group, () => {
          renderer.setScissorTest(true); renderer.setScissor(0, 0, 1, 1);
          renderer.render(scene, camera);
          renderer.setScissorTest(false);
        });
        actor.stop();
        renderer.render(scene, camera);
        if (!await rest()) return;
      }
    }
    ready = true;
    say('Effects ready');
  }
  function configure(next, preserve = false) {
    const previous = preserve ? skill?.stats() : null;
    skill?.dispose();
    preset = next;
    const gale = preset === 'gale-dance';
    if (gale) fan ??= buildFan(T, world);
    hammer.visible = !gale;
    if (fan) fan.root.visible = gale;
    galeLamp.visible = gale;
    const activeAnchors = gale ? { ground: windGround, 'gale-whirl': whirlGround, ...dustSockets, samplePose: pose,
      sampleWind: fan.launch, sampleBlade: fan.blade } : anchors;
    const spiritModel = preset === 'thunder-judgment' ? crown : preset === 'soul-reaper' ? souls : bird;
    const cast = { weapon: gale ? fan.root : hammer, preset, reducedMotion: reduce.checked, seed: 76 };
    // A stand-in only reads the anchors: it gets no pose to set, no camera to kick, no sound, and a spirit of its own.
    const spiritCopy = spiritModel.clone();
    standIn = (parent, quality) => createWeaponSkill(T, { ...cast, parent: parent.add(spiritCopy), spiritModel: spiritCopy,
      anchors: { ...activeAnchors, samplePose: undefined }, quality });
    skill = createWeaponSkill(T, { ...cast, parent: effects, anchors: activeAnchors, camera, spiritModel, quality: quality.value,
      qualityHint: width < 580 ? 'mobile' : 'desktop', audio: audioContext && { context: audioContext, spatial: false } });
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
    deck.querySelector('header > p:first-child').textContent = gale ? 'Nine-rib folding fan' : 'Stormforged warhammer';
    stage.setAttribute('aria-label', gale ? 'Interactive folding fan view' : 'Interactive warhammer view');
    renderer.domElement.setAttribute('aria-label', gale ? 'Drag to orbit the procedural folding fan' : 'Drag to orbit the procedural warhammer');
    deck.querySelector('.ultimate-note').textContent = note;
    for (const button of presetButtons.children) button.setAttribute('aria-pressed', String(button.dataset.preset === preset));
    present();
    void warm();
  }
  // A command alone leaves the camera kick off; advancing by no time puts it in the picture.
  function present() {
    skill.advance(transportTime);
    return render();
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
    skill.seek(skill.stats().position, stamp()); present();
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
  listen(play, 'click', () => { skill.play(stamp()); present(); });
  listen(pause, 'click', () => { skill.pause(stamp()); present(); });
  listen(replay, 'click', () => { skill.stop(); skill.play(stamp()); present(); });
  listen(seek, 'input', () => { skill.seek(Number(seek.value), stamp()); present(); });
  listen(quality, 'change', () => configure(preset, true));
  listen(reduce, 'change', () => configure(preset, true));
  listen(motion, 'change', () => { reduce.checked = motion.matches; configure(preset, true); });
  function showSound(on) {
    mute.disabled = !on; enableSound.disabled = on; enableSound.textContent = on ? 'Sound enabled' : 'Enable sound';
  }
  listen(enableSound, 'click', async () => {
    try {
      if (!audioContext) {
        const Audio = globalThis.AudioContext ?? globalThis.webkitAudioContext;
        if (!Audio) throw new Error('Web Audio unavailable');
        audioContext = new Audio();
        listen(audioContext, 'statechange', () => {
          // After an interruption the skill resumes by itself; the button follows it.
          if (audioReady) showSound(audioContext.state === 'running');
        });
        configure(preset, true);
      }
      if (!await skill.unlockSound() || disposed) return;
      audioReady = true;
      await skill.prepareSound(); // announce sound once the first Play cannot stall on synthesis
      if (disposed) return;
      showSound(audioContext.state === 'running'); status.hidden = true;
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
  // A lost context takes every shader with it. warm() waits for its return, then starts from the first cue.
  listen(canvas, 'webglcontextlost', () => { void warm(); });
  listen(canvas, 'webglcontextrestored', () => { renderer.render(scene, camera); void warm(); });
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
    get weapon() { return preset === 'gale-dance' ? fan.root : hammer; },
    get preset() { return preset; },
    get ready() { return ready; }, // every shader of this preset has been built and drawn once
    get duration() { return skill.duration; },
    get timeOnHost() { return skill.hostTime(skill.stats().position); },
    setPreset(name) { if (!Object.hasOwn(PRESETS, name)) throw new RangeError(`Unknown preset: ${name}`); configure(name); },
    seek(t) { skill.seek(t, stamp()); return present(); },
    stats() { return skill.stats(); },
    dispose() {
      if (disposed) return;
      disposed = true; cancelAnimationFrame(raf); abort.abort(); resized.disconnect(); skill.dispose();
      for (const actor of standIns) actor.dispose();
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
