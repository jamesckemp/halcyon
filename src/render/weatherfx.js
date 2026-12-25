// Weather inside the glass: volumetric cloud/fog, rain, snow, spray, lightning.
import * as THREE from 'three';
import { Pass, rt, U, material } from './gl.js';
import { CONST, BOTTLE, ENV, LIGHTS, WATER, GRID, GX, GY, GZ, GCX } from '../shaders/lib.js';
import { B, rInner } from '../shared/bottle.js';
const J = (...a) => a.join('\n');
const NOISE = /* glsl */`in vec2 vUv;out vec4 o;uniform float uZ;${CONST}
float h3(vec3 p,float P){return hash13(mod(p,P)+P*.91);}
float vn(vec3 p,float P){vec3 i=floor(p),f=fract(p);f=f*f*f*(f*(f*6.-15.)+10.);
#define Q(a,b,c) h3(i+vec3(a,b,c),P)
 return mix(mix(mix(Q(0,0,0),Q(1,0,0),f.x),mix(Q(0,1,0),Q(1,1,0),f.x),f.y),mix(mix(Q(0,0,1),Q(1,0,1),f.x),mix(Q(0,1,1),Q(1,1,1),f.x),f.y),f.z);}
float wo(vec3 p,float P){vec3 c=floor(p),f=fract(p);float a=9.;for(int z=-1;z<=1;z++)for(int y=-1;y<=1;y++)for(int x=-1;x<=1;x++){vec3 g=vec3(x,y,z);vec3 q=mod(c+g,P);vec3 h=vec3(hash13(q+1.3),hash13(q+7.7),hash13(q+13.1));vec3 d=g+h-f;a=min(a,dot(d,d));}return 1.-min(1.,sqrt(a));}
void main(){vec3 p=vec3(vUv,uZ);float a=0.,s=0.,A=.5,P=4.;for(int i=0;i<4;i++){a+=A*vn(p*P,P);s+=A;A*=.5;P*=2.;}a/=s;float w=wo(p*4.,4.)*.625+wo(p*8.,8.)*.25+wo(p*16.,16.)*.125;float d=wo(p*8.,8.)*.625+wo(p*16.,16.)*.25+wo(p*32.,32.)*.125;o=vec4(saturate(a*.55+w*.45),w,d,a);}`;
const VOX = J('in vec2 vUv;out vec4 o;', CONST, BOTTLE, ENV, LIGHTS, WATER, GRID, /* glsl */`
uniform highp sampler3D tN;uniform vec3 uCam;uniform float uFog,uCloud,uDark,uSpray,uRain;uniform vec2 uWindV;uniform vec3 uAmbTop,uAmbSide,uCloudCol;uniform vec3 uDrift;
float cloudD(vec3 p,bool hi){float r=length(vec2(p.y-AY,p.z));float below=AY+RI-p.y;float und=vnoise(vec3(p.xz*.045,uTime*.015))*10.;
 float lob=vnoise(vec3(p.xz*.06+vec2(uTime*.01,0.),3.))*2.-1.;float rag=textureLod(tN,p*vec3(.034,.05,.034)+uDrift*.034,0.).r;float base=mix(10.,19.,uDark)+und*.5+lob*mix(3.,3.5,uDark)+(rag-.5)*mix(4.,22.,uDark);float prof=smoothstep(base,base*mix(.35,.12,uDark),below)*smoothstep(-3.,-1.4,RI-r);if(prof<=0.)return 0.;
 vec3 q=p*vec3(1.,1.35,1.)*.021+uDrift*.021;vec4 n=textureLod(tN,q,0.);float cov=mix(.30,.86,uCloud);float d=n.r-(1.-cov*prof)*.92;d=saturate(d*2.2);if(d<=0.)return 0.;
 if(hi){float e=textureLod(tN,q*3.7+vec3(0,uTime*.006,0),0.).b;d=saturate(d-(1.-e)*.42*(1.-d*.55));}
 return d*uCloud*mix(.32,1.5,uDark)*smoothstep(-50.,-20.,p.x+30.)*smoothstep(100.,70.,p.x);}
float fogD(vec3 p,float eta){float h=max(p.y-eta,0.);float d=0.;
 if(uFog>.001){vec3 q=p*vec3(.016,.03,.016)+uDrift*vec3(.016,.01,.016);float n=textureLod(tN,q,0.).r*.72+textureLod(tN,q*3.1+3.7,0.).b*.28;
  float bank=smoothstep(.34,.78,n);d+=uFog*(.030*exp(-h/7.)*(.25+1.5*bank)+.0062*exp(-h/26.)*(.3+1.4*bank)+.0007);}
 if(uSpray>.001){vec3 q=vec3(p.x*.03,p.y*.09,p.z*.05)+uDrift*vec3(.07,0.,.07);d+=uSpray*.016*exp(-h/1.4)*smoothstep(.42,.8,textureLod(tN,q,0.).r);}
 return d+uRain*.0009;}
uniform sampler2D tPrev;
// one texel = one voxel of the air in the bottle: scattered radiance + density. Light taps read last frame's density.
void main(){ivec2 px=ivec2(gl_FragCoord.xy);ivec2 tl=px/GT;ivec2 lc=px-tl*GT;vec3 g=vec3(float(lc.x)+.5,float(lc.y)+.5,float(tl.y*GC.x+tl.x)+.5)/GN;g.z+=(vnoise2(vec2(lc)*.31)-.5)*1.6/GN.z;vec3 p=GMIN+g*GSZ;
 if(sdInner(p)>3.){o=vec4(0.);return;}
 float eta=etaAt(p.xz);float cl=uCloud>.001&&p.y>18.?cloudD(p,true):0.;float s=(cl+fogD(p,eta))*smoothstep(102.,78.,p.x);
 float od=0.;for(int k=1;k<=3;k++){float st=float(k*k)*.8;od+=gridAt(tPrev,p+uDirA*st).a*float(2*k-1)*.8;}
 vec3 d=normalize(p-uCam);float mu=dot(d,uDirA);float pA=.55*((1.-.49)/(12.566*pow(1.49-1.4*mu,1.5)))+.45*.0796;float mb=dot(d,uDirB);float pB=.55*((1.-.49)/(12.566*pow(1.49-1.4*mb,1.5)))+.45*.0796;
 float be=exp(-od),ms=exp(-od*.22)*.42;float pw=1.-exp(-s*9.);
 vec3 S=uColA*shadowHard(tShA,uMatA,p)*(be*pA+ms*.0796)*mix(1.,pw,cl>0.?.5:0.)*6.2;if(uColB.r>.01)S+=uColB*pB*mix(1.,mix(1.,.10,smoothstep(.1,.6,uDark)),step(1e-5,cl))*shadowHard(tShB,uMatB,p); // dark cloud shades itself from the lamp
 float up=saturate((p.y+2.)/44.);vec3 am=mix(uAmbSide*2.2,uAmbTop*1.35,.35+.65*up);am*=mix(1.,mix(1.,.34,uDark)*(1.-.45*saturate(cl*2.2))*mix(.22,1.,smoothstep(AY+RI-20.,AY+RI-3.,p.y)),step(1e-5,cl));
 vec3 f=uFlashPos-p;float fd=dot(f,f);S+=am+uFlashCol*exp(-sqrt(fd)*mix(.035,.02,step(1e-5,cl)))/(fd+60.)*mix(.5,1.2,step(1e-5,cl));o=vec4(S,s);}`);
