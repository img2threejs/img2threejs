import { activeUses, createRandom, qualityOf, restLight, worldScale } from './core.mjs';

export const META = {
  id: 'fire',
  params: {
    duration: { type: 'number', min: 0.15, max: 12, default: 2 },
    height: { type: 'number', min: 0.1, max: 24, default: 3.2 },
    radius: { type: 'number', min: 0.05, max: 12, default: 1.04 },
    intensity: { type: 'number', min: 0.1, max: 3, default: 1 },
    turbulence: { type: 'number', min: 0, max: 2.5, default: 1 },
    embers: { type: 'boolean', default: true },
    mode: { type: 'enum', values: ['plume', 'burst'], default: 'plume' },
    clearance: { type: 'number', min: 0, max: 12, default: 0 },
    light: { type: 'number', min: 0, max: 200, default: 0 },
  },
};

// [depth slices, embers per slot, slots, additional noise octave]
const tiers = { mobile: [4, 34, 2, 0], desktop: [7, 96, 3, 1], cinematic: [11, 210, 4, 1] };
const vertex = `
  varying vec3 sampleP;
  void main() {
    sampleP = position;
    vec4 origin = modelViewMatrix * vec4(0.,0.,0.,1.);
    vec3 y = modelViewMatrix[1].xyz;
    vec3 view = isOrthographic ? vec3(0.,0.,1.) : -normalize(origin.xyz);
    vec3 right = cross(normalize(y),view);
    if (dot(right,right)<1e-8) right = vec3(1.,0.,0.);
    right = normalize(right);
    vec3 depth = normalize(cross(right,y));
    float scale = length(modelViewMatrix[0].xyz);
    origin.xyz += right * position.x * scale + y * position.y + depth * position.z * scale;
    gl_Position = projectionMatrix * origin;
  }`;
