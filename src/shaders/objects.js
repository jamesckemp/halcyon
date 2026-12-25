import { CONST, BOTTLE, ENV, LIGHTS, GRID } from './lib.js';
import { PBR } from './surfaces.js';
const J = (...a) => a.join('\n');

export const LIT = /* glsl */`
uniform sampler2D tCausL;uniform float uCloud,uWetness,uSnowCover,uTimeL,uMirror,uClip;uniform vec3 uCloudCol;uniform vec4 uLant[6];uniform vec3 uLantT[6];uniform vec3 uLantCol;uniform mat4 uShipMatL;
vec3 ambient(vec3 P,vec3 N){vec3 e=irradiance(N);float up=N.y*.5+.5;return mix(e,uCloudCol*PI*up+e*.45,uCloud*.75);}
vec3 lanterns(vec3 P,vec3 N,float wrap){vec3 r=vec3(0.);for(int i=0;i<6;i++){vec3 q=(uShipMatL*vec4(uLant[i].xyz,1.)).xyz-P;float d2=dot(q,q);if(d2>900.)continue;float scr=i==1||i==2?smoothstep(-.1,.25,dot(q,mat3(uShipMatL)*vec3(0.,0.,-sign(uLant[i].z)))/sqrt(d2+1e-4)):1.;float w=scr*max(0.,(dot(N,q)/sqrt(d2+1e-4)+wrap)/(1.+wrap));r+=uLantT[i]*(uLant[i].w*w/(d2+.12)*step(d2,900.));}return r*uLantCol;}
// sunlight thrown back up by the moving water
vec3 waterBounce(vec3 P,vec3 N,float sh){float h=max(P.y,0.);vec2 d=normalize(vec2(uDirA.x,uDirA.z)+1e-4);vec2 q=P.xz-N.xz*(1.+h*.9)*1.4;vec2 uv=(q-WDOM.xy)/WDOM.zw;float c=textureLod(tCausL,uv,1.2+h*.12).r;float f=saturate(.35-N.y*.65)*exp(-h*.11);return uColA*(.035+.13*pow(max(c-.75,0.),1.3))*f*.55+irradiance(vec3(0,1,0))*.05*saturate(-N.y*.5+.5)*exp(-h*.06);}
vec3 shade(vec3 P,vec3 N,vec3 Ng,vec3 V,vec3 alb,float rough,float metal,float ao,float rnd){
 // weather on the ship
 float up=saturate(Ng.y);
 if(uWetness>0.){float w=uWetness*(.45+.55*up);alb*=mix(1.,.62,w*(1.-metal));rough=mix(rough,.16+.25*rough,w*.85);}
 if(uSnowCover>0.){float n=vnoise(P*vec3(1.6,1.6,1.6))*.6+.4*vnoise(P*5.3);float s=smoothstep(.72-uSnowCover*.62,.95-uSnowCover*.55,Ng.y*(.75+.25*ao)+n*.35-.12+.12*(1.-ao)*saturate(Ng.y));alb=mix(alb,vec3(.88,.9,.93),s);rough=mix(rough,.75,s);metal*=1.-s;if(s>.01){vec3 px=dFdx(P),py=dFdy(P),r1=cross(py,Ng),r2=cross(Ng,px);float dt=dot(px,r1);vec3 gd=(r1*dFdx(n)+r2*dFdy(n))*sign(dt)/max(abs(dt),1e-6);vec3 Ns=normalize(Ng-gd*min(.22,.5/max(length(gd),1e-3)));N=normalize(mix(N,Ns,s*.8));}}
 vec3 F0=mix(vec3(.04),alb,metal);vec3 dif=alb*(1.-metal);float a=max(rough*rough,.012);float nv=max(dot(N,-V),1e-3);
 float sa=shadowA(P+Ng*.05,rnd),sb=shadowB(P+Ng*.05,rnd);float na=saturate(dot(N,uDirA)),nb=saturate(dot(N,uDirB));
 vec3 E=uColA*na*sa+uColB*nb*sb;
 vec3 amb=ambient(P,N)*ao;amb+=waterBounce(P,N,sa)*mix(ao,1.,.4);
 vec3 f=uFlashPos-P;float fd=dot(f,f);E+=uFlashCol*(saturate(dot(N,f)/sqrt(fd))*.9+.1)/(fd+200.);
 E+=lanterns(P,N,.15);
 vec3 L=dif/PI*(E+amb);
 vec3 R=reflect(V,N);float so=saturate(pow(nv+ao,exp2(-16.*a-1.))-1.+ao);vec2 ab=envBRDF(nv,rough);
 vec3 es=envSpec(R,rough);es=mix(es,uCloudCol*(R.y*.5+.5)+es*.5,uCloud*.6*saturate(R.y+.4));es*=mix(1.,.35,saturate(-R.y*1.5));
 L+=es*(F0*ab.x+ab.y)*so;
 L+=directSpec(N,V,uDirA,F0,a)*uColA*sa+directSpec(N,V,uDirB,F0,a)*uColB*sb;
 L+=directSpec(N,V,normalize(f),F0,max(a,.05))*uFlashCol/(fd+200.);
 return L;}
`;
const HEAD = J(CONST, BOTTLE, ENV, LIGHTS, PBR, LIT);
const VCOM = /* glsl */`out vec3 vP;out vec3 vN;uniform float uMirror;`;

