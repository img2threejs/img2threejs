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

// [radial samples, lip subdivisions, dome latitude bands, slots]
const tiers = { mobile: [30, 3, 8, 2], desktop: [56, 5, 14, 3], cinematic: [80, 7, 20, 4] };
const annulusVertex = `
  uniform float radius, width, lift, age, key;
  varying vec3 field;
  const float tau=6.28318530718;
  void main() {
    float a=uv.x*tau, u=uv.y;
    vec2 direction=vec2(cos(a),sin(a));
    float breakUp = sin(7.*a+key)*.47+sin(17.*a+key*.71)*.28+sin(31.*a-key)*.25;
    float r=max(.002,radius + (u-.67 + .25*breakUp)*width);
    float roll=sin(u*3.14159265)*(.45+.55*max(0.,sin(11.*a+key)*.65+.35));
    field=vec3(direction,u);
    vec3 p=vec3(direction.x*r, .018+roll*lift*(.68+.32*sin(19.*a+key-age*14.)), direction.y*r);
    gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);
  }`;
const annulusFragment = `
  uniform vec3 tint;
  uniform float age, key, gain, grit;
  varying vec3 field;
  float hash(vec2 p) {
    p = fract(p*vec2(.1031,.11369)); p += dot(p,p.yx+19.19); return fract((p.x+p.y)*p.x);
  }
  float noise(vec2 p) {
    vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);
    return mix(mix(hash(i),hash(i+vec2(1,0)),f.x),mix(hash(i+vec2(0,1)),hash(i+vec2(1,1)),f.x),f.y);
  }
  void main() {
    vec2 d=normalize(field.xy); float u=field.z;
    float broken=noise(d*7.+key);
    float tear=noise(d*15. + key*.37);
    float crest=.70+.18*(tear-.5)+.13*(broken-.5);
    float shard=noise(d*47. + key*.64 + u*vec2(5.,-3.));
    float clumps=noise(d*(9.+u*4.) + vec2(key+age*2.,u*5.-age*4.));
    float mask=smoothstep(.43+.13*age,.77,.64*broken+.36*tear);
    float rim=exp(-pow((u-crest)/(mix(.064,.029,age)),2.))*mask;
    float scarf=exp(-pow((u-crest+.05)/.16,2.))*mask;
    float knots=smoothstep(.33,.80,clumps*.75+shard*.25+.24*broken)*sin(u*3.14159265);
    float dust=grit*knots*(.24+.78*(1.-u))*(.68+.32*shard);
    float teeth=smoothstep(.57,.8,shard)*.25*exp(-pow((u-.37)/.18,2.))*mask;
    vec3 rms=mix(vec3(.38,.30,.23),tint,dust*.35+.09);
    vec3 light=mix(tint,vec3(.94,.98,1.),clamp(rim*.85,0.,1.));
    float punch=exp(-age*2.5);
    float energy = punch*(1.09*rim+.29*scarf+teeth);
    vec3 c = mix(rms,light,energy/(energy+dust+.01));
    gl_FragColor=vec4(c,clamp(gain*(dust+energy),0.,.92));
    #include <colorspace_fragment>
  }`;
const domeVertex = `
  varying vec3 dir,n,v;
  void main() {
    dir=position;
    n=normalMatrix*normal;
    vec4 p=modelViewMatrix*vec4(position,1.);
    v=isOrthographic ? vec3(0.,0.,1.) : -p.xyz;
    gl_Position=projectionMatrix*p;
  }`;
const domeFragment = `
  uniform vec3 tint;
  uniform float age,key,gain;
  varying vec3 dir,n,v;
  void main() {
    vec3 p=normalize(dir), nv=normalize(n), eye=normalize(v);
    float fr=pow(1.-abs(dot(nv,eye)),2.8);
    float fold=sin(p.x*27.+p.z*16.+p.y*19.+key-age*25.)*.53
      +sin(p.z*44.-p.x*13.+p.y*31.-key*.7)*.31;
    float refraction=dot(reflect(-eye,nv),normalize(vec3(.22,.96,-.16)));
    float split=exp(-abs(refraction-fold*.12-.76)*17.)-.70*exp(-abs(refraction-fold*.13-.67)*15.);
    float patches=smoothstep(-.72,.66,fold+.30*sin(p.x*8.+p.z*6.+key));
    float silhouette=fr*(.51+.49*patches);
    vec3 glint=mix(tint,vec3(.93,.97,1.),.25+.53*max(0.,split));
    vec3 color=mix(vec3(.018,.026,.041),glint,smoothstep(-.34,.38,split+.31*silhouette));
    float a=(.37*silhouette + .34*abs(split)*(.24+.76*patches)) * smoothstep(0.,.22,p.y);
    gl_FragColor=vec4(color,clamp(gain*a,0.,.56));
    #include <colorspace_fragment>
  }`;