const MARCH = J('in vec2 vUv;out vec4 o;', CONST, BOTTLE, GRID, /* glsl */`
uniform highp sampler3D tN;uniform sampler2D tHz,tGrid;uniform mat4 uIVP;uniform vec3 uCam,uDrift;uniform float uJit;
void main(){vec4 q=uIVP*vec4(vUv*2.-1.,1.,1.);vec3 d=normalize(q.xyz/q.w-uCam);o=vec4(0.,0.,0.,1.);
 // straight ray against the plain cylinder of the inner wall, then the ends
 vec2 oy=vec2(uCam.y-AY,uCam.z),dy=d.yz;float a=max(dot(dy,dy),1e-6),b=dot(oy,dy),c=dot(oy,oy)-RI*RI,h=b*b-a*c;if(h<=0.)return;h=sqrt(h);float t0=max((-b-h)/a,0.),t1=(-b+h)/a;
 float ix=1./(abs(d.x)<1e-5?1e-5:d.x);float u0=(XB-uCam.x)*ix,u1=(100.-uCam.x)*ix;t0=max(t0,min(u0,u1));t1=min(t1,max(u0,u1));
 float zw=texelFetch(tHz,ivec2(gl_FragCoord.xy),0).r,z=(6000.-72000./zw)/5988.;if(zw<5000.){vec4 w=uIVP*vec4(vec3(vUv,z)*2.-1.,1.);t1=min(t1,length(w.xyz/w.w-uCam));}
 float len=t1-t0;if(len<=0.)return;const int NS=20;float dt=len/float(NS);float j=fract(ign(gl_FragCoord.xy)+uJit);vec3 L=vec3(0.);float T=1.;
 for(int i=0;i<NS;i++){vec3 p=uCam+d*(t0+dt*(float(i)+j));vec4 g=gridAt(tGrid,p);if(g.a<1e-5)continue;float s=g.a;if(s>.02){float n=textureLod(tN,p*.085+uDrift*.03,0.).b*.65+textureLod(tN,p*.21+uDrift*.05,0.).b*.35;s*=saturate(.15+2.6*(n-.18));if(p.y>18.){s*=smoothstep(-.2,1.8,RI-length(vec2(p.y-AY,p.z)));float er=textureLod(tN,p*.115,0.).b;s*=smoothstep(0.,.25+.5*(1.-er),s*6.);}}float at=exp(-s*dt);L+=T*(1.-at)*g.rgb;T*=at;if(T<.01)break;}
 o=vec4(L,T);}`);