const fragment = `
  uniform float elapsed, phase, key, gain, turbulence, burst, clearance;
  varying vec3 sampleP;
  float hash(vec3 p) {
    p = fract(p*.1031);
    p += dot(p,p.yzx+33.33);
    return fract((p.x+p.y)*p.z);
  }
  float noise(vec3 p) {
    vec3 i=floor(p), f=fract(p); f=f*f*(3.-2.*f);
    return mix(mix(mix(hash(i),hash(i+vec3(1,0,0)),f.x),mix(hash(i+vec3(0,1,0)),hash(i+vec3(1,1,0)),f.x),f.y),
      mix(mix(hash(i+vec3(0,0,1)),hash(i+vec3(1,0,1)),f.x),mix(hash(i+vec3(0,1,1)),hash(i+vec3(1,1,1)),f.x),f.y),f.z);
  }
  // Artist-fit black-body ramp in linear light, from dull red to near-white.
  vec3 thermal(float heat) {
    vec3 color=mix(vec3(.037,.0016,.00045),vec3(.96,.043,.003),smoothstep(.09,.54,heat));
    color=mix(color,vec3(1.,.37,.041),smoothstep(.49,.82,heat));
    return mix(color,vec3(1.,.93,.70),smoothstep(.78,1.03,heat));
  }
  float fbm(vec3 p) {
    #if DETAIL == 1
    float n=.56*noise(p)+.29*noise(p*2.13+7.1)+.15*noise(p*4.41-3.7);
    #else
    // Two octaves set further apart keep small tears on the cheap tier.
    float n=.55*noise(p*1.12)+.45*noise(p*3.05+7.1);
    #endif
    return n;
  }
  // One explosion: every slice shares a base and tears into its own set of long and short tongues.
  void explode(vec3 p) {
    float rush=smoothstep(0.,.17,phase), cool=smoothstep(.10,.62,phase), flow=2.4*elapsed;
    // Hot gas curls upward as it slows, so tips lift away from the floor.
    float span=length(p.xz);
    vec3 q=vec3(p.x,p.y*.94+.03-(.04+.13*cool)*span*span,p.z*.92);
    vec3 swirl=vec3(fbm(q*2.5+vec3(key,-flow*.5,0.)),fbm(q.zxy*2.7+vec3(0.,key,-flow*.4)),noise(q.yzx*2.6+key))-.5;
    q+=swirl*turbulence*(.10+.46*length(q))*(DETAIL == 1 ? 1. : .55);
    // Distance from the blast point, not height, sets age and heat: near and far slices are tips of the same burst.
    float r=length(q);
    vec3 d=q/max(r,.001);
    float broad=smoothstep(.22,.80,noise(d*2.6+key)), fine=noise(d*5.7+key*1.7), thin=noise(d*13.+key*.6);
    float tongue=.21+.50*broad+.74*fine*fine+.26*thin;
    float reach=mix(.62,1.40,rush)*tongue*(.84+.16*abs(d.x));
    float s=r/max(.04,reach);
    // Detail is stretched along the blast and streams outward.
    float tear=fbm(d*(2.4+3.2*r)+vec3(r*2.2-flow,key,-r*1.7));
    float grain=fbm(q*vec3(6.4,7.6,6.)-d*flow*1.6+key);
    float erode=(.50*tear+.50*grain-.5)*turbulence;
    float field=1.15-s+erode*(.86+2.35*s);
    float cut=.10+.76*cool+.14*s;
    float density=smoothstep(cut,cut+.36,field);
    float veil=smoothstep(cut-.42,cut+.12,field)*(1.-.75*density);
    float side=smoothstep(clearance*.55,clearance*1.05+.05,abs(p.x));
    // Slices beside the weapon clear it completely; those in front may still lick its foot.
    float lick=.16*smoothstep(.15,.45,p.z);
    float guard=1.-smoothstep(-.42,-.05,p.z)*step(.001,clearance)*(1.-side)*smoothstep(lick*.4,.05+lick*1.5,p.y);
    float foot=mix(.07,.30,smoothstep(-.25,.45,p.z))*(.15+1.9*grain*tear*1.6);
    float edge=(1.-smoothstep(1.12,1.52,abs(p.x)))*(1.-smoothstep(.48+.34*grain,.99,p.y))
      *(1.-smoothstep(.80,1.18,-p.z))*(1.-smoothstep(.42,.92,p.z))*smoothstep(-.01,foot,p.y)*guard;
    float heat=(1.64+.34*(1.-rush))*exp(-s*1.42)+(1.75-.75*min(s,1.))*(grain-.5)+.85*(tear-.5)+.12*density-.15-.16*s;
    heat=clamp(heat*(1.-.66*cool)-.14*cool,0.,1.02);
    vec3 smoke=mix(vec3(.018,.014,.015),vec3(.080,.050,.038),grain);
    vec3 color=mix(smoke,thermal(heat),smoothstep(.14,.42,heat));
    float alpha=density*(.44+.60*heat)+.42*veil*(.35+.65*smoothstep(.2,.8,s));
    gl_FragColor=vec4(color,clamp(gain*edge*alpha,0.,.91));
  }
  void main() {
    vec3 p=sampleP;
    if (burst > .5) {
      explode(p);
      #include <colorspace_fragment>
      return;
    }
    float y=p.y;
    float up=1.3*elapsed;
    float drift=sin(y*7.4-up*3. + key)*(.08+.16*y)*turbulence;
    vec3 q=vec3((p.x-drift)*3.9,y*4.3-up*2.8,p.z*3.8)+vec3(key,.31*key,.4*key);
    float fold=noise(q*.53);
    float n=.64*noise(q+vec3(2.6,0.,-2.1)*fold*turbulence)+.36*noise(q*2.1+4.);
    #if DETAIL == 1
    n=.86*n+.14*noise(q*4.07-7.);
    #endif
    vec2 center=vec2(p.x-drift,p.z*.91);
    float radial=length(center), a=atan(center.y,center.x);
    float reach=.24+.49*min(1.,y*4.)-.41*y;
    float wrap=clearance*(.91-.58*smoothstep(.36,.95,y));
    float plume=1.-abs(radial-wrap)/max(.16,reach*(1.-min(.65,clearance*.77)));
    float filaments=noise(vec3(q.x*3.2+.56*fold,q.y*.60,q.z*2.3));
    float field=plume+(n-.41)*turbulence*1.53
      +(filaments-.5)*turbulence*(.15+.61*y);
    float base=smoothstep(.008,.24+.13*fold,y);
    float caps=(1.-smoothstep(.61,.995,y))*(1.-smoothstep(.98,1.55,abs(p.x)))
      *(1.-smoothstep(.76,1.18,abs(p.z)))*base;
    // Feather the socket envelope before the opaque model can cut the cards.
    float keep=1.-(1.-smoothstep(clearance*.74,clearance+.16,length(p.xz)))
      *(1.-smoothstep(.43,.83,y))*step(.001,clearance);
    float density=smoothstep(.09,.68,field)*caps*keep;
    float soot=smoothstep(-.26,.28,field)*(1.-smoothstep(.27,.59,field))*caps*keep;
    float knot=smoothstep(.38,.81,.54*filaments+.46*n);
    float heat=clamp((.17 + .55*density + .38*knot + .12*max(0.,field) - .51*y)
      * (1.-.68*smoothstep(.24,.79,phase)),0.,1.04);
    vec3 smoke=mix(vec3(.038,.029,.032),vec3(.085,.047,.032),n);
    vec3 color=mix(smoke,thermal(heat),smoothstep(.17,.50,heat)*smoothstep(.06,.43,density));
    gl_FragColor=vec4(color,clamp(gain*(density*(.52+.67*heat)+.19*soot),0.,.91));
    #include <colorspace_fragment>
  }`;
