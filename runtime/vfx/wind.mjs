import { cachedParams, qualityOf, randomAt } from './core.mjs';

export const META = { id: 'wind', params: {
  look: { type: 'enum', values: ['blade', 'whirl', 'gust'], default: 'blade' },
  carried: { type: 'enum', values: ['petals', 'leaves'], default: 'petals' },
  duration: { type: 'number', min: .15, max: 5, default: 1.05 },
  radius: { type: 'number', min: .2, max: 6, default: 1.35 },
  height: { type: 'number', min: .12, max: 7, default: 2.65 },
  speed: { type: 'number', min: .2, max: 22, default: 6.8 },
  heading: { type: 'number', min: -360, max: 360, default: 0 },
  roll: { type: 'number', min: -180, max: 180, default: 0 },
  floor: { type: 'number', min: -20, max: 20, default: 0 },
  density: { type: 'number', min: 0, max: 1, default: .76 },
  size: { type: 'number', min: .2, max: 3, default: 1 },
  opacity: { type: 'number', min: 0, max: 1, default: .84 },
  body: { type: 'number', min: .2, max: 2, default: 1 },
  grit: { type: 'number', min: 0, max: 1, default: .72 },
  color: { type: 'color', default: '#a9f4ed' },
  carriedColor: { type: 'color', default: '#f5c1ae' },
  dustColor: { type: 'color', default: '#ad9685' },
} };

// Ribbons, samples per ribbon, sails of dust, fine streamers, petals, stone chips.
const TIERS = { mobile: [28, 20, 108, 560, 178, 21], desktop: [56, 28, 272, 3150, 510, 78], cinematic: [76, 36, 410, 5150, 760, 136] };
// Long strands of a full-density whirl. Each is stored twice: the far half is drawn before the near half.
const STRANDS = { mobile: 13, desktop: 16, cinematic: 16 };
// All winds together stay below this part of the tier, so they never push an older layer off the screen.
const SHARE = .45;
// Seconds in which crowded winds thin out before another starts, and fill in after it ends.
const EASE = .15;
// Half-length from which a carried piece is charged as debris, and the one drawn when there is no debris room.
const BIG = .104, SMALL = .103;
// The most rocks one destruction cue throws. They appear over its first moments, so wind leaves room from the start.
const ROCKS = { mobile: 24, desktop: 70, cinematic: 140 };
const KEEP = [3, 2, 0, 1]; // layers in the order in which crowded winds share out their pieces
const TAU = 2 * Math.PI, DEG = Math.PI / 180;
const clamp = x => Math.min(1, Math.max(0, x));
const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t*t*(3 - 2*t); };
const mix = (a, b, x) => a + (b-a)*x;

