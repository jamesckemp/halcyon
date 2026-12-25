"""Stage 1b: aged paper, folds, foxing, hand colouring; composes ink onto paper.
Run after tex_chart.py. Outputs tex/chart_color.png (8192x6144) + tex/chart_height.npy (metres, 2048x1536) + tex/chart_normal.png + tex/chart_orm.png"""
import os, sys, numpy as np, math
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy import ndimage as ndi
import cv2
Image.MAX_IMAGE_PIXELS=None
H0=os.path.dirname(os.path.abspath(__file__)); T=H0+'/tex'; C=H0+'/cache'
W,H=8192,6144; MMW,MMH=600.,450.; K=W/MMW
rng=np.random.default_rng(7)
def noise(w,h,cell,seed,octv=5,gain=.5,aniso=1.):
    r=np.random.default_rng(seed); out=np.zeros((h,w),np.float32); a=1.
    for _ in range(octv):
        gw,gh=max(4,int(w/cell/aniso)+3),max(4,int(h/cell)+3)
        g=r.standard_normal((gh,gw)).astype(np.float32); out+=a*cv2.resize(g,(w,h),interpolation=cv2.INTER_CUBIC); a*=gain; cell/=2
        if cell<1.5: break
    return (out-out.mean())/out.std()
def gn(s,seed):
    a=cv2.GaussianBlur(np.random.default_rng(seed).standard_normal((H,W)).astype(np.float32),(0,0),s); return a/a.std()
def fibres():                                             # laid pulp fibres: short curved hairs, light and dark
    r=np.random.default_rng(91); im=np.zeros((H,W),np.float32)
    for sg in (1,-1):
        a=np.zeros((H,W),np.uint8)
        for _ in range(60000):
            x,y=r.uniform(0,W),r.uniform(0,H); t=r.uniform(0,6.28); l=r.uniform(5,26); c=r.normal(0,.05); p=[]
            for k in range(6): p.append((x,y)); x+=math.cos(t)*l/5; y+=math.sin(t)*l/5; t+=c*l/5
            cv2.polylines(a,[(np.array(p)*8).astype(np.int32)],False,int(r.uniform(60,200)),1,cv2.LINE_AA,3)
        im+=sg*cv2.GaussianBlur(a.astype(np.float32)/255,(0,0),.7)
    return im/im.std()