const smooth = (a, b, x) => {
  const t = Math.max(0, Math.min(1, (x-a)/(b-a)));
  return t*t*(3-2*t);
};

export function createShockwave(THREE, parent, { quality = 'desktop', seed = 1, maxActive } = {}) {
  qualityOf(quality);
  const [segments, strips, parallels, capacity] = tiers[quality];
  if (maxActive !== undefined && (!Number.isInteger(maxActive) || maxActive < 1)) throw new RangeError('maxActive must be a positive integer');
  const count = Math.min(maxActive ?? 1, capacity);
  const ringGeometry = new THREE.PlaneGeometry(1,1,segments,strips);
  const domeGeometry = new THREE.SphereGeometry(1,segments,parallels,0,Math.PI*2,0,Math.PI/2);
  const pool = Array.from({length: count}, () => {
    const root=new THREE.Group();
    const materialOptions={ transparent:true, depthWrite:false, toneMapped:false,
      side:THREE.DoubleSide, forceSinglePass:true };
    const ring=new THREE.Mesh(ringGeometry,new THREE.ShaderMaterial({ ...materialOptions,
      vertexShader:annulusVertex, fragmentShader:annulusFragment,
      uniforms:{ radius:{value:0}, width:{value:0}, lift:{value:0}, age:{value:0}, key:{value:0},
        gain:{value:0}, grit:{value:0}, tint:{value:new THREE.Color()} } }));
    const dome=new THREE.Mesh(domeGeometry,new THREE.ShaderMaterial({ ...materialOptions, side:THREE.FrontSide,
      vertexShader:domeVertex, fragmentShader:domeFragment,
      uniforms:{ age:{value:0}, key:{value:0}, gain:{value:0}, tint:{value:new THREE.Color()} } }));
    // Draw the pressure skin before the ground front. Both still depth-test with the scene.
    ring.renderOrder=1; ring.frustumCulled=false; dome.frustumCulled=false;
    root.add(dome,ring); root.visible=false; parent.add(root);
    return { root,ring,dome };
  });
  let active=0, domes=0, disposed=false;
  function hideFrom(i) {
    for (let j=i; j<active; j++) pool[j].root.visible=false;
    active=i;
  }
  function clear() { hideFrom(0); domes=0; }
  return {
    draw(cues, position) {
      if (disposed) return;
      const uses=activeUses(META,cues,position,count);
      domes=0;
      let visible=0;
      for (const {cue,params:p,age,index} of uses) {
        if (age <= 0) continue;
        const t=age/p.duration;
        const key=createRandom(seed ^ Math.imul(index+1,0x9e3779b1))()*53;
        const {root,ring,dome}=pool[visible++];
        const radius=p.radius*(.042+.958*(1-(1-t)**3.9));
        const enter=smooth(0,.065,t);
        const a=enter*(1-smooth(.32,1,t));
        parent.worldToLocal(cue.anchor.getWorldPosition(root.position));
        const u=ring.material.uniforms;
        u.age.value=t; u.key.value=key; u.gain.value=p.intensity*a;
        u.radius.value=radius; u.width.value=p.radius*(.077+.13*Math.exp(-t*4.9));
        u.lift.value=p.radius*.072*(.27+.73*p.dust)*smooth(.0,.095,t)*(1-smooth(.34,1,t));
        u.tint.value.set(p.color); u.grit.value=p.dust;
        const d=dome.material.uniforms;
        d.age.value=t; d.key.value=key; d.tint.value.copy(u.tint.value);
        d.gain.value=p.intensity*enter*(1-smooth(.19,.58,t));
        const domeRadius=radius*(.67+.28*smooth(.01,.30,t));
        dome.scale.set(domeRadius,p.height*(.09+.91*smooth(0,.30,t)),domeRadius);
        dome.visible=d.gain.value>0;
        if (dome.visible) domes++;
        root.visible=true;
      }
      hideFrom(visible);
    },
    clear,
    dispose() {
      if (disposed) return;
      clear(); disposed=true;
      for (const {root,ring,dome} of pool) { root.removeFromParent(); ring.material.dispose(); dome.material.dispose(); }
      ringGeometry.dispose(); domeGeometry.dispose();
    },
    stats() { return { drawCalls:active+domes,
      triangles:(active*ringGeometry.index.count+domes*domeGeometry.index.count)/3, particles:0,lights:0 }; },
  };
}
