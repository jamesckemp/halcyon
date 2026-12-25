// Shared GLSL. Everything is in world units (1 u = 1 m at ship scale).
import { B, HEEL_P } from '../shared/bottle.js';
const f = v => (Number.isInteger(v) ? v + '.0' : String(v));

export const CONST = /* glsl */`
// tracing effort, overridable per quality tier through material defines
#ifndef WB
#define WB 3
#endif
#ifndef WS
#define WS 6
#endif
#ifndef SB
#define SB 14
#endif
#ifndef HT
#define HT 30
#endif
#define PI 3.14159265358979
#define saturate(x) clamp(x,0.,1.)
const float AY=${f(B.AXIS_Y)}, RI=${f(B.R)}, XB=${f(B.X_BASE)}, HEEL=${f(B.HEEL)}, SH0=${f(B.X_SH0)}, SH1=${f(B.X_SH1)}, RN=${f(B.R_NECK)}, XLIP=${f(B.X_LIP)};
const float RO=${f(B.RO)}, XOB=${f(B.XO_BASE)}, HEELO=${f(B.HEELO)}, RON=${f(B.RO_NECK)}, LIP0=${f(B.LIP0)}, LIP1=${f(B.LIP1)}, ROL=${f(B.RO_LIP)};
const float PUNTR=${f(B.PUNT_R)}, PUNTH=${f(B.PUNT_H)}, DESKY=${f(B.DESK_Y)};
const float HP=${f(HEEL_P)}; // both heels are superellipses
const float IOR_G=1.52, IOR_W=1.333;
const float MEN=.30,MENW=.36; // meniscus height and decay at the glass
const vec4 WDOM=vec4(-68.,-33.2,156.,66.4); // water domain: x0,z0,Lx,Lz
float sq(float x){return x*x;}
float luma(vec3 c){return dot(c,vec3(.2126,.7152,.0722));}
float hash12(vec2 p){vec3 p3=fract(vec3(p.xyx)*.1031);p3+=dot(p3,p3.yzx+33.33);return fract((p3.x+p3.y)*p3.z);}
vec2 hash22(vec2 p){vec3 p3=fract(vec3(p.xyx)*vec3(.1031,.1030,.0973));p3+=dot(p3,p3.yzx+33.33);return fract((p3.xx+p3.yz)*p3.zy);}
float hash13(vec3 p3){p3=fract(p3*.1031);p3+=dot(p3,p3.zyx+31.32);return fract((p3.x+p3.y)*p3.z);}
uniform vec2 uIgn;
float ign(vec2 p){p+=uIgn;return fract(52.9829189*fract(dot(p,vec2(.06711056,.00583715))));}
float vnoise(vec3 x){vec3 i=floor(x),f=fract(x);f=f*f*f*(f*(f*6.-15.)+10.);
 return mix(mix(mix(hash13(i),hash13(i+vec3(1,0,0)),f.x),mix(hash13(i+vec3(0,1,0)),hash13(i+vec3(1,1,0)),f.x),f.y),
            mix(mix(hash13(i+vec3(0,0,1)),hash13(i+vec3(1,0,1)),f.x),mix(hash13(i+vec3(0,1,1)),hash13(i+vec3(1,1,1)),f.x),f.y),f.z);}
float vnoise2(vec2 x){vec2 i=floor(x),f=fract(x);f=f*f*f*(f*(f*6.-15.)+10.);
 return mix(mix(hash12(i),hash12(i+vec2(1,0)),f.x),mix(hash12(i+vec2(0,1)),hash12(i+vec2(1,1)),f.x),f.y);}
`;