const emberVertex = `
  uniform float pixelRatio;
  attribute float heat;
  varying float ember;
  varying vec2 direction;
  void main() {
    vec4 p=modelViewMatrix*vec4(position,1.);
    ember=heat;
    direction=(mat3(modelViewMatrix)*vec3(position.x,.6,position.z)).xy;
    gl_PointSize=pixelRatio*clamp((20. + heat*34.) / max(1.,-p.z/length(modelViewMatrix[0].xyz)),1.15,9.);
    gl_Position=projectionMatrix*p;
  }`;
const emberFragment = `
  varying float ember;
  varying vec2 direction;
  void main() {
    vec2 axis=normalize(direction+vec2(.0001)), p=vec2(gl_PointCoord.x-.5,.5-gl_PointCoord.y);
    vec2 q=vec2(dot(p,axis)*2.,dot(p,vec2(-axis.y,axis.x))*4.);
    float d=dot(q,q);
    float edge=1.-smoothstep(.03,1.,d);
    vec3 c=mix(vec3(.95,.085,.006),vec3(1.,.72,.31),clamp(ember*(1.2-d*.45),0.,1.));
    gl_FragColor=vec4(c,min(1.,1.23*ember)*edge);
    #include <colorspace_fragment>
  }`;
const smooth = (a, b, x) => {
  const t = Math.max(0, Math.min(1, (x-a)/(b-a)));
  return t*t*(3-2*t);
};
// Strength over a fire's life, without its breathing, and the share of that life it takes to catch.
const burnAt = (mode, t) => mode==='burst' ? smooth(0,.026,t)*(1-smooth(.17,.69,t)) : smooth(0,.15,t)*(1-smooth(.4,1,t));
const catches = { burst: .026, plume: .15 };
const breatheAt = (age, key) => 0.91 + 0.09*Math.sin(age*16 + key);
const riseAt = (mode, t) => mode==='burst' ? .49+.51*smooth(0,.15,t) : .29+.71*smooth(0,.29,t);
// To light a fire elsewhere, a lamp fades out, rests dark for longer than a frame, moves and fades in. In seconds.
// Between fires on one anchor it stays lit and crosses from the old light to the new one instead.
const FADE = .24, REST = .04;

