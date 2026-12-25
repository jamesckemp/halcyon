// Per-frame water maps: height+slope, foam (advected), underwater caustics.
import * as THREE from 'three';
import { Pass, rt, U, material, glsl } from './gl.js';
import { CONST, BOTTLE, LIGHTS } from '../shaders/lib.js';
import { Cascade } from './cascades.js';

const COMPOSE = glsl(/* glsl */`in vec2 vUv;out vec4 o;`, CONST, /* glsl */`
uniform sampler2D tA,tB;uniform float uMix;uniform vec2 uGrid;uniform sampler2D tC1;uniform float uL1,uTime,uChop;uniform vec2 uGustOff;
vec4 fetch(ivec2 i){ivec2 g=ivec2(uGrid);i=ivec2(i.x<0?-1-i.x:i.x>=g.x?2*g.x-1-i.x:i.x,i.y<0?-1-i.y:i.y>=g.y?2*g.y-1-i.y:i.y);return mix(texelFetch(tA,i,0),texelFetch(tB,i,0),uMix);}
void main(){vec2 p=vUv*uGrid-.5;ivec2 i=ivec2(floor(p));vec2 f=p-vec2(i);
 vec4 wx=vec4((1.-f.x)*(1.-f.x)*(1.-f.x),4.-6.*f.x*f.x+3.*f.x*f.x*f.x,1.+3.*f.x+3.*f.x*f.x-3.*f.x*f.x*f.x,f.x*f.x*f.x)/6.;
 vec4 wy=vec4((1.-f.y)*(1.-f.y)*(1.-f.y),4.-6.*f.y*f.y+3.*f.y*f.y*f.y,1.+3.*f.y+3.*f.y*f.y-3.*f.y*f.y*f.y,f.y*f.y*f.y)/6.;
 vec4 dx=vec4(-(1.-f.x)*(1.-f.x),-4.*f.x+3.*f.x*f.x,1.+2.*f.x-3.*f.x*f.x,f.x*f.x)*.5;
 vec4 dy=vec4(-(1.-f.y)*(1.-f.y),-4.*f.y+3.*f.y*f.y,1.+2.*f.y-3.*f.y*f.y,f.y*f.y)*.5;
 vec4 a=vec4(0.);float b=0.;
 for(int y=0;y<4;y++)for(int x=0;x<4;x++){vec4 v=fetch(i+ivec2(x-1,y-1));a.x+=v.x*wx[x]*wy[y];a.y+=v.x*dx[x]*wy[y];a.z+=v.x*wx[x]*dy[y];b+=v.w*wx[x]*wy[y];}
 vec2 cell=WDOM.zw/uGrid;a.yz/=cell;vec2 xz=WDOM.xy+vUv*WDOM.zw;
 vec2 q=(xz-uGustOff)/17.;float g=.35+1.25*smoothstep(.25,.8,vnoise(vec3(q,uTime*.07))*.65+.35*vnoise(vec3(q*2.7,uTime*.13+9.)));
 g*=1.+.9*clamp(a.x*uChop,-.6,1.); // short waves ride steeper on the crests (hydrodynamic modulation)
 vec4 c=textureLod(tC1,xz/uL1,0.);
 o=vec4(a.x+c.x*g,a.yz+c.yz*g,b);}`);