const BLUR = /* glsl */`in vec2 vUv;out vec4 o;uniform sampler2D t,tHz;uniform vec2 uPx;const vec2 Q[8]=vec2[8](vec2(1.,.4),vec2(-.4,1.),vec2(-1.,-.4),vec2(.4,-1.),vec2(1.9,-1.1),vec2(1.1,1.9),vec2(-1.9,1.1),vec2(-1.1,-1.9));float dz(vec2 u){return textureLod(tHz,u,0.).r;}
void main(){vec4 s=texture(t,vUv);float w=1.,z=dz(vUv);for(int i=0;i<8;i++){vec2 u=vUv+Q[i]*uPx;float k=exp(-abs(dz(u)-z)/z*24.)*(i<4?.9:.55);s+=texture(t,u)*k;w+=k;}o=s/w;}`;
const PV = /* glsl */`${CONST}${BOTTLE}
in float aId;uniform float uTime,uPix,uAmt,uMode;uniform vec2 uWindM,uCarry;uniform vec3 uCam;uniform sampler2D tH,tVol;out vec2 vQ;out float vA;out vec3 vP;out float vS;
float ceilY(vec2 xz){float r;if(xz.x<XB+HEEL)r=RI-6.;else{float dr;r=rInner(xz.x,dr);}return AY+sqrt(max(r*r-xz.y*xz.y,0.))-.6;}
void main(){float id=aId;vec2 h=hash22(vec2(id,1.7)),h2=hash22(vec2(id,9.1));vec3 p;vec3 dir;float r,len;vA=step(h2.y,uAmt);
 vec2 xz=vec2(mix(-64.,84.,h.x),mix(-34.,34.,h.y));
 if(uMode<.5){float sp=8.+3.*h2.x;vec3 v=vec3(uWindM.x*.42,-sp,uWindM.y*.42);float T=46./sp;float ph=uTime/T+h2.x*13.7;float cyc=floor(ph);vec2 k=hash22(vec2(id,cyc));float a=fract(ph)*T;xz=k*vec2(152.,66.)+uCarry;p=vec3(XB+mod(xz.x-XB,152.),50.-sp*a,-33.+mod(xz.y+33.,66.));dir=normalize(v);len=1.1+1.3*h2.x;r=.030;}
 else{float sp=1.1+.9*h2.x;float T=46./sp;float ph=uTime/T+h2.x*17.;float cyc=floor(ph);vec2 k=hash22(vec2(id,cyc));float a=fract(ph)*T;xz=k*vec2(152.,66.)+uCarry;
  p=vec3(xz.x,50.-sp*a,xz.y);p.x=XB+mod(p.x-XB,152.);p.z=-33.+mod(p.z+33.,66.);p+=vec3(sin(a*1.7+id)*.7+sin(a*.6+id*2.)*1.1,0.,cos(a*1.3+id*1.3)*.8);dir=vec3(0,1,0);len=0.;r=.06+.07*h2.x*h2.x;}
 float cy=ceilY(p.xz);float fl=textureLod(tH,wuv(p.xz),0.).x;if(p.y>cy||p.y<fl||sdInner(p)>-.4)vA=0.;
 float dist=distance(p,uCam);float px=uPix*dist;float rr=max(r,px*(uMode<.5?1.1:.75));vS=id;vA*=min(1.,uMode<.5?(r/rr)*1.:pow(r/rr,1.5));vec3 V=normalize(p-uCam);vec2 c=position.xy;vQ=c;vec3 q;
 if(uMode<.5){vec3 s=normalize(cross(dir,V));q=p+s*c.x*rr+dir*c.y*len;}else{vec3 s=normalize(cross(V,vec3(0,1,0)));vec3 u=cross(s,V);float tw=uTime*(1.3+2.*h.x)+id;vec2 cc=c;cc.y*=.45+.55*abs(sin(tw));float ro=id*1.7+uTime*.6;cc=mat2(cos(ro),sin(ro),-sin(ro),cos(ro))*cc;q=p+(s*cc.x+u*cc.y)*rr*1.4;}
 vP=p;gl_Position=vA>0.?projectionMatrix*viewMatrix*vec4(q,1.):vec4(2.,2.,2.,1.);if(vA>0.)vA*=mix(.25,1.,textureLod(tVol,gl_Position.xy/gl_Position.w*.5+.5,0.).a);}`;
