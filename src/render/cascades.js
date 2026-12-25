// Short wind waves and capillaries (shorter than the solver's cut-off): spectral synthesis on the GPU.
// Omnidirectional saturation spectrum after Elfouhaily et al. (1997), dispersion with surface tension.
import * as THREE from 'three';
import { Pass, rt, U } from './gl.js';
import { CONST } from '../shaders/lib.js';
const SPEC = /* glsl */`
in vec2 vUv;out vec4 o;uniform float N,L,uKLo,uKHi,uTime,uWind;uniform vec2 uDir;
${CONST}
vec2 gauss(vec2 p){vec2 h=hash22(p);return sqrt(-2.*log(max(h.x,1e-6)))*vec2(cos(2.*PI*h.y),sin(2.*PI*h.y));}
float omega(float k){return sqrt(9.81*k+7.3e-5*k*k*k);}
float spec(vec2 kv){float k=length(kv);if(k<1e-4)return 0.;
 float win=smoothstep(uKLo*.72,uKLo*1.18,k)*(1.-smoothstep(uKHi*.7,uKHi,k));
 float on=smoothstep(.55,4.,uWind);float us=max(.04*uWind,.02);
 float Bl=(.0022+.00042*min(uWind,22.))*on+4e-5;{float cap=uWind<2.?mix(2e-5,3e-4,uWind*.5):uWind<9.5?mix(3e-4,5e-3,(uWind-2.)/7.5):mix(5e-3,1.1e-2,saturate((uWind-9.5)/14.));Bl=mix(min(Bl,cap),Bl,smoothstep(2.5,5.,k));}
 float am=.01*max(0.,1.+(us<.23?1.:3.)*log(us/.23));float Bh=.42*am*min(1.,.23*k/omega(k))*exp(-.25*sq(k/370.-1.))*on;
 float c=dot(kv/k,uDir);float D=sq(1.+c)/(3.*PI);
 return win*(Bl*exp(-sq(k/260.))+Bh)/(k*k*k*k)*D;}
vec2 h0(vec2 n){vec2 kv=n*2.*PI/L;float dk=2.*PI/L;return gauss(n+731.)*sqrt(spec(kv)*.25)*dk;}
vec2 cm(vec2 a,vec2 b){return vec2(a.x*b.x-a.y*b.y,a.x*b.y+a.y*b.x);}
void main(){vec2 n=floor(vUv*N);n-=N*step(N*.5,n);vec2 kv=n*2.*PI/L;float w=omega(length(kv))*uTime;
 vec2 a=h0(n),b=h0(-n);vec2 e=vec2(cos(w),-sin(w));vec2 h=cm(a,e)+cm(vec2(b.x,-b.y),vec2(e.x,-e.y));
 if(abs(n.x)>=N*.5-1.||abs(n.y)>=N*.5-1.)h=vec2(0.);
 vec2 ih=vec2(-h.y,h.x);vec2 A=ih*kv.x-h*kv.y;o=vec4(A,h);}`;
const FFT = /* glsl */`
in vec2 vUv;out vec4 o;uniform sampler2D t;uniform float N,S;uniform bool uV;
void main(){vec2 fc=floor(gl_FragCoord.xy);float i=uV?fc.y:fc.x;float e=floor(i/S)*(S*.5)+mod(i,S*.5);
 vec4 a,b;if(uV){a=texelFetch(t,ivec2(fc.x,e),0);b=texelFetch(t,ivec2(fc.x,e+N*.5),0);}else{a=texelFetch(t,ivec2(e,fc.y),0);b=texelFetch(t,ivec2(e+N*.5,fc.y),0);}
 float w=6.283185307*i/S;vec2 c=vec2(cos(w),sin(w));
 o=a+vec4(c.x*b.x-c.y*b.y,c.x*b.y+c.y*b.x,c.x*b.z-c.y*b.w,c.x*b.w+c.y*b.z);}`;
const OUT = /* glsl */`in vec2 vUv;out vec4 o;uniform sampler2D t;void main(){vec4 a=texelFetch(t,ivec2(gl_FragCoord.xy),0);o=vec4(a.z,a.x,a.y,dot(a.xy,a.xy));}`;
export class Cascade {
  constructor({ N = 256, L, kLo, kHi }) {
    this.N = N; this.L = L;
    const o = { minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, type: THREE.FloatType };
    this.a = rt(N, N, o); this.b = rt(N, N, o);
    this.out = rt(N, N, { minFilter: THREE.LinearMipmapLinearFilter, generateMipmaps: true, wrapS: THREE.RepeatWrapping, wrapT: THREE.RepeatWrapping, anisotropy: 8 });
    this.spec = new Pass(SPEC, { N: U(N), L: U(L), uKLo: U(kLo), uKHi: U(kHi), uTime: U(0), uWind: U(5), uDir: U(new THREE.Vector2(1, 0)) });
    this.fft = new Pass(FFT, { t: U(null), N: U(N), S: U(2), uV: U(false) });
    this.fin = new Pass(OUT, { t: U(null) });
  }
  update(r, time, wind, dir) {
    const u = this.spec.u; u.uTime.value = time; u.uWind.value = wind; u.uDir.value.set(dir[0], dir[1]);
    this.spec.render(r, this.a); let src = this.a, dst = this.b; const f = this.fft.u;
    for (let v = 0; v < 2; v++) for (let s = 2; s <= this.N; s *= 2) {
      f.uV.value = !!v; f.S.value = s; f.t.value = src.texture; this.fft.render(r, dst); [src, dst] = [dst, src];
    }
    this.fin.u.t.value = src.texture; this.fin.render(r, this.out);
  }
}