const noise = `
  float hash(vec2 p) {
    p = fract(p * vec2(.1031, .11369)); p += dot(p, p.yx + 19.19);
    return fract((p.x + p.y) * p.x);
  }
  float noise(vec2 p) {
    vec2 i = floor(p), f = fract(p); f = f*f*(3. - 2.*f);
    return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1)),f.x),f.y);
  }
`;
const ribbonVertex = `
  attribute vec3 tangent;
  attribute vec4 ink;
  attribute vec2 stroke;
  uniform vec2 bank;
  varying vec4 brush;
  varying float phase, wall;
  void main() {
    vec4 p = modelViewMatrix * vec4(position, 1.);
    mat3 mv = mat3(modelViewMatrix);
    vec3 t = mv * tangent;
    vec3 eye = isOrthographic ? vec3(0., 0., 1.) : -normalize(p.xyz);
    vec3 side = cross(t, eye);
    wall = 1.;
    if (ink.w < .5) side = cross(t, mv * vec3(-bank.x, bank.y, .18));
    if (ink.w > 2.5) side = cross(t, mv * vec3(0., 1., 0.));
    if (ink.w > 3.5) {
      // A strand lies flat on the funnel, so its foreshortening draws the wall.
      vec3 outward = normalize(mv * (vec3(position.x, 0., position.z) + vec3(0., -1e-4, 0.)));
      side = cross(t, outward);
      wall = dot(outward, eye);
    }
    if (dot(side, side) < 1e-10) side = vec3(1., 0., 0.);
    p.xyz += normalize(side) * length(modelViewMatrix[0].xyz) * ink.x * ink.y;
    brush = vec4(ink.x, stroke.x, ink.zw);
    phase = stroke.y;
    gl_Position = projectionMatrix * p;
  }
`;
const ribbonFragment = `
  uniform vec3 tint, dustTint;
  uniform float time;
  varying vec4 brush;
  varying float phase, wall;
  ${noise}
  void main() {
    if (brush.w > 3.5 && (brush.w < 4.5) == (wall > 0.)) discard;
    float x = brush.x, f = brush.y;
    float n = noise(vec2(f*13. + phase*12., x*2.8 - time*3.));
    float teeth = noise(vec2(f*48. - time*5., phase*17.));
    float a;
    vec3 rgb;
    if (brush.w < 1.5) {
      float edge = .56 + .20*n + .03*teeth;
      float inner = -.63 + .28*n + .21*teeth;
      float surface = smoothstep(inner-.09, inner+.08, x) * (1. - smoothstep(edge, edge+.19, x));
      float rise = x-edge+.07, lip = exp(-84. * rise*rise);
      float grain = noise(vec2(f*15.+time*9., x*19.+3.*n));
      float fibres = pow(grain, 3.) * surface;
      float shadow = smoothstep(inner-.21,inner+.03,x) * (1.-smoothstep(inner+.02,inner+.28,x));
      rgb = tint * (.30 + 1.07*fibres) + lip*vec3(1.47,1.56,1.54);
      rgb = mix(rgb, vec3(.023,.075,.080), shadow*.94);
      a = (.29*surface + .47*fibres + .77*lip + .41*shadow) * (brush.w < .5 ? 1. : .76);
    } else if (brush.w < 2.5) {
      float d = abs(x + .28*(n-.5));
      float fibre = pow(noise(vec2(f*17.-19.*time + phase*9., x*8.)), 2.8);
      float core = exp(-10.*d*d);
      a = (1.-smoothstep(.24,1.,d)) * (.25+.75*teeth) * (.28+.65*core);
      rgb = mix(tint * (.62 + 1.2*fibre), vec3(1.54,1.61,1.56), core * (.37+.33*fibre));
    } else if (brush.w > 3.5) {
      float limb = (1.-abs(wall)) * (1.-abs(wall));
      float fibre = noise(vec2(f*7. - time*3.4 + phase*23., x*5.2));
      float fine = noise(vec2(f*17. - time*7. + phase*61., x*13.));
      float edge = .60 + .16*(fibre-.5);
      float sheet = smoothstep(-1.,.42,x + .5*(fibre-.5)) * (1.-smoothstep(edge+.04,edge+.24,x));
      float lip = exp(-46.*(x-edge)*(x-edge)) * (.35+.65*fine);
      a = sheet*(.20+.55*fibre*fine+.30*limb) + lip*(.60+.35*limb);
      rgb = mix(mix(dustTint*.42,tint*.60,smoothstep(.10,.62,f)), tint*1.15, fibre*fine);
      rgb = mix(rgb, vec3(1.32,1.46,1.42), lip*(.35+.5*fine));
      if (wall < 0.) { rgb *= vec3(.17,.21,.24); a *= .80; }
    } else {
      float r = abs(x + .24*(n-.5));
      float edge = exp(-140.*(r-.53)*(r-.53));
      float hollow = 1. - smoothstep(.18,.67,r);
      rgb = mix(vec3(.023,.033,.032), mix(tint,dustTint,.45)*1.4, edge*.92);
      a = (edge*.55 + hollow*.68) * (.32+.68*n);
    }
    a *= brush.z;
    if (a < .007) discard;
    gl_FragColor = vec4(rgb, a);
    #include <colorspace_fragment>
  }
`;
const piecesVertex = `
  attribute vec4 centerSize, pieceShape, spin;
  uniform vec3 lamp;
  uniform float coil;
  varying vec2 uvPiece, puff;
  varying vec4 look;
  varying vec3 toLamp;
  varying float shine, wall;
  void main() {
    uvPiece = position.xy;
    float kind = pieceShape.x;
    vec4 center = modelViewMatrix * vec4(centerSize.xyz, 1.);
    float unit = length(modelViewMatrix[0].xyz);
    vec3 source = (modelViewMatrix * vec4(lamp.x, mix(lamp.y,centerSize.y,coil), lamp.z, 1.)).xyz - center.xyz;
    float range = length(source);
    toLamp = source / max(range,.001*unit) * exp(-.30*range/unit);
    // How far a piece sits on the near side of the funnel: 1 towards the eye, -1 behind the axis.
    vec3 outward = mat3(modelViewMatrix) * vec3(centerSize.x, 0., centerSize.z);
    wall = coil * dot(outward, isOrthographic ? vec3(0.,0.,1.) : -normalize(center.xyz)) / max(length(outward),.001*unit);
    puff = position.xy;
    if (kind < .5) {
      vec2 along = (modelViewMatrix * vec4(spin.xyz, 0.)).xy;
      along = length(along) > .001 ? normalize(along) : vec2(0.,1.);
      float scale = centerSize.w * unit;
      #ifdef WIND_MOBILE
        // Near-plane dust must not grow into a stack of viewport-sized transparent quads.
        if (kind > -.5 && !isOrthographic) scale = min(scale, max(0.,-center.z) * .29 / projectionMatrix[0][0]);
      #endif
      vec2 across = vec2(along.y,-along.x);
      puff = along*position.y + across*position.x;
      center.xy += (along*position.y*spin.w + across*position.x) * scale;
      shine = 0.;
    } else {
      vec3 s = sin(spin.xyz), c = cos(spin.xyz);
      vec3 across = vec3(c.y * c.z, s.x * s.y * c.z + c.x * s.z, -c.x * s.y * c.z + s.x * s.z);
      vec3 along = vec3(-c.y * s.z, -s.x * s.y * s.z + c.x * c.z, c.x * s.y * s.z + s.x * c.z);
      vec3 normal = cross(across, along);
      vec2 q = position.xy;
      float leaf = step(1.5,kind), stone = step(2.5,kind);
      float bend = spin.w*q.y*q.y + (.32-.22*stone)*q.x*q.x;
      vec3 local = across * q.x * mix(.76,.55,leaf*(1.-stone)) + along * q.y + normal*bend;
      center += modelViewMatrix * vec4(local * centerSize.w, 0.);
      vec3 worldNormal = normalize(mat3(modelMatrix) * (normal - across*q.x*.49 - along*q.y*spin.w));
      shine = dot(worldNormal, normalize(vec3(-.48, .87, .31)));
    }
    look = pieceShape;
    gl_Position = projectionMatrix * center;
  }
`;
const piecesFragment = `
  uniform vec3 tint, pigment, dustTint;
  uniform float time, glow;
  varying vec2 uvPiece, puff;
  varying vec4 look;
  varying vec3 toLamp;
  varying float shine, wall;
  ${noise}
  void main() {
    vec2 q = uvPiece;
    float alpha;
    vec3 rgb;
    if (look.x < -.5) {
      float u = q.y*.5+.5;
      float x = abs(q.x) / (.12+.81*u);
      alpha = look.y * (1.-smoothstep(.16,1.,x)) * u*u * (1.-smoothstep(.82,1.,u));
      rgb = mix(dustTint*.76,tint*(.75+.9*look.z),smoothstep(.28,.78,look.z));
    } else if (look.x < .5) {
      // look.w is the piece's height inside its own lump: the underside stays in shadow.
      float r = dot(q,q);
      if (r > 1.) discard;
      vec2 uv = q*vec2(2.3,2.6) + look.z*31. + vec2(-.25,.41)*time;
      float n = noise(uv), m = noise(uv*2.3 + 5.1);
      #ifdef WIND_MOBILE
        n = .5+.70*(n-.5); m = .5+.52*(m-.5);
      #else
        m = mix(m,noise(uv*5.7 - 3.3),.38);
      #endif
      // A fading puff is eaten from its edge, so old dust breaks into wisps instead of a veil.
      float worn = .52*(1.-min(1.,look.y*1.35));
      float body = 1.-r + (n-.5)*1.05 + (m-.5)*.70;
      alpha = min(1.,look.y*1.25) * smoothstep(.14+worn,.50+worn*1.3,body);
      vec3 normal = normalize(vec3(puff + (vec2(n,m)-.5)*1.45, sqrt(1.-r)+.12));
      float sky = clamp(.34 + .70*dot(normal,viewMatrix[1].xyz),0.,1.);
      float cavity = smoothstep(.24,.72,.55*n+.45*m);
      float lit = clamp(.16 + .92*dot(normal,toLamp),0.,1.);
      vec3 clay = mix(vec3(dot(dustTint,vec3(.34))),dustTint,.74);
      rgb = mix(vec3(.012,.016,.024),clay*.09,.40);
      rgb += (clay*1.45 + vec3(.012,.026,.040)) * sky*sky * (.10+.90*cavity) * mix(.07,1.,look.w*look.w);
      rgb += mix(clay*1.9,tint,.30) * lit*lit * (.12+.88*cavity) * glow * mix(.16,1.,look.w);
    } else if (look.x < 2.5) {
      float leaf = step(1.5,look.x);
      float u = clamp((q.y + 1.)*.5,0.,1.);
      float bow = .22*sin(u*3.14)*(1.-leaf);
      float width = pow(max(0.,sin(3.14159*u)),mix(.66,.94,leaf))*mix(.57+.28*u,.90,leaf);
      float d = abs(q.x-bow);
      float notch = (1.-leaf)*(1.-smoothstep(0.,.21,d))*smoothstep(.79,1.,u)*.137;
      float edge = abs(d-width);
      float rim = (1.-smoothstep(.02,.15,edge))*smoothstep(.18,.93,u);
      alpha = look.y * (1.-smoothstep(max(0.,width-.09),width+.017,d)) * step(u+notch,.999);
      float face = gl_FrontFacing ? shine : -shine;
      float lit = .44+.73*max(0.,face);
      float through = .46*max(0.,-face)*u;
      float vein = (1.-smoothstep(0.,.10,d))*mix(.085,.29,leaf);
      vec3 dye = pigment*mix(vec3(.72,.39,.54),vec3(1.35,1.28,.94),look.z);
      rgb = dye*mix(.22,1.3,smoothstep(.02,.74,u))*lit + through*dye
        + (rim*(.32+.52*abs(shine)) + vein)*mix(dye,vec3(1.,.93,.77),.64);
    } else {
      vec2 p = q + vec2(.17,.13)*(look.z-.5);
      float edge = max(abs(p.y)*.97 + p.x*.40,abs(p.x)*1.05 - p.y*.34);
      alpha = look.y * (1. - smoothstep(.65,.73,edge));
      float facet = step(.0,p.y-p.x*.8)*.32 + step(.05,p.x+p.y*.4)*.20;
      rgb = dustTint * (.20+facet+.34*max(0.,shine)+.1*noise(p*8.+look.z*12.));
      rgb += tint * .20*smoothstep(.32,.73,edge)*max(0.,shine);
    }
    // The far side of a funnel is dimmer; dust thins out where the eye looks straight through the near wall.
    float far = 1.-smoothstep(-.30,.12,wall);
    rgb *= mix(1.,.30,far);
    if (look.x < .5) alpha *= mix(1.,.62,far) * (1.-.50*smoothstep(.35,.95,wall));
    if (alpha < .009) discard;
    gl_FragColor = vec4(rgb, alpha);
    #include <colorspace_fragment>
  }
`;

