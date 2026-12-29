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
const TIERS = { mobile: [28, 18, 108, 570, 178, 21], desktop: [56, 24, 272, 3150, 510, 78], cinematic: [76, 32, 410, 5150, 760, 136] };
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
  varying float phase;
  void main() {
    vec4 p = modelViewMatrix * vec4(position, 1.);
    mat3 mv = mat3(modelViewMatrix);
    vec3 t = mv * tangent;
    vec3 eye = isOrthographic ? vec3(0., 0., 1.) : -normalize(p.xyz);
    vec3 side = cross(t, eye);
    if (ink.w < .5) side = cross(t, mv * vec3(-bank.x, bank.y, .18));
    if (ink.w > 2.5) side = cross(t, mv * vec3(0., 1., 0.));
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
  varying float phase;
  ${noise}
  void main() {
    float x = brush.x, f = brush.y;
    float n = noise(vec2(f*13. + phase*12., x*2.8 - time*3.));
    float teeth = noise(vec2(f*48. - time*5., phase*17.));
    float a;
    vec3 rgb;
    if (brush.w < 1.5) {
      float edge = .56 + .20*n + .03*teeth;
      float inner = -.63 + .28*n + .21*teeth;
      float surface = smoothstep(inner-.09, inner+.08, x) * (1. - smoothstep(edge, edge+.19, x));
      float lip = exp(-84. * pow(x-edge+.07, 2.));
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
    } else {
      float r = abs(x + .24*(n-.5));
      float edge = exp(-140.*pow(r-.53,2.));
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
  varying vec2 uvPiece;
  varying vec4 look;
  varying float shine;
  void main() {
    uvPiece = position.xy;
    float kind = pieceShape.x;
    vec4 center = modelViewMatrix * vec4(centerSize.xyz, 1.);
    if (kind < .5) {
      vec2 along = (modelViewMatrix * vec4(spin.xyz, 0.)).xy;
      along = length(along) > .001 ? normalize(along) : vec2(0.,1.);
      vec2 yz = vec2(position.x, position.y * spin.w);
      float scale = centerSize.w * length(modelViewMatrix[0].xyz);
      #ifdef WIND_MOBILE
        // Near-plane dust must not grow into a stack of viewport-sized transparent quads.
        if (kind > -.5 && !isOrthographic) scale = min(scale, max(0.,-center.z) * .29 / projectionMatrix[0][0]);
      #endif
      center.xy += (along * yz.y + vec2(along.y,-along.x)*yz.x) * scale;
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
  uniform float time;
  varying vec2 uvPiece;
  varying vec4 look;
  varying float shine;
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
      float r = dot(q,q);
      if (r > 1.05) discard;
      vec2 uv = q*vec2(3.1,4.2) + look.z*31. + vec2(-.42,.63)*time;
      #ifdef WIND_MOBILE
        float n = noise(uv);
        float lambert = clamp(.39 - .23*q.x + .2*q.y + .26*(n-.5),.05,.73);
      #else
        float n = .66*noise(uv)+.34*noise(uv*2.68+4.3);
        float lambert = clamp(.33 - .25*q.x + .2*q.y + .95*(noise(uv+vec2(-.34,.59))-n),.05,.73);
      #endif
      float billow = clamp(1.09 - r*1.08 + (n-.59)*1.32,0.,1.);
      alpha = look.y * smoothstep(.02,.73,billow) * (1.-smoothstep(.74,1.02,r));
      rgb = mix(dustTint*.12,mix(dustTint*1.43,tint,.17),lambert + .24*look.w);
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
    if (alpha < .009) discard;
    gl_FragColor = vec4(rgb, alpha);
    #include <colorspace_fragment>
  }
`;

// Each load samples the same analytic field as its long brush strokes.
function flow(out, look, p, t, cross, layer, lift, lag, sinRoll, cosRoll) {
  const u = clamp(t / p.duration), { radius:r, height, speed } = p;
  if (look === 'whirl') {
    const y = clamp(lift), build = smooth(0, .16, u), release = smooth(.51, .96, u);
    const radius = r * (.25 + .77*y**.91) * (.46+.64*layer) * (.59+.41*build+.34*release);
    const turn = cross + speed*t*(1-.42*u)*(1.62-.83*layer) - 3.3*y;
    return out.set(Math.cos(turn)*radius + y*y*r*.17,
      .031 + height*y*(.54+.46*build), Math.sin(turn)*radius - y*y*r*.29);
  }
  if (look === 'gust') {
    const travel = speed*t/(1+2.4*u);
    const width = r * (.16 + .84*smooth(0, .24, u)) + .32*travel;
    const crest = (.25 + .75*smooth(0,.12,u)) * (1-.58*smooth(.26,.92,u));
    return out.set(cross * width, .024 + Math.max(0,lift)*height*crest,
      travel * (.83 + .38*layer) - r*cross*cross*(.08+.20*smooth(0,.30,u)) - lag);
  }
  const spread = 1 + .25*smooth(0, .52, u), curve = Math.max(0,1-cross*cross);
  const x = cross*r*spread, y = r*(.36*curve + lift*.24);
  return out.set(x*cosRoll-y*sinRoll, y*cosRoll+x*sinRoll, speed*t/(1+1.3*u) - r*.74*cross*cross - lag);
}

export function createWind(THREE, parent, { quality = 'desktop', seed = 1, maxActive = 4, cues = [] } = {}) {
  const tier = qualityOf(quality);
  if (!Number.isInteger(maxActive) || maxActive < 1 || maxActive > 8) throw new RangeError('maxActive must be in [1, 8]');
  for (const cue of cues) if (cue.vfx?.wind) cachedParams(META, cue.vfx.wind);
  const [lanes, segments, ...limits] = TIERS[quality];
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
    const uniforms = {tint:color(),pigment:color(),dustTint:color(),time:{value:0},bank:{value:new THREE.Vector2()}};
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
    // Dust and cargo sit inside the translucent air, not painted over the white leading edge.
    cargo.renderOrder = 4; brush.renderOrder = 5;
    root.add(brush,cargo); root.visible = false; parent.add(root);
    return { root,brush,cargo,ribbon,sheet,positions,tangents,ink,stroke,uniforms,center,shape,spin,
      random:new Float32Array((lanes+capacity)*6),key:-1 };
  });
  const samples = Array.from({length:rows},()=>new THREE.Vector3());
  const pos = new THREE.Vector3(), tangent = new THREE.Vector3(), inverse = new THREE.Matrix4();
  const liveIndices = new Int32Array(maxActive);
  let active = 0, draws = 0, triangles = 0, particles = 0, debris = 0, disposed = false;

  function paint(slot,p,age,room,bigRoom) {
    const {root,ribbon,sheet,positions,tangents,ink,stroke,random,center,shape,spin,uniforms} = slot;
    const {look,radius:r,size,density,opacity,body} = p;
    const u = age/p.duration, blade = look === 'blade', whirl = look === 'whirl', gust = !blade && !whirl;
    const sr = Math.sin(p.roll*DEG), cr = Math.cos(p.roll*DEG);
    const floor = p.floor-root.position.y+.018;
    const energy = opacity * (blade ? (.82+.18*smooth(0,.20,u))*(1-smooth(.28,.78,u)) : whirl
      ? (.39+.61*smooth(0,.15,u))*(1-smooth(.49,.94,u)) : (.77+.23*smooth(0,.115,u))*(1-smooth(.16,.55,u)));
    let streaks = 0;
    const streakLimit = Math.min(room,Math.round(lanes*density));
    for (let i = 0; i < streakLimit; i++) {
      const j = i*6, a = random[j], b = random[j+1], c = random[j+2], d = random[j+3];
      const leading = i < 2, score = blade && i >= 2 && i < 6;
      const pressure = gust && i >= 2 && i < 4;
      const spiral = whirl && i < 6;
      const flash = gust && i >= 4 && i < 12 && u < .057;
      const profile = (blade || gust) && leading ? i : score || pressure ? 3 : 2;
      const power = score ? opacity*smooth(0,.13,u)*(1-smooth(.66,1,u))
        : flash ? opacity*(1-smooth(.006,.057,u)) : energy;
      if (power < .009) continue;
      const width = profile < 2 ? r*(blade ? (i ? .125 : .167) : .033)*body
        : score ? .028+.034*c : pressure ? (.035+.08*b)*body
        : flash ? .035+.03*b : (.030+.126*b)*body*(spiral ? 1.57 : whirl ? 1.2 : .85);
      for (let s = 0; s < rows; s++) {
        const f = s/segments, w = 2*f-1, point = samples[s];
        if (score) {
          const length = Math.min(p.speed*age*.82,4.6);
          const split = i < 4 ? 1 : -1;
          point.set(split*r*(.28+.18*f+c*.08) + .10*Math.sin(f*18.+i),floor+.0007*i,
            length*f - r*.37 + b*.31);
        } else if (blade) {
          const cross = leading ? w : (a*1.5-.75) + w*(.14+.37*b);
          const lag = leading ? r*i*.087 : r*(.12+c*.42 + (.15+.54*b)*(1-f) + u*.64);
          const lift = leading ? .03*i : (d-.5)*(.85+1.45*u) + .18*Math.sin(f*TAU+a*12);
          flow(point,look,p,age,cross,b,lift,lag,sr,cr);
        } else if (whirl) {
          const band = i%4;
          const y = spiral ? .12+i*.119 : .014 + .82*((i*.61803398875)%1);
          flow(point,look,p,age,TAU*a + (spiral ? 3.55+1.11*b : .58+2.19*b)*f,
            spiral ? .74+.26*c : (band+.22+.61*c)/4, y+(.083+.19*d)*f,0,sr,cr);
        } else if (flash) {
          const travel = f*(.25 + d*.93) * (1+u*32);
          point.set(travel*(a*2-1),floor+(.16+.71*b)*travel,travel*(.29+.59*c));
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
        const f = s/segments, tip = Math.sin(Math.PI*f)**.70;
        const fray = .33+.67*smooth(.12,.90,.5+.5*Math.sin(f*(12+16*b)+a*19+u*12));
        const lit = power * tip * (profile < 2 ? (blade ? .89 : .72)+fray*.18
          : (score ? .80 : spiral || flash ? .76+.24*c : .37+.63*c)*fray);
        const k = (streaks*rows+s)*2, point = samples[s];
        tangent.subVectors(samples[Math.min(segments,s+1)],samples[Math.max(0,s-1)]);
        for (let side = 0; side < 2; side++) {
          positions.setXYZ(k+side,point.x,point.y,point.z);
          tangents.setXYZ(k+side,tangent.x,tangent.y,tangent.z);
          ink.setXYZW(k+side,side*2-1,size*width*(.18+.82*tip),lit,profile);
          stroke.setXY(k+side,f,a);
        }
      }
      streaks++;
    }
    ribbon.setDrawRange(0,streaks*segments*6);
    slot.brush.visible = streaks > 0;
    if (streaks) {
      positions.needsUpdate = tangents.needsUpdate = ink.needsUpdate = stroke.needsUpdate = true;
      draws++; triangles += streaks*segments*2;
    }

    let pieces = 0, large = 0, offset = lanes;
    // Layer in render order, but reserve proportional room for the visible carriers when shared capacity is tight.
    const ratio = Math.min(1,(room-streaks)/(capacity*density));
    for (let layer = 0; layer < limits.length; layer++) {
      const dust = layer === 0, fleck = layer === 1, stone = layer === 3;
      const count = Math.round(limits[layer]*density*ratio*(stone ? p.grit : 1));
      for (let i = 0; i < count && pieces+streaks < room; i++) {
        const j = (offset+i)*6, a=random[j], b=random[j+1], c=random[j+2], d=random[j+3], e=random[j+4], f=random[j+5];
        const birth = b * (blade ? .22 : whirl ? .23 : .104);
        const life = (dust || stone || !fleck ? .69 : .48) + .49*e;
        const progress = (u-birth)/life;
        if (progress < 0 || progress >= 1) continue;
        const alpha = opacity*smooth(0,dust ? .09 : .065,progress)*(1-smooth(dust ? .57 : .63,1,progress));
        if (alpha < .006) continue;
        const half = dust ? size*body*(.14+.46*c*c)*(whirl || blade ? .78 : 1.12)*(.64+progress*.84)
          : fleck ? Math.min(.095,size*(.006+.027*c*c))
          : size*(stone ? .073+.112*c*c : .022+.053*c*c)*(i%13 === 0 && !stone ? 1.90 : 1);
        const big = !dust && !fleck && half >= .104;
        if (big && large >= bigRoom) continue;
        const release = smooth(whirl ? .37 : .25,.96,progress);
        let vx, vy, vz, stretch;
        if (whirl) {
          const y = dust && i%3 === 0 ? .012+.12*d : (.08+.91*d)*smooth(0,.31,progress);
          flow(pos,look,p,age,a*TAU,.19+.81*f,y,0,sr,cr);
          const eject = 1+(dust ? 1.25 : 1.95)*release;
          vx = -pos.z*a; vz = pos.x*a; vy = (.26+.96*c)*(1-release);
          pos.x *= eject; pos.z *= eject;
          pos.y = floor + pos.y*(1-.84*release);
          stretch = dust ? 1.03+c*.52 : 3.8+8.0*f;
        } else if (blade) {
          const floorLoad = dust || stone || i%4 === 0;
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
          stretch = dust ? 1.18+.71*b : 3.2+10.4*f;
        } else {
          const cross = (2*a-1)*(1+.43*release);
          const wake = dust && i%4 === 0;
          const drift = wake ? .38+.21*d : .64+.36*d;
          flow(pos,look,p,age*drift,cross,b,dust && !wake ? .043+.38*c*c : .052+.24*c,
            r*(.055+.46*f)*progress,sr,cr);
          const rise = Math.sin(Math.PI*progress)**1.35;
          pos.y = floor + Math.max(half*.41,pos.y*(1-.73*release) + rise*c*(dust ? .57 : 2.23));
          if (!dust) pos.z += (stone ? .79 : 1.48)*release*e;
          vx = cross*(.63+.49*f); vz = .52+1.01*b; vy = (c-.29)*(.82-release);
          stretch = dust ? 1.06+.49*c : 5.4+13*f;
        }
        const landed = pos.y < floor+half*.34;
        center.setXYZW(pieces,pos.x,Math.max(floor+half*.34,pos.y),pos.z,half);
        shape.setXYZW(pieces,dust ? 0 : fleck ? -1 : stone ? 3 : p.carried === 'leaves' ? 2 : 1,
          alpha*(dust ? (.20+.28*e)*(1-.54*progress) : fleck ? .49 : .99),e,1-release);
        if (dust || fleck) spin.setXYZW(pieces,vx,vy,vz,stretch);
        else {
          const t = age*(4.2+9.8*f);
          spin.setXYZW(pieces,landed ? Math.PI*.5 : a*TAU+t,landed ? 0 : d*TAU-t*.68,
            b*TAU+(landed ? 0 : t*.40),landed ? 0 : (.23+.22*c)*Math.sin(e*TAU+t));
        }
        pieces++; if (big) large++;
      }
      offset += limits[layer];
    }
    sheet.instanceCount = pieces;
    slot.cargo.visible = pieces > 0;
    if (pieces) {
      center.needsUpdate = shape.needsUpdate = spin.needsUpdate = true;
      draws++; triangles += pieces*8;
    }
    uniforms.tint.value.set(p.color); uniforms.pigment.value.set(p.carriedColor);
    uniforms.dustTint.value.set(p.dustColor); uniforms.time.value = age; uniforms.bank.value.set(sr,cr);
    particles += streaks+pieces; debris += large;
    return streaks+pieces > 0;
  }

  function hideFrom(count) {
    for (let i = count; i < active; i++) pool[i].root.visible = false;
    active = count;
  }
  function clear() { hideFrom(0); draws = triangles = particles = debris = 0; }
  return {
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
      if (count) {
        parent.updateWorldMatrix(true,false);
        inverse.copy(parent.matrixWorld).invert();
      }
      for (let i = Math.max(0,count-maxActive); i < count; i++) {
        const index = liveIndices[i%maxActive], cue = cues[index], p = cachedParams(META,cue.vfx.wind);
        const room = Math.min(tier.particles,remaining.particles)-particles;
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
        const bigRoom = Math.max(0,Math.min(tier.debris,remaining.debris)-debris);
        if (paint(slot,p,position-cue.at,room,bigRoom)) { root.visible = true; used++; }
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