export const shipVert = /* glsl */`
in vec2 uv1;in vec4 color;out vec2 vUv,vUv1;out vec3 vC;${VCOM}
void main(){vec4 w=modelMatrix*vec4(position,1.);mat3 m=mat3(modelMatrix);vN=normalize(m*normal);vUv=uv;vUv1=uv1;
#ifdef VCOLOR
 vC=color.rgb;
#else
 vC=vec3(1.);
#endif
 vP=w.xyz;if(uMirror>.5){vP.y*=-1.;vN.y*=-1.;}gl_Position=projectionMatrix*viewMatrix*w;}`;
export const shipFrag = J('in vec3 vP;in vec3 vN;in vec2 vUv,vUv1;in vec3 vC;out vec4 o;uniform vec3 uCamL;uniform vec3 uBase;uniform vec3 uRM;uniform float uGlow;uniform vec3 uEmisC;uniform float uNScale;', HEAD, /* glsl */`
#ifdef MAP
uniform sampler2D tMap;
#endif
#ifdef NMAP
uniform sampler2D tNor;
#endif
#ifdef ORM
uniform sampler2D tOrm;
#endif
#ifdef AOMAP
uniform sampler2D tAO;
#endif
void main(){if(uClip>.5&&vP.y<-.05)discard;vec3 V=normalize(vP-uCamL);vec3 N=normalize(vN);if(!gl_FrontFacing)N=-N;vec3 Ng=N;
 vec3 alb=uBase*vC;float ro=uRM.x,me=uRM.y,ao=1.;
#ifdef MAP
 vec4 m=texture(tMap,vUv);alb*=m.rgb;
#endif
#ifdef ORM
 vec4 r=texture(tOrm,vUv);ro*=r.g;me*=r.b;
#endif
#ifdef AOMAP
 ao=texture(tAO,vUv1).r;
#endif
#ifdef NMAP
 {vec3 n=texture(tNor,vUv).xyz*2.-1.;N=perturb(N,vP,vUv,n,uNScale);}
#endif
 if(dot(N,V)>0.)N=normalize(N-V*(dot(N,V)+.01));
 vec3 x=dFdx(vN),y=dFdy(vN);{float v=.5*(dot(x,x)+dot(y,y));ro=pow(min(pow(ro,4.)+min(v,.6),1.),.25);} // rods and rails under a pixel wide must not sparkle
 vec3 L=shade(vP,N,Ng,V,alb,ro,me,ao,ign(gl_FragCoord.xy));
 if(uGlow>0.)L+=uLantCol*uGlow*uEmisC*(.6+.4*pow(saturate(dot(N,-V)),2.));
 // the lit crest of a spar fills a sliver of a pixel: no brighter there than its paint in full light, or it breaks into dashes
 else{float w=smoothstep(.15,.8,length(abs(x)+abs(y))),l=max(L.r,max(L.g,L.b)),c=.10+max(.9*uSnowCover*saturate(Ng.y),max(alb.r,max(alb.g,alb.b)));L*=mix(1.,min(1.,c/max(l,1e-4)),w);}
 o=vec4(L,1.);}`);

