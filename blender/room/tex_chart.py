"""Stage 1a: engraved nautical chart, authored from scratch.
Outputs tex/chart_color.png (8192x6144, 600x450 mm), tex/chart_height.npy (2048x1536, metres), previews.
Run: cache/venv/bin/python tex_chart.py"""
import os, numpy as np, math
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy import ndimage as ndi
from skimage import measure
Image.MAX_IMAGE_PIXELS=None
H0=os.path.dirname(os.path.abspath(__file__)); T=H0+'/tex'
rng=np.random.default_rng(1869)
MMW,MMH=600.,450.
W,H=8192,6144; SS=2; PW,PH=W*SS,H*SS; K=PW/MMW      # px per mm at supersample
F='/System/Library/Fonts/Supplemental/'
def font(name,mm,idx=0): return ImageFont.truetype(F+name,max(4,int(mm*K*1.35)),index=idx)   # mm ~ cap height*1.0
DID='Didot.ttc'; BAS='Baskerville.ttc'; SNE='SnellRoundhand.ttc'; ZAP='Zapfino.ttf'; BOD='Bodoni 72.ttc'
def fidx(f):
    out={}
    for i in range(12):
        try: out[ImageFont.truetype(F+f,20,index=i).getname()[1]]=i
        except Exception: break
    return out
IB=fidx(BAS); ID=fidx(DID); ISN=fidx(SNE); IBO=fidx(BOD)
BI=IB['Italic']; BR=IB['Regular']; DI=ID.get('Italic',0); DR=ID['Regular']; BOI=IBO.get('Book Italic',0); BOB=IBO.get('Bold',0)
def fbm(h,w,scale,octv=6,seed=0,gain=.5):
    r=np.random.default_rng(seed); out=np.zeros((h,w),np.float32); a=1; s=scale
    for _ in range(octv):
        gh,gw=max(2,int(h/s)+3),max(2,int(w/s)+3); g=r.standard_normal((gh,gw)).astype(np.float32)
        z=ndi.zoom(g,(h/(gh-3),w/(gw-3)),order=3,mode='reflect'); oy,ox=int(h/(gh-3)),int(w/(gw-3))
        out+=a*z[oy:oy+h,ox:ox+w] if z.shape[0]>=oy+h and z.shape[1]>=ox+w else a*z[:h,:w]
        a*=gain; s/=2
        if s<2: break
    return out
# ---------------------------------------------------------------- terrain (local mm coords, x right, y up, centre origin)
GW,GH=4096,3072; gmm=MMW/GW
X,Y=np.meshgrid((np.arange(GW)+.5)*gmm-MMW/2, MMH/2-(np.arange(GH)+.5)*gmm)
n1=fbm(GH,GW,700,8,3,.52); n1/=n1.std(); n2=fbm(GH,GW,260,7,9,.55); n2/=n2.std()
def blob(cx,cy,sx,sy,rot=0,a=1):
    c,s=math.cos(rot),math.sin(rot); dx,dy=X-cx,Y-cy; u=(dx*c+dy*s)/sx; v=(-dx*s+dy*c)/sy
    return a*np.exp(-.5*(u*u+v*v)*1.0)
def sig(v): return 1/(1+np.exp(-v))
base=-1.02
base=base+2.5*sig(((Y-70)-0.35*(X+300)*.55-35*np.sin(X/55.))/26)                     # mainland NW/N
base=base+2.7*sig(((-Y-176)+.42*(X-180)+22*np.sin(X/38.))/20)                         # south-east promontory (foreground of the bottle)
base=base+blob(66,-52,20,11,.5,2.0)+blob(100,-20,9,6,-.3,1.7)+blob(-70,-60,38,22,.35,2.2)+blob(-150,-120,16,22,-.4,1.9)
base=base+blob(225,-8,17,34,-.35,2.0)+blob(250,-70,8,8,0,1.5)+blob(30,20,9,7,0,1.4)+blob(150,-105,9,5,.7,1.55)+blob(172,-78,4,3,0,1.3)+blob(212,-92,5,3.5,0,1.35)
base=base-blob(150,30,60,30,.3,.8)-blob(-230,-20,40,40,0,.4)
h=base+.30*n1+.17*n2
h=ndi.gaussian_filter(h,1.6)
land=h>0
lab,n=ndi.label(land); sz=ndi.sum(land,lab,range(1,n+1)); 
small=np.isin(lab,1+np.where(sz<260)[0]); land&=~small
lk,n=ndi.label(~land); sz=ndi.sum(~land,lk,range(1,n+1)); land|=np.isin(lk,1+np.where(sz<4000)[0])
dsea=ndi.distance_transform_edt(~land)*gmm; dland=ndi.distance_transform_edt(land)*gmm
depth=np.clip(1.2*dsea**.82+ (1.2+.9*n2)*np.clip(dsea/6,0,1)*2,0.3,None); depth*=1+.22*ndi.gaussian_filter(n1,8)
def toP(xmm,ymm): return ((xmm+MMW/2)*K,(MMH/2-ymm)*K)
def G(a,xmm,ymm):
    j=np.clip(((np.asarray(xmm)+MMW/2)/gmm).astype(int),0,GW-1); i=np.clip(((MMH/2-np.asarray(ymm))/gmm).astype(int),0,GH-1); return a[i,j]
