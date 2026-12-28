import { activeUses, createRandom, qualityOf } from './core.mjs';

export const META = {
  id: 'energy',
  params: {
    duration: { type: 'number', min: 0.1, max: 10, default: 1.55 },
    radius: { type: 'number', min: 0.05, max: 20, default: 1.42 },
    intensity: { type: 'number', min: 0.1, max: 3, default: 1 },
    flow: { type: 'number', min: 0, max: 6, default: 1.25 },
    shape: { type: 'enum', values: ['socket', 'hammer', 'vortex'], default: 'socket' },
    color: { type: 'color', default: '#8466ff' },
  },
};

// [lanes, segments, motes, slots]
const tiers = { mobile: [9, 8, 18, 2], desktop: [16, 13, 43, 3], cinematic: [24, 18, 78, 4] };
const laneVertex = `
  attribute vec3 tangent, ribbon;
  varying vec2 beam;
  void main() {
    vec4 p=modelViewMatrix*vec4(position,1.);
    vec3 eye=isOrthographic ? vec3(0.,0.,1.) : -normalize(p.xyz);
    vec3 side=cross(mat3(modelViewMatrix)*tangent,eye);
    if(dot(side,side)<1e-10) side=vec3(1.,0.,0.);
    p.xyz+=normalize(side)*length(modelViewMatrix[0].xyz)*ribbon.x*ribbon.y;
    beam=vec2(ribbon.x,ribbon.z);
    gl_Position=projectionMatrix*p;
  }`;
const laneFragment = `
  uniform vec3 tint;
  varying vec2 beam;
  void main() {
    float x=abs(beam.x);
    float core=1.-smoothstep(.05,.21,x);
    float halo=exp(-x*x*4.)*(1.-smoothstep(.7,1.,x));
    gl_FragColor=vec4(mix(tint,vec3(.94,.97,1.),core*.79),min(1.,beam.y*(.25*halo+.9*core)));
    #include <colorspace_fragment>
  }`;
const moteVertex = `
  attribute float glow;
  varying float power;
  void main() {
    vec4 p=modelViewMatrix*vec4(position,1.);
    power=glow;
    gl_PointSize=clamp((16.+42.*min(glow,1.))/max(1.,-p.z),1.,8.);
    gl_Position=projectionMatrix*p;
  }`;
const moteFragment = `
  uniform vec3 tint;
  varying float power;
  void main() {
    vec2 p=gl_PointCoord-.5;
    float r=dot(p,p)*4.;
    gl_FragColor=vec4(mix(tint,vec3(.84,.95,1.),max(0.,1.-2.*r)),power*pow(max(0.,1.-r),2.5));
    #include <colorspace_fragment>
  }`;
const lensVertex = `
  varying vec2 q;
  void main() {
    q=position.xy;
    vec4 p=modelViewMatrix*vec4(0.,0.,0.,1.);
    p.xy+=position.xy*length(modelViewMatrix[0].xyz);
    gl_Position=projectionMatrix*p;
  }`;
const lensFragment = `
  varying vec2 q;
  uniform vec3 tint;
  uniform float clock, opacity;
  void main() {
    vec2 p=q;
    float tilt=.13+.19*sin(clock*2.7);
    p=mat2(cos(tilt),-sin(tilt),sin(tilt),cos(tilt))*p;
    float a=atan(p.y,p.x), r=length(p);
    float wave=sin(3.*a+clock*9.)*.025+sin(7.*a-clock*11.)*.011;
    float edge=abs(r-.43-wave);
    float lane=abs(length(p*vec2(.69,2.9))-.515 + .07*sin(3.*a-clock*7.));
    float rim=exp(-edge*192.);
    float corona=exp(-edge*15.);
    float disk=exp(-lane*64.)*smoothstep(.0,.12,abs(p.x)-.20);
    float shadow=1.-smoothstep(.40+wave,.448+wave,r);
    float ripple=exp(-abs(r-.63-.05*sin(5.*a+clock*6.))*37.)*(.55+.45*cos(2.*a+clock*2.));
    float top=.45+.55*pow(max(0.,.5+.5*cos(a+1.05)),3.);
    vec3 color=tint*(.12*corona+.6*ripple+1.1*disk)+(rim*top+disk*.58)*vec3(1.7,1.1,2.6);
    float alpha=max(shadow, min(1., .47*corona+.78*rim+.45*ripple+disk*.68));
    gl_FragColor=vec4(color*(1.-shadow*.99), opacity*alpha);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
  }`;
const smooth = (a,b,x) => {
  const t=Math.max(0,Math.min(1,(x-a)/(b-a)));
  return t*t*(3-2*t);
};
const tau=2*Math.PI;