export const depthFrag = `void main(){}`;

/* ropes: camera-facing ribbons with a physical radius, never thinner than ~a pixel; coverage goes to alpha */
export const ropeVert = /* glsl */`
in vec3 aNext;in vec4 aData;in vec4 aCol;in float aDyn;uniform vec3 uCamL;uniform float uPix;uniform vec3 uCorner[80];uniform vec3 uOrthoDir;uniform float uOrtho,uMinPx,uSway,uTimeR;
out vec3 vP;out vec3 vN;out vec3 vT;out vec3 vB;out float vU;out float vS;out float vA;out vec3 vCol;out float vR;flat out float vE;uniform float uMirror;
// aData: side(-1/1), radius, s (metres along), t (0..1 along)
void main(){vec3 p=position,n=aNext;if(aDyn>-.5){int i=int(aDyn+.5);vec3 d=uCorner[i];p+=d*aData.w;n+=d*aData.w;}
 vec4 w=modelMatrix*vec4(p,1.);vec3 T=normalize((modelMatrix*vec4(n,1.)).xyz-w.xyz);
 vec3 real=w.xyz;vec3 cam=uCamL;
 vec3 v=uOrtho>.5?uOrthoDir:normalize(real-cam);float dist=uOrtho>.5?1.:distance(real,cam);
 vec3 side=normalize(cross(T,v));float px=uOrtho>.5?uPix:uPix*dist;float r=aData.y;float rr=max(r,px*uMinPx);vA=clamp(r/rr,0.,1.);
 float rd=uOrtho>.5?rr:rr+.5*px;vE=rr/px;
 vR=r;vec3 q=real+side*rd*aData.x;vP=q;vU=aData.x*rd/rr;vS=aData.z;vT=T;vB=side;vN=-normalize(cross(side,T))*sign(dot(cross(side,T),v));vCol=aCol.rgb;
 gl_Position=projectionMatrix*viewMatrix*vec4(q,1.);if(uMirror>.5){vP.y*=-1.;vN.y*=-1.;vB.y*=-1.;vT.y*=-1.;}}`;