// Each load samples the same analytic field as its long brush strokes.
function flow(out, look, p, t, cross, layer, lift, lag, sinRoll, cosRoll) {
  const u = clamp(t / p.duration), { radius:r, height, speed } = p;
  if (look === 'gust') {
    // The front has already burst out at contact, so the held frame shows it.
    const travel = speed*(t + .052*Math.exp(-9*t))/(1+2.4*u);
    const width = r * (.22 + .78*smooth(0, .24, u)) + .32*travel;
    const crest = (.34 + .66*smooth(0,.12,u)) * (1-.58*smooth(.26,.92,u));
    return out.set(cross * width, .024 + Math.max(0,lift)*height*crest,
      travel * (.83 + .38*layer) - r*cross*cross*(.08+.20*smooth(0,.30,u)) - lag);
  }
  const spread = 1 + .25*smooth(0, .52, u), curve = Math.max(0,1-cross*cross);
  const x = cross*r*spread, y = r*(.36*curve + lift*.24);
  return out.set(x*cosRoll-y*sinRoll, y*cosRoll+x*sinRoll, speed*(t+.034*Math.exp(-12*t))/(1+1.3*u) - r*.74*cross*cross - lag);
}

// The funnel wall: a narrow foot and a wide mouth. `y` is the share of the height, `layer` 1 lies on the wall.
// The twist follows log(y), which keeps one climb angle from the foot to the mouth.
const girth = y => .13 + .34*y + .53*y**3.2;
function funnel(out, p, t, bearing, y, layer) {
  const u = clamp(t / p.duration), { radius:r, height, speed } = p;
  const build = smooth(0, .20, u), unwind = smooth(.58, 1, u);
  const radius = r * girth(y) * layer * (.62+.38*build+.52*unwind);
  const turn = bearing + .46*speed*t*(1-.24*u) + 3.3*(1-.34*unwind)*Math.log1p(8*y);
  const lean = r*.13*y, sway = 2.3*t + 1.7*y;
  return out.set(Math.cos(turn)*radius + lean*Math.sin(sway),
    .02 + height*y*(.30+.70*build), Math.sin(turn)*radius + lean*Math.cos(sway*.8));
}

