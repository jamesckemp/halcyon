// Tiling procedural textures generated once on the GPU.
import * as THREE from 'three';
import { Pass, rt, U } from './gl.js';
import { CONST } from '../shaders/lib.js';
const N = /* glsl */`in vec2 vUv;out vec4 o;${CONST}
float tn(vec2 p,float P){vec2 i=floor(p),f=fract(p);f=f*f*f*(f*(f*6.-15.)+10.);
#define H(a,b) hash12(mod(i+vec2(a,b),P)+P*1.37)
 return mix(mix(H(0,0),H(1,0),f.x),mix(H(0,1),H(1,1),f.x),f.y);}
float fbm(vec2 p,float P){float a=.5,s=0.;for(int i=0;i<6;i++){s+=a*tn(p,P);p*=2.;P*=2.;a*=.5;}return s;}
vec3 vor(vec2 p,float P){vec2 c=floor(p),f=fract(p);float a=9.,b=9.;float id=0.;for(int y=-1;y<=1;y++)for(int x=-1;x<=1;x++){vec2 g=vec2(x,y);vec2 h=hash22(mod(c+g,P)+P*.77);vec2 d=g+h-f;float l=dot(d,d);if(l<a){b=a;a=l;id=h.x;}else b=min(b,l);}return vec3(sqrt(a),sqrt(b),id);}
`;
const FOAM = N + /* glsl */`void main(){vec2 u=vUv;vec2 w=vec2(fbm(u*6.,6.),fbm(u*6.+3.,6.))-.5;
 float e=0.,s=0.,A=.5;float P=7.;for(int i=0;i<4;i++){vec3 v=vor(u*P+w*(1.4),P);float wall=1.-smoothstep(.0,.22+.05*float(i),v.y-v.x);e+=A*wall*(.6+.4*v.z);s+=A;P*=2.13;P=floor(P);A*=.62;}e/=s;
 float big=fbm(u*5.+w,5.);vec3 l=vor(u*5.+w*2.6,5.);float lace=1.-smoothstep(.0,.16+.12*big,l.y-l.x);vec3 l2=vor(u*13.+w*2.,13.);lace=max(lace*.9,(1.-smoothstep(0.,.13,l2.y-l2.x))*.6*smoothstep(.35,.6,big));
 float r=saturate(e*.75+big*.6-.02);o=vec4(r,1.-lace*(.55+.6*big),fbm(u*24.,24.),1.);}`;
const DUST = N + /* glsl */`void main(){vec2 u=vUv;float sp=0.;for(int k=0;k<3;k++){float P=90.*pow(2.,float(k));vec3 v=vor(u*P,P);sp+=(1.-smoothstep(.03,.12,v.x))*step(.72,v.z)*.8;}
 float haze=fbm(u*5.,5.)*fbm(u*11.+3.,11.)*2.2;float sm=0.;for(int i=0;i<5;i++){vec2 c=hash22(vec2(float(i),3.7));vec2 d=fract(u-c+.5)-.5;float a=float(i)*1.9;d=mat2(cos(a),sin(a),-sin(a),cos(a))*d;d.x*=1.5;float r=length(d);float ridge=.5+.5*sin(r*1500.+fbm(u*20.,20.)*26.);sm+=(1.-smoothstep(.028,.042,r))*(.35+.65*ridge)*smoothstep(.3,.7,fbm(u*18.,18.)+.2);}
 float wipe=smoothstep(.62,.8,fbm(vec2(u.x*3.+u.y*2.,u.y*30.),1.*30.));o=vec4(sp,haze,saturate(sm*.6+wipe*.12),1.);}`;
const CANV = N + /* glsl */`float h(vec2 u){float P=96.;vec2 q=u*P;float a=sin(q.x*6.2832)*.5+.5,b=sin(q.y*6.2832)*.5+.5;float ck=mod(floor(q.x)+floor(q.y),2.);return mix(a,b,ck)*.4+fbm(u*vec2(12.),12.)*.8+tn(u*vec2(96.*1.,6.),96.)*.0;}
void main(){vec2 u=vUv;float e=1./1024.;float c=h(u),x=h(u+vec2(e,0))-c,y=h(u+vec2(0,e))-c;o=vec4(fbm(u*30.,30.)*.6+c*.4,fbm(u*4.,4.),fbm(u*7.+2.,7.),0.);vec2 s=vec2(x,y)*4.;s+=vec2(fbm(u*6.+vec2(.01,0.),6.)-fbm(u*6.,6.),fbm(u*6.+vec2(0,.01),6.)-fbm(u*6.,6.))*9.;o.ba=saturate(vec2(o.b,.5+s.y));o=vec4(o.rg,saturate(.5+s));}`;
// gradient of the slow waviness in hand-blown glass, 16 noise units per tile (sampled instead of evaluating 20 noises per pixel)
const WOB = N + /* glsl */`void main(){vec2 p=vUv*16.;float e=.03;float b=tn(p,16.);vec2 q=mod(p+vec2(7.7,3.1),16.);o=vec4(tn(p+vec2(e,0.),16.)-b,tn(p+vec2(0.,e),16.)-b,(tn(q.yx+vec2(e,0.),16.)-tn(q.yx,16.)),0.)/e;}`;
export function proceduralTextures(r, aniso) {
  const mk = (frag, n) => { const t = rt(n, n, { type: THREE.UnsignedByteType, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, wrapS: THREE.RepeatWrapping, wrapT: THREE.RepeatWrapping, anisotropy: aniso }); new Pass(frag, {}).render(r, t); return t.texture; };
  const wb = rt(512, 512, { wrapS: THREE.RepeatWrapping, wrapT: THREE.RepeatWrapping }); new Pass(WOB, {}).render(r, wb);
  return { wob: wb.texture, foam: mk(FOAM, 1024), dust: mk(DUST, 2048), canvas: mk(CANV, 1024) };
}
