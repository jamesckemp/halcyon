import { CONST, BOTTLE, ENV, LIGHTS, WATER, ROOM, TRACE } from './lib.js';
const J = (...a) => a.join('\n');

/* ---------- water surface seen from above, inside the bottle ---------- */
export const waterVert = J(CONST, BOTTLE, /* glsl */`
uniform sampler2D tH;uniform mat4 uVPc;out vec3 vP;out float vWall;
float halfW(float x,float y){float r;if(x<XB+HEEL){float a=saturate((XB+HEEL-x)/HEEL);r=RI-HEEL+HEEL*pow(max(1.-pow(a,HP),0.),1./HP);}else{float dr;r=rInner(x,dr);}return sqrt(max(r*r-sq(y-AY),0.));}
void main(){float x=mix(XB+.02,93.,position.x);float s=position.y*2.-1.;s=sign(s)*(1.-pow(1.-abs(s),1.6));
 float z=0.,y=0.;for(int i=0;i<2;i++){float w=halfW(x,y);z=s*w;y=textureLod(tH,wuv(vec2(x,z)),0.).x;}
 float w=halfW(x,y);float d=max(w-abs(z),0.);y+=MEN*exp(-d/MENW);z=s*halfW(x,y);
 vP=vec3(x,y,z);vWall=d;gl_Position=uVPc*vec4(vP,1.);}`);

const SEA = J('in vec3 vP;in float vWall;out vec4 o;', CONST, BOTTLE, ENV, LIGHTS, WATER, ROOM, TRACE, /* glsl */`
uniform sampler2D tC2,tRefl,tFoamTex,tVelF,tRing,tBody;uniform float uL2,uRain,uCloud,uWindS,uPix;uniform vec3 uCloudCol;uniform vec2 uWindV,uGustOff;uniform vec2 uRes;uniform mat4 uVPR;
// sea slopes are Gaussian (Cox & Munk), so the glint has no long tail
float D_BECK(float nh,float a){float c=max(nh*nh,1e-4),a2=a*a;return exp((c-1.)/(c*a2))/(PI*a2*c*c);}
// normal of the sea at this pixel: solver + ripples + rain rings + the climb up the glass
vec3 seaNormal(vec3 V,float dist,out vec4 h,out float rough2,out vec3 rr,out vec4 fm){
 h=hAt(vP.xz);vec2 sl=h.yz;float px=dist*uPix;
 vec4 c2=texture(tC2,vP.xz/uL2);{vec2 q=mat2(.8,.6,-.6,.8)*vP.xz;vec4 e=texture(tC2,q/(uL2*1.618)+.37);vec2 g=vec2(.8*e.y+.6*e.z,-.6*e.y+.8*e.z);c2=vec4(0.,c2.yz*.76+g*.65,c2.w*.5776+e.w*.4225+2.*.76*.65*dot(c2.yz,g));} // two scales at an angle hide the tile
 float gust=(.35+1.1*saturate(vnoise2((vP.xz-uGustOff)/15.)))*mix(.3,1.,smoothstep(.6,2.5,uWindS));
 rough2=max(c2.w-dot(c2.yz,c2.yz),0.)*gust*gust+.0011*min(uWindS,16.)*gust;sl+=c2.yz*gust;
 rr=vec3(0.);if(uRain>.01){rr=texture(tRing,vP.xz/16.).xyz;sl+=rr.xy*smoothstep(.6,.1,px);rough2+=.02*uRain*smoothstep(.1,.6,px);}
 float men=MEN/MENW*exp(-vWall/MENW);sl+=vec2(0.,sign(vP.z))*men;rough2+=.10*men;
 fm=texture(tFoam,wuv(vP.xz));sl*=1.-.35*saturate(fm.y); // foam film flattens the ripples
 vec3 N=normalize(vec3(-sl.x,1.,-sl.y));if(dot(N,-V)<.02)N=normalize(N-V*(dot(N,V)+.03));return N;}
`);
/* the light coming up out of the water, traced at half size: it is soft by nature */
export const seaBodyFrag = J(SEA, /* glsl */`
void main(){vec3 V=normalize(vP-uCam);vec4 h=textureLod(tH,wuv(vP.xz),2.5);vec3 N=normalize(vec3(-h.y,1.,-h.z));if(dot(N,-V)<.02)N=normalize(N-V*(dot(N,V)+.03));
 o=vec4(traceWater(vP-vec3(0.,.02,0.),refract(V,N,1./IOR_W),hash12(gl_FragCoord.xy)),1.);}`);