export const ropeFrag = J('in vec3 vP;in vec3 vN;in vec3 vT;in vec3 vB;in float vU;in float vS;in float vA;in vec3 vCol;in float vR;flat in float vE;out vec4 o;uniform vec3 uCamL;uniform sampler2D tGridA;uniform float uAir;', HEAD, GRID, /* glsl */`
void main(){ if(uClip>.5&&vP.y<0.)discard;
 vec3 V=normalize(vP-uCamL);float uu=clamp(vU,-1.,1.),z=sqrt(max(0.,1.-uu*uu));vec3 N=normalize(vN*z+vB*uu);
 float fade=smoothstep(.35,.95,vA)*smoothstep(4.,9.,vR*5./max(fwidth(vS),1e-6)),tw=fade>0.?sin((vS/(vR*5.)+uu*.9)*6.2832):0.;N=normalize(N+vT*tw*.42*fade);
 vec3 alb=vCol*(1.-.28*fade*(.5-.5*tw));float rnd=ign(gl_FragCoord.xy);
 // thin strands: average lighting over the cylinder
 vec3 E=uColA*(saturate(dot(N,uDirA))*.8+.12)*shadowA(vP,rnd)+uColB*(saturate(dot(N,uDirB))*.8+.12)*shadowB(vP,rnd)+ambient(vP,N)*.85;
 vec3 f=uFlashPos-vP;float fd=dot(f,f);E+=uFlashCol*.5/(fd+200.);E+=lanterns(vP,N,.6);
 if(uSnowCover>0.)alb=mix(alb,vec3(.85),uSnowCover*smoothstep(.35,.9,N.y));
 vec3 L=alb/PI*E;vec3 R=reflect(V,N);L+=envSpec(R,.55)*.02;// a strand a pixel or two wide shows the mean of its highlight, not whichever sliver a pixel happens to hit
 float kp=smoothstep(1.2,3.5,vE);L+=directSpec(normalize(mix(vN,N,kp)),V,uDirA,vec3(.04),mix(.8,.25,kp))*uColA*.5;
 float al=vA*saturate((1.-abs(vU))*vE+.5);
 if(uAir>.5&&uMirror<.5){vec2 oy=vec2(uCamL.y-AY,uCamL.z);float a=max(dot(V.yz,V.yz),1e-6),b=dot(oy,V.yz),t0=max((-b-sqrt(max(b*b-a*(dot(oy,oy)-RI*RI),0.)))/a,0.),dt=max(distance(vP,uCamL)-t0,0.)/8.,T=1.;vec3 S=vec3(0.);
  for(int i=0;i<8;i++){vec4 g=gridAt(tGridA,uCamL+V*(t0+dt*(float(i)+.5)));float x=exp(-g.a*dt);S+=T*(1.-x)*g.rgb;T*=x;}L=L*T+S;}
 o=vec4(L*al,al);}`);

export const ropeShadowFrag = CONST + `in float vA;in float vS;out vec4 o;void main(){if(vA<ign(gl_FragCoord.xy+fract(vS)*31.))discard;o=vec4(1.);}`;
export const plainShadowFrag = `out vec4 o;void main(){o=vec4(1.);}`;
/* sails: bicubic evaluation of the simulated cloth in the vertex shader */
export const sailVert = /* glsl */`
in vec4 aBlock;in vec2 aUv;in vec4 aInfo;uniform highp sampler2D tCloth;uniform float uClothW,uMirror;
out vec3 vP;out vec3 vN;out vec2 vUv;out vec4 vInfo;out vec2 vSize;
vec3 F(ivec2 g,int off,ivec2 n){ivec2 c=clamp(g,ivec2(0),n-1);int i=off+c.y*n.x+c.x;vec3 a=texelFetch(tCloth,ivec2(i%int(uClothW),i/int(uClothW)),0).xyz;
 if(g!=c){ivec2 m=2*c-g;m=clamp(m,ivec2(0),n-1);int j=off+m.y*n.x+m.x;vec3 b=texelFetch(tCloth,ivec2(j%int(uClothW),j/int(uClothW)),0).xyz;a=2.*a-b;}return a;}
vec4 cr(float f){return vec4(-.5*f+f*f-.5*f*f*f,1.-2.5*f*f+1.5*f*f*f,.5*f+2.*f*f-1.5*f*f*f,-.5*f*f+.5*f*f*f);}
vec4 dcr(float f){return vec4(-.5+2.*f-1.5*f*f,-5.*f+4.5*f*f,.5+4.*f-4.5*f*f,-f+1.5*f*f);}
void main(){ivec2 n=ivec2(aBlock.yz);int off=int(aBlock.x);vec2 g=aUv*vec2(n-1);ivec2 i=min(ivec2(g),n-2);vec2 f=g-vec2(i);vec4 wx=cr(f.x),wy=cr(f.y),dx=dcr(f.x),dy=dcr(f.y);
 vec3 p=vec3(0.),tu=vec3(0.),tv=vec3(0.);for(int y=0;y<4;y++)for(int x=0;x<4;x++){vec3 q=F(i+ivec2(x-1,y-1),off,n);p+=q*wx[x]*wy[y];tu+=q*dx[x]*wy[y];tv+=q*wx[x]*dy[y];}
 vSize=vec2(length(tu)*float(n.x-1),length(tv)*float(n.y-1));
 if(length(tu)<1e-4)tu=vec3(0,0,1e-4)+tu;
 vec4 w=modelMatrix*vec4(p,1.);vP=w.xyz;vN=normalize(mat3(modelMatrix)*cross(tu,tv)+vec3(1e-6));vUv=aUv;vInfo=aInfo;gl_Position=projectionMatrix*viewMatrix*w;if(uMirror>.5){vP.y*=-1.;vN.y*=-1.;}}`;