export const BOTTLE = /* glsl */`
float smoother(float t){t=saturate(t);return t*t*t*(t*(t*6.-15.)+10.);}
float dsmoother(float t){if(t<=0.||t>=1.)return 0.;return 30.*t*t*(t-1.)*(t-1.);}
float rInner(float x,out float dr){float k=1./(SH1-SH0),t=(x-SH0)*k;dr=(RN-RI)*dsmoother(t)*k;return RI+(RN-RI)*smoother(t);}
float rOuter(float x,out float dr){float k=1./(SH1-SH0),t=(x-SH0)*k;dr=(RON-RO)*dsmoother(t)*k;float r=RO+(RON-RO)*smoother(t);
 float a=(x-(LIP0-2.))/2.5,b=(x-(LIP1-3.))/3.;float wa=smoother(a),wb=1.-.18*smoother(b);
 dr+=(ROL-RON)*(dsmoother(a)/2.5*wb-wa*.18*dsmoother(b)/3.);return r+(ROL-RON)*wa*wb;}
float punt(float r){float q=1.-sq(r/PUNTR);return r<PUNTR?PUNTH*q*q*q:0.;}
float heel(vec2 a){a=max(a,0.);return a.x>0.&&a.y>0.?pow(pow(a.x,HP)+pow(a.y,HP),1./HP):a.x+a.y;}
float sdInner(vec3 p){vec2 yz=vec2(p.y-AY,p.z);float r=length(yz);
 if(p.x<0.){vec2 a=vec2(XB+HEEL-p.x+punt(r),r-(RI-HEEL));return heel(a)+min(max(a.x,a.y),0.)-HEEL;}
 float dr;float ri=rInner(p.x,dr);return (r-ri)/sqrt(1.+dr*dr);}
float sdOuter(vec3 p){vec2 yz=vec2(p.y-AY,p.z);float r=length(yz);
 if(p.x<0.){vec2 a=vec2(XOB+HEELO-p.x+punt(r),r-(RO-HEELO));return heel(a)+min(max(a.x,a.y),0.)-HEELO;}
 float dr;float ro=rOuter(p.x,dr);return max((r-ro)/sqrt(1.+dr*dr),p.x-XLIP);}
vec3 nInner(vec3 p){if(p.x>-40.){float dr;float r=max(length(vec2(p.y-AY,p.z)),1e-3);rInner(p.x,dr);return normalize(vec3(-dr,(p.y-AY)/r,p.z/r));}
 vec2 e=vec2(.02,0.);return normalize(vec3(sdInner(p+e.xyy)-sdInner(p-e.xyy),sdInner(p+e.yxy)-sdInner(p-e.yxy),sdInner(p+e.yyx)-sdInner(p-e.yyx)));}
vec3 nOuter(vec3 p){if(p.x>-40.){float dr;float r=max(length(vec2(p.y-AY,p.z)),1e-3);rOuter(p.x,dr);return normalize(vec3(-dr,(p.y-AY)/r,p.z/r));}
 vec2 e=vec2(.02,0.);return normalize(vec3(sdOuter(p+e.xyy)-sdOuter(p-e.xyy),sdOuter(p+e.yxy)-sdOuter(p-e.yxy),sdOuter(p+e.yyx)-sdOuter(p-e.yyx)));}
// distance to leave the inner cavity from a point inside it
float exitInner(vec3 p,vec3 d){
 vec2 o=vec2(p.y-AY,p.z),q=d.yz;float a=dot(q,q),b=dot(o,q),c=dot(o,o)-RI*RI;
 float t=a>1e-7?(-b+sqrt(max(b*b-a*c,0.)))/a:1e3;float x=p.x+d.x*t;
 if(x>XB+HEEL&&x<SH0)return t;
 t=.05;float s=0.,s0=0.;for(int i=0;i<64;i++){s=-sdInner(p+d*t);if(s<.002&&(t>1.5||s<s0-.0005))break;s0=s;t+=max(s*.95,.03);if(t>400.)break;}
 {float a=max(t-.8,0.),b=t+.05;for(int i=0;i<9;i++){float m=.5*(a+b);if(sdInner(p+d*m)<0.)a=m;else b=m;}t=.5*(a+b);}return t;}
// from inside glass: distance to outer surface
float exitOuter(vec3 p,vec3 d){
 {vec2 o=vec2(p.y-AY,p.z),q=d.yz;float a=dot(q,q),b=dot(o,q),c=dot(o,o)-RO*RO;float t=a>1e-7?(-b+sqrt(max(b*b-a*c,0.)))/a:1e3;float x=p.x+d.x*t;if(min(p.x,x)>XB+HEEL&&max(p.x,x)<SH0)return t;} // plain barrel: closed form
 float t=.02,s0=0.;for(int i=0;i<56;i++){float s=-sdOuter(p+d*t);if(s<.002&&(t>1.5||s<s0-.0003))break;s0=s;t+=max(s*.95,.02);if(t>400.)break;}
 float a=max(t-.5,0.),b=t+.03;for(int i=0;i<8;i++){float m=.5*(a+b);if(sdOuter(p+d*m)<0.)a=m;else b=m;}return .5*(a+b);}
// from the outer surface inward through glass: hits inner? returns t, or -1 on a miss
float hitInner(vec3 p,vec3 d){
 if(p.x>XB+HEEL+2.&&p.x<SH0-2.){vec2 o=vec2(p.y-AY,p.z),q=d.yz;float a=max(dot(q,q),1e-7),b=dot(o,q),c=dot(o,o)-RI*RI,h=b*b-a*c;if(h>0.){float t=(-b-sqrt(h))/a;float x=p.x+d.x*t;if(x>XB+HEEL&&x<SH0)return max(t,0.);}else{float t=-b/a;float x=p.x+d.x*t;if(x>XB+HEEL&&x<SH0)return -1.;}}
 float t=0.,m=1e9;for(int i=0;i<28;i++){float s=sdInner(p+d*t);if(s<.003)return t;if(s>m+.0001&&t>.5)return -1.;m=s;t+=max(s*.92,.008);}return m<.05?t:-1.;}
float hitOuter(vec3 o,vec3 d){ // from outside; -1 on miss
 float t=max(0.,length(o-vec3(35.,AY,0.))-125.);for(int i=0;i<80;i++){float s=sdOuter(o+d*t);if(s<.004)return t;t+=s*.9;if(t>900.)break;}return -1.;}
float fresnel(float c,float n1,float n2){float g=sq(n2/n1)-1.+c*c;if(g<=0.)return 1.;g=sqrt(g);float a=(g-c)/(g+c),b=(c*(g+c)-1.)/(c*(g-c)+1.);return .5*a*a*(1.+b*b);}
vec2 wuv(vec2 xz){return (xz-WDOM.xy)/WDOM.zw;}
`;