export const waterFrag = J(SEA, /* glsl */`
void main(){
 vec3 V=normalize(vP-uCam);float dist=length(vP-uCam);float rnd=ign(gl_FragCoord.xy);
 vec4 h,fm;float rough2;vec3 rr;vec3 N=seaNormal(V,dist,h,rough2,rr,fm);{vec3 dx=dFdx(N),dy=dFdy(N);rough2+=min(dot(dx,dx)+dot(dy,dy),.06);}float px=dist*uPix;
 float c=saturate(dot(N,-V));float F=fresnel(max(c,.001),1.,IOR_W);float a2=clamp(rough2+.00008,0.,.3);F=mix(F,F*.82,saturate(a2*4.));
 // reflection
 vec3 R=reflect(V,N);if(R.y<.01)R=normalize(vec3(R.x,.01+abs(R.y)*.3,R.z));
 float lod=clamp(.5*log2(a2)+log2(float(textureSize(tPano,0).x))-3.5,0.,8.);
 vec3 sky=panoLod(tPano,normalize(boxProject(vP,R)),lod);sky=mix(sky,uCloudCol,uCloud*smoothstep(-.05,.35,R.y));
 float tShip=clamp(sdHull(vP+R*2.)+3.,2.,26.);vec3 Q=vP+R*tShip;vec4 q=uVPR*vec4(Q.x,-Q.y,Q.z,1.);vec2 ruv=q.xy/q.w*.5+.5;
 vec4 rs=textureLod(tRefl,ruv,clamp(log2(1.+sqrt(a2)*tShip*3./max(px*2.,.01)),0.,5.));vec2 ed=smoothstep(vec2(0.),vec2(.04),ruv)*smoothstep(vec2(0.),vec2(.04),1.-ruv);rs*=ed.x*ed.y;
 vec3 refl=sky*(1.-rs.a)+rs.rgb;
 // sun glint with facet roughness
 float sh=shadowA(vP+N*.3,rnd);float al=sqrt(max(a2,.0006));
 vec3 H=normalize(uDirA-V);float nl=saturate(dot(N,uDirA));float gl=D_BECK(saturate(dot(N,H)),max(al,.03))*V_Smith(max(c,.05),max(nl,.01),max(al,.03))*nl*fresnel(saturate(dot(H,-V)),1.,IOR_W);
 refl+=0.;vec3 glint=uColA*min(gl,60.)*sh*.8;
 vec3 Hb=normalize(uDirB-V);float nb=saturate(dot(N,uDirB));glint+=uColB*min(D_BECK(saturate(dot(N,Hb)),max(al,.05))*V_Smith(max(c,.05),max(nb,.01),max(al,.05))*nb*fresnel(saturate(dot(Hb,-V)),1.,IOR_W),40.)*shadowB(vP+N*.3,rnd);
 vec3 fl=uFlashPos-vP;vec3 Hf=normalize(normalize(fl)-V);glint+=uFlashCol/(dot(fl,fl)+200.)*D_GGX(saturate(dot(N,Hf)),.12)*.05;
 // refraction into the body
 vec4 bd=textureLod(tBody,gl_FragCoord.xy/uRes,0.);vec3 body=bd.rgb/max(bd.a,.02);
 // light leaking through thin crests
 float back=pow(saturate(dot(normalize(vec3(V.x,0.,V.z)+N*.25),normalize(vec3(uDirA.x,.12,uDirA.z)))),3.);
 body+=uSigS/(uSigA+uSigS*.4)*uColA*.11*back*saturate(h.x*.55+.15)*saturate(length(h.yz)*2.2)*sh;
 vec3 col=mix(body,refl,F)+glint;
 // foam: advected coverage broken up by a cellular bubble raft pattern that rides with the water
 vec2 vel=texture(tVelF,wuv(vP.xz)).yz;float ph=fract(uTime*.35),pa=fract(uTime*.35+.5);vec2 f0=vP.xz-vel*(ph-.5)*2.,f1=vP.xz-vel*(pa-.5)*2.+7.7;float wA=abs(ph-.5)*2.;
 vec3 ft=mix(texture(tFoamTex,f0/9.).rgb,texture(tFoamTex,f1/9.).rgb,wA);vec3 fd=mix(texture(tFoamTex,f0/2.3).rgb,texture(tFoamTex,f1/2.3).rgb,wA);
 float cov=saturate(fm.x*1.25);float pat=ft.r*.62+fd.r*.38;float fine=mix(texture(tFoamTex,f0/.83).r,texture(tFoamTex,f1/.83).r,wA);float fo=smoothstep(.50,1.04,cov*(.06+.80*pat+.60*fine));
 float net=max(smoothstep(.25,.7,1.-ft.g),.8*smoothstep(.25,.7,1.-fd.g));fo=max(fo,net*smoothstep(.06,.5,fm.y)*mix(.6,.4,smoothstep(14.,22.,uWindS))); // the old foam a crest leaves behind
 fo=max(fo,smoothstep(.35,.0,vWall)*saturate(uWindS/14.)*.35*ft.r);
 // a gale combs the old foam into streaks along the wind
 if(uWindS>10.){const mat2 WR=mat2(.891,-.454,.454,.891);const vec2 sc=vec2(1./40.,1./5.);float strk=mix(texture(tFoamTex,(WR*f0)*sc).g,texture(tFoamTex,(WR*f1)*sc).g,wA);fo=max(fo,smoothstep(.95,.55,strk)*(.4+.6*fd.r)*smoothstep(.15,.7,fm.y)*smoothstep(12.,20.,uWindS)*.75);}
 fo=saturate(fo+rr.z*.8);
 if(fo>.002){vec3 Nf=normalize(vec3(-h.y-(ft.b-.5)*.25,1.,-h.z-(fd.b-.5)*.3));vec3 al2=vec3(.86,.89,.9)*(.62+.30*fd.r+.22*fine);vec3 e=irradiance(Nf)*(1.-.5*uCloud)+uCloudCol*uCloud*.9+uColA*saturate(dot(Nf,uDirA)*.8+.2)*sh+uColB*saturate(dot(Nf,uDirB)*.8+.2)*shadowB(vP+N*.3,rnd);
  e+=uFlashCol*saturate(dot(Nf,normalize(fl)))/(dot(fl,fl)+200.);e=mix(vec3(luma(e)),e,.22)*1.45+.5*irradiance(-Nf)+.3*PI*body;col=mix(col,al2*e/PI,fo*mix(.75,.94,smoothstep(.2,.6,fm.x)));}
 o=vec4(col,1.);}`);