const FOAM = glsl(/* glsl */`in vec2 vUv;out vec4 o;`, CONST, /* glsl */`
uniform sampler2D tPrev,tH,tVel;uniform float uDt,uReset,uTime,uWhite;uniform vec2 uWindV;uniform highp sampler3D tHull;uniform mat4 uShipInv;uniform float uShipSpeed;
float sdHull(vec3 p){vec3 q=(uShipInv*vec4(p,1.)).xyz;vec3 u=(q-vec3(-36.,-8.,-8.))/vec3(72.,16.,16.);vec3 c=clamp(u,vec3(.004,.012,.012),vec3(.996,.988,.988));return textureLod(tHull,c,0.).r+length((u-c)*vec3(72.,16.,16.));}
void main(){vec2 xz=WDOM.xy+vUv*WDOM.zw;vec4 h=textureLod(tH,vUv,0.);vec2 v=textureLod(tVel,vUv,0.).yz+uWindV*.02;
 vec2 q=vUv-v*uDt/WDOM.zw;vec4 p=textureLod(tPrev,q,0.);vec2 e=1./vec2(textureSize(tPrev,0));
 vec4 bl=.25*(textureLod(tPrev,q+vec2(e.x,0),0.)+textureLod(tPrev,q-vec2(e.x,0),0.)+textureLod(tPrev,q+vec2(0,e.y),0.)+textureLod(tPrev,q-vec2(0,e.y),0.));
 p=mix(p,bl,saturate(uDt*1.6));
 float sp=length(uWindV);float face=sp>.1?-dot(textureLod(tH,vUv,3.5).yz,uWindV/sp):0.;float src=max(h.w,smoothstep(.185,.30,face)*smoothstep(-.2,.35,h.x)*smoothstep(5.,10.,sp)*.9);float d=sdHull(vec3(xz.x,h.x,xz.y));
 float hull=smoothstep(.9,.0,abs(d-.1))*saturate(length(v)*.55-.18+uShipSpeed*.25)*.8;
 float r=RI_wall(xz);
 // a crest does not break all along its length at once
 vec2 wd=uWindV/max(sp,.1);float tear=smoothstep(.40,.60,.55*vnoise2(vec2(dot(xz,wd)/.7,dot(xz,vec2(-wd.y,wd.x))/2.4))+.45*vnoise2(xz/.5+7.));
 float fresh=max(p.x*exp(-uDt*1.25),saturate(src*1.4*tear));fresh=max(fresh,hull*uWhite);
 float aged=p.y*exp(-uDt*.16)+uDt*(p.x*.55);float bub=p.z*exp(-uDt)+uDt*1.6*(saturate(h.w*1.4)+.3*hull*uWhite);
 fresh=max(fresh,saturate(r)*uWhite*saturate(length(v)*.6-.45)*.7);
 o=vec4(saturate(fresh),saturate(aged),min(bub,.8),0.)*(1.-uReset);}`).replace('void main(){', 'float RI_wall(vec2 xz){float r=RI;float t=clamp((xz.x-SH0)/(SH1-SH0),0.,1.);r+=(RN-RI)*t*t*t*(t*(t*6.-15.)+10.);float w=sqrt(max(r*r-AY*AY,0.));return smoothstep(1.6,.2,w-abs(xz.y));}\nvoid main(){');

const CV = glsl(CONST, /* glsl */`
uniform sampler2D tH;uniform vec3 uDirA;uniform float uDepth;out vec2 vO;out vec2 vN;
void main(){vec2 uv=position.xy;vec2 xz=WDOM.xy+uv*WDOM.zw;vec4 h=textureLod(tH,uv,1.);vec3 n=normalize(vec3(-h.y,1.,-h.z));vec3 L0=refract(-uDirA,vec3(0,1,0),.7502);vec3 L=refract(-uDirA,n,.7502);
 vec2 p=xz+(L.xz/L.y-L0.xz/L0.y)*(-uDepth-h.x)+L0.xz/L0.y*(-uDepth-h.x)-L0.xz/L0.y*(-uDepth);vO=xz;vN=p;vec2 c=(p-WDOM.xy)/WDOM.zw*2.-1.;gl_Position=vec4(c,0.,1.);}`);
const CF = /* glsl */`in vec2 vO;in vec2 vN;out vec4 o;void main(){vec2 a=dFdx(vO),b=dFdy(vO),c=dFdx(vN),d=dFdy(vN);float r=abs(a.x*b.y-a.y*b.x)/max(1e-6,abs(c.x*d.y-c.y*d.x));o=vec4(min(r,9.));}`;

const LIT = glsl(/* glsl */`in vec2 vUv;out vec4 o;`, CONST, LIGHTS, /* glsl */`uniform sampler2D tH,tCaus;
void main(){vec2 xz=WDOM.xy+vUv*WDOM.zw;vec3 p=vec3(xz.x,textureLod(tH,vUv,0.).x+.05,xz.y);float s=mix(1.,shadowTap(tShA,uMatA,p,.0075,.003,0.),.62);o=vec4(s,s*textureLod(tCaus,vUv,0.).r,0.,1.);}`);