// Environment: mixed panorama (equirect, HDR) and blurred cube
export const ENV = /* glsl */`
uniform sampler2D tPano;   // mixed env panorama, with mips
uniform sampler2D tPanoFar;// mixed far panorama (no desk props)
uniform samplerCube tEnvCube; // GGX prefiltered
uniform vec3 uSH[9];
uniform vec4 uRoomMin,uRoomMax;
vec2 dirToUv(vec3 d){return vec2(atan(d.z,d.x)/(2.*PI)+.5,asin(clamp(d.y,-1.,1.))/PI+.5);}
vec3 panoLod(sampler2D t,vec3 d,float lod){return textureLod(t,dirToUv(d),lod).rgb;}
vec3 envSpec(vec3 d,float rough){return textureLod(tEnvCube,vec3(d.x,d.y,d.z),rough*6.).rgb;}
vec3 irradiance(vec3 n){return max(vec3(0.),uSH[0]+uSH[1]*n.y+uSH[2]*n.z+uSH[3]*n.x+uSH[4]*(n.x*n.y)+uSH[5]*(n.y*n.z)+uSH[6]*(3.*n.z*n.z-1.)+uSH[7]*(n.x*n.z)+uSH[8]*(n.x*n.x-n.y*n.y));}
vec3 boxProject(vec3 p,vec3 d){vec3 inv=1./(d+vec3(1e-6)*vec3(greaterThanEqual(d,vec3(0.)))-vec3(1e-6)*vec3(lessThan(d,vec3(0.))));
 vec3 a=(uRoomMax.xyz-p)*inv,b=(uRoomMin.xyz-p)*inv;vec3 m=max(a,b);float t=min(m.x,min(m.y,m.z));return p+d*t;}
`;