/* the air of the bottle laid over what stands in it, at full size; ropes and drops are drawn after this, each with its own share of haze */
export const airFrag = J('in vec2 vUv;out vec4 o;', CONST, /* glsl */`
uniform sampler2D tC,tIntD,tVol,tHz;uniform mat4 uIVP,uVPg;uniform vec3 uCam;
// air read back at full size: each of the four nearest half-size samples is shortened to this pixel's own depth, so thin ropes and sail edges get exactly the haze in front of them
vec4 air(vec2 u,float z,float z0,float zx){ivec2 n=textureSize(tVol,0);vec2 g=u*vec2(n)-.5;ivec2 i=ivec2(floor(g));vec2 f=g-vec2(i);vec4 s=vec4(0.);float w=0.;
 for(int k=0;k<4;k++){ivec2 q=ivec2(k&1,k>>1);ivec2 c=clamp(i+q,ivec2(0),n-1);float h=min(texelFetch(tHz,c,0).r,zx);vec4 v=texelFetch(tVol,c,0);float b=(q.x==1?f.x:1.-f.x)*(q.y==1?f.y:1.-f.y)+1e-3;
  if(h>z){float fr=clamp((z-z0)/max(h-z0,.01),0.,1.),T=pow(max(v.a,1e-4),fr);v=vec4(v.rgb*(v.a<.999?(1.-T)/(1.-v.a):fr),T);b*=1.+9.*exp(-(h-z)*.4);}else b*=exp(-(z-h)*.8)*10.+1e-4;
  s+=v*b;w+=b;}return s/max(w,1e-7);}
float lz(float d){return 72000./(6000.-d*5988.);}
void main(){ivec2 p=ivec2(gl_FragCoord.xy);vec4 c=texelFetch(tC,p,0);float d=texelFetch(tIntD,p,0).r;gl_FragDepth=d;o=c;if(textureSize(tVol,0).x<2)return;
 vec4 q=uIVP*vec4(vUv*2.-1.,1.,1.);vec3 r=normalize(q.xyz/q.w-uCam);vec2 oy=vec2(uCam.y-AY,uCam.z);float a=max(dot(r.yz,r.yz),1e-6),b=dot(oy,r.yz),h=b*b-a*(dot(oy,oy)-RI*RI);if(h<=0.)return;h=sqrt(h);
 float k=(uVPg*vec4(uCam+r,1.)).w,z0=max((-b-h)/a,0.)*k,zx=max((-b+h)/a,0.)*k,z=min(lz(d),zx);
 if(c.a>.004&&c.a<.996){z=min(z,min(min(lz(texelFetch(tIntD,p+ivec2(1,0),0).r),lz(texelFetch(tIntD,p-ivec2(1,0),0).r)),min(lz(texelFetch(tIntD,p+ivec2(0,1),0).r),lz(texelFetch(tIntD,p-ivec2(0,1),0).r))));
  vec4 n=air(vUv,z,z0,zx),f=air(vUv,zx,z0,zx);o=vec4(c.rgb*n.a+mix(f.rgb,n.rgb,c.a),c.a);return;} // an edge against the open air: each part of the pixel gets its own haze
 vec4 v=air(vUv,z,z0,zx);o=vec4(c.rgb*v.a+v.rgb,c.a);}`);