export function createFire(THREE, parent, { quality = 'desktop', seed = 1, maxActive, cues, maxLights } = {}) {
  const limits = qualityOf(quality);
  const [layers, emberCapacity, capacity, detail] = tiers[quality];
  if (maxActive !== undefined && (!Number.isInteger(maxActive) || maxActive < 1)) throw new RangeError('maxActive must be a positive integer');
  const count = Math.min(maxActive ?? 2, capacity);
  const n = Math.min(emberCapacity, Math.floor(limits.particles / count));
  const geometry = new THREE.BufferGeometry();
  const cards = new Float32Array(layers * 18);
  for (let i = 0; i < layers; i++) {
    const z = -1.18 + 2.36 * (i+0.5) / layers;
    // Far-to-near slices in view space; straight alpha accumulates naturally.
    cards.set([-1.55,0,z, 1.55,0,z, 1.55,1,z, -1.55,0,z, 1.55,1,z, -1.55,1,z], i*18);
  }
  geometry.setAttribute('position', new THREE.BufferAttribute(cards, 3));
  const emberMaterial = new THREE.ShaderMaterial({ vertexShader: emberVertex, fragmentShader: emberFragment,
    uniforms: { pixelRatio: { value: 1 } },
    transparent: true, depthWrite: false, blending: THREE.AdditiveBlending, toneMapped: false });
  const pool = Array.from({ length: count }, () => {
    const root = new THREE.Group();
    const uniforms = { phase: { value: 0 }, elapsed: { value: 0 }, key: { value: 0 }, gain: { value: 0 },
      turbulence: { value: 0 }, burst: { value: 0 }, clearance: { value: 0 } };
    const flameMaterial = new THREE.ShaderMaterial({ vertexShader: vertex, fragmentShader: fragment,
      defines: { DETAIL: detail }, uniforms, transparent: true, depthWrite: false, toneMapped: false,
      side: THREE.DoubleSide, forceSinglePass: true });
    const flame = new THREE.Mesh(geometry, flameMaterial);
    flame.frustumCulled = false;
    const embers = new THREE.BufferGeometry();
    embers.setAttribute('position', new THREE.BufferAttribute(new Float32Array(n * 3), 3).setUsage(THREE.DynamicDrawUsage));
    embers.setAttribute('heat', new THREE.BufferAttribute(new Float32Array(n), 1).setUsage(THREE.DynamicDrawUsage));
    embers.setDrawRange(0, 0);
    const sparks = new THREE.Points(embers, emberMaterial);
    sparks.frustumCulled = false; sparks.renderOrder = 1;
    sparks.onBeforeRender = renderer => { emberMaterial.uniforms.pixelRatio.value = renderer.getPixelRatio(); };
    root.add(flame, sparks); parent.add(root);
    root.visible = false;
    return { root, flame, sparks };
  });
  // Lamps join the scene once, as soon as a timeline that uses firelight is known, and only then.
  const lamps = [], home = new THREE.Vector3();
  const burns = cue => cue.vfx?.fire?.light > 0;
  let decided = false;
  function addLamps(cues, wanted) {
    if (decided || !cues?.some(burns)) return;
    decided = true;
    while (lamps.length < Math.min(wanted, maxLights ?? limits.lights)) {
      const lamp = new THREE.PointLight(0xff984a, 0, 0, 2);
      lamps.push(lamp); parent.add(lamp);
    }
  }
  // A timeline given up front needs only as many lamps as it ever burns at once.
  function together(cues) {
    const lit = cues.filter(burns), end = ({ at, vfx }) => at + (vfx.fire.duration ?? META.params.duration.default);
    return Math.max(...lit.map(({ at }) => lit.filter(other => other.at <= at && at < end(other)).length));
  }
  if (cues) addLamps(cues, Math.min(count, together(cues)));
  // One random stream per cue: the first number is its flame's key, the rest its embers.
  function keyOf(index) {
    const random = createRandom(seed ^ Math.imul(index+1,0x9e3779b1));
    return { key: random()*53, random };
  }
  // Who has which lamp, and when. Read from the timeline alone, so play, seek and replay agree on every moment.
  let planned, turns = [];
  function plan(cues) {
    planned = cues; turns = [];
    const { duration: life, radius: wide, height: tall } = META.params;
    const fires = cues.flatMap(({ at, anchor, vfx }, index) => {
      if (!vfx?.fire) return [];
      const { duration = life.default, radius = wide.default, height = tall.default, mode = 'plume', light = 0 } = vfx.fire;
      return [{ index, at, anchor, duration, radius, height, mode, light, key: keyOf(index).key,
        end: at+duration, out: at+duration*(mode==='burst' ? .69 : 1), strength: time => light*burnAt(mode, (time-at)/duration) }];
    });
    const times = [...new Set(fires.flatMap(({ at, out, end }) => [at, out, end]))].sort((a, b) => a - b);
    const latest = lamps.map(() => ({ to: -1 })); // each lamp's latest turn, endless while it still has its fire
    times.forEach((from, i) => {
      const holds = fire => latest.some(turn => turn.fire === fire && turn.to === Infinity);
      // Mean light until any fire next starts or ends. A fire keeps its lamp unless another is clearly brighter.
      const worth = fire => (holds(fire) ? 1.25 : 1) *
        [.1, .3, .5, .7, .9].reduce((sum, u) => sum + fire.strength(from + u*(times[i+1]-from)), 0);
      const shown = fires.filter(({ at, end }) => at <= from && from < end).slice(-count);
      const lit = shown.filter(({ light, out }) => light > 0 && from < out).map(fire => [fire, worth(fire)])
        .sort((a, b) => b[1] - a[1]).slice(0, lamps.length).map(([fire]) => fire);
      for (const turn of latest) if (turn.to === Infinity && !lit.includes(turn.fire)) turn.to = from;
      // The lamp of a fire that stops here goes to the next one on its anchor first, the others to the longest dark.
      for (const inherit of [true, false]) for (const fire of lit) {
        if (holds(fire)) continue;
        const before = latest.find(turn => turn.to === from && turn.fire.anchor === fire.anchor);
        if (inherit && !before) continue;
        const last = before ?? latest.reduce((best, turn) => turn.to < best.to ? turn : best), lamp = latest.indexOf(last);
        if (before) before.inherited = true;
        else if (from - last.to < REST && last.fire.anchor !== fire.anchor) last.yields = true;
        turns.push(latest[lamp] = { fire, lamp, from, to: Infinity, before });
      }
    });
    // Each turn's light goes from `fade` to `dark`. A fire that burns out with its lamp needs neither.
    for (const { fire, from, to, before, inherited } of turns) {
      if (!before) continue;
      const crossed = from + (from > fire.at ? FADE : Math.max(FADE, catches[fire.mode]*fire.duration));
      before.dark = inherited ? crossed : Math.min(crossed, to);
      before.fade = Math.min(from, before.dark-FADE);
    }
    for (const turn of turns) if (!turn.inherited && (turn.yields || turn.to < turn.fire.out)) {
      turn.dark = turn.to-REST; turn.fade = turn.dark-FADE;
    }
  }
  const left = ({ fade, dark }, position) => dark === undefined ? 1 : 1 - smooth(fade, dark, position);
  // What a turn shines with: [power, x, y, z, reach], from its own fire and what is left of the one it took over from.
  function glowOf({ fire, from, before }, position) {
    const { at, duration, radius, height, mode, light, key } = fire, age = position-at, t = age/duration;
    const own = [light * burnAt(mode,t) * breatheAt(age,key) * (from > at ? smooth(from, from+FADE, position) : 1),
      -radius*.38, .56+height*.13*riseAt(mode,t), radius*.29, Math.min(18, 5+2*radius)];
    if (!before || position >= before.dark) return own;
    const old = glowOf(before, position);
    // Never brighter than the brighter of the two, so a strong strike is itself from its first bright frame.
    const power = Math.min(own[0] + old[0]*left(before,position), Math.max(own[0], old[0]));
    const share = power > 0 ? (power-own[0])/power : 0;
    return own.map((value, i) => i ? value + (old[i]-value)*share : power);
  }
  let active = 0, particles = 0, particleDraws = 0, lights = 0, disposed = false;
  function hideFrom(i) {
    for (let j=i; j<active; j++) pool[j].root.visible = false;
    active = i;
  }
  function shine(position) {
    lights = 0;
    lamps.forEach((lamp, i) => {
      const line = turns.filter(turn => turn.lamp === i && position < turn.to), [turn] = line;
      if (!turn || position < turn.from) return restLight(lamp);
      const [glow, x, y, z, reach] = glowOf(turn, position);
      // Later turns count too: a short one may need the light to start fading before it begins.
      const power = line.reduce((sum, turn) => sum*left(turn,position), glow);
      if (power <= .16) return restLight(lamp);
      const unit = worldScale(parent);
      lamp.intensity = power*unit*unit;
      parent.worldToLocal(turn.fire.anchor.getWorldPosition(home));
      lamp.position.set(x, y, z).add(home);
      lamp.distance = unit*reach;
      lights++;
    });
  }
  function clear() { hideFrom(0); particles = particleDraws = 0; shine(); }
  function paintEmbers(sparks, p, t, random) {
    const g = sparks.geometry;
    const { position, heat } = g.attributes;
    let live = 0;
    if (p.embers) {
      const burst=p.mode==='burst';
      for (let j=0; j<n; j++) {
        const birth = random() ** 2.4 * (burst ? .115 : .60);
        const life = 0.10 + random() * 0.50;
        const angle = random() * Math.PI * 2;
        const spread = 0.12 + random() ** 2 * 2.6;
        const lift = 0.38 + random() * 1.50;
        const flicker = random() * 8;
        const u = (t-birth)/life;
        if (u <= 0 || u >= 1) continue;
        const drift = p.clearance + spread * (burst ? .37 + 3.05*u - .95*u*u : .17 + 1.17*u - .55*u*u) * p.radius;
        const rise = (0.032 + lift*(burst ? 1.64*u - .99*u*u : u - .24*u*u)) * p.height;
        const fade = Math.min(1,u*13) * (1-u)**1.32 * Math.min(1,(1-t)*8);
        position.setXYZ(live, Math.cos(angle)*drift + (Math.sin(u*7+flicker)-Math.sin(flicker))*u*p.radius*.12,
          rise, Math.sin(angle)*drift);
        heat.setX(live++, Math.min(1, fade*(0.49 + (flicker/8)*0.68) * p.intensity));
      }
    }
    if (live < g.drawRange.count) {
      position.array.fill(0,live*3,g.drawRange.count*3); heat.array.fill(0,live,g.drawRange.count);
    }
    if (live > 0) {
      for (const a of [position,heat]) { a.clearUpdateRanges(); a.addUpdateRange(0,live*a.itemSize); a.needsUpdate=true; }
      particles += live; particleDraws++;
    }
    g.setDrawRange(0,live); sparks.visible = live > 0;
  }
  return {
    get lamps() { return lamps.length; }, // lights in the scene until disposal, dark or not
    draw(cues, position) {
      if (disposed) return;
      addLamps(cues, count);
      if (cues !== planned) plan(cues);
      const uses = activeUses(META,cues,position,count);
      particles = particleDraws = 0;
      let visible = 0;
      for (const { age, cue, index, params: p } of uses) {
        if (age <= 0) continue;
        const { root, flame, sparks } = pool[visible++];
        const t = age / p.duration;
        const { key, random } = keyOf(index);
        const u = flame.material.uniforms;
        u.phase.value=t; u.elapsed.value=age; u.key.value=key; u.turbulence.value=p.turbulence;
        const burst=p.mode==='burst';
        const burn = burnAt(p.mode,t);
        const breathe = breatheAt(age,key);
        const width=p.radius*(burst ? .91+.93*smooth(0,.20,t) : .73+.48*burn);
        const rise=riseAt(p.mode,t);
        u.burst.value=Number(burst);
        u.clearance.value=p.clearance/width;
        u.gain.value = Math.min(.94, (4.7/layers) * p.intensity * burn * breathe);
        flame.scale.set(width,p.height*rise*(1-.43*smooth(.46,1,t)),width);
        parent.worldToLocal(cue.anchor.getWorldPosition(root.position));
        paintEmbers(sparks,p,t,random);
        root.visible=true;
      }
      hideFrom(visible);
      shine(position);
    },
    clear,
    dispose() {
      if (disposed) return;
      clear(); disposed = true;
      for (const { root, flame, sparks } of pool) {
        root.removeFromParent(); flame.material.dispose(); sparks.geometry.dispose();
      }
      for (const lamp of lamps) { lamp.removeFromParent(); lamp.dispose(); }
      geometry.dispose(); emberMaterial.dispose();
    },
    stats() { return { drawCalls: active+particleDraws, triangles: active*2*layers, particles, lights }; },
  };
}
