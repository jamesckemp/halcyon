import * as THREE from 'three';
import { Pass, rt, U } from './gl.js';
import { CONST } from '../shaders/lib.js';
const DOFPRE = /* glsl */`in vec2 vUv;out vec4 o;uniform sampler2D tC,tD;uniform float uNear,uFar,uFocus,uAp,uMax;
// alpha 0 marks props that are drawn again in front of the glass: they stay out of the blur
void main(){ivec2 p=ivec2(gl_FragCoord.xy)*2;vec3 s=vec3(0.);float w=0.,b=0.;for(int i=0;i<4;i++){ivec2 q=p+ivec2(i&1,i>>1);vec4 c=texelFetch(tC,q,0);float z=texelFetch(tD,q,0).r;float d=z>.9999?2600.:uNear*uFar/(uFar-z*(uFar-uNear));float k=c.a<.5?0.:clamp(uAp*(d-uFocus)/d,-uMax,uMax);b+=k;s+=min(c.rgb,vec3(40.));w+=1.;}o=vec4(s/w,b*.25);}`;
const DOF = /* glsl */`in vec2 vUv;out vec4 o;${CONST}
uniform sampler2D t;uniform float uMax;uniform int uN;uniform vec2 uPx;
void main(){vec4 m=textureLod(t,vUv,0.);float c0=m.a,a0=abs(c0);vec3 s=m.rgb;float w=1.;float rot=ign(gl_FragCoord.xy)*6.283;int N=uN;float R=uMax;
 // near-field blur may spill over sharp neighbours, far-field may not
 for(int i=0;i<N;i++){float r=sqrt((float(i)+.5)/float(N));float th=float(i)*2.39996323+rot;vec4 v=textureLod(t,vUv+vec2(cos(th),sin(th))*(r*R)*uPx,0.);float c=v.a;float ac=c>c0+.5?min(abs(c),a0*2.):abs(c);float k=smoothstep(r*R-1.2,r*R+1.2,ac);s+=v.rgb*k;w+=k;}
 o=vec4(s/w,a0);}`;
// the gather is noisy by design; this second, smaller disc dissolves the noise into smooth bokeh
const DOFFILL = /* glsl */`in vec2 vUv;out vec4 o;${CONST} uniform sampler2D t;uniform vec2 uPx;void main(){vec4 c=textureLod(t,vUv,0.);float a=c.a,r=clamp(a*.3,.0,4.5);vec3 s=c.rgb;float w=1.,m=a;if(r>.3){for(int i=0;i<12;i++){float q=float(i);float k=i<5?.5:1.;float th=q*(i<5?1.2566:.8976)+(i<5?0.:.3);vec4 v=textureLod(t,vUv+vec2(cos(th),sin(th))*r*k*uPx,0.);float g=smoothstep(.2,.7,v.a/max(a,.01));s+=v.rgb*g;w+=g;m+=v.a;}m/=13.;}o=vec4(s/w,m);}`;
const DOFMIX = /* glsl */`in vec2 vUv;out vec4 o;${CONST} uniform sampler2D tC,tB;void main(){vec4 b=texture(tB,vUv);o=vec4(mix(texture(tC,vUv).rgb,b.rgb,smoothstep(.6,2.2,b.a)),1.);}`;
const DOWN = /* glsl */`in vec2 vUv;out vec4 o;uniform sampler2D t;uniform vec2 uPx;uniform float uFirst;vec3 s(vec2 d){vec3 c=texture(t,vUv+d*uPx).rgb;if(uFirst>.5){float l=max(c.r,max(c.g,c.b));c/=1.+l*.12;}return c;}
void main(){vec3 a=s(vec2(0))*.125;a+=(s(vec2(-1,-1))+s(vec2(1,-1))+s(vec2(-1,1))+s(vec2(1,1)))*.125;a+=(s(vec2(-2,-2))+s(vec2(2,-2))+s(vec2(-2,2))+s(vec2(2,2)))*.03125;a+=(s(vec2(-2,0))+s(vec2(2,0))+s(vec2(0,-2))+s(vec2(0,2)))*.0625;o=vec4(a,1.);}`;
const UP = /* glsl */`in vec2 vUv;out vec4 o;uniform sampler2D t,tBase;uniform vec2 uPx;uniform float uK;void main(){vec2 h=.5*uPx;vec3 a=.25*(texture(t,vUv+h).rgb+texture(t,vUv-h).rgb+texture(t,vUv+vec2(h.x,-h.y)).rgb+texture(t,vUv+vec2(-h.x,h.y)).rgb);o=vec4(texture(tBase,vUv).rgb+a*uK,1.);}`;
const FINAL = /* glsl */`in vec2 vUv;out vec4 o;${CONST}
uniform sampler2D tC,tBloom;uniform float uExp,uBloom,uTime,uVig,uSat,uCon,uFade;uniform vec3 uLift,uGain;uniform vec2 uRes;
vec3 agx(vec3 v){const mat3 m=mat3(.842479062253094,.0423282422610123,.0423756549057051,.0784335999999992,.878468636469772,.0784336,.0792237451477643,.0791661274605434,.879142973793104);v=m*max(v,vec3(0.));v=clamp(log2(max(v,1e-10)),-12.47393,4.026069);v=(v+12.47393)/16.5;
 vec3 x2=v*v,x4=x2*x2;return 15.5*x4*x2-40.14*x4*v+31.96*x4-6.868*x2*v+.4298*x2+.1191*v-.00232;}
vec3 agxEotf(vec3 v){const mat3 m=mat3(1.19687900512017,-.0528968517574562,-.0529716355144438,-.0980208811401368,1.15190312990417,-.0980434501171241,-.0990297440797205,-.0989611768448433,1.15107367264116);v=m*v;return pow(max(v,vec3(0.)),vec3(2.2));}
void main(){vec2 p=vUv-.5;vec2 ca=p*dot(p,p)*.0028;vec3 c=vec3(texture(tC,vUv+ca).r,texture(tC,vUv).g,texture(tC,vUv-ca).b);
 {vec2 e=1./uRes;vec3 n=texture(tC,vUv+vec2(e.x,0.)).rgb,s=texture(tC,vUv-vec2(e.x,0.)).rgb,u=texture(tC,vUv+vec2(0.,e.y)).rgb,d=texture(tC,vUv-vec2(0.,e.y)).rgb;vec3 mn=min(c,min(min(n,s),min(u,d))),mx=max(c,max(max(n,s),max(u,d)));vec3 k=c+(c*4.-n-s-u-d)*.12;c=clamp(k,mn,mx);} // light sharpening that cannot ring
 vec3 b=texture(tBloom,vUv).rgb;c=mix(c,b,uBloom);float r=length(p*vec2(uRes.x/uRes.y,1.)*.92);c*=mix(1.,pow(cos(min(atan(r*.95),1.2)),4.),uVig);
 c*=uExp;c=agx(c);float l=dot(c,vec3(.2126,.7152,.0722));c=pow(c*uGain+uLift*(1.-c),vec3(uCon));c=mix(vec3(dot(c,vec3(.2126,.7152,.0722))),c,uSat);c=agxEotf(c);
 c=mix(12.92*c,1.055*pow(max(c,vec3(0.)),vec3(1./2.4))-.055,step(.0031308,c));
 float g=hash12(gl_FragCoord.xy+fract(uTime)*517.)+hash12(gl_FragCoord.xy*1.37+fract(uTime*1.7)*311.)-1.;c+=g*.013*(1.-.6*saturate(l));
 o=vec4(saturate(c)*uFade,1.);}`;