export const LIGHTS = /* glsl */`
uniform vec3 uDirA,uColA; uniform vec3 uDirB,uColB;       // directional key (window/sun) and lamp, irradiance
uniform float uSoftA,uSoftB;
uniform highp sampler2DShadow tShA,tShB; uniform mat4 uMatA,uMatB; uniform float uShTexel;
uniform vec3 uFlashPos,uFlashCol;
const vec2 POIS[12]=vec2[12](vec2(-.326,-.406),vec2(-.840,-.074),vec2(-.696,.457),vec2(-.203,.621),vec2(.962,-.195),vec2(.473,-.480),vec2(.519,.767),vec2(.185,-.893),vec2(.507,.064),vec2(.896,.412),vec2(-.322,-.933),vec2(-.792,-.598));
float shadowTap(highp sampler2DShadow m,mat4 M,vec3 p,float soft,float bias,float rnd){
 vec3 s=(M*vec4(p,1.)).xyz*.5+.5;if(any(lessThan(s,vec3(0.)))||any(greaterThan(s,vec3(1.))))return 1.;
 s.z-=bias;float a=rnd*6.2832;mat2 r=mat2(cos(a),sin(a),-sin(a),cos(a));float v=0.;
 for(int i=0;i<12;i++)v+=texture(m,vec3(s.xy+r*POIS[i]*soft,s.z));v/=12.;
#ifdef QUADSH
 // neighbours in a 2x2 block drew different samples of the same edge: share them, or the grain stands still on the screen while she moves
 v-=dFdx(v)*(mod(floor(gl_FragCoord.x),2.)-.5);v-=dFdy(v)*(mod(floor(gl_FragCoord.y),2.)-.5);v=clamp(v,0.,1.);
#endif
 return v;}
float shadowA(vec3 p,float rnd){return shadowTap(tShA,uMatA,p,uSoftA,.0008,rnd);}
float shadowB(vec3 p,float rnd){return shadowTap(tShB,uMatB,p,uSoftB,.0008,rnd);}
float shadowHard(highp sampler2DShadow m,mat4 M,vec3 p){vec3 s=(M*vec4(p,1.)).xyz*.5+.5;if(any(lessThan(s,vec3(0.)))||any(greaterThan(s,vec3(1.))))return 1.;return texture(m,vec3(s.xy,s.z-.0015));}
float D_GGX(float nh,float a){float a2=a*a,d=nh*nh*(a2-1.)+1.;return a2/(PI*d*d);}
float V_Smith(float nv,float nl,float a){float a2=a*a;return .5/max(1e-5,nl*sqrt(nv*nv*(1.-a2)+a2)+nv*sqrt(nl*nl*(1.-a2)+a2));}
vec2 envBRDF(float nv,float r){vec4 c0=vec4(-1,-.0275,-.572,.022),c1=vec4(1,.0425,1.04,-.04);vec4 q=r*c0+c1;float a=min(q.x*q.x,exp2(-9.28*nv))*q.x+q.y;return vec2(-1.04,1.04)*a+q.zw;}
`;