const PF = J('in vec2 vQ;in float vA;in vec3 vP;in float vS;out vec4 o;uniform float uMode;uniform vec3 uAmbTop,uAmbSide,uCloudCol;', CONST, ENV, LIGHTS, /* glsl */`
void main(){vec3 E=irradiance(vec3(0,1,0))*.35+irradiance(vec3(0,0,1))*.35+uCloudCol*.8+uColA*.35*shadowHard(tShA,uMatA,vP)+uColB*.22*shadowHard(tShB,uMatB,vP);vec3 f=uFlashPos-vP;E+=uFlashCol*.5/(dot(f,f)+200.);
 float a=vA;if(uMode<.5){a*=exp(-3.*vQ.x*vQ.x)*smoothstep(1.,.55,abs(vQ.y))*.62;E*=.62;}else{float th=atan(vQ.y,vQ.x);float r=length(vQ)*(1.08+.09*sin(th*3.+vS)+.10*sin(th*5.+vS*2.3)+.07*sin(th*8.+vS*1.3));a*=smoothstep(1.,.25,r)*.95;E*=.60;}
 o=vec4(E*a,a);}`);
const SV = /* glsl */`in vec4 aP;in vec4 aV;uniform float uTime,uPix;uniform vec2 uWindM;uniform vec3 uCam;uniform sampler2D tVol;out vec2 vQ;out float vA;out vec3 vP;out float vS;out float vT;
void main(){float t=uTime-aP.w;float life=.7+1.5*fract(aV.w*7.31);vT=step(.55,fract(aV.w*17.3));vA=0.;vS=aV.w;vec3 p=aP.xyz;if(t>=0.&&t<life){float k=1.6;float e=(1.-exp(-k*t))/k;vec3 w=vec3(uWindM.x*.8,mix(-2.4,-6.,vT),uWindM.y*.8);p+=w*t+(aV.xyz-w)*e;p.y-=1.2*t*t;float q=t/life;vA=(1.-q)*smoothstep(0.,.05,t);float s=mix((.06+.38*q)*(.5+fract(aV.w*3.7)),.035+.03*fract(aV.w*3.7),vT);vec3 vel=w+(aV.xyz-w)*exp(-k*t)-vec3(0.,2.4*t,0.);
 float px=uPix*distance(p,uCam);float rr=max(s,px*.9);vA*=mix(1.,smoothstep(150.,70.,s/px),1.-vT)*pow(s/rr,mix(1.,.7,vT));vec3 V=normalize(p-uCam);vec3 u=vel-V*dot(vel,V);float ul=length(u);u/=max(ul,1e-3);vec3 r=normalize(cross(u,V));vP=p;vA*=smoothstep(0.,1.5,36.-length(vec2(p.y-14.,p.z)));p+=r*position.x*rr+u*position.y*(rr+ul*mix(.02,.035,vT));}vQ=position.xy;gl_Position=vA>0.?projectionMatrix*viewMatrix*vec4(p,1.):vec4(2.,2.,2.,1.);if(vA>0.)vA*=mix(.35,1.,textureLod(tVol,gl_Position.xy/gl_Position.w*.5+.5,0.).a);}`;