export class Post {
  constructor() {
    this.pre = new Pass(DOFPRE, { tC: U(null), tD: U(null), uNear: U(1), uFar: U(1), uFocus: U(1), uAp: U(1), uMax: U(30) });
    this.dof = new Pass(DOF, { t: U(null), uMax: this.pre.u.uMax, uN: U(30), uPx: U(new THREE.Vector2()) });
    this.dofFill = new Pass(DOFFILL, { t: U(null), uPx: U(new THREE.Vector2()) });
    this.dofMix = new Pass(DOFMIX, { tC: U(null), tB: U(null) });
    this.down = new Pass(DOWN, { t: U(null), uPx: U(new THREE.Vector2()), uFirst: U(0) });
    this.up = new Pass(UP, { t: U(null), tBase: U(null), uPx: U(new THREE.Vector2()), uK: U(.85) });
    this.final = new Pass(FINAL, { tC: U(null), tBloom: U(null), uExp: U(1), uBloom: U(.045), uTime: U(0), uVig: U(.55), uSat: U(1.08), uCon: U(1.03), uFade: U(1), uLift: U(new THREE.Vector3(.011, .011, .013)), uGain: U(new THREE.Vector3(1, 1, 1)), uRes: U(new THREE.Vector2()) });
  }
  resize(w, h) { this.w = w; this.h = h; this.d?.forEach(t => t.dispose()); this.ups?.forEach(t => t.dispose()); this.half?.dispose(); this.half = rt(w >> 1, h >> 1); this.half2?.dispose(); this.half2 = rt(w >> 1, h >> 1); this.d = []; this.ups = []; let a = w >> 1, b = h >> 1; for (let i = 0; i < 7; i++) { this.d.push(rt(a, b)); this.ups.push(rt(a, b)); a = Math.max(2, a >> 1); b = Math.max(2, b >> 1); } }
  dofRoom(r, src, depth, cam, focus, out) { const u = this.pre.u; u.tC.value = src; u.tD.value = depth; u.uNear.value = cam.near; u.uFar.value = cam.far; u.uFocus.value = focus; const s = this.h / 1080; u.uAp.value = 46 * s * (28 / cam.fov) ** .8 * Math.min(1.35, 330 / focus); u.uMax.value = 24 * s; this.pre.render(r, this.half2); this.dof.u.t.value = this.half2.texture; this.dof.u.uPx.value.set(1 / this.w, 1 / this.h); this.dof.render(r, this.half); this.dofFill.u.t.value = this.half.texture; this.dofFill.u.uPx.value.set(2 / this.w, 2 / this.h); this.dofFill.render(r, this.half2); this.dofMix.u.tC.value = src; this.dofMix.u.tB.value = this.half2.texture; this.dofMix.render(r, out); }
  run(r, src, target) { let t = src, w = this.w, h = this.h; const D = this.down.u; for (let i = 0; i < 7; i++) { D.t.value = t; D.uPx.value.set(1 / w, 1 / h); D.uFirst.value = i === 0 ? 1 : 0; this.down.render(r, this.d[i]); t = this.d[i].texture; w = this.d[i].width; h = this.d[i].height; }
    const Q = this.up.u; let acc = this.d[6].texture; for (let i = 5; i >= 0; i--) { Q.t.value = acc; Q.tBase.value = this.d[i].texture; Q.uPx.value.set(1 / this.d[i + 1].width, 1 / this.d[i + 1].height); this.up.render(r, this.ups[i]); acc = this.ups[i].texture; }
    const f = this.final.u; f.tC.value = src; f.tBloom.value = acc; f.uRes.value.set(this.w, this.h); this.final.render(r, target); }
}