// Water state (height map etc). tH: eta, d/dx, d/dz, breaking
export const WATER = /* glsl */`
uniform sampler2D tH; uniform sampler2D tFoam; uniform sampler2D tCaus;
uniform highp sampler3D tHull; uniform mat4 uShipInv; uniform mat4 uShipMat;
uniform vec3 uSigA,uSigS; // absorption, scattering per u
uniform float uTime; uniform float uFlood;
float etaAt(vec2 xz){return textureLod(tH,wuv(xz),0.).x;}
vec4 hAt(vec2 xz){return textureLod(tH,wuv(xz),0.);}
float sdHull(vec3 p){vec3 q=(uShipInv*vec4(p,1.)).xyz;vec3 u=(q-vec3(-36.,-8.,-8.))/vec3(72.,16.,16.);vec3 c=clamp(u,vec3(.004,.012,.012),vec3(.996,.988,.988));
 float d=textureLod(tHull,c,0.).r;return d+length((u-c)*vec3(72.,16.,16.));}
vec2 gNear; // closest the ray came to her, and where
float hullTrace(vec3 p,vec3 d,float tmax){gNear=vec2(1e3,0.);vec3 o=(uShipInv*vec4(p,1.)).xyz,v=(uShipInv*vec4(d,0.)).xyz;
 vec3 inv=1./(v+1e-7);vec3 a=(vec3(-33.,-7.,-6.2)-o)*inv,b=(vec3(34.,6.5,6.2)-o)*inv;vec3 mn=min(a,b),mx=max(a,b);float t0=max(max(mn.x,mn.y),max(mn.z,0.)),t1=min(min(mx.x,mx.y),min(mx.z,tmax));
 if(t0>=t1)return -1.;float t=t0;for(int i=0;i<HT;i++){float s=sdHull(p+d*t);if(s<.04)return t;if(s<gNear.x)gNear=vec2(s,t);t+=max(s*.97,.07);if(t>t1)break;}return -1.;}
vec3 hullNormal(vec3 p){vec2 e=vec2(.28,0.);return normalize(vec3(sdHull(p+e.xyy)-sdHull(p-e.xyy),sdHull(p+e.yxy)-sdHull(p-e.yxy),sdHull(p+e.yyx)-sdHull(p-e.yyx)));}
// ray from inside water towards the surface from below. returns t or -1
float surfFromBelow(vec3 p,vec3 d,float tmax){if(d.y<=.0005&&p.y<-6.)return -1.;float h0=textureLod(tH,wuv(p.xz),2.).x-p.y;float t=0.,tp=0.,hp=h0;
 float dt=clamp(max(h0,.4)/max(abs(d.y),.12),.4,tmax/6.+.4);
 for(int i=0;i<SB;i++){t+=dt;if(t>tmax)t=tmax;vec3 q=p+d*t;float h=textureLod(tH,wuv(q.xz),2.).x-q.y;
  if(h<0.){float a=tp,b=t;for(int j=0;j<4;j++){float m=.5*(a+b);vec3 r=p+d*m;if(textureLod(tH,wuv(r.xz),2.).x-r.y<0.)b=m;else a=m;}return .5*(a+b);}
  if(t>=tmax)break;hp=h;tp=t;dt=clamp(h/max(abs(d.y),.15)*.8,.5,tmax*.3+.5);}
 return -1.;}
`;

// Deck of the outside world as seen by any ray leaving the bottle
export const ROOM = /* glsl */`
uniform sampler2D tRoom; uniform sampler2D tRoomDepth; uniform sampler2D tDesk; uniform vec4 uDeskMap; // x0,z0,w,h
uniform mat4 uVP; uniform vec3 uCam; uniform vec4 uDeskRect; uniform float uRoomLodBias;
vec3 roomColor(vec3 p,vec3 d,float lod,float pm){ // pm: least blur of the panorama (mip of a 4096 map); below 0: hide what stands before the desk; 100 more: leave the desk out
 bool nob=pm>50.;if(nob)pm-=100.;
 float pl=max(lod*.7,pm+log2(float(textureSize(tPano,0).x))-12.);
 vec3 X;bool desk=false;
 if(d.y<-1e-4){float t=(DESKY-p.y)/d.y;X=p+d*t;desk=!nob&&X.x>uDeskRect.x&&X.x<uDeskRect.z&&X.z>uDeskRect.y&&X.z<uDeskRect.w;}
 vec3 deskC=vec3(0.);
 if(desk){vec2 uv=(X.xz-uDeskMap.xy)/uDeskMap.zw;deskC=textureLod(tDesk,uv,lod).rgb;vec2 e2=smoothstep(vec2(0.),vec2(.05),uv)*smoothstep(vec2(0.),vec2(.05),1.-uv);float k2=e2.x*e2.y;if(k2<.999)deskC=mix(panoLod(tPano,normalize(X),pl),deskC,k2);}
 else X=boxProject(p,d);
 vec4 c=uVP*vec4(X,1.);vec3 back=desk?deskC:panoLod(tPano,normalize(X),pl);
 if(c.w<=0.)return back;
 vec2 s=c.xy/c.w;vec2 e=smoothstep(vec2(.98),vec2(.86),abs(s));float w=e.x*e.y;
 // only trust the screen when the ray keeps roughly the camera's direction
 w*=smoothstep(.72,.93,dot(normalize(X-uCam),d));
 if(w<=0.)return back;
 vec2 uv=s*.5+.5;
 if(desk&&pm<0.){float zr=textureLod(tRoomDepth,uv,0.).r;float zs=c.z/c.w*.5+.5; w*=1.-smoothstep(.0,.004,zs-zr-.0005);}
 return mix(back,textureLod(tRoom,uv,lod).rgb,w);
}
`;