export const ringFrag = J('in vec2 vUv;out vec4 o;uniform float uRain,uTime;', CONST, /* glsl */`
vec3 rings(vec2 p,float t){vec2 n=vec2(0.);float f=0.;for(int k=0;k<4;k++){float cells=k==0?8.:k==1?5.:k==2?4.:16.;float sc=16./cells;vec2 q=p/sc;vec2 c=floor(q);
  for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){vec2 g=c+vec2(i,j);vec2 m=mod(g,cells)+float(k)*17.;vec2 h=hash22(m+float(k)*91.);float ph=t*(1.1+h.x*.5)+h.y*7.;float cyc=mod(floor(ph),977.);vec2 h2=hash22(m+cyc*13.7);if(h2.x>uRain*.85)continue;
   vec2 d=(q-g-.2-.6*hash22(m+cyc*3.1))*sc;float r=length(d),a=fract(ph);float R=a*(k==3?.5:1.25);float w=exp(-sq((r-R)/.085))*(1.-a);n+=d/max(r,.01)*w*cos((r-R)*38.)*1.4;f+=exp(-sq(r/.12))*exp(-a*9.);}}return vec3(n,f);}
void main(){o=vec4(rings(vUv*16.,uTime),1.);}`);
/* beads of condensation on a 19.2 u tile: slope, the wetness at which the bead appears, inside flag */
export const beadFrag = J('in vec2 vUv;out vec4 o;', CONST, /* glsl */`
// signed slope of a flattened cap with a hanging lower edge; whichever bead stands highest wins, so none is cut by its cell
void main(){o=vec4(0.,0.,1.,0.);float top=0.;for(int k=0;k<3;k++){float cells=k==0?9.:k==1?18.:36.;vec2 q=vUv*cells;vec2 cc=floor(q);
 for(int j=-1;j<=1;j++)for(int i=-1;i<=1;i++){vec2 g=cc+vec2(i,j);vec2 m=mod(g,cells);vec2 h=hash22(m+float(k)*37.);if(h.x>.8)continue;vec2 cp=g+.15+.7*hash22(m*1.7+5.3+float(k));float rr=(.10+.24*h.y*h.y);
  vec2 d=(q-cp)/rr;float a=atan(d.x,d.y);d*=1.+.10*sin(a*2.+h.x*40.)+.06*sin(a*3.+h.y*50.);d.x*=.92+.16*h.y;float l=length(d);if(l>=1.)continue;float ht=sqrt(1.-l*l)*rr/cells;if(ht>top){top=ht;float e=l/sqrt(max(1.-l*l,.16));o=vec4(d/max(l,1e-3)*e*.42,h.x*1.25,smoothstep(1.,.9,l));}}}}`);

