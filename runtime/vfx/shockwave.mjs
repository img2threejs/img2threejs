import { activeUses, createRandom, qualityOf } from './core.mjs';

export const META = {
  id: 'shockwave',
  params: {
    duration: { type: 'number', min: 0.12, max: 6, default: 1.35 },
    radius: { type: 'number', min: 0.1, max: 40, default: 5.2 },
    intensity: { type: 'number', min: 0.1, max: 3, default: 1 },
    height: { type: 'number', min: 0.05, max: 12, default: 1.8 },
    dust: { type: 'number', min: 0, max: 1, default: 0.74 },
    color: { type: 'color', default: '#93c8ff' },
  },
};

const tiers = { mobile: [24, 2, 0], desktop: [57, 3, 1], cinematic: [96, 4, 1] };
const noise = `
  float hash(vec2 p) {
    p=fract(p*vec2(.1031,.11369)); p+=dot(p,p.yx+19.19); return fract((p.x+p.y)*p.x);
  }
  float noise(vec2 p) {
    vec2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f);
    return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+1.),f.x),f.y);
  }`;
const front = `
  float speed(vec2 d, float key) {
    return .79 + .23*noise(4.*d+key) + .14*noise(9.*d-key*.67);
  }
  float travel(float t) { return .04+.91*(1.-pow(1.-clamp(t,0.,1.),3.85)); }`;
const edgeVertex = `
  varying vec2 ground;
  uniform float radius;
  void main() {
    ground=position.xy;
    gl_Position=projectionMatrix*modelViewMatrix*vec4(radius*ground.x,.019,radius*ground.y,1.);
  }`;
const edgeFragment = `
  varying vec2 ground;
  uniform float age, key, gain;
  uniform vec3 tint;
  ${noise}
  ${front}
  void main() {
    float r=length(ground); vec2 d=ground/max(.001,r);
    float a=noise(8.*d+key), b=noise(29.*d-key*.43);
    float ridge=travel(age)*speed(d,key) + .024*(a-.5) + .013*(b-.5);
    float tear=smoothstep(.44,.69,.7*a+.3*b);
    float gap=r-ridge;
    float tip=exp(-abs(gap)*224.)*tear;
    float wake=exp(-abs(gap+.034)*31.) * smoothstep(.43,.77,noise(d*54.+key));
    float linger=exp(-r*13.) * exp(-age*67.);
    vec3 hot=mix(tint,vec3(1.,.64,.31),.43+.42*tip);
    gl_FragColor=vec4(hot,clamp(gain*(.86*tip+.31*wake+.62*linger),0.,.86));
    #include <colorspace_fragment>
  }`;
const dustVertex = `
  attribute vec4 puff;
  uniform float age, key, radius, lift;
  varying vec4 cloud;
  varying vec2 grain;
  ${noise}
  ${front}
  void main() {
    float angle=puff.x+key, scatter=puff.y, tier=puff.z;
    vec2 d=vec2(cos(angle),sin(angle));
    float sector=noise(d*6.+key*.73);
    float t=clamp(age-puff.w*.045,0.,1.);
    float swell=sin(pow(t,.74)*2.3);
    float spread=(.095+.19*t)*radius;
    float r=max(.02,radius*travel(t)*speed(d,key)-spread*(.12+.92*scatter));
    float h=lift*(.18+.71*tier)*swell*(.39+.61*sector);
    vec3 c=vec3(d.x*r,h*.43+.015,d.y*r);
    vec4 p=modelViewMatrix*vec4(c,1.);
    vec3 up=modelViewMatrix[1].xyz;
    vec3 eye=isOrthographic ? vec3(0.,0.,1.) : -normalize(p.xyz);
    vec3 right=normalize(cross(up,eye)+vec3(1e-6,0.,0.));
    float slant=dot(right,mat3(modelViewMatrix)*vec3(d.x,0.,d.y));
    float wide=(1.11+1.03*scatter)*spread;
    h=max(h,wide*mix(.16,.44,smoothstep(.12,.5,age)));
    p.xyz+=right*(position.x*wide*length(modelViewMatrix[0].xyz) + slant*position.y*h*.42)
      +up*position.y*h;
    // Equal noise scale on both axes: a wide, low puff must not stretch its texture.
    grain=vec2(position.x*wide,position.y*h)/spread;
    cloud=vec4(position.xy,puff.w*53.+angle,smoothstep(.31,.63,sector)*smoothstep(0.,.040,t));
    gl_Position=projectionMatrix*p;
  }`;