// Tracing the light path inside the water body
export const TRACE = /* glsl */`
// old hand-blown glass is never quite true: long shallow undulations on both skins
uniform sampler2D tWob;vec3 wob(vec3 p,float a,float s){return a*textureLod(tWob,vec2(p.x*.035,atan(p.z,p.y-AY)*1.5)*s/16.,0.).xyz;}
uniform vec3 uAmbTop,uAmbSide; // ambient radiance feeding the water volume
vec3 copper(vec3 P,vec3 N){vec3 q=(uShipInv*vec4(P,1.)).xyz;vec2 g=vec2(q.x/1.22,q.y/.36);g.x+=.5*mod(floor(g.y),2.);vec2 c=floor(g),f=fract(g);
 float r=hash12(c+17.),r2=hash12(c*1.7+3.);vec3 a=mix(vec3(.30,.17,.085),vec3(.36,.22,.12),r);a=mix(a,vec3(.11,.20,.155),smoothstep(.55,1.,r2)*.75);
 a*=.75+.5*vnoise(q*1.7);float e=min(min(f.x,1.-f.x)*1.22,min(f.y,1.-f.y)*.36);a*=.72+.28*smoothstep(0.,.03,e);
 return a;}
// what the surface lets through where the beam reaching p came in: r = shadow of the rig, g = shadow times caustic; the deeper, the softer
uniform sampler2D tLit;
float beamAt(vec3 p,float dep,float st){vec3 L=refract(-uDirA,vec3(0,1,0),1./IOR_W);vec2 xz=p.xz-L.xz/L.y*p.y;vec2 c=textureLod(tLit,wuv(xz),clamp(max(1.+dep*.16,log2(st*2.6+1e-3)),0.,5.)).rg;return mix(c.r,c.g,saturate(dep*.35));}
float exitCyl(vec3 p,vec3 d){vec2 o=vec2(p.y-AY,p.z),q=d.yz;float a=max(dot(q,q),1e-4),b=dot(o,q),c=dot(o,o)-RI*RI;return (-b+sqrt(max(b*b-a*c,0.)))/a;}
// light reaching a point in the water from the key lights (after surface transmission)
uniform float uBub;
vec3 lightIn(vec3 p,float dep,float st){vec3 L=refract(-uDirA,vec3(0,1,0),1./IOR_W);vec3 k=uSigA+uSigS*.35;
 float path=min(min(dep/max(-L.y,.3),40.),exitCyl(p,uDirA));
 vec3 s=uColA*exp(-k*path)*beamAt(p,dep,st);
 if(uColB.r>.01)s+=uColB*exp(-k*min(exitCyl(p,uDirB),dep/max(uDirB.y,.2)))*.85;
 return s*.92;}
float hg(float c,float g){float g2=g*g;return (1.-g2)/(4.*PI*pow(max(1e-3,1.+g2-2.*g*c),1.5));}
vec3 ambIn(vec3 p,float dep){float r=length(vec2(p.y-AY,p.z));float wall=max(0.,RI-r);vec3 k=uSigA+uSigS*.25;
 return uAmbTop*exp(-k*dep*1.3)+uAmbSide*exp(-k*wall*1.6);}
vec3 bubblesAt(vec3 p,float dep){return dep>6.?vec3(0.):vec3(.8,.95,1.)*textureLod(tFoam,wuv(p.xz),0.).z*exp(-dep*.9);}
// radiance arriving at p from direction d (p inside water)
vec4 gHull; // her colour where the ray only just missed her: what is seen through water has no razor edge
vec3 traceWater0(vec3 p,vec3 d,float rnd){gHull=vec4(0.);
 p.y=min(p.y,etaAt(p.xz)-.03);
#ifdef BODY
 float s=sdInner(p)+.6; // the outermost row of pixels would look straight out through the wall it touches
#else
 float s=sdInner(p)+.02;
#endif
 if(s>0.)p-=nInner(p)*s;
 vec3 L=vec3(0.),T=vec3(1.);vec3 st=uSigA+uSigS;
 for(int b=0;b<WB;b++){
  float tw=exitInner(p,d);float ts=surfFromBelow(p,d,tw);float tmax=ts>0.?ts:tw;
  float th=hullTrace(p,d,tmax);float t=th>0.?th:tmax;
  // single scattering, short stratified march
  const int NS=WS;float pa=.6*hg(dot(d,uDirA),.72)+.4*.0796;
  float te=min(t,5./max(st.g,.01));vec3 acc=vec3(0.);float prev=0.;
  for(int i=0;i<NS;i++){float u=(float(i)+1.)/float(NS);float tt=te*u*u;float dt=tt-prev;float tm=prev+dt*(.47+.06*rnd);prev=tt;vec3 q=p+d*tm;float dep=max(0.,etaAt(q.xz)-q.y);
   vec3 bub=bubblesAt(q,dep)*uBub;vec3 ss=uSigS+bub;vec3 a=exp(-(st)*tm);
   vec3 li=lightIn(q,dep,dt);acc+=a*(ss*(li*pa*1.6+ambIn(q,dep)))*dt*exp(-bub*dt*.5);}
  if(b==0&&th<0.&&gNear.x<.6){vec3 h=p+d*gNear.y,N=hullNormal(h),a=copper(h,N),l=refract(-uDirA,vec3(0,1,0),1./IOR_W),e0=exp(-st*gNear.y);float dep=max(0.,etaAt(h.xz)-h.y);
   gHull=vec4(acc*(1.-e0)/max(1.-exp(-st*t),vec3(.02))+e0*a*(lightIn(h+N*.3,dep,.2)*smoothstep(-.05,-.25,sdHull(h-N*(gNear.x+.45)))*max(0.,dot(N,-l))/PI+ambIn(h+N*.5,dep)*(.65+.35*N.y)),1.-smoothstep(0.,.6,gNear.x));}
  L+=T*acc;T*=exp(-st*t);
  p=p+d*t;
  if(th>0.){vec3 N=hullNormal(p);{float g=dot(N,d);if(g>0.)N=normalize(N-d*(g+.02));}vec3 a=copper(p,N);vec3 l=refract(-uDirA,vec3(0,1,0),1./IOR_W);
   float dep=max(0.,etaAt(p.xz)-p.y);vec3 li=ambIn(p+N*.5,dep)*(.65+.35*N.y);float nl=dot(N,-l);if(nl>0.)li+=lightIn(p+N*.3,dep,.2)*smoothstep(-.05,-.25,sdHull(p-N*.45))*nl/PI; // the edge of the rudder is thinner than the field can hold
   L+=T*a*li;return L;}
  if(ts>0.){vec4 h=textureLod(tH,wuv(p.xz),3.);vec3 N=normalize(vec3(-h.y,1.,-h.z));float c=max(dot(N,d),0.);float F=fresnel(c,IOR_W,1.);
   if(F<.999){vec3 o=refract(d,-N,IOR_W);vec3 e=panoLod(tPano,normalize(boxProject(p,o)),2.5);L+=T*(1.-F)*mix(e,uAmbTop*.8,textureLod(tFoam,wuv(p.xz),0.).x);}
   T*=F;if(max(T.r,max(T.g,T.b))<.02)return L;d=reflect(d,-N);p.y-=.03;continue;}
  // far glass wall: water -> glass -> air as a thin parallel plate, with exact outer refraction
  vec3 N=nInner(p);vec3 g=refract(d,-normalize(N+wob(p+57.,.020,1.3)),IOR_W/IOR_G);if(dot(g,g)<.5){d=reflect(d,-N);p-=N*.03;T*=.9;continue;}
  float tg=exitOuter(p+N*.01,g);vec3 q=p+g*tg;vec3 M=normalize(nOuter(q)+wob(q,.014,1.)+wob(q+31.,.007,3.1));float c=dot(g,M);float F=fresnel(max(c,0.),IOR_G,1.);
#ifdef BODY
  F=mix(1.,F,smoothstep(.755,.87,c)); // seen from above through a rough sea, the edge of total reflection has no outline
#define OUTK .15
#define OUTL(y) 3.
#else
#define OUTK 1.
#define OUTL(y) mix(1.,7.,smoothstep(-.1,.1,y)) // the window seen through a cylinder of water is far out of focus
#endif
  vec3 gl=exp(-vec3(.030,.010,.018)*tg);
  if(F<.999){vec3 o=refract(g,-M,IOR_G);L+=T*gl*(1.-F)*OUTK*roomColor(q,o,OUTL(o.y),-9.);}
  T*=F*gl*gl;if(max(T.r,max(T.g,T.b))<.03)return L;
  vec3 r=reflect(g,-M);vec3 w=refract(r,N,IOR_G/IOR_W);if(dot(w,w)<.5)w=reflect(d,-N);d=normalize(w);p=p-N*.05;
 }
 // whatever is left ends in the water body itself
 L+=T*(uSigS/(uSigA+uSigS))*ambIn(p-nInner(p)*4.,max(0.,-p.y));
 return L;}
vec3 traceWater(vec3 p,vec3 d,float rnd){vec3 L=traceWater0(p,d,rnd);return mix(L,gHull.rgb,gHull.a);}
`;