/* ---------- the glass ---------- */
export const glassVert = /* glsl */`uniform mat4 uVPc;out vec3 vP;void main(){vP=position;gl_Position=uVPc*vec4(position,1.);}`;
export const glassFrag = J('in vec3 vP;out vec4 o;', CONST, BOTTLE, ENV, LIGHTS, WATER, ROOM, TRACE, /* glsl */`
uniform sampler2D tInt,tIntS,tVol,tDust,tBead;uniform mat4 uVPg;uniform vec2 uRes;uniform float uWet,uFrost;uniform vec3 uGlassAbs;
vec2 proj(vec3 p){vec4 q=uVPg*vec4(p,1.);return q.xy/q.w*.5+.5;}

vec3 envRefl(vec3 p,vec3 d,float lod){if(d.y<-.002){float t=(DESKY-p.y)/d.y;vec3 X=p+d*t;if(X.x>uDeskRect.x&&X.x<uDeskRect.z&&X.z>uDeskRect.y&&X.z<uDeskRect.w){vec2 uv=(X.xz-uDeskMap.xy)/uDeskMap.zw;vec2 e=smoothstep(vec2(0.),vec2(.06),uv)*smoothstep(vec2(0.),vec2(.06),1.-uv);
   return mix(panoLod(tPano,d,lod),textureLod(tDesk,uv,lod).rgb,e.x*e.y);}}
 return panoLod(tPano,normalize(boxProject(p,d)),lod);}
const float GUARD=1.07;vec2 mir(vec2 u){return clamp(1.-abs(1.-abs(u)),vec2(.001),vec2(.999));} // rays bent past the frame edge see the scene folded back, not a smeared border
vec4 interior(vec3 Q,vec3 d,float bd,out vec3 X){vec2 uv=(gl_FragCoord.xy/uRes-.5)/GUARD+.5;float far=exitInner(Q,d);X=Q+d*far;vec4 c=vec4(0.);vec2 u1=uv;
 // how far off the ship is, as a smooth guess (her centre plane, or her middle when she is seen end on): reading the depth map here tears every thin rope
 {float tc=max(dot(vec3(0.,8.,0.)-Q,d),0.),tp=-Q.z/(abs(d.z)<1e-3?1e-3:d.z);float dist=mix(tc,tp>0.?tp:far,smoothstep(.12,.45,abs(d.z)));X=Q+d*min(dist,far);u1=proj(X);}float jx=dFdx(u1.x)*uRes.x;
 // where the ray dips under the sea right behind the glass the raster is a hair off: solve that hit exactly
 if(d.y<0.&&Q.y<9.){float a=0.,b=-1.;float w0=etaAt(Q.xz);for(int i=1;i<=12;i++){float t=.02+.16*float(i*i);vec3 q=Q+d*t;float wall=max(-sdInner(q),0.);if(q.y<etaAt(q.xz)+MEN*exp(-wall/MENW)){b=t;break;}a=t;}
  if(b>0.){for(int i=0;i<7;i++){float m=.5*(a+b);vec3 q=Q+d*m;float wall=max(-sdInner(q),0.);if(q.y<etaAt(q.xz)+MEN*exp(-wall/MENW))b=m;else a=m;}X=Q+d*b;u1=proj(X);float sg=uCam.y>X.y?1.:-1.;for(int i=0;i<5;i++){if(textureLod(tInt,u1,0.).a>.995)break;u1.y+=sg/uRes.y;}u1.y+=2.*sg/uRes.y;}}
 u1=mir(u1);c=textureLod(tInt,u1,0.);
 if(bd>.5){vec2 g=vec2(length(dFdx(u1)*uRes),length(dFdy(u1)*uRes))*.25;c=textureLod(tIntS,u1,clamp(log2(max(max(g.x,g.y),1e-3)),1.,5.));} // a bead squeezes the whole view into a few pixels
 // where the heel folds the view over, drops at every depth would fold at a different place: only their mean is left
 {float k=smoothstep(.75,.35,jx)*smoothstep(.95,.6,c.a);if(k>.01){float r=hash12(gl_FragCoord.xy);vec4 m=vec4(0.);for(int i=0;i<10;i++){float s=(float(i)+r)/10.-.5;m+=textureLod(tInt,mir(u1+s*vec2(.05,.012)),0.);}c=mix(c,m*.1,k);}}
 return c;}
float volT(vec3 X){return textureLod(tVol,mir(proj(X)),0.).a;}
vec3 glassSpec(vec3 N,vec3 V,float a){vec3 r=vec3(0.);vec3 H=normalize(uDirA-V);r+=uColA*min(D_GGX(saturate(dot(N,H)),a)*V_Smith(max(dot(N,-V),.05),max(dot(N,uDirA),.01),a)*saturate(dot(N,uDirA))*fresnel(saturate(dot(H,-V)),1.,IOR_G),400.);
 H=normalize(uDirB-V);r+=uColB*min(D_GGX(saturate(dot(N,H)),a*1.6)*V_Smith(max(dot(N,-V),.05),max(dot(N,uDirB),.01),a)*saturate(dot(N,uDirB))*fresnel(saturate(dot(H,-V)),1.,IOR_G),200.);return r;}
void main(){float pwid=length(fwidth(vP))*.7/19.2;
 vec3 V=normalize(vP-uCam);vec3 N0=nOuter(vP);if(dot(N0,V)>0.)discard;float rnd=ign(gl_FragCoord.xy);
 {float zr=textureLod(tRoomDepth,gl_FragCoord.xy/uRes,0.).r;if(zr<gl_FragCoord.z-1e-6)discard;}
 vec3 N=normalize(N0+wob(vP,.0055,1.)+wob(vP+31.,.0022,3.1));if(dot(N,V)>-.004)N=normalize(N-V*(dot(N,V)+.01));
 // where the glass curves hard inside one pixel, widen its reflections to match
 float kN=length(fwidth(N))*.7;float lr=clamp(log2(kN*1304.+1e-4),0.,8.);
 float c=-dot(N,V);float F=fresnel(c,1.,IOR_G);
 // surface film: fine dust on the shoulders of the glass, faint finger smears
 vec2 du=vec2(vP.x*.02,atan(vP.z,vP.y-AY)*.9);vec3 ds=texture(tDust,du).rgb;float up=saturate(N0.y);
 float dust=ds.r*(.25+.75*up)*.05+ds.g*.05*smoothstep(.2,.9,up);float smear=ds.b;
 vec3 R=reflect(V,N);vec3 refl;{float td=R.y<-.002?(DESKY-vP.y)/R.y:0.;vec3 Xd=vP+R*td;vec2 ud=(Xd.xz-uDeskMap.xy)/uDeskMap.zw,gx=dFdx(ud),gy=dFdy(ud); // the round wall squeezes the desk one way only: filter it that way
  vec2 ee=smoothstep(vec2(0.),vec2(.06),ud)*smoothstep(vec2(0.),vec2(.06),1.-ud);float kd=R.y<-.002?ee.x*ee.y:0.;refl=kd<.999?envRefl(vP,R,max(smear*2.2,lr)):vec3(0.);if(kd>0.)refl=mix(kd<.999?panoLod(tPano,R,max(smear*2.2,lr)):vec3(0.),textureGrad(tDesk,ud,gx*(1.+smear*3.),gy*(1.+smear*3.)).rgb,kd);}
 vec3 L=refl*F+glassSpec(N,V,sqrt(.000144+kN*kN))+glassSpec(N,V,.16)*smear*.18;
 vec3 T=vec3(1.-F);
 vec3 g=refract(V,N,1./IOR_G);float ti=hitInner(vP+g*.01,g);
 if(ti<0.){ // ray runs entirely through the wall
  vec3 p=vP,d=g;vec3 acc=vec3(0.);
  for(int i=0;i<4;i++){float t=exitOuter(p+d*.02,d);p+=d*(t+.02);T*=exp(-uGlassAbs*t);vec3 M=nOuter(p);float k=dot(M,d);float f=fresnel(max(k,0.),IOR_G,1.);
   if(f<.999)acc+=T*(1.-f)*roomColor(p,refract(d,-M,IOR_G),max(.5,lr),-9.);T*=f;if(T.g<.02)break;d=reflect(d,-M);p-=M*.03;
   float s=hitInner(p+d*.05,d);if(s>=0.){acc+=T*irradiance(d)/PI*.8;break;}}
  L+=acc;o=vec4(mix(L,irradiance(N0)/PI+uColA*saturate(dot(N0,uDirA))/PI,dust),1.);return;}
 vec3 Q=vP+g*ti;T*=exp(-uGlassAbs*ti);vec3 Ni=normalize(nInner(Q)+wob(Q+57.,.008,1.3)+wob(Q+11.,.003,4.));
 float wl=etaAt(Q.xz*vec2(1.,.995))+MEN;bool dry=step(Q.x,XB+1.)>0.;
 float dy=Q.y-wl;
 if(dy<0.&&Q.x<92.){ // glass to water: almost index matched
  float cw=max(dot(-Ni,g),.001);float Fw=fresnel(cw,IOR_G,IOR_W);vec3 d=refract(g,Ni,IOR_G/IOR_W);if(dot(d,d)<.5)d=g;
  L+=T*Fw*envRefl(Q,reflect(V,Ni),1.)*(1.-F);
  vec3 w=traceWater(Q-Ni*.02,normalize(d),hash12(gl_FragCoord.xy));
  float line=smoothstep(-.32,-.02,dy);w=mix(w,w*.45+.30*irradiance(normalize(vec3(V.x*.4,.8,V.z*.4)))/PI,line*.7);
  L+=T*(1.-Fw)*w;
 }else{
  // beads and runs of water on the inside of the wall
  vec3 nd=Ni;float bead=0.;
  if(uWet>.01){float wb=step(.7,abs(Ni.x)),an=atan(Q.z,Q.y-AY);vec2 p=mix(vec2(Q.x,an*RI),vec2(Q.z,Q.y-AY),wb)/19.2;vec3 tx=mix(vec3(1,0,0),vec3(0,0,1),wb),ty=normalize(cross(Ni,tx));
   // runs: now and then a drop grows too heavy, lets go in fits and starts and sweeps the glass clear behind it
   float clear=0.;vec2 rg=vec2(0.);float ra=0.;if(wb<.5){float sd=an>0.?1.:-1.,sl=abs(an)*RI,cx=Q.x/.95+sd*50.,ci=floor(cx);vec2 h=hash22(vec2(ci,3.7));if(h.x<uWet*.42){float rate=.025+.07*h.y,ph=uTime*rate+h.x*31.;vec2 h2=hash22(vec2(ci,floor(ph)));float a=fract(ph);a+=.93*sin(a*37.7)/37.7;float s0=mix(4.+16.*h2.x,64.,a),xc=.95*(ci-sd*50.+.5)+.13*sin(sl*.55+h2.y*20.)+.06*sin(sl*1.7+h2.x*9.);float r0=.20+.13*h2.y,dx=Q.x-xc,ds=sl-s0;
     vec2 q=vec2(dx,ds>0.?ds:ds*.55)/r0;float l=length(q);if(l<1.){rg=vec2(q.x,q.y*sd)*.42/sqrt(max(1.-l*l,.16));ra=smoothstep(1.,.85,l);}else if(ds<0.&&ds>-11.){float wd=mix(.17,.05,-ds/11.);clear=smoothstep(wd+.12,wd,abs(dx));float e=dx/wd;if(abs(e)<1.){rg=vec2(e*.16,0.);ra=(1.+ds/11.)*smoothstep(1.,.8,abs(e));}}}}
   // drops smaller than a pixel: the mean slope of four points in it, and quieter the farther off
   vec2 gr=vec2(0.);if(ra>.01)gr=rg*ra;else if(clear<.5){float lim=uWet*(.55+.3*saturate(1.-dy/14.));for(int i=0;i<4;i++){vec2 s=mat2(.984,.492,-.492,.984)*vec2(i<2?-.25:.25,(i&1)==0?-.25:.25);vec4 bt=textureLod(tBead,p+s*pwid,0.);gr+=bt.rg*bt.a*step(bt.b*1.004,lim);}gr*=.25*(1.-.65*smoothstep(.004,.016,pwid));}
   if(dot(gr,gr)>1e-6){nd=normalize(Ni+(tx*gr.x+ty*gr.y)*.85*smoothstep(0.,.5,dy));bead=1.;}}
  float ci=max(dot(-nd,g),0.),bl=bead*2.5;float Fi=fresnel(ci,IOR_G,1.);vec3 r2=reflect(g,nd);
  // first inner reflection, returned through the outer skin
  {vec3 e=reflect(V,normalize(mix(N,nd,1.)));L+=T*Fi*(1.-F)*envRefl(Q,e,max(.6+bl,lr))*.96+T*Fi*glassSpec(nd,V,sqrt(.0004+kN*kN))*2.;}
  if(Fi>.999){float t=exitOuter(Q,r2);vec3 p=Q+r2*t;vec3 M=nOuter(p);vec3 x=refract(r2,-M,IOR_G);if(dot(x,x)<.5)x=reflect(r2,-M);L+=T*exp(-uGlassAbs*t)*roomColor(p,normalize(x),1.+bl,-9.);}
  else{vec3 d=normalize(refract(g,nd,IOR_G));vec3 X;vec4 I=interior(Q,d,bead,X);vec3 Ti=T*(1.-Fi);
   vec3 Lin=I.rgb;
   if(I.a<.995){ // out through the far wall
    float t=exitInner(Q,d);vec3 W=Q+d*t;vec3 Nw=normalize(nInner(W)+wob(W+57.,.008,1.3));vec3 far=vec3(0.);float vt=volT(X);
    float k=max(dot(Nw,d),0.);float Fw=fresnel(k,1.,IOR_G);vec3 g2=refract(d,-Nw,1./IOR_G);float t2=exitOuter(W+Nw*.01,g2);vec3 W2=W+g2*t2;vec3 M=nOuter(W2);float k2=max(dot(M,g2),0.);float F2=fresnel(k2,IOR_G,1.);
    vec3 gl=exp(-uGlassAbs*t2);
    if(F2<.999){vec3 rd=refract(g2,-M,IOR_G);float lq=max(bl,lr-1.);vec3 c0=roomColor(W2,rd,lq,3.6); // near its edge the desk gives way to the room behind it softly
     if(rd.y<-1e-4){vec3 Xd=W2+rd*((DESKY-W2.y)/rd.y);float fe=min(min(Xd.x-uDeskRect.x,uDeskRect.z-Xd.x),min(Xd.z-uDeskRect.y,uDeskRect.w-Xd.z)),kd=smoothstep(0.,120.,fe);if(kd>0.&&kd<1.)c0=mix(roomColor(W2,rd,lq,103.6),c0,kd);}
     far+=(1.-Fw)*(1.-F2)*gl*c0;}
    else far+=(1.-Fw)*gl*gl*envRefl(W2,reflect(d,-M),2.);
    // reflections off both skins of the far wall (concave: inverted window)
    // going down they meet the sea, not the desk
    vec3 seaC=uAmbTop*.35;vec3 rw=reflect(d,-Nw);float u1=smoothstep(-.08,.06,rw.y);far+=Fw*(u1>0.?mix(seaC,envRefl(W,rw,3.),u1):seaC);
    if(F2<.999){vec3 rm=reflect(d,-M);float u2=smoothstep(-.08,.06,rm.y);far+=(1.-Fw)*(1.-Fw)*F2*gl*gl*(u2>0.?mix(seaC,envRefl(W,rm,3.),u2):seaC);}
    Lin+=(1.-I.a)*vt*far;}
   L+=Ti*Lin;
   // contact line: the meniscus is a tiny cylindrical lens
   float line=exp(-sq((dy-.10)/.13));L=mix(L,L*.35+T*.5*irradiance(normalize(vec3(V.x*.3,.9,V.z*.3)))/PI,line*.65);
  }
 }
 vec3 dl=irradiance(N0)/PI*.7+uColA*(saturate(dot(N0,uDirA))*.5+.5*pow(saturate(dot(V,uDirA)),4.)*2.)/PI+uColB*saturate(dot(N0,uDirB))/PI;
 L=mix(L,dl,saturate(dust));L=min(L,vec3(mix(6.,400.,smoothstep(.10,.16,c)))); // a mirror-bright rim would defeat the edge smoothing
 o=vec4(L,1.);}`);