const dustFragment = `
  uniform float age, gain;
  uniform vec3 tint;
  varying vec4 cloud;
  varying vec2 grain;
  ${noise}
  void main() {
    vec2 p=cloud.xy;
    float old=smoothstep(.0,.32,age);
    vec2 q=grain*mix(4.3,2.5,old)+vec2(cloud.z,cloud.z*.26-age*1.4);
    float roll=noise(q*.69);
    float billow=.65*noise(q+vec2(2.3,-1.4)*roll)+.35*noise(q*2.16);
    #if DETAIL == 1
    billow=mix(billow,noise(q*4.11+1.4),.14*(1.-old));
    #endif
    // The rim is eaten by the same noise, and the whole puff softens as it spreads.
    float body=1.-length(p*2.)+(billow-.5)*.75;
    float envelope=smoothstep(0.,mix(.55,1.25,old),body)*(1.-smoothstep(.36,.5,max(abs(p.x),abs(p.y))));
    float clump=mix(smoothstep(.30,.74,billow+.2*envelope),.34+.34*billow,old);
    vec3 shadow=vec3(.037,.024,.019);
    vec3 lit=mix(vec3(.27,.159,.089),tint,.11+.15*exp(-age*9.));
    vec3 color=mix(shadow,lit,mix(smoothstep(.30,.83,.85*billow+.18*p.y),.36+.24*billow+.12*p.y,old));
    gl_FragColor=vec4(color,clamp(gain*cloud.w*envelope*clump*(1.-.15*old),0.,.69));
    #include <colorspace_fragment>
  }`;
const smooth = (a,b,x) => {
  const t=Math.max(0,Math.min(1,(x-a)/(b-a)));
  return t*t*(3-2*t);
};

export function createShockwave(THREE, parent, { quality = 'desktop', seed = 1, maxActive } = {}) {
  qualityOf(quality);
  const [puffs,capacity,detail]=tiers[quality];
  if (maxActive !== undefined && (!Number.isInteger(maxActive) || maxActive < 1)) throw new RangeError('maxActive must be a positive integer');
  const count=Math.min(maxActive ?? 1,capacity);
  const edgeGeometry=new THREE.PlaneGeometry(2.5,2.5);
  const quad=new THREE.PlaneGeometry(1,1);
  const dustGeometry=new THREE.InstancedBufferGeometry();
  dustGeometry.index=quad.index;
  dustGeometry.setAttribute('position',quad.attributes.position);
  dustGeometry.instanceCount=puffs;
  const scatter=new Float32Array(puffs*4);
  const random=createRandom(seed ^ 0xc6ef3720);
  for (let i=0;i<puffs;i++) scatter.set([(i+random()*.87)*Math.PI*2/puffs,random(),random(),random()],i*4);
  dustGeometry.setAttribute('puff',new THREE.InstancedBufferAttribute(scatter,4));
  quad.dispose();
  const pool=Array.from({length:count},()=>{
    const root=new THREE.Group();
    const opts={transparent:true,depthWrite:false,toneMapped:false,side:THREE.DoubleSide,forceSinglePass:true};
    const uniforms={age:{value:0},key:{value:0},gain:{value:0},radius:{value:0},tint:{value:new THREE.Color()}};
    const edge=new THREE.Mesh(edgeGeometry,new THREE.ShaderMaterial({...opts,vertexShader:edgeVertex,
      fragmentShader:edgeFragment,uniforms,blending:THREE.AdditiveBlending}));
    const dust=new THREE.Mesh(dustGeometry,new THREE.ShaderMaterial({...opts,vertexShader:dustVertex,
      fragmentShader:dustFragment,defines:{DETAIL:detail},uniforms:{...uniforms,gain:{value:0},lift:{value:0}}}));
    edge.frustumCulled=dust.frustumCulled=false;
    dust.renderOrder=-1; edge.renderOrder=1;
    root.add(edge,dust); root.visible=false; parent.add(root);
    return {root,edge,dust};
  });
  let active=0,edges=0,clouds=0,disposed=false;
  function clear() {
    for (let i=0;i<active;i++) pool[i].root.visible=false;
    active=edges=clouds=0;
  }
  return {
    draw(cues,position) {
      if (disposed) return;
      const uses=activeUses(META,cues,position,count);
      edges=clouds=0;
      let live=0;
      for (const {cue,params:p,age,index} of uses) {
        if (age<=0) continue;
        const t=age/p.duration;
        const hot=(1-smooth(.045,.17,t))*smooth(0,.018,t);
        const grit=p.dust*(1-smooth(.33,1,t));
        if (hot<=0 && grit<=0) continue;
        const {root,edge,dust}=pool[live++];
        parent.worldToLocal(cue.anchor.getWorldPosition(root.position));
        const u=edge.material.uniforms;
        u.age.value=t; u.key.value=createRandom(seed ^ Math.imul(index+1,0x9e3779b1))()*31;
        u.radius.value=p.radius; u.tint.value.set(p.color); u.gain.value=hot*p.intensity;
        const d=dust.material.uniforms;
        d.gain.value=grit*p.intensity; d.lift.value=p.height;
        edge.visible=hot>0; dust.visible=grit>0;
        edges+=Number(edge.visible); clouds+=Number(dust.visible);
        root.visible=true;
      }
      for (let i=live;i<active;i++) pool[i].root.visible=false;
      active=live;
    },
    clear,
    dispose() {
      if (disposed) return;
      clear(); disposed=true;
      for (const {root,edge,dust} of pool) { root.removeFromParent(); edge.material.dispose(); dust.material.dispose(); }
      edgeGeometry.dispose(); dustGeometry.dispose();
    },
    stats() { return {drawCalls:edges+clouds,triangles:2*(edges+clouds*puffs),particles:clouds*puffs,lights:0}; },
  };
}