// voxel grid of the bottle's air, z-slices tiled in a 2D atlas: scattered radiance + extinction
export const GX = 160, GY = 48, GZ = 48, GCX = 8;
export const GRID = /* glsl */`
const ivec2 GT=ivec2(${GX},${GY}),GC=ivec2(${GCX},${GZ / GCX});const vec3 GN=vec3(${GX}.,${GY}.,${GZ}.),GMIN=vec3(-68.,-6.,-36.),GSZ=vec3(168.,57.,72.);
vec4 gridAt(sampler2D t,vec3 p){vec3 g=(p-GMIN)/GSZ;if(any(lessThan(g,vec3(0.)))||any(greaterThan(g,vec3(1.))))return vec4(0.);vec2 l=clamp(g.xy*GN.xy,vec2(.5),GN.xy-.5);float z=clamp(g.z*GN.z-.5,0.,GN.z-1.001);float k=floor(z);vec2 A=GN.xy*vec2(GC);
 vec2 a=(vec2(mod(k,float(GC.x)),floor(k/float(GC.x)))*GN.xy+l)/A;float k1=k+1.;vec2 b=(vec2(mod(k1,float(GC.x)),floor(k1/float(GC.x)))*GN.xy+l)/A;return mix(textureLod(t,a,0.),textureLod(t,b,0.),z-k);}`;

export const FSQ_VERT = /* glsl */`out vec2 vUv;void main(){vUv=position.xy*.5+.5;gl_Position=vec4(position.xy,0.,1.);}`;