const SF = J('in vec2 vQ;in float vA;in vec3 vP;in float vS;in float vT;out vec4 o;', CONST, ENV, LIGHTS, /* glsl */`uniform sampler2D tFoamTex;uniform vec3 uCloudCol;
void main(){float r=length(vQ);if(r>1.)discard;float n=texture(tFoamTex,vQ*.085+vS*.37).r;float a=vA*smoothstep(1.,.1,r)*mix(smoothstep(.15,.5,n*.7+.5*(1.-r)-.12)*.62,.9,vT);vec3 E=irradiance(vec3(0,1,0))*.5+irradiance(vec3(0,0,1))*.3+uCloudCol+uColA*.55*shadowHard(tShA,uMatA,vP)+uColB*.12;vec3 f=uFlashPos-vP;E+=uFlashCol*.5/(dot(f,f)+200.);E=mix(vec3(luma(E)),E,.3);o=vec4(E*.6*a,a);}`);
const BV = /* glsl */`in vec3 aNext;in vec2 aD;uniform vec3 uCam;uniform float uPix;out float vU;out float vW;void main(){vec3 V=normalize(position-uCam);vec3 T=normalize(aNext-position);float px=uPix*distance(position,uCam);float hw=aD.y<0.?1.:0.;float w=hw>.5?-aD.y/3.:max(aD.y,px*.8);vW=hw>.5?-1.:aD.y/w;vU=aD.x;gl_Position=projectionMatrix*viewMatrix*vec4(position+normalize(cross(T,V))*aD.x*w*3.,1.);}`;
const BF = /* glsl */`in float vU;in float vW;out vec4 o;uniform float uI;void main(){if(vW<0.){float h=1.-abs(vU);o=vec4(vec3(.55,.68,1.)*h*h*h*uI*.012,0.);return;}float r=abs(vU)*3.;float c=smoothstep(1.1,.6,r)+.16*exp(-r*1.4);o=vec4(vec3(.72,.82,1.)*c*uI*vW*vW,0.);}`;