export function createWind(THREE, parent, { quality = 'desktop', seed = 1, maxActive = 4, cues = [] } = {}) {
  const tier = qualityOf(quality);
  if (!Number.isInteger(maxActive) || maxActive < 1 || maxActive > 8) throw new RangeError('maxActive must be in [1, 8]');
  for (const cue of cues) if (cue.vfx?.wind) cachedParams(META, cue.vfx.wind);
  const [lanes, segments, ...limits] = TIERS[quality];
  const share = Math.floor(tier.particles*SHARE);
  const plump = quality === 'mobile' ? 1.26 : 1; // fewer puffs must still close a lump
  const parting = quality === 'mobile' ? 0 : .80; // how far a gust's dust opens in the middle, in front of the weapon
  const capacity = limits.reduce((a,b)=>a+b), rows = segments+1;
  const indices = new Uint16Array(lanes*segments*6);
  for (let i = 0, j = 0; i < lanes; i++) for (let s = 0; s < segments; s++, j += 6) {
    const k = (i*rows+s)*2;
    indices.set([k,k+1,k+2,k+2,k+1,k+3],j);
  }
  // A single 3×3 grid bends both axes of a petal. Depth writes stay off for dust and transmitted light.
  const grid = new Float32Array([-1,-1,0, 0,-1,0, 1,-1,0, -1,0,0, 0,0,0, 1,0,0, -1,1,0, 0,1,0, 1,1,0]);
  const faces = [0,1,3,3,1,4, 1,2,4,4,2,5, 3,4,6,6,4,7, 4,5,7,7,5,8];
  const attr = size => new THREE.BufferAttribute(new Float32Array(lanes*rows*2*size),size).setUsage(THREE.DynamicDrawUsage);
  const instance = () => new THREE.InstancedBufferAttribute(new Float32Array(capacity*4),4).setUsage(THREE.DynamicDrawUsage);
  const material = { depthWrite:false, transparent:true, toneMapped:false, side:THREE.DoubleSide, forceSinglePass:true };
  const pool = Array.from({length:maxActive},()=>{
    const root = new THREE.Group(), ribbon = new THREE.BufferGeometry(), sheet = new THREE.InstancedBufferGeometry();
    const positions = attr(3), tangents = attr(3), ink = attr(4), stroke = attr(2);
    ribbon.setIndex(new THREE.BufferAttribute(indices,1));
    ribbon.setAttribute('position',positions); ribbon.setAttribute('tangent',tangents);
    ribbon.setAttribute('ink',ink); ribbon.setAttribute('stroke',stroke);
    ribbon.setDrawRange(0,0);
    const color = () => ({value:new THREE.Color()});
    const uniforms = {tint:color(),pigment:color(),dustTint:color(),time:{value:0},bank:{value:new THREE.Vector2()},
      lamp:{value:new THREE.Vector3()},coil:{value:0},glow:{value:0}};
    const brush = new THREE.Mesh(ribbon,new THREE.ShaderMaterial({ ...material,
      vertexShader:ribbonVertex, fragmentShader:ribbonFragment, uniforms }));
    sheet.setIndex(faces);
    sheet.setAttribute('position',new THREE.BufferAttribute(grid,3));
    const center = instance(), shape = instance(), spin = instance();
    sheet.setAttribute('centerSize',center); sheet.setAttribute('pieceShape',shape); sheet.setAttribute('spin',spin);
    sheet.instanceCount = 0;
    const cargo = new THREE.Mesh(sheet,new THREE.ShaderMaterial({ ...material,
      defines:quality === 'mobile' ? { WIND_MOBILE:1 } : {},
      vertexShader:piecesVertex, fragmentShader:piecesFragment, uniforms }));
    brush.frustumCulled = cargo.frustumCulled = false;
    // The renderer sorts by this center. Left alone, it would measure the first frame drawn and keep that.
    ribbon.boundingSphere = new THREE.Sphere(new THREE.Vector3(),Infinity);
    sheet.boundingSphere = ribbon.boundingSphere.clone();
    // Dust and cargo sit inside the translucent air, not painted over the white leading edge.
    cargo.renderOrder = 4; brush.renderOrder = 5;
    root.add(brush,cargo); root.visible = false; parent.add(root);
    return { root,brush,cargo,ribbon,sheet,positions,tangents,ink,stroke,uniforms,center,shape,spin,
      strokeData:[positions,tangents,ink,stroke],pieceData:[center,shape,spin],
      random:new Float32Array((lanes+capacity)*6),key:-1 };
  });
  const samples = Array.from({length:rows},()=>new THREE.Vector3()), widths = new Float32Array(rows);
  const pos = new THREE.Vector3(), tangent = new THREE.Vector3(), inverse = new THREE.Matrix4();
  const liveIndices = new Int32Array(maxActive);
  let active = 0, draws = 0, triangles = 0, particles = 0, debris = 0, disposed = false;

  function upload(count,attributes) {
    for (const attribute of attributes) {
      attribute.clearUpdateRanges();
      attribute.addUpdateRange(0,count*attribute.itemSize);
      attribute.needsUpdate = true;
    }
  }
  const strandsOf = p => Math.round(mix(6,STRANDS[quality],p.density));
  const ribbonsOf = p => p.look === 'whirl' ? 2*strandsOf(p) : Math.round(lanes*p.density);
  // Whole pieces a wind asks for in each layer, and the order in which a layer gives them up.
  const askedOf = (p,layer) => Math.round(limits[layer]*p.density*(layer === 3 ? p.grit : 1));
  const piecesOf = p => askedOf(p,0)+askedOf(p,1)+askedOf(p,2)+askedOf(p,3);
  const turns = limits.map(n => {
    const rank = i => (i*.61803398875)%1, turn = new Uint16Array(n);
    Array.from(turn,(_,i)=>i).sort((a,b)=>rank(a)-rank(b)).forEach((i,place)=>{ turn[i] = place; });
    return turn;
  });
  // How much of the debris room a wind can use, against the others.
  const heftOf = p => askedOf(p,3) + askedOf(p,2)*(p.size*.075 >= BIG ? 1 : 1/13);

  // The winds drawn at `time`, or just `before` it, and what they may keep. `away` is the distance from now in seconds.
  const moments = [];
  let momentCount = 0;
  function survey(cues,time,before,away,total,bigTotal) {
    const moment = moments[momentCount++] ??= {};
    let left = maxActive, oldest = cues.length, strokes = 0, demand = 0, heft = 0, from = Infinity, to = -Infinity;
    for (let i = cues.length-1; i >= 0 && left; i--) {
      const cue = cues[i], input = cue.vfx?.wind;
      if (!input || (before ? cue.at >= time : cue.at > time)) continue;
      const p = cachedParams(META,input), end = cue.at+p.duration;
      if (before ? time > end : time >= end) continue;
      left--; oldest = i;
      if (!cue.anchor?.isObject3D || !p.density || !p.opacity) continue;
      strokes += ribbonsOf(p); demand += piecesOf(p); heft += heftOf(p);
      from = Math.min(from,cue.at); to = Math.max(to,end);
    }
    let rocks = 0;
    for (const { at, vfx } of cues) {
      const wreck = vfx?.destruction;
      if (wreck && at < to && at+(wreck.duration ?? Infinity) > from) rocks += Math.min(ROCKS[quality],wreck.pieces ?? Infinity);
    }
    moment.time = time; moment.before = before; moment.near = away/EASE; moment.oldest = oldest;
    moment.share = clamp((total-strokes)/Math.max(1,demand));
    moment.big = Math.max(0,Math.min(tier.debris-rocks,bigTotal))/Math.max(1e-6,heft);
  }
  // Now, and the far side of every start and end nearby: what differs there has to fade out first, or fade in.
  function surroundings(cues,position,total,bigTotal) {
    momentCount = 0;
    survey(cues,position,false,0,total,bigTotal);
    for (let i = 0; i < cues.length; i++) {
      const cue = cues[i], input = cue.vfx?.wind;
      if (cue.at >= position+EASE) break;
      if (!input) continue;
      for (let end = 0; end < 2; end++) {
        const edge = cue.at + end*cachedParams(META,input).duration;
        if (Math.abs(edge-position) < EASE) survey(cues,edge,edge <= position,Math.abs(edge-position),total,bigTotal);
      }
    }
  }
  // A row per moment in which a wind lives: how near it is, whole pieces by layer, big pieces, big pieces counted so far.
  const terms = [], ROW = 7;
  // Fills the rows of one wind. Returns its strength, which ebbs before a newer wind takes its place in the pool.
  function settle(p,index,start) {
    let strength = 1;
    terms.length = 0;
    for (let k = 0; k < momentCount; k++) {
      const {time,before,near,oldest,share,big} = moments[k];
      if (before ? start >= time : start+p.duration <= time) continue;
      if (index < oldest) { strength = Math.min(strength,near); continue; }
      const row = terms.length;
      let left = Math.floor(piecesOf(p)*share+1e-6);
      terms.push(near,0,0,0,0,Math.floor(heftOf(p)*big+1e-6),0);
      // Every layer keeps something. The fine streamers are the most, so they come last and take up the rounding.
      for (const layer of KEEP) {
        const asked = askedOf(p,layer), least = layer === 1 ? left : Math.max(1,Math.floor(asked*share+1e-6));
        left -= terms[row+1+layer] = Math.min(left,asked,least);
      }
    }
    return strength;
  }

  function paint(slot,p,age,room,strength) {
    const {root,ribbon,sheet,positions,tangents,ink,stroke,random,center,shape,spin,uniforms} = slot;
    const {look,radius:r,size,body} = p, opacity = p.opacity*strength;
    const u = age/p.duration, blade = look === 'blade', whirl = look === 'whirl', gust = !blade && !whirl;
    const sr = Math.sin(p.roll*DEG), cr = Math.cos(p.roll*DEG);
    const floor = p.floor-root.position.y+.018;
    const energy = opacity * (blade ? (.82+.18*smooth(0,.20,u))*(1-smooth(.42,.94,u)) : whirl
      ? (.55+.45*smooth(0,.12,u))*(1-smooth(.62,.98,u)) : (.77+.23*smooth(0,.115,u))*(1-smooth(.16,.55,u)));
    const strands = strandsOf(p);
    let streaks = 0;
    const streakLimit = Math.min(room,ribbonsOf(p));
    for (let i = 0; i < streakLimit; i++) {
      const strand = i%strands, j = (whirl ? strand : i)*6, a = random[j], b = random[j+1], c = random[j+2], d = random[j+3];
      const leading = i < 2, score = blade && i >= 2 && i < 6;
      const pressure = gust && i >= 2 && i < 4;
      const flash = gust && i >= 4 && i < 18 && u < .064;
      const profile = whirl ? (i < strands ? 4 : 5) : leading ? i : score || pressure ? 3 : 2;
      const power = score ? opacity*smooth(0,.13,u)*(1-smooth(.66,1,u))
        : flash ? opacity*(1-smooth(.010,.064,u)) : energy;
      if (power < .009) continue;
      const width = whirl ? r*(.150+.050*c)*body : profile < 2 ? r*(blade ? (i ? .125 : .167) : .033)*body
        : score ? .028+.034*c : pressure ? (.035+.08*b)*body
        : flash ? r*(.012+.014*b)*body : (.030+.126*b)*body*.85;
      for (let s = 0; s < rows; s++) {
        const f = s/segments, w = 2*f-1, point = samples[s];
        widths[s] = 1;
        if (whirl) {
          const y = mix(.10*((strand*.618034)%1),.83+.17*((strand*.381966)%1),f**1.18);
          widths[s] = .16+girth(y);
          funnel(point,p,age,TAU*strand/strands,y,1);
        } else if (score) {
          const length = Math.min(p.speed*age*.82,4.6);
          const split = i < 4 ? 1 : -1;
          point.set(split*r*(.28+.18*f+c*.08) + .10*Math.sin(f*18.+i),floor+.0007*i,
            length*f - r*.37 + b*.31);
        } else if (blade) {
          const cross = leading ? w : (a*1.5-.75) + w*(.14+.37*b);
          const lag = leading ? r*i*.087 : r*(.12+c*.42 + (.15+.54*b)*(1-f) + u*.64);
          const lift = leading ? .03*i : (d-.5)*(.85+1.45*u) + .18*Math.sin(f*TAU+a*12);
          flow(point,look,p,age,cross,b,lift,lag,sr,cr);
        } else if (flash) {
          // Rays thrown low and forward from the contact point.
          const angle = ((i-4+.5*a)/14-.5)*3.9, reach = r*(.08 + f*(.24+.40*d)*(1+u*13));
          widths[s] = 1.3-f;
          point.set(Math.sin(angle)*reach,floor+(.05+.34*b)*reach*(1-.35*f),Math.cos(angle)*reach);
        } else {
          const cross = leading || pressure ? w*(1-.06*i) : (a*1.90-.95)+w*(.10+.21*d);
          const lift = pressure ? 0 : leading ? .12+.062*i+.031*Math.sin(f*14.+b*9.)
            : .039+c*.23+.036*Math.sin(f*8+a*19);
          const lag = leading ? r*(.033+.13*i) : pressure ? r*(.011+.15*(i-2))
            : r*(.09+.31*b+(.18+.75*d)*(1-f));
          flow(point,look,p,age,cross,leading || pressure ? 1 : .7+b*.3,lift,lag,sr,cr);
          if (pressure) point.y = floor+.001*i;
        }
      }
      for (let s = 0; s < rows; s++) {
        const f = s/segments, tip = whirl ? smooth(0,.22,f)*(1-smooth(.70,1,f)) : Math.sin(Math.PI*f)**.70;
        const fray = whirl ? .86+.14*Math.sin(f*9+a*19+u*7) : .33+.67*smooth(.12,.90,.5+.5*Math.sin(f*(12+16*b)+a*19+u*12));
        const lit = power * tip * (profile < 2 ? (blade ? .89 : .72)+fray*.18
          : (score ? .80 : whirl || flash ? .76+.24*c : .37+.63*c)*fray);
        const k = (streaks*rows+s)*2, point = samples[s];
        tangent.subVectors(samples[Math.min(segments,s+1)],samples[Math.max(0,s-1)]);
        for (let side = 0; side < 2; side++) {
          positions.setXYZ(k+side,point.x,point.y,point.z);
          tangents.setXYZ(k+side,tangent.x,tangent.y,tangent.z);
          ink.setXYZW(k+side,side*2-1,size*width*widths[s]*(.18+.82*tip),lit,profile);
          stroke.setXY(k+side,f,a);
        }
      }
      streaks++;
    }
    ribbon.setDrawRange(0,streaks*segments*6);
    slot.brush.visible = streaks > 0;
    if (streaks) {
      upload(streaks*rows*2,slot.strokeData);
      draws++; triangles += streaks*segments*2;
    }

    let pieces = 0, large = 0, offset = lanes;
    const unwind = whirl ? smooth(.58,1,u) : 0, lumps = blade ? 7 : 12;
    for (let layer = 0; layer < limits.length; layer++) {
      const dust = layer === 0, fleck = layer === 1, stone = layer === 3;
      for (let i = 0; i < limits[layer] && pieces+streaks < room; i++) {
        const j = (offset+i)*6, a=random[j], b=random[j+1], c=random[j+2], d=random[j+3], e=random[j+4], f=random[j+5];
        let half = fleck ? Math.min(.095,size*(.006+.027*c*c))
          : size*(stone ? .073+.112*c*c : .022+.053*c*c)*(i%13 === 0 && !stone ? 1.90 : 1);
        // Crowded winds drop the same share of every layer, and a piece that has to go fades first. Big pieces are
        // chosen for the whole cue, in the air or not, so none grows or shrinks because another one comes or goes.
        const big = !dust && !fleck && half >= BIG;
        let hold = 1, grown = 1;
        for (let k = 0; k < terms.length; k += ROW) {
          if (turns[layer][i] >= terms[k+1+layer]) hold = Math.min(hold,terms[k]);
          else if (big && terms[k+6]++ >= terms[k+5]) grown = Math.min(grown,terms[k]);
        }
        if (hold <= 0) continue;
        if (grown < 1) half = SMALL*(half/SMALL)**grown;
        // Part of a gust is already in the air at contact.
        const birth = whirl ? b*(fleck ? .50 : .20) : blade ? b*.22 : b*.112-.045;
        // Nothing outlives its cue: the last pieces have faded when the cue retires.
        const life = Math.min(1-birth,(fleck ? whirl ? .30 : blade ? .48 : .30 : .69)+(gust && fleck ? .34 : .49)*e);
        const progress = (u-birth)/life;
        if (progress < 0 || progress >= 1) continue;
        let alpha = opacity*smooth(0,dust ? .09 : .065,progress)*(1-smooth(dust ? .42 : .63,1,progress))*hold;
        if (alpha < .006) continue;
        const release = smooth(.25,.96,progress);
        let vx, vy, vz, stretch, shade = 1;
        if (whirl) {
          const strand = i%strands, skirt = dust && i%6 === 0;
          const y = clamp(skirt ? .015+.05*d : dust || fleck ? .03+.74*d+.14*progress : (.10+.80*d)*smooth(0,.30,progress));
          const wall = skirt ? 1.5+1.6*f : f < .76 ? .96+.10*c : .58+.32*c;
          if (dust) half = size*body*(.15+.21*c*c)*(.62+.62*girth(y))*(.80+.45*progress);
          // Dust rides the strands; everything heavier orbits a little faster on the same wall.
          const bearing = dust ? TAU*(strand+.62*(a-.5))/strands : TAU*a + p.speed*age*(.10+.22*f);
          funnel(pos,p,age,bearing,y,wall*(stone || !dust && !fleck ? 1.07 : 1));
          const drift = 1+(dust ? .34 : 1.05)*unwind*(.35+.65*e), around = Math.hypot(pos.x,pos.z) || 1;
          vx = -pos.z/around+.7*unwind*pos.x/around; vz = pos.x/around+.7*unwind*pos.z/around; vy = .62-1.1*unwind;
          pos.x *= drift; pos.z *= drift;
          pos.y = floor + pos.y*(1-(dust ? .42 : .86)*unwind);
          stretch = dust ? 1.25+.6*c : 4.2+8.5*f;
          shade = skirt ? .30 : .28+.72*y;
        } else if (dust) {
          // Dust gathers in separate lumps, back to front, and each lump is painted from its base to its crest.
          const lump = Math.floor(i*lumps/limits[0]), crest = i*lumps/limits[0]-lump, k = (lanes+limits[0]+lump*7)*6;
          const depth = (lump+random[k])/lumps, cross = 2*((lump*.618034+random[3])%1)-1;
          // Behind the front the middle clears first, so the weapon shows between the billows at the sides.
          if (gust) alpha *= 1-parting*smooth(.10,.25,u)*(1-smooth(.18,.36,Math.abs(cross)));
          const bulk = size*body*(blade ? .19+.19*random[k+1] : .36+.44*random[k+1])*(.52+.68*smooth(0,.9,progress));
          flow(pos,look,p,age*(blade ? .30+.62*depth : .10+.46*depth),cross*.94,1,0,
            r*(blade ? .30+.5*(1-depth) : .06+.24*(1-depth))*progress,sr,cr);
          const ring = Math.sqrt(1-crest*crest)*(.30+.74*b), angle = a*TAU;
          half = bulk*(.42+.30*c)*plump;
          pos.x += Math.cos(angle)*ring*bulk; pos.z += Math.sin(angle)*ring*bulk;
          pos.y = floor + half*.30 + bulk*crest*(blade ? .95 : 1.15+1.25*random[k+2])*(.55+.45*Math.sin(Math.PI*Math.min(1,progress*1.25+.12)));
          vx = Math.cos(angle)*.4; vz = Math.sin(angle)*.4; vy = 1;
          stretch = 1.02+.22*c;
          shade = .06+.94*crest;
        } else if (blade) {
          const floorLoad = stone || i%4 === 0;
          const burst = smooth(.24,.65,u);
          const cross = 2*a-1;
          flow(pos,look,p,age*(.48+.52*d),cross,b,(c-.49)*(1+1.5*burst),r*(.09+.94*f)*progress,sr,cr);
          if (floorLoad) {
            pos.x += Math.sign(cross) * (.14+r*.96*release)*e;
            pos.y = floor + half*.43 + (stone ? 1.62 : .86)*d*Math.sin(Math.PI*progress)**1.1;
          } else {
            pos.x += cross*r*.83*burst;
            pos.y = mix(pos.y+.62*c*burst,floor,.92*release);
          }
          vx = cross*(.48+burst*1.9); vz = 1.4-d; vy = .33+.76*c;
          stretch = 3.2+10.4*f;
        } else {
          const cross = (2*a-1)*(1+.43*release);
          flow(pos,look,p,age*(.64+.36*d),cross,b,.052+.24*c,r*(.055+.46*f)*progress,sr,cr);
          const rise = Math.sin(Math.PI*progress)**1.35;
          pos.y = floor + Math.max(half*.41,pos.y*(1-.73*release) + rise*c*2.23);
          pos.z += (stone ? .79 : 1.48)*release*e;
          vx = cross*(.63+.49*f); vz = .52+1.01*b; vy = (c-.29)*(.82-release);
          stretch = 5.4+13*f;
        }
        if (big && half >= BIG) large++;
        const landed = pos.y < floor+half*.34;
        center.setXYZW(pieces,pos.x,Math.max(floor+half*.34,pos.y),pos.z,half);
        shape.setXYZW(pieces,dust ? 0 : fleck ? -1 : stone ? 3 : p.carried === 'leaves' ? 2 : 1,
          alpha*(dust ? (.52+.36*e)*(1-.20*progress) : fleck ? .49 : .99),e,shade);
        if (dust || fleck) spin.setXYZW(pieces,vx,vy,vz,stretch);
        else {
          const t = age*(4.2+9.8*f);
          spin.setXYZW(pieces,landed ? Math.PI*.5 : a*TAU+t,landed ? 0 : d*TAU-t*.68,
            b*TAU+(landed ? 0 : t*.40),landed ? 0 : (.23+.22*c)*Math.sin(e*TAU+t));
        }
        pieces++;
      }
      offset += limits[layer];
    }
    sheet.instanceCount = pieces;
    slot.cargo.visible = pieces > 0;
    if (pieces) {
      upload(pieces,slot.pieceData);
      draws++; triangles += pieces*8;
    }
    uniforms.tint.value.set(p.color); uniforms.pigment.value.set(p.carriedColor);
    uniforms.dustTint.value.set(p.dustColor); uniforms.time.value = age; uniforms.bank.value.set(sr,cr);
    uniforms.coil.value = Number(whirl);
    uniforms.glow.value = whirl ? .85*(1-.6*unwind) : blade ? .9*(1-smooth(.2,.8,u)) : .85+1.7*Math.exp(-3.6*age);
    if (blade) flow(uniforms.lamp.value,look,p,age,0,1,0,0,sr,cr); else uniforms.lamp.value.set(0,1.75,0);
    particles += streaks+pieces; debris += large;
    return streaks+pieces > 0;
  }

  function hideFrom(count) {
    for (let i = count; i < active; i++) pool[i].root.visible = false;
    active = count;
  }
  function clear() { hideFrom(0); draws = triangles = particles = debris = 0; }
  return {
    budgeted: true, // asks createWeaponSkill for the remaining budget and a reused stats object
    draw(cues,position,remaining=tier) {
      if (disposed) return;
      draws = triangles = particles = debris = 0;
      let count = 0, used = 0;
      // Same newest-live policy as activeUses, without building per-frame entries or arrays.
      for (let i = 0; i < cues.length; i++) {
        const cue = cues[i];
        if (cue.at > position) break;
        const input = cue.vfx?.wind;
        if (!input) continue;
        const p = cachedParams(META,input);
        if (position < cue.at+p.duration) liveIndices[count++%maxActive] = i;
      }
      const total = Math.min(share,remaining.particles);
      if (count) {
        parent.updateWorldMatrix(true,false);
        inverse.copy(parent.matrixWorld).invert();
        surroundings(cues,position,total,remaining.debris);
      }
      for (let i = Math.max(0,count-maxActive); i < count; i++) {
        const index = liveIndices[i%maxActive], cue = cues[index], p = cachedParams(META,cue.vfx.wind);
        const room = total-particles;
        if (room <= 0 || !cue.anchor?.isObject3D || p.density === 0 || p.opacity === 0) continue;
        const slot = pool[used], {root} = slot;
        if (slot.key !== index) {
          const key = seed^Math.imul(index+1,0x5bd1e995);
          for (let n = 0; n < slot.random.length; n++) slot.random[n] = randomAt(key,n+1);
          slot.key = index;
        }
        if (p.look === 'blade' && cue.sampleWind) cue.sampleWind(cue.at,cue.anchor,root.position);
        else cue.anchor.getWorldPosition(root.position);
        root.position.applyMatrix4(inverse);
        root.rotation.y = p.heading*DEG;
        if (paint(slot,p,position-cue.at,room,settle(p,index,cue.at))) { root.visible = true; used++; }
      }
      hideFrom(used);
    },
    clear,
    dispose() {
      if (disposed) return;
      disposed = true; clear();
      for (const {root,brush,cargo,ribbon,sheet} of pool) {
        root.removeFromParent(); ribbon.dispose(); sheet.dispose(); brush.material.dispose(); cargo.material.dispose();
      }
      pool.length = 0;
    },
    stats(out={}) {
      out.drawCalls = draws; out.triangles = triangles; out.particles = particles; out.lights = 0; out.debris = debris;
      return out;
    },
  };
}