ink=Image.new('L',(PW,PH),0); D=ImageDraw.Draw(ink)
def line(pts,w=.12,v=255): D.line([toP(*p) for p in pts],fill=v,width=max(1,int(round(w*K))),joint='curve')
def textc(x,y,s,f,v=255,anchor='mm'): D.text(toP(x,y),s,font=f,fill=v,anchor=anchor)
def textrot(x,y,s,f,ang,v=255,spacing=0):
    w=int(sum(f.getlength(c)+spacing for c in s))+80; hh=int(f.size*2)
    im=Image.new('L',(w,hh),0); d=ImageDraw.Draw(im); cx=40
    if spacing:
        for c in s: d.text((cx,hh//2),c,font=f,fill=v,anchor='lm'); cx+=f.getlength(c)+spacing
    else: d.text((w//2,hh//2),s,font=f,fill=v,anchor='mm')
    im=im.rotate(ang,expand=True,resample=Image.BICUBIC); px,py=toP(x,y)
    ink.paste(255,(int(px-im.width/2),int(py-im.height/2)),im)
def spaced(x,y,s,f,sp,v=255):
    tot=sum(f.getlength(c) for c in s)+sp*K*(len(s)-1); px,py=toP(x,y); cx=px-tot/2
    for c in s: D.text((cx,py),c,font=f,fill=v,anchor='lm'); cx+=f.getlength(c)+sp*K
# ---------------------------------------------------------------- plate layout
MX,MY=17.,16.            # paper margin
IX0,IX1,IY0,IY1=-MMW/2+MX+7,MMW/2-MX-7,-MMH/2+MY+7,MMH/2-MY-7       # inner neatline
OX0,OX1,OY0,OY1=IX0-5.2,IX1+5.2,IY0-5.2,IY1+5.2
# occupied zones for soundings: list of (x0,x1,y0,y1) or circles
CART=(70,172,62,176)      # title cartouche rect
ROSE=(12,-112,31); ROSE2=(-205,-60,19)
VIEWS=(-262,40,172,196)
keep=np.ones((GH,GW),bool)
def block(x0,x1,y0,y1): keep[(X>x0)&(X<x1)&(Y>y0)&(Y<y1)]=False
def blockc(x,y,r): keep[(X-x)**2+(Y-y)**2<r*r]=False
block(CART[0]-4,CART[1]+4,CART[2]-4,CART[3]+4)
# cartouche and views: land art must not run through them
artmask=np.ones((GH,GW),bool); artmask&=~((X>CART[0]-2)&(X<CART[1]+2)&(Y>CART[2]-2)&(Y<CART[3]+2))
inside=(X>IX0)&(X<IX1)&(Y>IY0)&(Y<IY1)
viewm=(X>VIEWS[0]-3)&(X<VIEWS[1]+3)&(Y>VIEWS[2]-6)
artmask&=inside&~viewm; keep&=inside&~viewm
# ---------------------------------------------------------------- coast
hh=np.where(land,np.maximum(h,.004),np.minimum(h,-.004))
hh=ndi.gaussian_filter(hh.astype(np.float32),.8)
coasts=measure.find_contours(hh,0)
def drawc(c,w,v=255,mask=artmask,dash=None):
    xs=(c[:,1]+.5)*gmm-MMW/2; ys=MMH/2-(c[:,0]+.5)*gmm; ok=G(mask,xs,ys); run=[]
    if dash is None:
        for a,b,o in zip(xs,ys,ok):
            if o: run.append((a,b))
            else:
                if len(run)>1: line(run,w,v)
                run=[]
        if len(run)>1: line(run,w,v)
    else:
        s=np.concatenate([[0],np.cumsum(np.hypot(np.diff(xs),np.diff(ys)))]); L=s[-1]; t=0; k=0
        while t<L:
            on,off=dash[k%len(dash)]; tt=np.linspace(t,min(L,t+on),4); px=np.interp(tt,s,xs); py=np.interp(tt,s,ys)
            if G(mask,px[:1],py[:1])[0]: 
                if on<.12: x_,y_=toP(px[0],py[0]); r=w*K*.62; D.ellipse((x_-r,y_-r,x_+r,y_+r),fill=v)
                else: line(list(zip(px,py)),w,v)
            t+=on+off; k+=1
for c in coasts:
    if len(c)<14: continue
    drawc(c,.17)
# shaded (weighted) coastline: thicker on the south-east sides, as engravers did
gy,gx=np.gradient(ndi.gaussian_filter(h,3)); gx,gy=gx,-gy
for c in coasts:
    if len(c)<14: continue
    xs=(c[:,1]+.5)*gmm-MMW/2; ys=MMH/2-(c[:,0]+.5)*gmm
    g=-(G(gx,xs,ys)*.7-G(gy,xs,ys)*.7); nn=np.hypot(G(gx,xs,ys),G(gy,xs,ys))+1e-9; s=np.clip(g/nn,0,1); ok=G(artmask,xs,ys)
    for i in range(0,len(xs)-3,3):
        if ok[i] and s[i]>.35: line([(xs[i],ys[i]),(xs[i+3],ys[i+3])],.17+.16*s[i])
# water lining: horizontal ruled strokes along the shore
nz=ndi.gaussian_filter(rng.standard_normal((GH,GW)).astype(np.float32),(0.1,14)); nz/=nz.std()
nzl=ndi.gaussian_filter(rng.standard_normal((GH,GW)).astype(np.float32),(3,30)); nzl/=nzl.std()
y=IY0+.2; row=0
while y<IY1:
    i=int((MMH/2-y)/gmm)
    reach=(1.5+.45*nz[i]+.5*nzl[i])+(1.1 if row%2==0 else 0)+(.9 if row%4==0 else 0)
    m=(dsea[i]>0.05)&(dsea[i]<reach)&artmask[i]
    d=np.diff(np.concatenate([[0],m.astype(int),[0]])); a=np.where(d==1)[0]; b=np.where(d==-1)[0]
    for p,q in zip(a,b):
        if q-p>2: line([(p*gmm-MMW/2,y),(q*gmm-MMW/2,y)],.075,225)
    y+=.36; row+=1
# shoal lines (dotted, one / three / five / ten fathom)
dd=ndi.gaussian_filter(np.where(land,-1.,depth),5)
for lev,dash,w in ((5.5,[(.02,.55)],.13),(11,[(.02,.4),(.02,1.2)],.13),(20,[(1.3,.5),(.02,.5)],.09),(34,[(2.2,.7),(.02,.45),(.02,.7)],.08)):
    for c in measure.find_contours(dd,lev):
        if len(c)>160: drawc(c,w,235,keep,dash)
# sand stipple inside the shallow zone on some coasts
sandn=ndi.gaussian_filter(rng.standard_normal((GH//8,GW//8)).astype(np.float32),9); sandn=ndi.zoom(sandn/sandn.std(),8,order=1)
P=rng.uniform([IX0,IY0],[IX1,IY1],(420000,2)); ds=G(dsea,P[:,0],P[:,1]); sn=G(sandn,P[:,0],P[:,1]); ok=(ds>.15)&(ds<3.2*np.clip(sn-.35,0,1.4))&G(artmask,P[:,0],P[:,1])&(rng.random(len(P))<np.exp(-ds/2.2))
for a,b in P[ok]:
    x_,y_=toP(a,b); r=rng.uniform(.035,.06)*K; D.ellipse((x_-r,y_-r,x_+r,y_+r),fill=235)
# ---------------------------------------------------------------- hills: hachures down the slope
e=ndi.gaussian_filter(np.where(land,np.clip(h,0,None)*(1-np.exp(-dland/5.)),0),7); hn=ndi.gaussian_filter(fbm(GH,GW,150,5,77,.55),3); hn/=hn.std()
e=np.where(land,e*(1+.0*hn)+.34*np.clip(hn,-.3,3)*(1-np.exp(-dland/7.)),0); e=ndi.gaussian_filter(e,4)
ey,ex=np.gradient(e,gmm); ey=-ey; sl=np.hypot(ex,ey)
print('elev',e.max(),np.percentile(sl[land],[50,90,99]))
s90=np.percentile(sl[land],93)
for lev in np.arange(.14,e.max(),.082):
    for c in measure.find_contours(e,lev):
        if len(c)<60: continue
        xs=(c[:,1]+.5)*gmm-MMW/2; ys=MMH/2-(c[:,0]+.5)*gmm; s=np.concatenate([[0],np.cumsum(np.hypot(np.diff(xs),np.diff(ys)))])
        for t in np.arange(0,s[-1],.36)+rng.uniform(0,.1):
            x=np.interp(t,s,xs); y=np.interp(t,s,ys); k=G(sl,x,y)/s90
            if k<.20 or not G(artmask,x,y): continue
            shade=.5+.5*np.clip((G(ex,x,y)*-.7+G(ey,x,y)*.7)/(G(sl,x,y)+1e-6),-1,1)     # NW light -> SE slopes heavier
            j=rng.uniform(-.35,.35)*.082/(G(sl,x,y)+1e-3); x-=j*G(ex,x,y)/(G(sl,x,y)+1e-6); y-=j*G(ey,x,y)/(G(sl,x,y)+1e-6); L=np.clip(.082/(G(sl,x,y)+1e-3),.45,2.4)*rng.uniform(.8,1.35); p=[(x,y)]
            for _ in range(4):
                g=G(sl,p[-1][0],p[-1][1])+1e-6; p.append((p[-1][0]-G(ex,p[-1][0],p[-1][1])/g*L/4,p[-1][1]-G(ey,p[-1][0],p[-1][1])/g*L/4))
            if G(dland,p[-1][0],p[-1][1])<.35: continue
            w=(.05+.13*np.clip(k,0,1.2)*(.35+.65*(1-shade)))
            line(p[:3],w); line(p[2:],w*.62)
# trees / marsh / settlements
def house(x,y,s=.55):
    x_,y_=toP(x,y); D.rectangle((x_-s*K*.6,y_-s*K*.35,x_+s*K*.6,y_+s*K*.35),fill=255)
for (cx,cy,nh,nm) in ((-118,85,34,'Merriden'),(249,-134,30,'St. Alcyone'),(232,-20,16,'Fort'),(-82,-72,16,'Kirkby')):
    placed=0; tries=0
    while placed<nh and tries<4000:
        tries+=1; x,y=rng.normal(cx,6),rng.normal(cy,4.5)
        if G(land,x,y) and G(dland,x,y)>.6 and G(artmask,x,y): house(x,y,rng.uniform(.35,.75)); placed+=1
for _ in range(9000):
    x,y=rng.uniform(IX0,IX1),rng.uniform(IY0,IY1)
    if G(land,x,y) and G(dland,x,y)>2 and G(artmask,x,y) and G(sl,x,y)/s90<.16 and G(sandn,x,y)>.25:
        for q in (-1,0,1): line([(x+q*.22,y),(x+q*.34,y+.55-.12*abs(q))],.055,215)
# ---------------------------------------------------------------- rhumb lines
def rose_lines(cx,cy,r0,every=1,w=.055):
    for k in range(0,32,every):
        a=math.radians(k*11.25); ux,uy=math.sin(a),math.cos(a); tt=np.arange(r0,700,.4); xs=cx+ux*tt; ys=cy+uy*tt
        ins=(xs>IX0)&(xs<IX1)&(ys>IY0)&(ys<IY1); xs,ys=xs[ins],ys[ins]; ok=~G(land,xs,ys)&G(keep,xs,ys); ok&=~(((xs-ROSE[0])**2+(ys-ROSE[1])**2<(ROSE[2]+1.5)**2)&((cx,cy)!=(ROSE[0],ROSE[1])))&~(((xs-ROSE2[0])**2+(ys-ROSE2[1])**2<(ROSE2[2]+1.5)**2)&((cx,cy)!=(ROSE2[0],ROSE2[1])))
        d=np.diff(np.concatenate([[0],ok.astype(int),[0]]))
        for p,q in zip(np.where(d==1)[0],np.where(d==-1)[0]):
            if q-p>3: line([(xs[p],ys[p]),(xs[q-1],ys[q-1])],w*(1.5 if k%8==0 else 1),200)
rose_lines(ROSE[0],ROSE[1],ROSE[2],1); rose_lines(ROSE2[0],ROSE2[1],ROSE2[2],2)
def poly(pts,fill): D.polygon([toP(*p) for p in pts],fill=fill)
def rose(cx,cy,R,main=True):
    x_,y_=toP(cx,cy); rr=(R+1)*K; D.ellipse((x_-rr,y_-rr,x_+rr,y_+rr),fill=0)
    def circ(r,w): q=r*K; D.ellipse((x_-q,y_-q,x_+q,y_+q),outline=255,width=max(1,int(w*K)))
    for r,w in ((R,.22),(R*.965,.07),(R*.90,.07),(R*.885,.14),(R*.62,.07),(R*.60,.07)): circ(r,w)
    for d in range(360):
        a=math.radians(d); l=.90 if d%5 else (.88 if d%10 else .86); 
        line([(cx+R*.965*math.sin(a),cy+R*.965*math.cos(a)),(cx+R*(l+.035 if d%5 else .90)*math.sin(a),cy+R*(l+.035 if d%5 else .90)*math.cos(a))],.06)
        if d%10==0 and main:
            textrot(cx+R*.835*math.sin(a),cy+R*.835*math.cos(a),str(d if d<=90 else (180-d if d<=180 else (d-180 if d<=270 else 360-d))),font(BAS,R*.032,BI),-d)
    def star(n,off,rl,rw,hatch):
        for k in range(n):
            a=math.radians(360/n*k+off); u=(math.sin(a),math.cos(a)); 
            for sgn in (1,-1):
                b=a+sgn*math.radians(rw[1]); tip=(cx+u[0]*rl,cy+u[1]*rl); sh=(cx+math.sin(b)*rw[0],cy+math.cos(b)*rw[0])
                poly([(cx,cy),tip,sh],0); line([(cx,cy),tip,sh,(cx,cy)],.09)
                if sgn>0:                                  # shaded half: fine engraved hatching
                    for t in np.linspace(.03,.97,int(rl*2.6)):
                        q0=(cx+(tip[0]-cx)*t,cy+(tip[1]-cy)*t); 
                        ts=rw[0]/rl*math.cos(math.radians(rw[1]))
                        if t<ts: q1=(cx+(sh[0]-cx)*t/ts,cy+(sh[1]-cy)*t/ts)
                        else: f=(t-ts)/(1-ts); q1=(sh[0]+(tip[0]-sh[0])*f,sh[1]+(tip[1]-sh[1])*f)
                        line([q0,q1],.10 if hatch else .07)
    star(16,11.25/1,R*.57,(R*.12,11.25),False); star(8,22.5,R*.60,(R*.14,14),False); star(4,45,R*.72,(R*.16,20),True); star(4,0,R*.80,(R*.20,22.5),True)
    for r,w in ((R*.10,.12),(R*.075,.06)): q=r*K; D.ellipse((x_-q,y_-q,x_+q,y_+q),fill=0,outline=255,width=max(1,int(w*K)))
    # north fleur-de-lis
    f=ImageFont.truetype(F+'Bodoni Ornaments.ttf',int(R*.30*K)); s=R*.17; bx,by=cx,cy+R*1.03
    def bez(p0,p1,p2,p3,n=24):
        t=np.linspace(0,1,n)[:,None]; p0,p1,p2,p3=map(np.array,(p0,p1,p2,p3)); return ((1-t)**3*p0+3*(1-t)**2*t*p1+3*(1-t)*t*t*p2+t**3*p3)
    c=np.vstack([bez((0,0),(-.34,.35),(-.30,.75),(0,1.25)),bez((0,1.25),(.30,.75),(.34,.35),(0,0))])*s+[bx,by+s*.35]; poly([tuple(p) for p in c],255)
    for sg in (1,-1):
        c=np.vstack([bez((.08*sg,0),(.2*sg,.5),(.75*sg,1.05),(.85*sg,.45)),bez((.85*sg,.45),(.80*sg,.15),(.62*sg,.25),(.62*sg,.42)),bez((.62*sg,.42),(.55*sg,.62),(.32*sg,.35),(.12*sg,-.05))])*s+[bx,by+s*.35]; poly([tuple(p) for p in c],255)
    c=np.array([(-.5,.28),(.5,.28),(.5,.12),(-.5,.12)])*s+[bx,by+s*.25]; poly([tuple(p) for p in c],255)
    c=np.vstack([bez((-.1,.1),(-.1,-.3),(-.4,-.45),(-.45,-.35)),bez((-.45,-.35),(-.2,-.2),(-.05,-.5),(0,-.75)),bez((0,-.75),(.05,-.5),(.2,-.2),(.45,-.35)),bez((.45,-.35),(.4,-.45),(.1,-.3),(.1,.1))])*s+[bx,by+s*.35]; poly([tuple(p) for p in c],255)
    if main:
        for ang,t in ((90,'E'),(180,'S'),(270,'W')):
            a=math.radians(ang); textrot(cx+R*1.07*math.sin(a),cy+R*1.07*math.cos(a),t,font(DID,R*.07,DR),-ang if ang!=180 else 0)
        for a,t in ((45,'N.E.'),(135,'S.E.'),(225,'S.W.'),(315,'N.W.')):
            r=math.radians(a); textrot(cx+R*.77*math.sin(r),cy+R*.77*math.cos(r),t,font(BAS,R*.045,BR),-a if a in(45,315) else 180-a)
        for k,t in enumerate(['N.b.E.','N.N.E.','N.E.b.N.','','N.E.b.E.','E.N.E.','E.b.N.','','E.b.S.','E.S.E.','S.E.b.E.','','S.E.b.S.','S.S.E.','S.b.E.','','S.b.W.','S.S.W.','S.W.b.S.','','S.W.b.W.','W.S.W.','W.b.S.','','W.b.N.','W.N.W.','N.W.b.W.','','N.W.b.N.','N.N.W.','N.b.W.']):
            a=(k+1)*11.25; r=math.radians(a)
            if t: textrot(cx+R*.68*math.sin(r),cy+R*.68*math.cos(r),t,font(BAS,R*.024,BI),-a)
        # magnetic meridian
        a=math.radians(-22.2); line([(cx-math.sin(a)*R*.58,cy-math.cos(a)*R*.58),(cx+math.sin(a)*R*.60,cy+math.cos(a)*R*.60)],.12)
        p=(cx+math.sin(a)*R*.60,cy+math.cos(a)*R*.60); 
        poly([p,(p[0]+R*.05*math.sin(a+2.75),p[1]+R*.05*math.cos(a+2.75)),(p[0]+R*.05*math.sin(a-2.75),p[1]+R*.05*math.cos(a-2.75))],255)
        textrot(cx-R*.155,cy+R*.265,'Var. 22° 14\u2032 W.',font(BAS,R*.030,BI),90+22.2-0)
rose(*ROSE); rose(*ROSE2,main=False)
blockc(ROSE[0],ROSE[1],ROSE[2]+6); blockc(ROSE2[0],ROSE2[1],ROSE2[2]+5)
# ---------------------------------------------------------------- place names
seaT=font(BAS,5.2,BI)
names=[]
def nm(x,y,s,mm,f=(BAS,BI),ang=0,sp=0,halo=True):
    ff=font(f[0],mm,f[1]); w=(sum(ff.getlength(c) for c in s)/K+sp*(len(s)-1)); block(x-w/2-1.5,x+w/2+1.5,y-mm*1.1,y+mm*1.1) if abs(ang)<8 else blockc(x,y,w/2)
    if halo:                                               # engravers left the work clear round lettering
        px,py=toP(x,y)
        if abs(ang)<1: D.rectangle((px-(w/2+.7)*K,py-mm*.75*K,px+(w/2+.7)*K,py+mm*.75*K),fill=0)
    if ang: textrot(x,y,s,ff,ang,spacing=sp*K)
    else: spaced(x,y,s,ff,sp)
nm(-150,-6,'HALCYON  SOUND',6.2,(DID,DR),14,3.6,False)
nm(120,-62,'The  Narrows',3.0,(BAS,BI),24,.8,False)
nm(-215,120,'MERRIDENSHIRE',5.2,(DID,DR),0,2.6)
nm(258,-172,'SOUTH  FORELAND',2.5,(DID,DR),46,.7,False)
nm(-72,-64,'GANNET  ISLE',3.0,(DID,DR),0,.8)
nm(66,-53,'Merle  I.',2.6); nm(100,-21,'Tern  Holm',1.9); nm(-150,-121,'Skerry  Fell',2.2); nm(226,-12,'EAST  ISLE',2.7,(DID,DR),0,.6); nm(30,19.5,'Calf',1.9)
nm(-112,69,'Merriden',2.5,(BAS,BR)); nm(222,-131,'St. Alcyone',2.2,(BAS,BR)); nm(-84,-96,'Kirkby',1.9,(BAS,BR)); nm(153,-111.5,'Hen & Chickens',1.7); nm(173,-83,'Black Rk.',1.5); nm(213,-98,'Ceyx Rk.',1.5); nm(250,-80,'Lt. Ho.',1.6)
nm(-20,-165,'Good holding ground',1.9); nm(100,-98,'Kingfisher  Bank',2.3,(BAS,BI),-18,.5,False); nm(-236,-128,'WESTERN  OCEAN',3.4,(DID,DR),90,1.8,False)
nm(-40,20,'Mid  Channel',2.3,(BAS,BI),8,.7,False); nm(185,10,'Halcyon  Roads',2.7,(BAS,BI),-28,.7,False)
# headland names set normal to the coast
for (x,y,s,a) in ((205,-149,'Alcyone Pt.',44),(-24,33,'Cape Merriden',0),(-163,43,'Old Head',0),(192,-178,'Gull Pt.',38),(-244,97,'Long Ness',-8)):
    blockc(x,y,6); textrot(x,y,s,font(BAS,1.75,BI),a)
def anchor(x,y,s=2.2,rot=15):
    r=math.radians(rot); c,sn=math.cos(r),math.sin(r); T_=lambda p:(x+(p[0]*c-p[1]*sn)*s,y+(p[0]*sn+p[1]*c)*s)
    line([T_((0,.75)),T_((0,-.8))],.2); line([T_((-.38,.55)),T_((.38,.55))],.17); a=np.linspace(math.radians(200),math.radians(340),20)
    line([T_((.75*math.cos(q),.0+.8*math.sin(q))) for q in a],.22); px,py=toP(*T_((0,.93))); q=.17*s*K; D.ellipse((px-q,py-q,px+q,py+q),outline=255,width=int(.12*K))
    for sg in (1,-1): poly([T_((sg*.86,-.12)),T_((sg*.52,-.22)),T_((sg*.8,-.46))],255)
    blockc(x,y,s*1.5)
for a in ((112,-84),(-30,-140),(196,-30),(-100,-10),(150,-40),(-200,10),(40,-20)): 
    if G(dsea,*a)>3: anchor(*a,rot=rng.uniform(-20,20))
def rock(x,y):
    for q in (0,60,120): a=math.radians(q); line([(x-.55*math.cos(a),y-.55*math.sin(a)),(x+.55*math.cos(a),y+.55*math.sin(a))],.09)
    for q in range(8): a=q*math.pi/4; px,py=toP(x+1.05*math.cos(a),y+1.05*math.sin(a)); r=.05*K; D.ellipse((px-r,py-r,px+r,py+r),fill=255)
k=0
while k<90:
    x,y=rng.uniform(IX0+3,IX1-3),rng.uniform(IY0+3,IY1-3); d=G(dsea,x,y)
    if 1.6<d<9 and G(keep,x,y) and G(sandn,x,y)<.2: rock(x,y); blockc(x,y,1.7); k+=1
# light house star + sector dots
for (x,y) in ((250,-71),(-165,54),(-48,42)):
    for q in range(12): a=q*math.pi/6; line([(x,y),(x+1.7*math.cos(a),y+1.7*math.sin(a))],.09)
    px,py=toP(x,y); r=.45*K; D.ellipse((px-r,py-r,px+r,py+r),fill=255)
# ---------------------------------------------------------------- soundings
occ=~keep; occd=ndi.distance_transform_edt(~occ)*gmm
sfs={s:font(BAS,s,BI) for s in (1.15,1.35)}; qf=font(BAS,.85,BI); cnt=0
quals=['f.s.','m.','s.sh.','r.','c.s.','bk.m.','gr.','oz.','sh.','bl.m.']
pts=[]; cell={}
def far(x,y,r):
    ci,cj=int(x//8),int(y//8)
    for a in range(ci-2,ci+3):
        for b in range(cj-2,cj+3):
            for (u,v) in cell.get((a,b),()):
                if ((u-x)*.8)**2+(v-y)**2<r*r: return False
    return True
# survey lines: soundings run along ship tracks -> stretched spacing
for _ in range(90000):
    x,y=rng.uniform(IX0+3,IX1-3),rng.uniform(IY0+2,IY1-2); d=G(dsea,x,y)
    if d<2.4 or not G(keep,x,y) or occd[int((MMH/2-y)/gmm),int((x+MMW/2)/gmm)]<1.6: continue
    r=np.clip(3.3+d*.075,3.3,7.4)
    if not far(x,y,r): continue
    cell.setdefault((int(x//8),int(y//8)),[]).append((x,y)); v=float(G(depth,x,y)); s=1.15 if v<10 else 1.35
    t=str(int(round(v))) if v>=6 else (str(int(v)) if v-int(v)<.3 else str(int(v))+('¼' if v-int(v)<.42 else '½' if v-int(v)<.7 else '¾'))
    if t=='0': t='½'
    textc(x,y,t,sfs[s]); cnt+=1
    if rng.random()<.16: textc(x+.4,y-1.65,quals[rng.integers(len(quals))],qf,235)
print('soundings',cnt)
# ---------------------------------------------------------------- borders / graticule
def rect(x0,x1,y0,y1,w): line([(x0,y0),(x1,y0),(x1,y1),(x0,y1),(x0,y0)],w)
rect(IX0,IX1,IY0,IY1,.14); rect(IX0-1.3,IX1+1.3,IY0-1.3,IY1+1.3,.09); rect(IX0-2.7,IX1+2.7,IY0-2.7,IY1+2.7,.09); rect(OX0,OX1,OY0,OY1,.12); rect(OX0-1.5,OX1+1.5,OY0-1.5,OY1+1.5,.75)
mn=4.6                                                    # mm per minute of longitude
def grat(horizontal):
    a0,a1=(IX0,IX1) if horizontal else (IY0,IY1); sc=mn if horizontal else mn*1.32; k0=0
    m=0; p=a0+1.7
    while p<a1:
        q=min(p+sc,a1)
        for side in (0,1):
            base=(IY0 if side==0 else IY1) if horizontal else (IX0 if side==0 else IX1); sg=-1 if side==0 else 1
            f=(lambda t,o:(t,base+sg*o)) if horizontal else (lambda t,o:(base+sg*o,t))
            if m%2==0: poly([f(p,1.3),f(q,1.3),f(q,2.7),f(p,2.7)],255)
            line([f(p,0 if m%5 else 0),f(p,1.3)],.09)
            for t in range(1,6): line([f(p+(q-p)*t/6,0),f(p+(q-p)*t/6,.55 if t!=3 else .95)],.055)
            line([f(p,2.7),f(p,5.2 if m%5==0 else 3.3)],.09)
            if m%5==0:
                val=(m*1)%60; deg=(5 if horizontal else 50)-(0); s=f'{val:02d}\u2032' if val else f'{deg}°'
                tx=f(p+sc*.55,3.95); fo=font(BAS,1.25,BR)
                if horizontal: textc(*tx,s,fo)
                else: textrot(*tx,s,fo,90)
        p+=sc; m+=1
grat(True); grat(False)
# faint graticule lines through the plate
for m in range(5,130,5):
    x=IX0+1.7+m*mn*2
    if x<IX1:
        ys=np.arange(IY0,IY1,.4); ok=~G(land,np.full_like(ys,x),ys)&G(keep,np.full_like(ys,x),ys); d=np.diff(np.concatenate([[0],ok.astype(int),[0]]))
        for p,q in zip(np.where(d==1)[0],np.where(d==-1)[0]): line([(x,ys[p]),(x,ys[q-1])],.05,190)
    y=IY0+1.7+m*mn*1.32*2
    if y<IY1:
        xs=np.arange(IX0,IX1,.4); ok=~G(land,xs,np.full_like(xs,y))&G(keep,xs,np.full_like(xs,y)); d=np.diff(np.concatenate([[0],ok.astype(int),[0]]))
        for p,q in zip(np.where(d==1)[0],np.where(d==-1)[0]): line([(xs[p],y),(xs[q-1],y)],.05,190)
# ---------------------------------------------------------------- cartouche
cx=(CART[0]+CART[1])/2; top=CART[3]
def flourish(y,w,s=1):
    t=np.linspace(-1,1,240)
    for ph,a in ((0,1.5),(math.pi,1.5)): line([(cx+w*u,y+a*s*math.sin(ph+u*math.pi*3)*(1-u*u)) for u in t],.10)
    for sg in (1,-1):
        q=np.linspace(0,5.2*math.pi,160); r=2.3*s*(1-q/(5.6*math.pi)); line([(cx+sg*(w+2.0*s-r_*math.cos(a)+0.3),y+r_*math.sin(a)) for a,r_ in zip(q,r)],.13)
    line([(cx-w,y),(cx+w,y)],.08)
textc(cx,top-7,'A  Chart',font(SNE,7.2,0)); flourish(top-15.5,20)
textc(cx,top-20.5,'of  the',font(BAS,2.4,BI)); spaced(cx,top-27.5,'APPROACHES',font(DID,5.0,DR),1.5); textc(cx,top-34,'to',font(BAS,2.4,BI))
def outlined(x,y,s,f,sp):                                 # open-face shaded capitals, line filled
    tot=sum(f.getlength(c) for c in s)+sp*K*(len(s)-1); w,hh=int(tot+80),int(f.size*1.6); m=Image.new('L',(w,hh),0); d=ImageDraw.Draw(m); c_=40
    for c in s: d.text((c_,hh//2),c,font=f,fill=255,anchor='lm'); c_+=f.getlength(c)+sp*K
    a=np.array(m)>127; sh=np.zeros_like(a); 
    for k in range(int(.55*K)): sh|=np.roll(np.roll(a,k,0),k,1)
    dt=ndi.distance_transform_edt(a); out=(a&(dt<.13*K))|(a&((np.arange(hh)[:,None]%int(.42*K))<int(.13*K)))|(sh&~ndi.binary_dilation(a,iterations=int(.10*K)))
    im=Image.fromarray((out*255).astype(np.uint8)); px,py=toP(x,y); ink.paste(255,(int(px-w/2),int(py-hh/2)),im)
outlined(cx,top-43,'HALCYON',font(DID,9.0,DR),2.6)
outlined(cx,top-55,'SOUND',font(DID,6.8,DR),2.6)
textc(cx,top-64,'with  the  adjacent  Islands,  Rocks  &  Shoals,',font(BAS,2.35,BI)); textc(cx,top-70,'Surveyed  by  Captn. J. R. Merriden,',font(SNE,3.7,0)); textc(cx,top-76,'in the Sloop  KINGFISHER,',font(BAS,2.2,BR)); textc(cx,top-82.5,'1851.',font(DID,3.0,DR)); flourish(top-89.5,15,.8)
textc(cx,top-95,'Soundings in Fathoms, reduced to Low Water Spring Tides.',font(BAS,1.35,BI)); textc(cx,top-98.6,'High Water, Full & Change, V h. 40 m.  Rise 14 feet.',font(BAS,1.35,BI))
# scale bar
sy=top-107; x0=cx-40
for r_,(a,b) in enumerate(((0,1.0),(1.0,2.0))): pass
rect(x0,x0+80,sy,sy+1.5,.09); line([(x0,sy+.75),(x0+80,sy+.75)],.07)
for k in range(8): 
    y0=sy if k%2 else sy+.75; poly([(x0+10*k,y0),(x0+10*k+10,y0),(x0+10*k+10,y0+.75),(x0+10*k,y0+.75)],255)
    textc(x0+10*k,sy+3,str(k),font(BAS,1.3,BR))
textc(x0+80,sy+3,'8',font(BAS,1.3,BR)); textc(cx,sy-2.6,'Scale of Nautick Miles',font(BAS,1.6,BI))
# ---------------------------------------------------------------- coastal views
vx0,vx1,vy0,vy1=VIEWS
labs=['Appearance of  Cape Merriden,  bearing N.E. b. E., distant five Leagues.','The entrance to  Halcyon Sound,  Gannet Isle in one with the Old Head,  N. ½ W.']
for r_,yb in enumerate((187.5,176.5)):
    xs=np.arange(vx0,vx1,.12); q=fbm(900,len(xs),420,7,50+r_)[450]; q=(q-q.min())/np.ptp(q); env=np.clip(np.sin((xs-vx0)/(vx1-vx0)*math.pi*(2+r_)+.6*r_)+.55,0,1)**.7; hv=(8.6*env*(.30+.70*q**1.3)+.5*(env>.03))*np.clip(env*12,0,1); 
    line([(vx0,yb),(vx1,yb)],.08)
    line([(a,yb+b) for a,b in zip(xs,hv)],.13); slope=np.gradient(hv,.12)
    for k in range(0,len(xs),2):
        if hv[k]>.35:
            d=np.clip(.35+.9*slope[k],.12,.92)*hv[k]*rng.uniform(.7,1); line([(xs[k],yb+hv[k]),(xs[k]+.35*np.sign(slope[k]+.01)*d*.3,yb+hv[k]-d)],.055+.03*(slope[k]>.3),225)
    for k in range(60): a=rng.uniform(vx0,vx1-6); line([(a,yb-.35-rng.uniform(0,.9)),(a+rng.uniform(2,7),yb-.35-rng.uniform(0,.05)-.4*(k%3))],.05,170) if False else None
    textc((vx0+vx1)/2,yb-2.2,labs[r_],font(BAS,1.5,BI))
line([(vx0-3,vy0-6),(vx1+3,vy0-6),(vx1+3,IY1)],.10); line([(vx0-3,vy0-6.7),(vx1+3.7,vy0-6.7),(vx1+3.7,IY1)],.06)
# imprint
textc(0,OY0-4.4,'Engraved by W. Harker & Son, Cheapside.',font(BAS,1.45,BI)); textc(-235,OY0-4.4,'Magnetic Bearings.',font(BAS,1.3,BI)); textc(238,OY0-4.4,'Price Three Shillings.',font(BAS,1.3,BI)); textc(OX1-6,OY1+4.6,'2167',font(DID,2.2,DR))
ink=ink.resize((W,H),Image.LANCZOS); INK=np.asarray(ink,np.float32)/255
Image.fromarray((255-INK*255).astype(np.uint8)).resize((2048,1536),Image.LANCZOS).save(H0+'/cache/chart_ink.png')
np.save(H0+'/cache/chart_ink.npy',(INK*255).astype(np.uint8))
Image.fromarray(land.astype(np.uint8)*255).resize((W,H),Image.BILINEAR).save(H0+'/cache/chart_land.png')