ink=np.load(C+'/chart_ink.npy').astype(np.float32)/255
land=np.asarray(Image.open(C+'/chart_land.png'),np.float32)/255
xx,yy=np.meshgrid(np.arange(W,dtype=np.float32)/K,np.arange(H,dtype=np.float32)/K)       # mm from top left
lin=lambda c:(np.array(c,np.float32)/255)**2.2
# base sheet
n_big=noise(W,H,1500,1,4); n_mid=noise(W,H,260,2,5); n_f=gn(5,3)+.7*gn(11,4)+.5*gn(2,5); n_f/=n_f.std(); fib=fibres()
paper=np.empty((H,W,3),np.float32); c0,c1=lin((228,213,182)),lin((200,174,130))
t=np.clip(.34+.16*n_big+.08*n_mid,0,1)
edge=np.minimum(np.minimum(xx,MMW-xx),np.minimum(yy,MMH-yy)); wob=edge+6*n_mid*np.exp(-edge/30)
t=np.clip(t+.62*np.exp(-np.clip(wob,0,None)/9.)+.25*np.exp(-np.clip(wob,0,None)/40.),0,1)
for i in range(3): paper[...,i]=c0[i]*(1-t)+c1[i]*t
paper*=(1+.018*n_f+.011*fib)[...,None]
# old hand colouring: thin wash along the land side of the coast + pale sea-green in the shallows
L4=cv2.resize(land,(W//4,H//4),interpolation=cv2.INTER_AREA)>.5
di=cv2.resize(ndi.distance_transform_edt(L4).astype(np.float32),(W,H))*4/K; do=cv2.resize(ndi.distance_transform_edt(~L4).astype(np.float32),(W,H))*4/K
wash=np.clip((3.6+.7*n_mid-di)/.8,0,1)*(land>.5)*(.72+.12*n_mid+.35*np.exp(-np.abs(di-3.2)/.5)); plate=(xx>24)&(xx<MMW-24)&(yy>23)&(yy<MMH-23); wash=np.clip(wash,0,1)*.52*plate
tint=np.where((xx<395)[...,None]&(yy<210)[...,None],lin((205,136,104))/c0,np.where((xx>480)[...,None]&(yy>300)[...,None],lin((206,176,92))/c0,lin((150,164,112))/c0)).astype(np.float32)
paper*=1-wash[...,None]*(1-tint)
sw=np.clip((2.6+.5*n_mid-do)/1.4,0,1)*(land<.5)*.30*plate; paper*=1-sw[...,None]*(1-lin((158,186,170))/c0)
# folds: 3 vertical, 1 horizontal  (mm)
VF=[150.,300.,450.]; HF=[225.]
wv=noise(16,H,400,31,3)[:,0]*.35; wh=noise(W,16,400,32,3)[0]*.35
dirt=np.zeros((H,W),np.float32); crack=np.zeros((H,W),np.float32)
nl=noise(W,H,60,12,5)
for k,x in enumerate(VF):
    d=np.abs(xx-x-wv[:,None]); dirt+=(.42*np.exp(-d/1.6)+.22*np.exp(-d/7))*(.75+.35*nl); crack+=np.exp(-(d/.16)**2)*np.clip(nl*.55+.45,0,1)
for y in HF:
    d=np.abs(yy-y-wh[None,:]); dirt+=(.42*np.exp(-d/1.6)+.22*np.exp(-d/7))*(.75+.35*nl); crack+=np.exp(-(d/.16)**2)*np.clip(nl*.55+.45,0,1)
dirt=np.clip(dirt,0,1.1); paper*=1-dirt[...,None]*(1-lin((176,142,98))/c0)*.62
# creases (short, sharp, random) used for colour and height
cre=Image.new('L',(W//2,H//2),0); cd=ImageDraw.Draw(cre); segs=[]
for _ in range(26):
    a=rng.uniform(0,math.pi); x,y=rng.uniform(0,MMW),rng.uniform(0,MMH); l=rng.uniform(12,70)
    if rng.random()<.6: x,y=(rng.choice([rng.uniform(0,45),rng.uniform(555,600)]),y) if rng.random()<.5 else (x,rng.choice([rng.uniform(0,35),rng.uniform(415,450)]))
    p=[(x,y)]; 
    for _ in range(9): a+=rng.normal(0,.10); p.append((p[-1][0]+math.cos(a)*l/9,p[-1][1]+math.sin(a)*l/9))
    cd.line([(u*K/2,v*K/2) for u,v in p],fill=int(rng.uniform(90,230)),width=2); segs.append(p)
cre=cv2.resize(np.asarray(cre,np.float32)/255,(W,H)); creb=cv2.GaussianBlur(cre,(0,0),3); paper*=1-.35*np.clip(creb*2,0,1)[...,None]*(1-lin((150,118,80))/c0)
# foxing
fox=np.zeros((H//2,W//2),np.float32); dens=noise(W//2,H//2,500,40,3)
for _ in range(1500):
    x,y=int(rng.uniform(0,W//2)),int(rng.uniform(0,H//2)); 
    if dens[y,x]<rng.normal(.55,.5): continue
    r=float(np.exp(rng.normal(1.15,.75))); R=int(r*5+3); y0,y1,x0,x1=max(0,y-R),min(H//2,y+R+1),max(0,x-R),min(W//2,x+R+1)
    gy,gx=np.mgrid[y0:y1,x0:x1]; d=np.hypot(gx-x,(gy-y)*rng.uniform(.8,1.25)); fox[y0:y1,x0:x1]+=rng.uniform(.15,.75)*(np.exp(-(d/r)**2)*.7+.35*np.exp(-(d/(r*2.3))**2))
fox=cv2.resize(np.clip(fox,0,1),(W,H)); fox=np.clip(fox*(1+.25*n_mid),0,1); paper*=1-fox[...,None]*(1-lin((158,104,56))/c0)*.85
# damp tide-marks and one tea/rum glass ring
def tide(cx,cy,r,irr,seed,s):
    a=noise(W//4,H//4,150,seed,5); x4,y4=xx[::4,::4],yy[::4,::4]; d=np.hypot(x4-cx,(y4-cy)*1.2)+a[:x4.shape[0],:x4.shape[1]]*irr-r
    m=np.clip(-d/2,0,1)*.12+np.exp(-(d/.9)**2)*.50+np.exp(np.clip(d,None,0)/9)*(d<0)*.26; return cv2.resize(m.astype(np.float32),(W,H))*s
st=tide(610,30,95,7,61,1.)+tide(20,470,80,9,62,.9)+tide(240,330,1,0,63,0)
rg=np.hypot(xx-118,yy-292)+.35*nl; ang=np.arctan2(yy-292,xx-118); st+=(np.exp(-((rg-33)/.55)**2)*.42+np.exp(-((rg-32.0)/1.7)**2)*.16)*np.clip(.62+.55*np.sin(ang*1.0+.8)+.2*nl,0,1)
st=np.clip(st,0,1); paper*=1-st[...,None]*(1-lin((150,108,62))/c0)*.75
# thumb grime
gr=np.clip(noise(W,H,700,71,4)*.5-.25,0,1)*.28; paper*=1-gr[...,None]*(1-lin((165,138,104))/c0)
# ---- ink: brown-black, slightly uneven, soaked a hair into the fibres, worn on the folds
I=ink*1.02+cv2.GaussianBlur(ink,(0,0),1.6)*.16; I=np.clip(I*(.90+.07*n_mid+.10*fib*.5+.06*n_f),0,1)
wear=np.clip(1-.75*np.clip(crack,0,1)-.5*np.clip(creb*1.5,0,1),.12,1); I*=wear
inkc=lin((38,27,20)); col=paper*(1-I[...,None]*.93)+inkc*I[...,None]*.93
col=col*(1-np.clip(crack,0,1)[...,None]*.55)+lin((214,196,158))*np.clip(crack,0,1)[...,None]*.55*np.clip(.8+.2*nl,0,1)[...,None]
# ---- navigator's pencil: course line, fixes, notes
pen=Image.new('L',(W,H),0); pd=ImageDraw.Draw(pen); mm=lambda x,y:((x+300)*K,(225-y)*K)
tr=[(-262,20),(-120,8),(-52,-12),(20,-40),(84,-78),(136,-92),(176,-55),(206,38)]
for a,b in zip(tr[:-1],tr[1:]): pd.line([mm(*a),mm(*b)],fill=150,width=3)
for k,p in enumerate(tr[1:]):
    x,y=mm(*p); r=1.5*K; pd.line((x-r,y-r,x+r,y+r),fill=175,width=3); pd.line((x-r,y+r,x+r,y-r),fill=175,width=3); pd.ellipse((x-r,y-r,x+r,y+r),outline=140,width=2)
f=ImageFont.truetype('/System/Library/Fonts/Supplemental/SnellRoundhand.ttc',int(4.0*K))
def note(x,y,s,a):
    im=Image.new('L',(int(f.getlength(s)+60),int(6*K)),0); ImageDraw.Draw(im).text((30,im.height//2),s,font=f,fill=185,anchor='lm'); im=im.rotate(a,expand=True,resample=Image.BICUBIC); px,py=mm(x,y); pen.paste(255,(int(px),int(py-im.height/2)),im)
note(-46,-18,'noon 14th',-9); note(90,-82,'4 bells',6); note(140,-97,'8 a.m.',4); note(181,-52,'hove to',38)
P=np.asarray(pen,np.float32)/255; P=cv2.GaussianBlur(P,(0,0),.8)*np.clip(.62+.30*n_f+.18*fib,0,1); col=col*(1-P[...,None]*.78)+lin((74,72,72))*P[...,None]*.78
# faint overall darkening, clamp to plausible paper albedo
col=np.clip(col*.96,0.004,.80)
Image.fromarray((np.clip(col,0,1)**(1/2.2)*255+.5).astype(np.uint8)).save(T+'/chart_color.png',compress_level=1)
# ---------------------------------------------------------------- relief (metres) on 2048x1536: only the FINE part; big folds/curl live in the mesh
w2,h2=4096,3072; x2,y2=np.meshgrid(np.arange(w2)/w2*MMW,np.arange(h2)/h2*MMH); wv2=cv2.resize(wv[:,None],(1,h2))[:,0]; wh2=cv2.resize(wh[None,:],(w2,1))[0]
hgt=noise(w2,h2,120,81,3)*28e-6+noise(w2,h2,26,82,3)*5e-6+noise(w2,h2,3,83,2)*1.6e-6
for x in VF: d=x2-x-wv2[:,None]; hgt+=60e-6*np.exp(-np.abs(d)/.8)*(1 if x!=300 else -1)
for y in HF: d=y2-y-wh2[None,:]; hgt+=-60e-6*np.exp(-np.abs(d)/.8)
c2=cv2.resize(cre,(w2,h2),interpolation=cv2.INTER_AREA); hgt+=cv2.GaussianBlur(c2,(0,0),2.2)*110e-6
pm=np.minimum(np.minimum(x2-6.5,MMW-6.5-x2),np.minimum(y2-5.5,MMH-5.5-y2)); hgt+=-45e-6/(1+np.exp(-pm/.25))       # plate-mark
hgt+=-3e-6*cv2.resize(ink,(w2,h2),interpolation=cv2.INTER_AREA)*-1.5
px=MMW/1000/w2; gy,gx=np.gradient(hgt.astype(np.float32),px); nx,ny=-gx,gy; nz=np.ones_like(nx); l=np.sqrt(nx*nx+ny*ny+1); N=np.stack([nx/l,ny/l,nz/l],-1)
os.makedirs(T+'/../cache/nrm',exist_ok=True); np.save(T+'/../cache/nrm/chart_normal.npy',cv2.resize(N.astype(np.float32),(2048,1536),interpolation=cv2.INTER_AREA))
if os.environ.get('NPYONLY'): sys.exit()
Image.fromarray(((N*.5+.5)*255+.5).astype(np.uint8)).resize((2048,1536),Image.LANCZOS).save(T+'/chart_normal.png')
ro=np.clip(.80+.03*n_mid-.10*I-.08*st+.05*np.clip(crack,0,1)-.05*gr*3,0,1); ro=cv2.resize(ro,(1024,768),interpolation=cv2.INTER_AREA)
Image.fromarray((np.stack([np.ones_like(ro),ro,np.zeros_like(ro)],-1)*255).astype(np.uint8)).save(T+'/chart_orm.png')
im=Image.open(T+'/chart_color.png'); im.resize((1600,1200),Image.LANCZOS).save(H0+'/../../shots/room/chart_full.png'); im.crop((5000,3300,6600,4500)).save(H0+'/../../shots/room/chart_crop.png'); im.crop((900,3000,2500,4200)).save(H0+'/../../shots/room/chart_crop2.png')