export const sailFrag = J('in vec3 vP;in vec3 vN;in vec2 vUv;in vec4 vInfo;in vec2 vSize;out vec4 o;uniform vec3 uCamL;uniform sampler2D tCanvas;', HEAD, /* glsl */`
// vInfo: cloths, reef band as a share of the hoist, type(0 square,1 stay,2 gaff,3 flag), seed
void main(){
 if(uClip>.5&&vP.y<0.)discard;
 vec3 V=normalize(vP-uCamL);vec3 N=normalize(vN);if(dot(N,V)>0.)N=-N;float rnd=ign(gl_FragCoord.xy);
 vec2 m=vUv*vSize;vec3 alb=vec3(.80,.745,.64);float tr=.34;vec2 sl=vec2(0.);
 if(vInfo.z<2.5){
  // fore-and-aft sails are cut from cloths that run parallel to the leech
  float w=vInfo.z>.5?.61:vSize.x/max(vInfo.x,1.);float cl=vInfo.z>.5?(1.-vUv.x)*vSize.x/.61:vUv.x*vInfo.x;float cf=fract(cl),ci=floor(cl);float d=min(cf,1.-cf)*w;float fw=max(fwidth(cl)*w,.004);
  float seam=(1.-smoothstep(.035,.035+fw,d))*smoothstep(.5,.25,fwidth(cl));tr*=1.-.42*seam;alb*=1.-.10*seam;alb*=.94+.10*hash12(vec2(ci,vInfo.w*7.));sl.x+=(1.-smoothstep(.0,.09,d))*sign(cf-.5)*.12;
  float ed=min(min(vUv.x,1.-vUv.x)*vSize.x,min(vUv.y,1.-vUv.y)*vSize.y);float fe=fwidth(ed)+.002;
  float hem=1.-smoothstep(.22,.22+fe,ed);tr*=1.-.55*hem;alb*=1.-.07*hem;float bolt=1.-smoothstep(.05,.05+fe,ed);alb=mix(alb,vec3(.34,.26,.17),bolt*.8);tr*=1.-bolt;
  if(vInfo.y>0.){float ry=(vUv.y-vInfo.y)*vSize.y,yb=abs(ry),fb=fwidth(vUv.y)*vSize.y+.002;float band=1.-smoothstep(.16,.16+fb,yb);tr*=1.-.45*band;alb*=1.-.06*band;
   vec2 rh=hash22(vec2(floor(cl*2.),vInfo.w*13.));float px=abs((fract(cl*2.)-.5)/2.*w-(rh.y-.5)*.28*ry);float pt=(1.-smoothstep(.010,.010+fw,px))*step(yb,.35+.15*rh.x)*min(1.,.03/fw);alb=mix(alb,vec3(.42,.33,.22),pt*(.6+.2*rh.x));}
  vec2 cn=vec2(min(vUv.x,1.-vUv.x)*vSize.x,(1.-vUv.y)*vSize.y);float pat_=1.-smoothstep(1.35,1.35+fe,cn.x+cn.y);tr*=1.-.4*pat_;alb*=1.-.05*pat_;
  vec4 cv=texture(tCanvas,m*.55);vec4 c2=texture(tCanvas,m*.045+vInfo.w);alb*=.86+.28*cv.r;alb*=.80+.36*c2.g;alb=mix(alb,alb*vec3(.86,.80,.70),smoothstep(.55,.95,c2.b)*.6);sl+=(cv.ba-.5)*.22+(c2.ba-.5)*.16;
 }else if(vInfo.z<3.5){ // red ensign with canton
  alb=vec3(.42,.03,.035);vec2 q=vUv;if(q.x<.5&&q.y<.5){vec2 c=(q*2.-.5)*vec2(2.,1.);alb=vec3(.02,.035,.16);float dg=abs(abs(c.x*.5)-abs(c.y))*.9;if(dg<.1)alb=vec3(.7);if(dg<.035)alb=vec3(.42,.03,.035);if(min(abs(c.x),abs(c.y))<.16)alb=vec3(.7);if(min(abs(c.x),abs(c.y))<.09)alb=vec3(.42,.03,.035);}tr=.3;sl+=(texture(tCanvas,m*2.).ba-.5)*.1;
 }else{alb=vUv.x<.5?vec3(.02,.05,.2):vec3(.72);if(length((vUv-vec2(.5))*vec2(vSize.x/vSize.y,1.))<.22)alb=vec3(.75,.5,.08);tr=.3;}
 vec3 Tu=normalize(dFdx(vP)*dFdy(vUv.y)-dFdy(vP)*dFdx(vUv.y)+1e-7),Tv=normalize(cross(N,Tu));vec3 Ng=N;N=normalize(N-Tu*sl.x-Tv*sl.y);
 float wet=uWetness;alb*=mix(1.,.72,wet);tr*=mix(1.,.8,wet);
 float na=dot(N,uDirA),nb=dot(N,uDirB);float sa=shadowA(vP+uDirA*.35,rnd),sb=shadowB(vP+uDirB*.35,rnd);
 vec3 tint=pow(alb,vec3(.55))*vec3(1.,.90,.70);
 vec3 E=uColA*sa*(alb*saturate(na)*(1.-tr)+tint*tr*saturate(-na))+uColB*sb*(alb*saturate(nb)*(1.-tr)+tint*tr*saturate(-nb));
 vec3 af=ambient(vP,N),ab=ambient(vP,-N);E+=af*alb*(1.-tr)*.9+ab*tint*tr*.9;E+=waterBounce(vP,vec3(N.x,-.35,N.z),1.)*alb;
 vec3 f=uFlashPos-vP;float fd=dot(f,f);E+=uFlashCol*alb*(.35+.65*abs(dot(N,f))/sqrt(fd))/(fd+200.);E+=lanterns(vP,N,.5)*alb;
 vec3 L=E/PI;L+=directSpec(N,V,uDirA,vec3(.03),.45)*uColA*sa*(.3+wet);
 if(uSnowCover>0.&&vInfo.z<.5){float e=vUv.y*vSize.y,d=e+.75*vnoise(vP*1.1)+.45*vnoise(vP*3.7)+.18*vnoise(vP*11.),k=1.-smoothstep(.95,1.35,d),lip=smoothstep(.6,1.25,d); // a drift lies along the head: broken edge, shaded lip, a shadow under it
  L*=1.-.28*uSnowCover*smoothstep(1.75,1.3,d)*(1.-k);vec3 s=vec3(.88)*(uColA*sa*.3+uColB*sb*mix(1.15,.55,lip)+ambient(vP,vec3(0,1,0))*mix(1.,.7,lip))/PI;L=mix(L,s,uSnowCover*k*.95);}
 o=vec4(L,1.);}`);