export function createEnergy(THREE, parent, { quality = 'desktop', seed = 1, maxActive } = {}) {
  const limits=qualityOf(quality);
  const [lanes,segments,maxMotes,capacity]=tiers[quality];
  if (maxActive !== undefined && (!Number.isInteger(maxActive) || maxActive < 1)) throw new RangeError('maxActive must be a positive integer');
  const count=Math.min(maxActive ?? 1,capacity);
  const motes=Math.min(maxMotes,Math.floor(limits.particles/count));
  const stride=segments+1;
  const samples=Array.from({length:stride},()=>new THREE.Vector3());
  const tangent=new THREE.Vector3(), inverseParent=new THREE.Quaternion();
  const indices=new Uint16Array(lanes*segments*6);
  for (let i=0,j=0;i<lanes;i++) for(let s=0;s<segments;s++,j+=6) {
    const k=(i*stride+s)*2;
    indices.set([k,k+1,k+2,k+2,k+1,k+3],j);
  }
  const dynamic=(n,k)=>new THREE.BufferAttribute(new Float32Array(n*k),k).setUsage(THREE.DynamicDrawUsage);
  const lensGeometry=new THREE.PlaneGeometry(2,2);
  const pool=Array.from({length:count},()=>{
    const root=new THREE.Group(), ribbon=new THREE.BufferGeometry(), particles=new THREE.BufferGeometry();
    for(const key of ['position','tangent','ribbon']) ribbon.setAttribute(key,dynamic(lanes*stride*2,3));
    ribbon.setIndex(new THREE.BufferAttribute(indices,1));
    particles.setAttribute('position',dynamic(motes,3)); particles.setAttribute('glow',dynamic(motes,1));
    particles.setDrawRange(0,0);
    const uniforms={tint:{value:new THREE.Color()}};
    const opt={uniforms,transparent:true,depthWrite:false,toneMapped:false,blending:THREE.AdditiveBlending};
    const arcs=new THREE.Mesh(ribbon,new THREE.ShaderMaterial({...opt,vertexShader:laneVertex,fragmentShader:laneFragment,
      side:THREE.DoubleSide,forceSinglePass:true}));
    const dust=new THREE.Points(particles,new THREE.ShaderMaterial({...opt,vertexShader:moteVertex,fragmentShader:moteFragment}));
    const lens=new THREE.Mesh(lensGeometry,new THREE.ShaderMaterial({
      uniforms:{...uniforms, clock:{value:0}, opacity:{value:0}}, vertexShader:lensVertex, fragmentShader:lensFragment,
      depthWrite:false, transparent:true,
    }));
    lens.frustumCulled=arcs.frustumCulled=dust.frustumCulled=false;
    lens.renderOrder=4;
    root.add(arcs,dust,lens); root.visible=false; parent.add(root);
    return {root,arcs,dust,lens,uniforms};
  });
  let active=0,particles=0,particleDraws=0,lensDraws=0,disposed=false;

  function paint(slot, p, t, key) {
    const build=smooth(.02,.65,t);
    const swept=smooth(.59,.71,t), release=smooth(.722,.90,t);
    const flash=Math.exp(-((t-.746)**2)/.00022);
    const vortex = p.shape === 'vortex';
    const shrink = vortex ? 1 - .88*smooth(.30,.90,t) : 1;
    const lens=slot.lens;
    lens.visible=vortex;
    if(vortex) {
      const growth=smooth(0,.24,t);
      lens.scale.setScalar((.23+.55*growth)*(.28+.72*shrink));
      lens.position.y=.27+.15*growth;
      lens.material.uniforms.clock.value=t*p.duration;
      lens.material.uniforms.opacity.value=growth*(1-smooth(.93,1,t));
      lensDraws++;
    }
    const strength = p.intensity * smooth(0,.14,t) * (vortex
      ? (.55 + 1.1*build) * (1-smooth(.91,1,t))
      : (.28+.8*build+.75*flash) * (1-smooth(.81,1,t)));
    const random=createRandom(key);
    const a=slot.arcs.geometry.attributes;
    const time=t*p.flow;
    for (let i=0;i<lanes;i++) {
      const phase=random(), sign=random()<.5?-1:1, angle=tau*random();
      const length=.31+.61*random(), offset=random()-.5;
      const shaft=p.shape==='hammer' && i%4===0;
      const crest=(phase+time*(shaft ? .82 : 1.43))%1;
      for(let j=0;j<=segments;j++) {
        const u=j/segments, v=(u-.5)*2;
        const arch=Math.max(0,1-v*v), wav=(random()-.5)*.09*arch;
        const wobble=wav*(1-.76*swept)+(.12+.28*phase)*release;
        const q=samples[j];
        if (vortex) {
          const theta = angle - time + v*(.94 + length*1.86);
          const r = (.17 + length*(1-.73*u)) * shrink + .37*wobble*shrink;
          q.set(Math.cos(theta)*r, .09 + (.12 + offset*.19 + .36*u)*shrink, Math.sin(theta)*r);
        } else if(shaft) {
          const theta=angle+2.42*v;
          const r=.153+.025*arch+wobble;
          q.set(Math.cos(theta)*r, .62+1.57*(phase*.77+u*.23)+release*.52, Math.sin(theta)*r);
        } else if (p.shape==='hammer') {
          const x=(v*length+offset*(1-length)*1.7)*(.99-.21*swept+.49*release);
          const outer=.455+arch*(.016+.12*phase*(1-swept))+wobble;
          const inner=offset*.72+v*.13*Math.sin(angle)+wav;
          if(i%3===0) q.set(x,sign*outer,inner);
          else q.set(x,inner,sign*outer);
        } else {
          const r=(.44+.38*phase)*(.99-.63*swept+.85*release);
          q.set(Math.cos(angle)*r*v-Math.sin(angle)*wobble,offset*.78+u*.25+wav,
            Math.sin(angle)*r*v+Math.cos(angle)*wobble);
        }
      }
      for(let j=0;j<=segments;j++) {
        const u=j/segments, q=samples[j], k=(i*stride+j)*2;
        const tip=Math.min(1,u*8,(1-u)*8);
        const pulse=Math.exp(-Math.abs(u-crest)*(6+8*swept));
        const lit=strength*tip*(.22+.96*pulse+.73*flash)*(.66+.41*phase);
        const w=(.034+.037*pulse+.045*flash)*(.23+.77*tip)*(.55+.52*phase);
        tangent.subVectors(samples[Math.min(segments,j+1)],samples[Math.max(0,j-1)]);
        for (let s=0;s<2;s++) {
          a.position.setXYZ(k+s,q.x,q.y,q.z);
          a.tangent.setXYZ(k+s,tangent.x,tangent.y,tangent.z);
          a.ribbon.setXYZ(k+s,s*2-1,w,lit);
        }
      }
    }
    a.position.needsUpdate=a.tangent.needsUpdate=a.ribbon.needsUpdate=true;
    const g=slot.dust.geometry, {position,glow}=g.attributes;
    let live=0;
    for(let i=0;i<motes;i++) {
      const a=tau*random(), phase=random(), rate=.58+.84*random(), height=random()*2-1, scale=.8+.9*random();
      const u=(phase+t*rate*(.65+.35*p.flow))%1;
      const power=strength*Math.sin(Math.PI*u)*(.35+.5*phase);
      if(power<.015) continue;
      const radius = vortex ? (.16+.64*(1-u))*shrink
        : (.29+scale*(1-u)**1.7)*(1-.69*swept)+release*(.45+scale)*smooth(.73,.83,t);
      const turn = vortex ? a + 2.8*u - time : a+.9*u+1.17*release;
      const y = vortex ? .18 + (height*.11+.16)*shrink : height*radius*.77+.2+release*.29;
      position.setXYZ(live,Math.cos(turn)*radius,y,Math.sin(turn)*radius);
      glow.setX(live++,Math.min(1,power));
    }
    if(live<g.drawRange.count) {
      position.array.fill(0,live*3,g.drawRange.count*3); glow.array.fill(0,live,g.drawRange.count);
    }
    if(live>0) position.needsUpdate=glow.needsUpdate=true;
    g.setDrawRange(0,live); slot.dust.visible=live>0;
    particles+=live; particleDraws+=Number(live>0);
    slot.uniforms.tint.value.set(p.color);
  }
  function hideFrom(i) {
    for(let j=i;j<active;j++) pool[j].root.visible=false;
    active=i;
  }
  function clear() { hideFrom(0); particles=particleDraws=lensDraws=0; }
  return {
    draw(cues, position) {
      if(disposed) return;
      const uses=activeUses(META,cues,position,count);
      let live=0;
      particles=particleDraws=lensDraws=0;
      if(uses.length) parent.getWorldQuaternion(inverseParent).invert();
      for(const {age,cue,index,params:p} of uses) {
        if(age<=0) continue;
        const slot=pool[live++], {root}=slot;
        parent.worldToLocal(cue.anchor.getWorldPosition(root.position));
        cue.anchor.getWorldQuaternion(root.quaternion).premultiply(inverseParent);
        root.scale.setScalar(p.radius);
        paint(slot,p,age/p.duration,seed ^ Math.imul(index+1,0x9e3779b1));
        root.visible=true;
      }
      hideFrom(live);
    },
    clear,
    dispose() {
      if(disposed) return;
      clear(); disposed=true;
      for(const {root,arcs,dust,lens} of pool) {
        root.removeFromParent(); arcs.geometry.dispose(); arcs.material.dispose(); dust.geometry.dispose(); dust.material.dispose();
        lens.material.dispose();
      }
      lensGeometry.dispose();
    },
    stats() { return {drawCalls:active+particleDraws+lensDraws,triangles:active*lanes*segments*2+lensDraws*2,particles,lights:0}; },
  };
}
