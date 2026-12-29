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
    bend: { type: 'boolean', default: true },
  },
};

// [lanes, segments, motes, slots]
// Horizon radius of the vortex lens, as a fraction of its billboard half-width.
export const HORIZON = 0.4;
const swirlSegments = { mobile: 40, desktop: 52, cinematic: 64 };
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
  uniform float heart, corewidth;
  varying vec2 beam;
  void main() {
    float x=abs(beam.x);
    float core=1.-smoothstep(.05,corewidth,x);
    float halo=exp(-x*x*4.)*(1.-smoothstep(.7,1.,x));
    gl_FragColor=vec4(mix(tint,vec3(.94,.97,1.),core*heart),min(1.,beam.y*(.25*halo+.9*core)));
    #include <colorspace_fragment>
  }`;
const moteVertex = `
  uniform float pixelRatio;
  attribute float glow;
  varying float power;
  void main() {
    vec4 p=modelViewMatrix*vec4(position,1.);
    power=glow;
    gl_PointSize=pixelRatio*clamp((16.+42.*min(glow,1.))/max(1.,-p.z/length(modelViewMatrix[0].xyz)),1.,8.);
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
  uniform float clock, opacity, refraction;
  uniform sampler2D behind;
  uniform vec2 screen;
  #ifdef SCENE_DEPTH
    uniform sampler2D opaqueDepth;
    uniform vec4 viewport;
    // True when something opaque in front of the lens is in the four texels that filtering reads here, or right beside
    // them: antialiasing lets an object colour the next pixel without reaching its depth sample.
    bool covered(vec2 pixel) {
      vec2 first=floor(pixel-.5)-.5;
      float nearest=1.;
      for(float y=0.;y<4.;y++) for(float x=0.;x<4.;x++)
        nearest=min(nearest,texture2D(opaqueDepth,clamp((first+vec2(x,y)-viewport.xy)/viewport.zw,0.,1.)).r);
      return nearest<gl_FragCoord.z;
    }
  #endif
  float band(float x, float width) { x/=width; return exp(-x*x); }
  void main() {
    const float H=${HORIZON.toFixed(3)};
    float r=max(length(q),1e-4);
    if(r>=1.) discard;
    float a=atan(q.y,q.x), aa=max(fwidth(r),.002);
    float shadow=1.-smoothstep(H-aa,H+aa,r);
    // The far side of the disc is lifted over the pole by the same field that bends the background.
    float ring=band(r-H*1.03,max(.0085,aa*1.1));
    float echo=band(r-H*1.13,max(.010,aa*1.2))*.30;
    float arch=band(r-H*1.36,.050)*smoothstep(-.25,.95,q.y/r)*(.72+.28*sin(r*118.-clock*3.));
    float halo=exp(-max(0.,r-H)*11.)*(1.-shadow)*(1.-smoothstep(.55,.98,r));
    float tilt=-.17+.05*sin(clock*1.7);
    vec2 p=mat2(cos(tilt),-sin(tilt),sin(tilt),cos(tilt))*q;
    float e=length(p*vec2(1.,5.2));
    float lanes=.66+.20*sin(e*61.+a*2.-clock*8.)+.14*sin(e*103.-a*3.+clock*5.);
    float disc=band(e-.69,.125)*lanes*(1.-smoothstep(.86,.98,r));
    float near=1.-smoothstep(-.03,.015,p.y);
    disc*=mix(1.-shadow,1.,near);
    float approach=.55+.75*(1.-smoothstep(-.75,.75,p.x));
    // Light grazing the horizon falls away softly toward the centre.
    float graze=shadow*pow(min(1.,r/H),9.)*(.55+.45*cos(a-2.2));
    vec3 hot=mix(tint,vec3(1.),.72);
    vec3 light=hot*(ring*(1.5+.9*sin(a+.6))+echo)+mix(tint,vec3(1.),.36)*(disc*1.55*approach+arch*.62*approach)
      +tint*(halo*.34+graze*.34);
    gl_FragColor=vec4(light,1.);
    #include <tonemapping_fragment>
    #include <colorspace_fragment>
    float cover=max(shadow,min(1.,max(gl_FragColor.r,max(gl_FragColor.g,gl_FragColor.b))));
    if(refraction>.5) {
      // Pixels already on screen, pulled inward around the horizon; the pull is zero at the billboard rim.
      float pull=H*H/r*.86*(1.-smoothstep(.45,1.,r));
      vec2 source=clamp(gl_FragCoord.xy-q/r*pull/vec2(dFdx(q.x),dFdy(q.y)),.001*screen,.999*screen);
      #ifdef SCENE_DEPTH
        // Light from behind the lens cannot carry the picture of something in front of it.
        if(covered(source)) source=gl_FragCoord.xy;
      #endif
      vec3 sky=texture2D(behind,source/screen).rgb;
      gl_FragColor.rgb+=sky*(1.-shadow)*(1.-.35*halo);
      cover=1.;
    }
    gl_FragColor.a=cover*opacity;
  }`;
const smooth = (a,b,x) => {
  const t=Math.max(0,Math.min(1,(x-a)/(b-a)));
  return t*t*(3-2*t);
};
const tau=2*Math.PI;

export function createEnergy(THREE, parent, { quality = 'desktop', seed = 1, maxActive, depthTexture = null } = {}) {
  const limits=qualityOf(quality);
  const [lanes,segments,maxMotes,capacity]=tiers[quality], swirl=swirlSegments[quality];
  if (maxActive !== undefined && (!Number.isInteger(maxActive) || maxActive < 1)) throw new RangeError('maxActive must be a positive integer');
  const count=Math.min(maxActive ?? 1,capacity);
  const motes=Math.min(maxMotes,Math.floor(limits.particles/count));
  const samples=Array.from({length:Math.max(segments,swirl)+1},()=>new THREE.Vector3());
  const tangent=new THREE.Vector3(), inverseParent=new THREE.Quaternion();
  const indicesFor=segments=>{
    const indices=new Uint16Array(lanes*segments*6);
    for (let i=0,j=0;i<lanes;i++) for(let s=0;s<segments;s++,j+=6) {
      const k=(i*(segments+1)+s)*2;
      indices.set([k,k+1,k+2,k+2,k+1,k+3],j);
    }
    return indices;
  };
  const indices=indicesFor(segments), swirlIndices=indicesFor(swirl);
  const dynamic=(n,k)=>new THREE.BufferAttribute(new Float32Array(n*k),k).setUsage(THREE.DynamicDrawUsage);
  const lensGeometry=new THREE.PlaneGeometry(2,2);
  const ribbonOf=(segments,indices)=>{
    const ribbon=new THREE.BufferGeometry();
    for(const key of ['position','tangent','ribbon']) ribbon.setAttribute(key,dynamic(lanes*(segments+1)*2,3));
    return ribbon.setIndex(new THREE.BufferAttribute(indices,1));
  };
  // Pixels behind the lens. Only the default framebuffer can be copied; other targets keep the unrefracted lens.
  const screen=new THREE.Vector2(), corner=new THREE.Vector2();
  // r165 moved the texture in front of the position; older renderers read the first argument as the position.
  const positionFirst=parseInt(THREE.REVISION,10)<165;
  let behind=null;
  function grab(renderer,uniforms,bend) {
    uniforms.refraction.value=0;
    if(!bend || renderer.getRenderTarget()) return;
    renderer.getDrawingBufferSize(screen);
    if(behind?.image.width!==screen.x || behind.image.height!==screen.y) {
      behind?.dispose();
      behind=new THREE.FramebufferTexture(screen.x,screen.y);
      behind.magFilter=behind.minFilter=THREE.LinearFilter;
    }
    // Three.js skips selecting unit 0 when the copy is still bound there, and would then write into the depth texture.
    renderer.state.activeTexture(renderer.getContext().TEXTURE0);
    if(positionFirst) renderer.copyFramebufferToTexture(corner,behind);
    else renderer.copyFramebufferToTexture(behind);
    if(depthTexture) renderer.getCurrentViewport(uniforms.viewport.value);
    uniforms.behind.value=behind;
    uniforms.refraction.value=1;
  }
  const pool=Array.from({length:count},()=>{
    const root=new THREE.Group(), ribbon=ribbonOf(segments,indices), particles=new THREE.BufferGeometry();
    particles.setAttribute('position',dynamic(motes,3)); particles.setAttribute('glow',dynamic(motes,1));
    particles.setDrawRange(0,0);
    const uniforms={tint:{value:new THREE.Color()}, heart:{value:.79}, corewidth:{value:.21}, pixelRatio:{value:1}};
    const opt={uniforms,transparent:true,depthWrite:false,toneMapped:false,blending:THREE.AdditiveBlending};
    const arcs=new THREE.Mesh(ribbon,new THREE.ShaderMaterial({...opt,vertexShader:laneVertex,fragmentShader:laneFragment,
      side:THREE.DoubleSide,forceSinglePass:true}));
    const dust=new THREE.Points(particles,new THREE.ShaderMaterial({...opt,vertexShader:moteVertex,fragmentShader:moteFragment}));
    const lens=new THREE.Mesh(lensGeometry,new THREE.ShaderMaterial({
      uniforms:{tint:uniforms.tint, clock:{value:0}, opacity:{value:0}, refraction:{value:0}, behind:{value:null}, screen:{value:screen},
        ...(depthTexture && {opaqueDepth:{value:depthTexture}, viewport:{value:new THREE.Vector4()}})},
      defines:depthTexture ? {SCENE_DEPTH:1} : {}, vertexShader:lensVertex, fragmentShader:lensFragment,
      depthWrite:false, transparent:true,
    }));
    dust.onBeforeRender=renderer=>{ uniforms.pixelRatio.value=renderer.getPixelRatio(); };
    lens.name='Event horizon';
    const slot={root,arcs,dust,lens,uniforms,ribbon,swirl:null,bend:true};
    lens.onBeforeRender=renderer=>grab(renderer,lens.material.uniforms,slot.bend);
    lens.frustumCulled=arcs.frustumCulled=dust.frustumCulled=false;
    lens.renderOrder=4;
    root.add(arcs,dust,lens); root.visible=false; parent.add(root);
    return slot;
  });
  let active=0,particles=0,particleDraws=0,lensDraws=0,ribbonTriangles=0,disposed=false;

  // One stream of the vortex: a continuous spiral that climbs from the floor into the horizon, thinning all the way.
  function spiral({arcs,lens},{i,angle,phase,length,offset,crest,shrink,time,strength}) {
    const {position,tangent:direction,ribbon}=arcs.geometry.attributes;
    const mouth=lens.scale.x*HORIZON*1.02, outer=mouth+(.26+.70*length)*shrink;
    const turn=2.5+2.3*phase, start=angle-time*(.72+.35*phase), low=.018+.05*(offset+.5);
    for(let j=0;j<=swirl;j++) {
      const u=j/swirl, fall=(1-u)**1.55, theta=start-turn*u, r=mouth+(outer-mouth)*fall;
      samples[j].set(Math.cos(theta)*r, low+(lens.position.y*(1+.24*offset)-low)*u**2.3, Math.sin(theta)*r);
    }
    for(let j=0;j<=swirl;j++) {
      const u=j/swirl, q=samples[j], k=(i*(swirl+1)+j)*2;
      const pulse=Math.exp(-((u-crest)**2)*38), enter=smooth(0,.30,u), leave=1-smooth(.90,1,u);
      const lit=strength*enter*leave*(.13+.60*pulse+.22*u)*(.45+.55*phase);
      const w=(.0048+.032*(1-u)**1.25*(.5+.5*phase))*(.12+.88*enter)*(.42+.58*shrink);
      tangent.subVectors(samples[Math.min(swirl,j+1)],samples[Math.max(0,j-1)]);
      for(let s=0;s<2;s++) {
        position.setXYZ(k+s,q.x,q.y,q.z);
        direction.setXYZ(k+s,tangent.x,tangent.y,tangent.z);
        ribbon.setXYZ(k+s,s*2-1,w,lit);
      }
    }
  }
  function paint(slot, p, t, key) {
    const build=smooth(.02,.65,t);
    const swept=smooth(.59,.71,t), release=smooth(.722,.90,t);
    const flash=Math.exp(-((t-.746)**2)/.00022);
    const vortex = p.shape === 'vortex';
    const shrink = vortex ? 1 - .88*smooth(.30,.90,t) : 1;
    const lens=slot.lens;
    lens.visible=vortex;
    slot.bend=p.bend;
    if(vortex) slot.swirl ??= ribbonOf(swirl,swirlIndices);
    slot.arcs.geometry=vortex ? slot.swirl : slot.ribbon;
    slot.uniforms.heart.value=vortex ? .55 : .79;
    slot.uniforms.corewidth.value=vortex ? .52 : .21;
    const segs=vortex ? swirl : segments;
    ribbonTriangles+=lanes*segs*2;
    if(vortex) {
      const growth=smooth(0,.24,t), sink=smooth(.42,.96,t);
      lens.scale.setScalar((.14+.46*growth)*(.24+.76*shrink)*(1-.84*smooth(.84,1,t)));
      lens.position.y=.40-.30*sink;
      lens.material.uniforms.clock.value=t*p.duration;
      lens.material.uniforms.opacity.value=growth*(1-smooth(.965,1,t));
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
      if(vortex) {
        spiral(slot,{i,angle,phase,length,offset,crest,shrink,time,strength});
        continue;
      }
      for(let j=0;j<=segments;j++) {
        const u=j/segments, v=(u-.5)*2;
        const arch=Math.max(0,1-v*v), wav=(random()-.5)*.09*arch;
        const wobble=wav*(1-.76*swept)+(.12+.28*phase)*release;
        const q=samples[j];
        if(shaft) {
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
        const u=j/segments, q=samples[j], k=(i*(segments+1)+j)*2;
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
      const radius = vortex ? lens.scale.x*HORIZON + (.05+.72*(1-u)**1.4)*shrink
        : (.29+scale*(1-u)**1.7)*(1-.69*swept)+release*(.45+scale)*smooth(.73,.83,t);
      const turn = vortex ? a + 2.8*u - time : a+.9*u+1.17*release;
      const y = vortex ? .03 + (lens.position.y-.03)*u*u + height*.06*shrink : height*radius*.77+.2+release*.29;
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
  function clear() { hideFrom(0); particles=particleDraws=lensDraws=ribbonTriangles=0; }
  return {
    draw(cues, position) {
      if(disposed) return;
      const uses=activeUses(META,cues,position,count);
      let live=0;
      particles=particleDraws=lensDraws=ribbonTriangles=0;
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
      for(const {root,arcs,dust,lens,ribbon,swirl} of pool) {
        root.removeFromParent(); ribbon.dispose(); swirl?.dispose(); arcs.material.dispose(); dust.geometry.dispose(); dust.material.dispose();
        lens.material.dispose();
      }
      lensGeometry.dispose(); behind?.dispose(); behind=null;
    },
    stats() { return {drawCalls:active+particleDraws+lensDraws,triangles:ribbonTriangles+lensDraws*2,particles,lights:0}; },
  };
}