/* ---------- the room ---------- */
export const farFrag = J('in vec2 vUv;out vec4 o;uniform mat4 uIVPr;uniform vec3 uCamL;', CONST, ENV, /* glsl */`
void main(){vec4 q=uIVPr*vec4(vUv*2.-1.,1.,1.);vec3 d=normalize(q.xyz/q.w-uCamL);vec3 X=boxProject(uCamL,d);o=vec4(textureLod(tPanoFar,dirToUv(normalize(X)),0.).rgb,1.);gl_FragDepth=1.;}`);
export const roomVert = shipVert;
export const roomFrag = J('in vec3 vP;in vec3 vN;in vec2 vUv,vUv1;in vec3 vC;out vec4 o;uniform vec3 uCamL;uniform vec3 uBase,uEmis;uniform vec3 uRM;uniform float uNScale;', CONST, BOTTLE, ENV, LIGHTS, PBR, /* glsl */`
uniform sampler2D tLmW,tLmS,tLmL,tPhA,tPhB;uniform vec3 uWinC,uSunC,uLampC;
uniform vec4 uLmM;uniform sampler2D tLmI;uniform float uGlassA;
#if defined(FLAME)||defined(GLASS)
uniform float uTime;
#endif
uniform vec4 uMapA,uMapB;uniform float uOrthoView;uniform vec3 uBottleGlow;uniform float uPhMix;uniform vec3 uFlashTint;
#ifdef MAP
uniform sampler2D tMap;
#endif
#ifdef NMAP
uniform sampler2D tNor;
#endif
#ifdef ORM
uniform sampler2D tOrm;
#endif
#ifdef EMAP
uniform sampler2D tEmi;
#endif
vec3 ph(sampler2D t,vec4 m,vec3 P,vec3 L){vec2 x=P.xz-L.xz/L.y*(P.y-DESKY);vec2 u=(x-m.xy)/m.zw;vec2 e=smoothstep(vec2(0.),vec2(.05),u)*smoothstep(vec2(0.),vec2(.05),1.-u);vec2 k=uOrthoView>.5?vec2(0.):normalize(L.xz)*.13/m.zw;vec3 c=vec3(textureLod(t,u-k,0.).r,textureLod(t,u,0.).g,textureLod(t,u+k,0.).b);return mix(vec3(1.),c,e.x*e.y*step(P.y,-14.));}
// the window is as wide as it is far away: what it throws through the bottle has no sharp edge
float phWide(sampler2D t,vec4 m,vec3 P,vec3 L){vec2 x=P.xz-L.xz/L.y*(P.y-DESKY);vec2 u=(x-m.xy)/m.zw;vec2 e=smoothstep(vec2(0.),vec2(.12),u)*smoothstep(vec2(0.),vec2(.12),1.-u);return mix(1.,textureLod(t,u,5.).g,e.x*e.y*step(P.y,-14.));}
void main(){vec3 V=uOrthoView>.5?vec3(0.,-1.,0.):normalize(vP-uCamL);vec3 N=normalize(vN);if(gl_FrontFacing==(uOrthoView>.5))N=-N;vec3 Ng=N; // the map of the desk is drawn mirrored, which turns every face about
 vec3 alb=uBase*vC;float ro=uRM.x,me=uRM.y;float al=1.;
#ifdef MAP
 vec4 m=texture(tMap,vUv);alb*=m.rgb;al=m.a;
#endif
#ifdef ACUT
 if(al<.5)discard;
#endif
#ifdef ORM
 vec4 r=texture(tOrm,vUv);ro*=r.g;me*=r.b;
#endif
#ifdef NMAP
 {vec3 n=texture(tNor,vUv).xyz*2.-1.;n.z=max(n.z,.4);N=perturb(N,vP,vUv,n,uNScale);}
#endif
 if(dot(N,V)>0.)N=normalize(N-V*(dot(N,V)+.01));
 vec3 lw=texture(tLmW,vUv1).rgb,ls=texture(tLmS,vUv1).rgb,ll=texture(tLmL,vUv1).rgb;lw*=lw*uLmM.x;ls*=ls*uLmM.y;ll*=ll*uLmM.z;vec3 li=texture(tLmI,vUv1).rgb;li=min(li*li*uLmM.w,ls);vec3 ld=ls-li;
 vec3 pa=ph(tPhA,uMapA,vP,uDirA),pb=ph(tPhB,uMapB,vP,uDirB);
 vec3 E=lw*uWinC*mix(1.,phWide(tPhA,uMapA,vP,uDirA),uPhMix)+(ld*pa+li)*uSunC+ll*uLampC*mix(vec3(1.),pb,.85);
 // normal-map relief from the dominant lights
 float ra=clamp(saturate(dot(N,uDirA)+.15)/max(saturate(dot(Ng,uDirA)+.15),.08),.3,1.8);E*=mix(1.,ra,.75);
 vec3 f=uFlashPos-vP;float fd=dot(f,f);E+=uFlashTint*saturate(dot(N,f)/sqrt(fd))/(fd+400.)/PI;
 
#ifdef SPECAA
 {vec3 q0=dFdx(N),q1=dFdy(N);ro=sqrt(ro*ro+min(.18,2.*(dot(q0,q0)+dot(q1,q1))));}
#endif
 vec3 F0=mix(vec3(.04),alb,me);float a=max(ro*ro,.01);vec3 L=alb*(1.-me)*E;
 float nv=max(dot(N,-V),1e-3);vec2 ab=envBRDF(nv,ro);float oc=saturate(luma(lw*uWinC+ls*uSunC+ll*uLampC)/max(luma(irradiance(Ng))/PI*.8,1e-3));
 vec3 R=reflect(V,N);
 if(uOrthoView<.5){vec3 es=mix(panoLod(tPano,normalize(boxProject(vP,R)),ro*7.),envSpec(R,ro),smoothstep(.12,.4,ro));
  // the bottle itself mirrored in the polish
  if(R.y>0.){vec3 bc=vec3(12.,AY,0.);vec3 q=vP-bc;float t=max(-dot(q.yz,R.yz)/max(dot(R.yz,R.yz),1e-4),0.);vec3 h=q+R*t;float d=length(h.yz);float w=smoothstep(RO+ro*t*.7+2.,RO-ro*t*.7-2.,d)*smoothstep(95.,75.,abs(h.x));vec3 bcw=mix(es*.75,uBottleGlow,smoothstep(2.,-6.,h.y+AY)*.85);es=mix(es,bcw,w);}
  L+=es*(F0*ab.x+ab.y)*mix(.25,1.,saturate(oc));
  L+=directSpec(N,V,uDirA,F0,max(a,.02))*uSunC*2.*ls/max(luma(vec3(uLmM.y*.5)),.2)*pa;}
 L+=uEmis
#ifdef EMAP
  *texture(tEmi,vUv).rgb
#endif
 ;
 #ifdef GLASS
 {float fr=clamp(ab.x*.04+ab.y,0.,1.);vec3 es=panoLod(tPano,normalize(boxProject(vP,R)),0.);L=es*fr+alb*(1.-me)*E*.02;al=clamp(uGlassA*.35+fr+.12*pow(1.-nv,3.),0.,1.);}
 #endif
 #ifdef FLAME
 {float h=saturate((vP.y-115.)/34.);float core=pow(saturate(dot(N,-V)),1.6);vec3 c=mix(vec3(.10,.22,.9)*.25,vec3(1.,.62,.24),smoothstep(.02,.3,h));c=mix(c,vec3(1.,.82,.5),core*smoothstep(.2,.6,h));L=c*uLampC*(6.+34.*core*smoothstep(.1,.45,h)*(1.-.4*h));al=0.;L*=core*.9+.1;}
 #endif
 #ifdef NOBLUR
 al=0.;
 #endif
 o=vec4(L,al);}`);