/* ---------- light through the bottle onto the desk (photon mesh) ---------- */
export const photonVert = J(CONST, BOTTLE, /* glsl */`
uniform sampler2D tH;uniform vec3 uL;uniform vec3 uLPos;uniform float uPoint;uniform float uIor;uniform vec4 uMap;uniform vec3 uCx,uAx,uAy;uniform vec3 uSig;uniform vec3 uGA;uniform mat4 uShM;
out vec2 v0;out vec2 v1;out float vW,vT;out vec3 vS;out float vId; // vId names the path taken, so triangles that straddle two paths can be thrown away
float eta(vec2 xz){return textureLod(tH,wuv(xz),1.).x;}
void main(){vec3 tgt=uCx+uAx*position.x+uAy*position.y;vec3 o,d;if(uPoint>.5){o=uLPos;d=normalize(tgt-o);}else{d=-uL;o=tgt+uL*220.;}
 vec3 X0=o+d*((DESKY-o.y)/d.y);float w=1.;vec3 p=o;vec3 dir=d;vec3 mid=tgt;float ior=uIor;vId=0.;vT=0.;
 float t=hitOuter(o,d);
 if(t>0.){p=o+d*t;vec3 N=nOuter(p);float c=max(-dot(N,d),0.);w*=1.-fresnel(c,1.,ior);dir=refract(d,N,1./ior);float ti=hitInner(p+dir*.01,dir);
  if(ti<0.){vId=1.;float tt=exitOuter(p+dir*.02,dir);p+=dir*tt;w*=exp(-uGA.g*tt);vec3 M=nOuter(p);vec3 q=refract(dir,-M,ior);if(dot(q,q)<.5)w=0.;else{w*=1.-fresnel(max(dot(M,dir),0.),ior,1.);dir=q;}}
  else{p+=dir*ti;w*=exp(-uGA.g*ti);vec3 Ni=nInner(p);bool wet=p.y<eta(p.xz);vId=wet?3.:5.;float n2=wet?1.333:1.;w*=1.-fresnel(max(-dot(Ni,dir),0.),ior,n2);vec3 q=refract(dir,Ni,ior/n2);if(dot(q,q)<.5){w=0.;q=dir;}dir=q;mid=p+dir*30.;
   for(int b=0;b<3;b++){if(w<.004)break;float te=exitInner(p,dir);
    if(!wet){float ts=-1.;if(dir.y<0.){float a=0.;float st=te/14.;for(int i=0;i<14;i++){float tn=a+st;vec3 r=p+dir*tn;if(r.y<eta(r.xz)){float lo=a,hi=tn;for(int j=0;j<6;j++){float m=.5*(lo+hi);vec3 e=p+dir*m;if(e.y<eta(e.xz))hi=m;else lo=m;}ts=.5*(lo+hi);break;}a=tn;}}
      if(ts>0.){vId+=16.;p+=dir*ts;vec4 h=textureLod(tH,wuv(p.xz),1.);vec3 n=normalize(vec3(-h.y,1.,-h.z));mid=p;w*=1.-fresnel(max(-dot(n,dir),0.),1.,1.333);dir=refract(dir,n,1./1.333);wet=true;p.y-=.02;continue;}}
    else{float ts=-1.;if(dir.y>0.){float a=0.;float st=te/10.;for(int i=0;i<10;i++){float tn=a+st;vec3 r=p+dir*tn;if(r.y>eta(r.xz)){ts=a+st*.5;break;}a=tn;}}
      if(ts>0.){p+=dir*ts;w*=exp(-uSig.g*ts);vT+=ts;vec4 h=textureLod(tH,wuv(p.xz),1.);vec3 n=normalize(vec3(-h.y,1.,-h.z));vec3 r=refract(dir,-n,1.333);if(dot(r,r)<.5){vId+=64.;dir=reflect(dir,-n);p.y-=.03;}else{vId+=256.;dir=r;wet=false;p.y+=.03;}continue;}
      w*=exp(-uSig.g*te);vT+=te;}
    p+=dir*te;vec3 M=nInner(p);vec3 r=refract(dir,-M,(wet?1.333:1.)/ior);if(dot(r,r)<.5){w=0.;break;}float tg=exitOuter(p+M*.01,r);p+=r*tg;w*=exp(-uGA.g*tg);vec3 O=nOuter(p);vec3 z=refract(r,-O,ior);if(dot(z,z)<.5){w=0.;break;}w*=1.-fresnel(max(dot(O,r),0.),ior,1.);dir=z;break;}
  }}
 if(dir.y>-.02){w=0.;dir.y=-.02;}
 vec3 X=p+dir*((DESKY-p.y)/dir.y);if(uPoint>.5){float a=length(X-uLPos),b=length(X0-uLPos);w*=pow(a/b,3.);}
 v0=X0.xz;v1=X.xz;vW=w;vec4 s=uShM*vec4(mid,1.);vS=s.xyz*.5+.5;vec2 cc=(X.xz-uMap.xy)/uMap.zw*2.-1.;gl_Position=vec4(clamp(cc,-8.,8.),0.,1.);}`);