export class WaterState {
  constructor({ nx, nz, W = 1024, H = 512, shared }) {
    this.nx = nx; this.nz = nz; this.off = shared.uGustOff.value;
    const tex = () => { const t = new THREE.DataTexture(new Float32Array(nx * nz * 4), nx, nz, THREE.RGBAFormat, THREE.FloatType); t.minFilter = t.magFilter = THREE.LinearFilter; t.needsUpdate = true; return t; };
    this.tA = tex(); this.tB = tex();
    this.h = rt(W, H, { generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter });
    this.f0 = rt(W, H, { generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter }); this.f1 = this.f0.clone();
    this.caus = rt(1024, 512, { generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter });
    this.lit = rt(512, 256, { generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter }); this.litPass = new Pass(LIT, { tH: U(this.h.texture), tCaus: U(this.caus.texture), ...Object.fromEntries('uDirA uColA uDirB uColB uSoftA uSoftB tShA tShB uMatA uMatB uFlashPos uFlashCol'.split(' ').map(k => [k, shared[k]])) });
    this.c1 = new Cascade({ L: 29, kLo: 2.0, kHi: 14 });
    this.c2 = new Cascade({ L: 5.3, kLo: 14, kHi: 145 });
    this.compose = new Pass(COMPOSE, { tA: U(this.tA), tB: U(this.tB), uMix: U(1), uGrid: U(new THREE.Vector2(nx, nz)), tC1: U(this.c1.out.texture), uL1: U(29), uTime: U(0), uChop: U(0.2), uGustOff: shared.uGustOff });
    this.foam = new Pass(FOAM, { tPrev: U(null), tH: U(this.h.texture), tVel: U(this.tB), uDt: U(0), uReset: U(1), uTime: U(0), uWhite: U(1), uWindV: U(new THREE.Vector2()), tHull: shared.tHull, uShipInv: shared.uShipInv, uShipSpeed: U(0) });
    const g = new THREE.PlaneGeometry(1, 1, 640, 320); g.translate(0.5, 0.5, 0);
    this.cm = material({ vertexShader: CV, fragmentShader: CF, uniforms: { tH: U(this.h.texture), uDirA: shared.uDirA, uDepth: U(7) }, depthTest: false, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, blendEquation: THREE.AddEquation, side: THREE.DoubleSide });
    this.cs = new THREE.Scene(); const m = new THREE.Mesh(g, this.cm); m.frustumCulled = false; this.cs.add(m); this.cc = new THREE.Camera();
  }
  /** newest solver frame; the one before it stays on the other texture and the two are blended to the display time */
  push(f) { [this.tA, this.tB] = [this.tB, this.tA]; this.tB.image.data.set(f); this.tB.needsUpdate = true; this.compose.u.tA.value = this.tA; this.compose.u.tB.value = this.tB; this.foam.u.tVel.value = this.tB; for (const u of this.velUsers || []) u.value = this.tB; }
  update(r, { time, dt, mix, wind, shipSpeed, Hs, reset }) {
    const sp = Math.hypot(wind[0], wind[1]), dir = sp > 1e-3 ? [wind[0] / sp, wind[1] / sp] : [1, 0];
    this.off.x += wind[0] * dt * .55; this.off.y += wind[1] * dt * .55; // the gusts travel with the wind they were given, not with the wind of this instant
    this.c1.spec.u.uKLo.value = 1.30 + .12 * Math.min(1, Math.max(0, (Hs - 2) / 2)); this.c1.update(r, time, sp, dir); this.c2.update(r, time, sp, dir);
    let u = this.compose.u; u.uMix.value = mix; u.uTime.value = time; u.uChop.value = 0.8 / Math.max(Hs, 0.3);
    this.compose.render(r, this.h);
    u = this.foam.u; u.tPrev.value = this.f0.texture; u.uDt.value = Math.min(dt, 0.1); u.uTime.value = time; u.uReset.value = reset ? 1 : 0; u.uWindV.value.set(wind[0], wind[1]); u.uShipSpeed.value = shipSpeed; u.uWhite.value = Math.min(1, sp / 9);
    this.foam.render(r, this.f1); [this.f0, this.f1] = [this.f1, this.f0];
    this.n = (this.n || 0) + 1; if (!reset && this.n > 8 && this.n % 2) return; // light patterns under water move slowly enough for every other frame
    r.setRenderTarget(this.caus); r.setClearColor(0, 0); r.clear(); r.render(this.cs, this.cc); this.litPass.render(r, this.lit);
  }
}