export class WeatherFX {
  constructor(E) {
    this.E = E; const S = E.S, r = E.r, n = 64;
    this.noise = new THREE.WebGL3DRenderTarget(n, n, n, { type: THREE.UnsignedByteType, format: THREE.RGBAFormat, depthBuffer: false }); const t = this.noise.texture; t.minFilter = t.magFilter = THREE.LinearFilter; t.wrapS = t.wrapT = t.wrapR = THREE.RepeatWrapping;
    const np = new Pass(NOISE, { uZ: U(0) }); for (let i = 0; i < n; i++) { np.u.uZ.value = (i + .5) / n; np.render(r, this.noise, i); }
    const add = (k, v) => S[k] || (S[k] = U(v)); add('uDrift', new THREE.Vector3()); add('uWindM', new THREE.Vector2()); E.wx = this;
    this.vol = new Pass(VOX, { ...E.pick('uCam uTime uCloud uRain uWindV uAmbTop uAmbSide uCloudCol uDirA uColA uDirB uColB uSoftA uSoftB tShA tShB uMatA uMatB uFlashPos uFlashCol uSH uRoomMin uRoomMax tPano tH tFoam tCaus tHull uShipInv uShipMat uSigA uSigS uDrift'), tN: U(t), uFog: U(0), uDark: U(0), uSpray: U(0), tPrev: U(null) });
    this.g0 = rt(GX * GCX, GY * GZ / GCX); this.g1 = this.g0.clone(); this.march = new Pass(MARCH, { ...E.pick('tHz uIVP uCam uDrift'), tN: U(t), tGrid: U(null), uJit: U(0) });
    // farthest of four depths: half-size air must not stop at a rope that fills a tenth of the pixel
    this.hzPass = new Pass('in vec2 vUv;out vec4 o;uniform sampler2D tIntD;void main(){vec2 h=.75/vec2(textureSize(tIntD,0));float z=max(max(textureLod(tIntD,vUv+h,0.).r,textureLod(tIntD,vUv-h,0.).r),max(textureLod(tIntD,vUv+vec2(h.x,-h.y),0.).r,textureLod(tIntD,vUv+vec2(-h.x,h.y),0.).r));o=vec4(72000./(6000.-z*5988.));}', { tIntD: S.tIntD });
    this.blur = new Pass(BLUR, { t: U(null), tHz: S.tHz, uPx: U(new THREE.Vector2()) });
    const quad = (cnt, extra) => { const g = new THREE.InstancedBufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0]), 3)); g.setIndex([0, 1, 2, 0, 2, 3]); g.instanceCount = cnt; for (const [k, a, s] of extra) g.setAttribute(k, new THREE.InstancedBufferAttribute(a, s)); return g; };
    const PM = { blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, transparent: true, depthWrite: false, side: THREE.DoubleSide };
    const lit = 'uSH uRoomMin uRoomMax uDirA uColA uDirB uColB uSoftA uSoftB tShA tShB uMatA uMatB uFlashPos uFlashCol uCloudCol';
    const drops = (mode, cnt) => { const m = material({ vertexShader: PV, fragmentShader: PF, uniforms: { ...E.pick(lit + ' uTime uPix uWindM uCam tH tVol uAmbTop uAmbSide'), uAmt: U(0), uMode: U(mode), uCarry: U(new THREE.Vector2()) }, ...PM }); const o = new THREE.Mesh(quad(cnt, [['aId', Float32Array.from({ length: cnt }, (_, i) => i + 1), 1]]), m); o.frustumCulled = false; o.renderOrder = 20; o.visible = false; E.insideExtra.add(o); return o; };
    this.rain = drops(0, 10500); this.snow = drops(1, 7000);
    const N = this.N = 14000; this.allow = 0; this.aP = new Float32Array(N * 4).fill(-1e6); this.aV = new Float32Array(N * 4); this.head = 0; const sg = quad(N, [['aP', this.aP, 4], ['aV', this.aV, 4]]); this.sg = sg;
    this.spray = new THREE.Mesh(sg, material({ vertexShader: SV, fragmentShader: SF, uniforms: { ...E.pick(lit + ' uTime uPix uWindM uCam tVol tFoamTex'), }, ...PM })); this.spray.frustumCulled = false; this.spray.renderOrder = 19; E.insideExtra.add(this.spray);
    this.boltMat = material({ vertexShader: BV, fragmentShader: BF, uniforms: { ...E.pick('uCam uPix'), uI: U(0) }, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, transparent: true, depthWrite: false, side: THREE.DoubleSide }); this.bolt = new THREE.Mesh(new THREE.BufferGeometry(), this.boltMat); this.bolt.frustumCulled = false; this.bolt.renderOrder = 21; this.bolt.visible = false; E.insideExtra.add(this.bolt);
    const LV = `in float aId;uniform vec4 uLant[6];uniform vec3 uLantT[6];uniform mat4 uShipMat;uniform vec3 uCam,uLantCol;uniform float uK,uR;uniform sampler2D tVol;out vec2 vQ;out vec3 vC;
void main(){int i=int(aId);vec4 l=uLant[i];vec3 p=(uShipMat*vec4(l.xyz,1.)).xyz;vec3 V=normalize(p-uCam);float f=1.;if(i==1||i==2)f=smoothstep(-.1,.3,dot(-V,mat3(uShipMat)*vec3(0.,0.,sign(l.z))));vC=uLantT[i]*uLantCol*(l.w*uK*f);vQ=position.xy;vec3 r=normalize(cross(V,vec3(0,1,0))),u=cross(r,V);p-=V*.35;gl_Position=l.w>0.?projectionMatrix*viewMatrix*vec4(p+(r*position.x+u*position.y)*uR,1.):vec4(2.,2.,2.,1.);vec4 c=projectionMatrix*viewMatrix*vec4(p,1.);vC*=sqrt(textureLod(tVol,c.xy/c.w*.5+.5,0.).a);}`;
    this.halo = new THREE.Mesh(quad(6, [['aId', new Float32Array([0, 1, 2, 3, 4, 5]), 1]]), material({ vertexShader: LV, fragmentShader: 'in vec2 vQ;in vec3 vC;out vec4 o;void main(){float r=length(vQ);if(r>1.)discard;o=vec4(vC*(.0011/(r*r+.004)*(1.-r)*(1.-r)),0.);}', uniforms: { ...E.pick('uLant uLantT uLantCol uShipMat uCam tVol'), uK: U(1), uR: U(2) }, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, transparent: true, depthWrite: false, side: THREE.DoubleSide })); this.halo.frustumCulled = false; this.halo.renderOrder = 18; E.insideExtra.add(this.halo);
    this.flash = 0; this.next = 2.5; this.seed = 11; this.calmFlash = matchMedia('(prefers-reduced-motion: reduce)').matches;
    const old = E.onresize; E.onresize = (w, h) => { old?.(w, h); this.resize(w, h); }; if (E.w) this.resize(E.w, E.h); E.hooks.after.push((r, s) => this.draw(r, s)); for (const o of [this.rain, this.snow, this.spray, this.halo]) o.layers.set(1);
  }
  rnd() { this.seed = this.seed * 16807 % 2147483647; return this.seed / 2147483647; }
  resize(w, h) { [this.v0, this.v1, this.hz].forEach(t => t?.dispose()); const k = Math.min(.5, 960 / w), a = w * k | 0, b = h * k | 0; this.v0 = rt(a, b); this.v1 = rt(a, b); this.hz = rt(a, b, { format: THREE.RedFormat, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter }); this.E.S.tHz.value = this.hz.texture; }
  /** events from the solver: {x,y,z,vx,vy,vz,amount}. The sprite budget is shared fairly when the sea throws more than can be drawn. */
  emit(ev, time) {
    if (!ev.length) return; const want = ev.map(e => Math.min(60, 2 + 40 * Math.sqrt(e.amount) * Math.min(1, e.amount * 6))); const sum = want.reduce((a, b) => a + b, 0), k0 = Math.min(1, this.allow / Math.max(sum, 1)); const from = this.head; let made = 0;
    const g = () => (this.rnd() + this.rnd() + this.rnd() - 1.5) * 1.3;
    for (const [j, e] of ev.entries()) { const c = Math.floor(want[j] * k0 + this.rnd()); const s = .25 + .22 * Math.hypot(e.vx, e.vy, e.vz); for (let i = 0; i < c; i++) { const k = this.head * 4; this.head = (this.head + 1) % this.N; made++; const u = this.rnd(); this.aP.set([e.x + g() * .8, e.y + this.rnd() * .3, e.z + g() * .8, time - this.rnd() * .06], k); const m = .55 + .7 * u; this.aV.set([e.vx * m + g() * s, e.vy * (.4 + .9 * this.rnd()), e.vz * m + g() * s, this.rnd()], k); } }
    this.allow -= made; if (made) for (const a of [this.sg.attributes.aP, this.sg.attributes.aV]) { a.clearUpdateRanges(); if (from + made <= this.N) a.addUpdateRange(from * 4, made * 4); else { a.addUpdateRange(from * 4, (this.N - from) * 4); a.addUpdateRange(0, (from + made - this.N) * 4); } a.needsUpdate = true; }
  }
  strike(x, z, force) {
    const top = () => B.AXIS_Y + Math.sqrt(Math.max(0, 30 ** 2)); x ??= -52 + this.rnd() * 112; z ??= (this.rnd() < .5 ? -1 : 1) * (12 + this.rnd() * 12); if (Math.abs(x) < 34 && Math.abs(z) < 12) z = Math.sign(z || 1) * 16;
    const P = [], N = [], D = [], I = []; let v = 0; const poly = (pts, w) => { pts.forEach((p, i) => { const q = pts[Math.min(i + 1, pts.length - 1)], o = pts[Math.max(i - 1, 0)]; const n = i < pts.length - 1 ? q : p.map((c, k) => c + (c - o[k])); for (const s of [-1, 1]) { P.push(...p); N.push(...n); D.push(s, w); } if (i) I.push(v - 2, v - 1, v, v - 1, v + 1, v); v += 2; }); };
    const frac = (a, b, d, amp) => { let p = [a, b]; for (let k = 0; k < d; k++) { const q = [p[0]]; for (let i = 1; i < p.length; i++) { const m = p[i - 1].map((c, j) => (c + p[i][j]) / 2 + (this.rnd() - .5) * amp * (j === 1 ? .35 : 1)); q.push(m, p[i]); } p = q; amp *= .56; } return p; };
    const a = [x, 41, z * .8], b = [x + (this.rnd() - .5) * 16, .2, Math.max(-28, Math.min(28, z * 1.15))]; const main = frac(a, b, 7, 11); poly(main, .08); poly(main.filter((_, i) => i % 16 === 0 || i === main.length - 1), -2.2); for (let k = 0; k < 7; k++) { const i = 8 + Math.floor(this.rnd() * 85), s = main[i], l = 5 + this.rnd() * 13; const e = [s[0] + (this.rnd() - .5) * l * 1.6, Math.max(2, s[1] - l * (.4 + this.rnd() * .6)), Math.max(-27, Math.min(27, s[2] + (this.rnd() - .5) * l * 1.3))]; poly(frac(s, e, 5, l * .2), .02); }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('aNext', new THREE.Float32BufferAttribute(N, 3)); g.setAttribute('aD', new THREE.Float32BufferAttribute(D, 2)); g.setIndex(I); this.bolt.geometry.dispose(); this.bolt.geometry = g; this.E.S.uFlashPos.value.set((a[0] + b[0]) / 2, 30, (a[2] + b[2]) / 2); this.t0 = this.time; this.pulses = [[0, 1], [.16, .55]]; this.onStrike?.();
  }
  /** per frame, before Engine.render */
  update(s) {
    const W = s.weather, dt = s.dt; this.time = s.time; const S = this.E.S; const sp = Math.hypot(...s.wind); S.uDrift.value.x -= s.wind[0] * dt * .35 + .25 * dt; S.uDrift.value.z -= s.wind[1] * dt * .35; S.uDrift.value.y -= dt * .12;
    { const w = S.uWindM.value, k = 1 - Math.exp(-dt / 1.2); if (!this.warm) { this.warm = true; w.set(s.wind[0], s.wind[1]); } w.x += (s.wind[0] - w.x) * k; w.y += (s.wind[1] - w.y) * k; for (const [o, f] of [[this.rain, .42], [this.snow, .5]]) { const c = o.material.uniforms.uCarry.value; c.x = (c.x + s.wind[0] * dt * f) % 152; c.y = (c.y + s.wind[1] * dt * f) % 66; } this.allow = Math.min(700, this.allow + 9000 * dt); }
    const dampTo = (u, v, up, dn) => { u.value += (v - u.value) * (1 - Math.exp(-dt / (v > u.value ? up : dn))); }; dampTo(S.uWetness, Math.min(1, W.rain * 1.1), 4, 14); dampTo(S.uSnowCover, W.snow * .92, 16, 6); { const q = Math.min(1, Math.max(0, W.spray * 2 - 1)); dampTo(S.uWet, Math.max(W.rain * .8, q * q * (3 - 2 * q) * .5), 6, 16); }
    this.halo.visible = W.lanterns > .02; this.halo.material.uniforms.uK.value = 1.6 + 14 * W.fog * W.fog + W.snow + W.rain; this.halo.material.uniforms.uR.value = 1.5 + 2.5 * Math.min(1, W.fog + .3 * W.rain + .3 * W.snow);
    this.rain.visible = W.rain > .01; this.rain.material.uniforms.uAmt.value = W.rain; this.snow.visible = W.snow > .01; this.snow.material.uniforms.uAmt.value = W.snow;
    let I = 0; if (W.lightning > .3 && !s.noFlash) { this.next -= dt; if (this.next < 0) { this.next = 4 + this.rnd() * 9; this.strike(); } } if (this.t0 != null) { const a = s.time - this.t0; if (this.calmFlash) I = Math.exp(-a * 1.2) * .25 * Math.min(1, a * 3); else for (const [d, k] of this.pulses) if (a > d) I += k * Math.exp(-(a - d) * 17); if (a > 2.5) this.t0 = null; }
    this.flash = I; S.uFlashCol.value.set(.70, .82, 1).multiplyScalar(I * 1900); this.bolt.visible = I > .01; this.boltMat.uniforms.uI.value = I * 60;
    const u = this.vol.u; u.uFog.value = W.fog; u.uDark.value = W.cloudDark; u.uSpray.value = W.spray; this.active = W.fog + W.cloud + W.rain + W.spray > .004;
  }
  draw(r) { const S = this.E.S; S.uAir.value = this.active ? 1 : 0; if (!this.active) { S.tVol.value = this.E.volClear; return; } const a = this.v0; this.hzPass.render(r, this.hz); const fr = this.E.frame || 0; if (fr < 8 || fr % 2 === 0 || this.flash > .01 || this.E.nAcc > 0) { this.vol.u.tPrev.value = this.g0.texture; this.vol.render(r, this.g1); [this.g0, this.g1] = [this.g1, this.g0]; } /* air drifts slowly: every other frame will do, but a flash may not wait */ this.march.u.tGrid.value = S.tGridA.value = this.g0.texture; this.march.render(r, a); const b = this.blur.u; b.uPx.value.set(1 / a.width, 1 / a.height); b.t.value = a.texture; this.blur.render(r, this.v1); S.tVol.value = this.v1.texture; }
}