export const photonFrag = J('in vec2 v0;in vec2 v1;in float vW,vT;in vec3 vS;in float vId;out vec4 o;uniform vec3 uMask,uSig;uniform highp sampler2DShadow tSh;', /* glsl */`
void main(){if(fwidth(vId)>1e-3)discard;vec2 a=dFdx(v0),b=dFdy(v0),c=dFdx(v1),d=dFdy(v1);float r=abs(a.x*b.y-a.y*b.x)/max(1e-7,abs(c.x*d.y-c.y*d.x));
 float s=0.;for(int i=0;i<9;i++){vec2 e=vec2(i%3-1,i/3-1)*.0012;s+=texture(tSh,vec3(vS.xy+e,vS.z-.002));}s/=9.;if(any(lessThan(vS.xy,vec2(0.)))||any(greaterThan(vS.xy,vec2(1.))))s=1.;
 // a thin triangle can be shaded at a point outside itself, so what it carries must be held to what is possible
 o=vec4(uMask*min(r,8.)*clamp(vW,0.,1.)*s*exp(-(uSig-uSig.g)*clamp(vT,0.,70.)*.8),1.);}`);

/* ---------- PBR for ship, sails, ropes, room ---------- */
export const PBR = /* glsl */`
vec3 perturb(vec3 N,vec3 P,vec2 uv,vec3 m,float k){vec3 q0=dFdx(P),q1=dFdy(P);vec2 s0=dFdx(uv),s1=dFdy(uv);vec3 a=cross(q1,N),b=cross(N,q0);vec3 T=a*s0.x+b*s1.x,Bt=a*s0.y+b*s1.y;float d=max(dot(T,T),dot(Bt,Bt));float s=d==0.?0.:inversesqrt(d);m.xy*=k;return normalize(T*(m.x*s)+Bt*(m.y*s)+N*m.z);}
vec3 directSpec(vec3 N,vec3 V,vec3 L,vec3 F0,float a){vec3 H=normalize(L-V);float nh=saturate(dot(N,H)),nv=max(dot(N,-V),1e-3),nl=saturate(dot(N,L)),vh=saturate(dot(H,-V));return (F0+(1.-F0)*pow(1.-vh,5.))*D_GGX(nh,a)*V_Smith(nv,nl,a)*nl;}
`;
export { J };
