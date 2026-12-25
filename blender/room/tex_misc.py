"""Stage 1c: desk wood, brass, cork, cord, felt, books, letters, stand wood ... all as sRGB color / GL normal / ORM PNGs in tex/.
Run: cache/venv/bin/python tex_misc.py [name ...]"""
import os, sys, math, numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter
Image.MAX_IMAGE_PIXELS=None
H0=os.path.dirname(os.path.abspath(__file__)); T=H0+'/tex'; D=H0+'/downloads/tex'; F='/System/Library/Fonts/Supplemental/'
def rd(p,size=None,gray=False):
    im=cv2.imread(p,cv2.IMREAD_UNCHANGED); a=im.astype(np.float32)/(65535 if im.dtype==np.uint16 else 255)
    if a.ndim==3: a=a[...,:3][...,::-1]
    if gray and a.ndim==3: a=a.mean(-1)
    if size: a=cv2.resize(a,size,interpolation=cv2.INTER_AREA)
    return a
toL=lambda a:np.clip(a,0,1)**2.2; toS=lambda a:np.clip(a,0,1)**(1/2.2)
c8=lambda *c:(np.array(c,np.float32)/255)**2.2
def sv(name,a,srgb=False):
    if name.endswith('_normal'): os.makedirs(T+'/../cache/nrm',exist_ok=True); np.save(T+f'/../cache/nrm/{name}.npy',(a*2-1).astype(np.float32))   # float copy: 71_tex.py re-encodes it amplified
    if os.environ.get('NPYONLY'): return
    a=toS(a) if srgb else np.clip(a,0,1); Image.fromarray((a*255+.5).astype(np.uint8)).save(f'{T}/{name}.png',compress_level=1)
def orm(name,r,m,ao=None):
    r=np.broadcast_to(r,r.shape); sv(name,np.stack([np.ones_like(r) if ao is None else ao,r,np.broadcast_to(np.float32(m),r.shape)],-1))
def gn(w,h,s,seed,sy=None,wrap=True):
    a=np.random.default_rng(seed).standard_normal((h,w)).astype(np.float32); sy=sy or s; p=int(3*max(s,sy))+1
    if p<min(w,h) : a=np.pad(a,p,mode='wrap'); a=cv2.GaussianBlur(a,(0,0),sigmaX=s,sigmaY=sy)[p:-p,p:-p]
    return (a-a.mean())/a.std()
def fb(w,h,cell,seed,o=5,g=.55):                          # tileable fbm
    out=np.zeros((h,w),np.float32); a=1
    for k in range(o):
        gw,gh=max(2,round(w/cell)),max(2,round(h/cell)); q=np.random.default_rng(seed+k).standard_normal((gh,gw)).astype(np.float32); q=np.pad(q,3,mode='wrap'); sx,sy=w/gw,h/gh
        M=np.float32([[1/sx,0,3+.5/sx-.5],[0,1/sy,3+.5/sy-.5]]); out+=a*cv2.warpAffine(q,M,(w,h),flags=cv2.INTER_CUBIC|cv2.WARP_INVERSE_MAP); a*=g; cell/=2
        if cell<2: break
    return (out-out.mean())/out.std()
def nrm(hgt,mpx,mpy=None,wrap=False):                      # height in metres -> GL normal
    mpy=mpy or mpx; h=np.pad(hgt,1,mode='wrap' if wrap else 'edge'); gx=(h[1:-1,2:]-h[1:-1,:-2])/(2*mpx); gy=(h[2:,1:-1]-h[:-2,1:-1])/(2*mpy); l=np.sqrt(gx*gx+gy*gy+1)
    return np.stack([-gx/l,gy/l,1/l],-1)*.5+.5
def scratches(w,h,n,seed,lmin,lmax,width=1,curve=.004,ang=None,spread=3.14,v=(40,200),ss=8):
    r=np.random.default_rng(seed); a=np.zeros((h,w),np.uint8)
    for _ in range(n):
        x,y=r.uniform(0,w),r.uniform(0,h); t=(r.uniform(0,6.28) if ang is None else ang+r.normal(0,spread)); l=np.exp(r.uniform(np.log(lmin),np.log(lmax))); c=r.normal(0,curve); p=[]; k=14
        for i in range(k): p.append((x,y)); x+=math.cos(t)*l/k; y+=math.sin(t)*l/k; t+=c*l/k
        cv2.polylines(a,[(np.array(p)*ss).astype(np.int32)],False,int(r.uniform(*v)),width,cv2.LINE_AA,3)
    return a.astype(np.float32)/255
def desk():
    S=4096; sx=750/S; boards=[(0,.33),(.33,.67),(.67,1.)]          # v fractions of the 1.0 m depth
    src=rd(D+'/wood_table_001/diff.jpg'); dsp=rd(D+'/wood_table_001/disp.png',gray=True); ro=rd(D+'/wood_table_001/rough.jpg',gray=True)
    n=src.shape[0]; dsp=cv2.resize(dsp,(n,n)); ro=cv2.resize(ro,(n,n)); src=np.rot90(src); dsp=np.rot90(dsp); ro=np.rot90(ro)     # grain -> x
    col=np.zeros((S,S,3),np.float32); hg=np.zeros((S,S),np.float32); rg=np.zeros((S,S),np.float32); offs=[(.08,.05),(.42,.395),(.23,.70)]; tone=[1.0,1.14,.92]
    for (a,b),(ox,oy),t in zip(boards,offs,tone):
        y0,y1=int(a*S),int(b*S); hp=(b-a)*1000/1500*n; wp=.5*n; X0,Y0=int(ox*n),int(oy*n); sl=(slice(Y0,int(Y0+hp)),slice(X0,int(X0+wp)))
        col[y0:y1]=cv2.resize(src[sl],(S,y1-y0),interpolation=cv2.INTER_AREA)**2.2*t; hg[y0:y1]=cv2.resize(dsp[sl],(S,y1-y0),interpolation=cv2.INTER_AREA); rg[y0:y1]=cv2.resize(ro[sl],(S,y1-y0),interpolation=cv2.INTER_AREA)
    lum=col.mean(-1); col=col*(1-.0)+0; print('desk mean lin',col.mean((0,1)))
    # French-polished mahogany that has seen a century: warmer, lifted, faded where the light falls
    big=fb(S,S,900,5,4); mid=fb(S,S,220,15,5); lt=np.clip(cv2.GaussianBlur(lum,(0,0),.6)/lum.mean(),.02,4); col=np.stack([.112*lt**.42,.0455*lt**.52,.0215*lt**.58],-1); col*=(1+.10*big+.05*mid)[...,None]
    # height (m)
    H=(hg-cv2.GaussianBlur(hg,(0,0),24))*50e-6
    fine=scratches(S,S,2600,1,30,420,1,.002)*.8+scratches(S,S,900,2,60,700,1,.0012,0,.25)*.8; deep=scratches(S,S,90,3,40,330,1,.0012,v=(120,255))*np.clip(.45+.5*fb(S,S,90,37,3),0,1); fine=fine*np.clip(.6+.45*fb(S,S,120,38,3),0,1)
    dent=np.zeros((S,S),np.float32); r=np.random.default_rng(4)
    for _ in range(170):
        x,y=r.uniform(20,S-20),r.uniform(20,S-20); q=r.uniform(2.5,11); R=int(q*3); x0,y0=max(0,int(x-R)),max(0,int(y-R)); gy,gx=np.mgrid[y0:min(S,int(y+R)),x0:min(S,int(x+R))]; dent[y0:min(S,int(y+R)),x0:min(S,int(x+R))]-=np.exp(-(((gx-x)/q)**2+((gy-y)/(q*r.uniform(.4,1)))**2))*r.uniform(.3,1)
    H+=-fine*3e-6-deep*16e-6+dent*70e-6+fb(S,S,420,33,3)*14e-6
    # joints between boards + pore dirt
    yy=np.arange(S)[:,None].astype(np.float32); joint=np.zeros((S,S),np.float32); jn=fb(S,S,160,44,4)
    for b in (.33,.67): d=np.abs(yy-b*S+jn*.5); joint+=np.exp(-(d/1.5)**2)+.30*np.exp(-d/9)*(.7+.3*jn)
    H-=np.clip(joint,0,1)*160e-6; col*=1-.72*np.clip(joint,0,1)[...,None]
    pore=np.clip(-(hg-cv2.GaussianBlur(hg,(0,0),6))*9,0,1); col*=1-.35*pore[...,None]
    # wear: finish rubbed through in patches -> paler, drier; scratches show bare pale fibre or dark old dirt
    wear=np.clip(fb(S,S,520,51,6,.62)*.55-.62,0,1); worn=(lum/lum.mean())[...,None]*c8(150,98,62)*.85; col=col*(1-.42*wear[...,None])+worn*.42*wear[...,None]
    col=col+(fine*.16+deep*.34)[...,None]*(c8(176,118,76)*.6-col)
    # marks: pale tumbler ring, ink spill, dark burn
    X,Y=np.meshgrid(np.arange(S)*sx,np.arange(S)*1000/S); ring=lambda cx,cy,R,w:np.exp(-((np.hypot(X-cx,Y-cy)-R+.4*mid)/w)**2)
    wr=ring(620,300,34,1.1)*np.clip(.7+.5*np.sin(np.arctan2(Y-300,X-620)+1),0,1)+ring(180,760,29,1.0)*np.clip(.6+.5*np.sin(np.arctan2(Y-760,X-180)*1+3),0,1); col=col*(1-.30*wr[...,None])+c8(178,140,112)*.6*.30*wr[...,None]
    ink=np.zeros((S,S),np.float32)
    for cx,cy,R in ((545,905,9),(556,894,3.2),(531,915,1.6),(565,911,1.2),(538,889,.9)): ink=np.maximum(ink,np.clip((R+.9*mid+.5*jn-np.hypot(X-cx,Y-cy))/.8,0,1))
    col*=1-.80*ink[...,None]
    # waxed sheen: smooth where polished, smeared by hands and cloths; dust film
    smear=fb(S,S,300,61,5); sm2=gn(S,S,40,62,3); rough=.285+.035*smear+.022*sm2+.14*wear+.10*np.clip(fine,0,1)+.12*np.clip(deep,0,1)+.18*np.clip(joint,0,1)+.10*pore+.10*wr+.05*(rg-rg.mean())/(rg.std()+1e-6)*.4
    dust=scratches(S,S,2600,71,4,22,1,.09,v=(60,170))*.5; sp=np.random.default_rng(72); spk=np.zeros((S,S),np.float32); q=sp.integers(0,S,(16000,2)); spk[q[:,0],q[:,1]]=sp.uniform(.3,1,16000); spk=cv2.GaussianBlur(spk,(0,0),.75)*2.6
    du=np.clip(dust+spk,0,1)*.45+np.clip(.10+.05*big,0,.2)*.22; col=col*(1-du[...,None])+c8(186,176,160)*.75*du[...,None]; rough=np.clip(rough+.45*du,.16,.95)
    print('final lin',col.mean((0,1)),'rough',rough.mean()); sv('desk_color',np.clip(col,.003,.8),True); sv('desk_normal',nrm(H,750e-3/S,1000e-3/S)); 
    orm('desk_orm',cv2.resize(rough,(2048,2048),interpolation=cv2.INTER_AREA),0.)
def brass():
    """polished, hand-rubbed lamp brass; 45 mm tile. Even roughness (.27 +-.05): only fine rubbing marks and a few pin-pricks, no clouds"""
    S=1024; mp=45e-3/S; a=fb(S,S,340,1,3); b=fb(S,S,60,9,4); lay=gn(S,S,70,31,.8)*.7+gn(S,S,22,32,.7)*.5
    f=scratches(S,S,1100,3,30,420,1,.003,v=(30,130))*.8; f2=scratches(S,S,420,4,60,500,1,.002,0,.22,v=(30,150))*.8; sp=np.clip(fb(S,S,9,17,2)-3.0,0,1)
    col=c8(212,168,94)*(1+.018*a+.012*b+.012*lay)[...,None]; tn=np.clip(.10+.03*a,0,1)[...,None]; col=col*(1-tn)+c8(158,112,62)*tn; col=col*(1-.45*sp[...,None])+c8(96,70,44)*.45*sp[...,None]
    r=.262+.009*a+.006*b+.010*lay+.055*f+.045*f2+.08*sp; r=np.clip(r,.22,.36); print('brass rough',r.mean(),r.std(),np.percentile(r,[1,50,99]))
    sv('brass_color',col,True); orm('brass_orm',r,1.); sv('brass_normal',nrm(a*.5e-6+lay*.02e-6-(f+f2)*.10e-6-sp*.8e-6,mp,wrap=True))
def cork():
    S=1024; mp=45e-3/S; r=np.random.default_rng(3); n1=fb(S,S,130,1,6,.62); n2=fb(S,S,26,8,4,.6); lab=fb(S,S,46,20,3)
    col=c8(188,148,106)*(1+.12*n1[...,None]*c8(255,240,220)+.10*n2[...,None]); H=n1*25e-6+n2*18e-6; pit=np.zeros((S,S),np.float32); dark=np.zeros((S,S),np.float32)
    for k in range(420):                                             # lenticels: elongated ragged pores running across the cork (u = circumference, v = axis)
        cx,cy=r.uniform(0,S),r.uniform(0,S); L=np.exp(r.normal(1.85,.62)); W=L*r.uniform(.16,.45)+1; an=r.normal(math.pi/2,.18); c,s=math.cos(an),math.sin(an); R=int(L*2.2+5)
        gy,gx=np.mgrid[-R:R+1,-R:R+1]; u=(gx*c+gy*s)/L; v=(-gx*s+gy*c)/W; ix=(gx+int(cx))%S; iy=(gy+int(cy))%S; m=np.clip(1.25-np.sqrt(u*u+v*v)-.30*n2[iy,ix],0,1); m=np.clip(m*2.2,0,1); pit[iy,ix]=np.maximum(pit[iy,ix],m*r.uniform(.5,1)); 
    crumbs=np.clip(-n2-1.7,0,1); pit=np.clip(pit+crumbs*.8,0,1); col=col*(1-.68*pit[...,None])+c8(84,50,28)*.68*pit[...,None]; rim=np.clip(cv2.GaussianBlur(pit,(0,0),3)-pit,0,1); col*=1-.35*rim[...,None]
    strip=np.clip(fb(S,S,300,55,3)*.5-.2,0,1); col*=1-.18*strip[...,None]
    H-=pit*220e-6; sv('cork_color',np.clip(col,0,1),True); sv('cork_normal',nrm(H,mp,wrap=True)); orm('cork_orm',np.clip(.86+.05*n2,0,1),0.,np.clip(1-.7*pit,0,1))
def cord():
    W,Hh=1024,256; X,Y=np.meshgrid((np.arange(W)+.5)/W,(np.arange(Hh)+.5)/Hh)     # u: along 12 mm of cord, v: round the 2.6 mm rope
    ph=(X*3+Y*1)%1.0; st=np.abs(np.sin(math.pi*((X*3+Y*3)%1.0)));                        # three-strand lay
    st=np.sqrt(np.clip(1-(2*((X*4+Y*3)%1.0)-1)**2,0,1)); r=np.random.default_rng(1); fib=np.zeros((Hh,W),np.float32)
    q=gn(W,Hh,1.0,5); a=np.zeros_like(q)
    for k in range(14): a+=np.roll(np.roll(q,int(k*3.2),1),int(-k*1.1),0)
    fib=a/a.std(); big=fb(W,Hh,120,3,3); col=c8(112,86,56)*(.42+.62*st[...,None])*(1+.16*fib[...,None]+.10*big[...,None]); sv('cord_color',np.clip(col,0,1),True); sv('cord_normal',nrm(st*260e-6+fib*9e-6,12e-3/W,8.2e-3/Hh,wrap=True)); orm('cord_orm',np.clip(.80-.05*fib,0,1),0.,np.clip(.35+.75*st,0,1))
def felt():
    S=512; f=np.zeros((S,S),np.float32)
    for k in range(4): f+=scratches(S,S,2600,k,8,40,1,.06)*(1 if k%2 else -1)
    f/=f.std(); n=fb(S,S,60,2,5); col=c8(44,62,46)*(1+.22*f[...,None]+.12*n[...,None]); sv('felt_color',np.clip(col,.002,1),True); sv('felt_normal',nrm(cv2.GaussianBlur(f,(0,0),.8)*22e-6,20e-3/S,wrap=True)); orm('felt_orm',np.full((S,S),.95,np.float32),0.)
def standwood():
    """deep black walnut, 120 x 60 mm tile, grain along u; figure lines 1-1.5 mm apart, open pores 2-6 mm long, French-polished"""
    W,Hh=2048,1024; mm=120/W; r=np.random.default_rng(8); Y=np.arange(Hh)[:,None]*mm
    an=lambda cu,cv,seed:gn(W,Hh,cu,seed,cv)
    t=Y+2.0*fb(W,Hh,1000,3,2)+.30*an(190,34,5)+.10*an(90,12,6)+.022*an(40,2.5,7)                    # growth rings, bent slowly along the board
    n=int(60/.02); g=lambda s,sd:(lambda a:(a-a.mean())/a.std())(np.fft.irfft(np.fft.rfft(np.random.default_rng(sd).standard_normal(n))*np.exp(-2*(np.pi*s/.02*np.fft.rfftfreq(n))**2),n)); xs=np.arange(n)*.02
    look=lambda a:np.interp((t%60).ravel(),xs,a,period=60).reshape(Hh,W).astype(np.float32)
    ring=look(g(.27,1)); fine=look(g(.09,2)); broad=look(g(1.9,3)); late=np.clip(ring*.9-.55,0,1.6)/1.6
    fib=gn(W,Hh,70,21,.8)*.7+gn(W,Hh,26,22,.6)*.6; big=fb(W,Hh,420,2,3); ripple=fb(W,Hh,90,12,2)
    por=np.zeros((Hh,W),np.uint8)
    for _ in range(5200):
        x,y,l=r.uniform(0,W),r.uniform(0,Hh),np.exp(r.normal(math.log(48),.45)); s=r.normal(0,.012); v=int(r.uniform(90,255))
        for ox in (0,-W): cv2.line(por,(int((x+ox)*8),int(y*8)),(int((x+ox+l)*8),int((y+s*l)*8)),v,1,cv2.LINE_AA,3)
    por=por.astype(np.float32)/255*np.clip(.75+.35*ring,.2,1)
    c=c8(86,56,38)*(1+.15*broad+.10*fine+.09*fib+.07*big+.05*ripple)[...,None]; c=c*(1-.62*late[...,None])+c8(36,23,17)*.62*late[...,None]; c*=(1-.55*por)[...,None]
    sc=scratches(W,Hh,260,5,20,260,1,.003,v=(30,150))*.8; c=c+sc[...,None]*.10*(c8(130,92,64)*.6-c); c*=np.array([.33,.33,.40],np.float32); print('stand lin mean',c.mean((0,1)))
    sv('stand_color',np.clip(c,.003,1),True); orm('stand_orm',np.clip(.27+.015*big+.10*sc+.05*por+.02*late,.2,.6)[::2,::2],0.); sv('stand_normal',nrm(-por*1.6e-6-sc*2e-6+big*7e-6+fib*.25e-6-late*1.2e-6,120e-3/W,wrap=True))
def wax():
    """shellac sealing wax, 20 mm tile: uneven pigment, skin that sagged as it set, pin-holes, handling scuffs"""
    S=512; mp=20e-3/S; a=fb(S,S,150,1,4); b=fb(S,S,36,7,3); w=fb(S,S,220,12,2); r=np.random.default_rng(4); pit=np.zeros((S,S),np.float32)
    q=r.integers(0,S,(170,2)); pit[q[:,0],q[:,1]]=r.uniform(.4,1,170); pit=np.clip(cv2.GaussianBlur(pit,(0,0),1.3,borderType=cv2.BORDER_REFLECT)*10,0,1); sc=scratches(S,S,190,9,14,150,1,.01,v=(40,170))*.8
    col=np.array([.080,.0085,.0072],np.float32)*(1+.13*a+.07*b)[...,None]; col=col*(1-.6*pit[...,None]); col+=sc[...,None]*np.array([.016,.008,.007],np.float32)
    sv('wax_color',np.clip(col,.002,1),True); orm('wax_orm',np.clip(.36+.045*a+.03*b+.16*sc+.2*pit,.2,.8),0.); sv('wax_normal',nrm(w*16e-6+a*7e-6+b*1.6e-6-pit*14e-6-sc*1.2e-6,mp,wrap=True))
def spyleather():
    """pebbled black-brown morocco for the telescope barrel, 45 mm tile: cells about .7 mm"""
    from scipy.spatial import cKDTree
    S=1024; mp=45e-3/S; r=np.random.default_rng(6); n=62; g=(np.stack(np.meshgrid(np.arange(n),np.arange(n)),-1)+r.uniform(.05,.95,(n,n,2))).reshape(-1,2)*S/n; P=np.concatenate([g+np.array((i,j))*S for i in(-1,0,1) for j in(-1,0,1)]); wx,wy=fb(S,S,30,3,2)*2.2,fb(S,S,30,5,2)*2.2
    X,Y=np.meshgrid(np.arange(S),np.arange(S)); d,_=cKDTree(P).query(np.stack([X+wx,Y+wy],-1).reshape(-1,2),k=2); e=((d[:,1]-d[:,0])/(S/n)).reshape(S,S).astype(np.float32); peb=np.clip(e*2.6,0,1); peb=np.sqrt(np.clip(1-(1-peb)**2,0,1)); fine=fb(S,S,7,8,2); big=fb(S,S,260,9,4); wear=np.clip(big*.5-.45,0,1)*peb
    col=c8(56,36,28)*(.55+.55*peb+.10*big+.05*fine)[...,None]; col=col*(1-.45*wear[...,None])+c8(82,53,38)*.45*wear[...,None]
    sv('spyleather_color',np.clip(col,.002,1),True); orm('spyleather_orm',np.clip(.60-.14*peb-.08*wear+.03*fine,.3,.8),0.); sv('spyleather_normal',nrm(peb*55e-6+fine*2e-6,mp,wrap=True))
def fnt(f,px,i=0): return ImageFont.truetype(F+f,int(px),index=i)
def books():
    """2048 atlas. Four 1024x700 cells in the top 1400 rows, drawn at twice that size: the cover (shared by front and back) at x 572-1024, the spine at double density in two halves at x 0-240 (head) and 252-492 (tail); page-edge strips below."""
    A=2048; col=np.zeros((A,A,3),np.float32); hg=np.zeros((A,A),np.float32); ro=np.full((A,A),.5,np.float32); me=np.zeros((A,A),np.float32)
    srcs=['brown_leather','fabric_leather_01','brown_leather','fabric_leather_02']; tint=[c8(108,46,36),c8(64,72,58),c8(62,52,47),c8(134,92,60)]; tl=[('NORIE','EPITOME'),('VOYAGES','VOL. II'),('SAILING','DIRECTIONS'),('LOG','1868')]
    for k in range(4):
        Z=2; w,h=1024*Z,700*Z; y0,x0=(k//2)*700,(k%2)*1024; s=rd(f'{D}/{srcs[k]}/diff.jpg',(4096,4096))**2.2; ds=rd(f'{D}/{srcs[k]}/disp.png',(4096,4096),True) if os.path.exists(f'{D}/{srcs[k]}/disp.png') else s.mean(-1)
        if srcs[k].startswith('fabric'): yo,xo=300*Z,(1000 if k==3 else 560)*Z
        else: yo,xo=(100+k*300)*Z,200*Z
        c=s[yo:yo+h,xo:xo+w]; d=ds[yo:yo+h,xo:xo+w]; g=c.mean(-1,keepdims=True)/c.mean(); c=tint[k]*g**.9; n=fb(1024*Z,1024*Z,240*Z,k*9+3,7,.6)[:h]; n2=fb(1024*Z,1024*Z,40*Z,k*9+4,5)[:h]; kid=fb(1024*Z,1024*Z,7,k*9+5,2)[:h]; c=c*(1+.05*kid)[...,None]
        X,Y=np.meshgrid(np.arange(w,dtype=np.float32),np.arange(h,dtype=np.float32)); X/=Z; Y/=Z; sp0,sp1=452,572      # spine band (px)
        eg=np.minimum(np.minimum(X,1024-X),np.minimum(Y,700-Y)); eg=np.minimum(eg,np.minimum(np.abs(X-sp0),np.abs(X-sp1))*1.4+4); wearm=np.clip(np.exp(-np.clip(eg+n*7,0,None)/7)*1.1+np.clip(n2*.5-.75,0,1)*.5,0,1)
        c=c*(1+.16*n[...,None]); pale=c8(176,128,92)*.8 if k!=2 else c8(130,104,84)*.7; c=c*(1-.55*wearm[...,None])+pale*.55*wearm[...,None]; hh=(d-d.mean())*120e-6-wearm*20e-6+kid*3e-6
        gi=Image.new('L',(w*2,h*2),0); GS=2*Z; G=ImageDraw.Draw(gi); q=lambda *a:[v*GS for v in a]; w,h=1024,700
        for (a,b) in ((14,sp0-14),(sp1+14,w-14)):
            if k in (0,3): G.rectangle(q(a,14,b,h-14),outline=255,width=4*Z); G.rectangle(q(a+9,23,b-9,h-23),outline=255,width=2*Z)
            if k==0:
                for (u,v) in ((a+22,36),(b-22,36),(a+22,h-36),(b-22,h-36)): G.ellipse(q(u-7,v-7,u+7,v+7),outline=255,width=3*Z); G.ellipse(q(u-2,v-2,u+2,v+2),fill=255)
        for v in (60,185,330,475,615): G.line(q(sp0+3,v-9,sp1-3,v-9),fill=255,width=3*Z); G.line(q(sp0+3,v+9,sp1-3,v+9),fill=255,width=3*Z)
        lab=np.zeros((h*Z,w*Z),np.float32); lab[204*Z:311*Z,(sp0+4)*Z:(sp1-4)*Z]=1; c=c*(1-lab[...,None]*.9)+(c8(74,22,18) if k!=0 else c8(30,34,30))*(1+.1*n[...,None])*lab[...,None]*.9
        G.text(q((sp0+sp1)/2,240),tl[k][0],font=fnt('Didot.ttc',(34 if len(tl[k][0])<7 else 29)*Z,0),fill=255,anchor='mm'); G.text(q((sp0+sp1)/2,278),tl[k][1],font=fnt('Didot.ttc',22*Z,0),fill=255,anchor='mm')
        for v in (122,402,545): 
            cx,cy=(sp0+sp1)/2,v; G.polygon(q(cx,cy-16,cx+9,cy,cx,cy+16,cx-9,cy),outline=255,width=Z); G.ellipse(q(cx-3,cy-3,cx+3,cy+3),fill=255)
        gl=np.asarray(gi.resize((w*Z,h*Z),Image.LANCZOS),np.float32)/255*np.clip(1.0-.75*wearm-.30*np.clip(n2,0,2)-.12*np.clip(-n,0,2),.12,1); c=c*(1-gl[...,None])+c8(212,160,76)*gl[...,None]; hh-=gl*30e-6
        rr=np.clip(.46+.05*n+.16*wearm-.12*gl,0,1); hx=slice(sp0*Z,sp1*Z)
        for dst,a_,hk in ((col,c,1),(hg,hh,2.),(ro,rr,1),(me,gl*.85,1)):                       # hk: same slopes at double density
            dst[y0:y0+h,x0+500:x0+w]=cv2.resize(a_,(w,h),interpolation=cv2.INTER_AREA)[:,500:]; s_=cv2.resize(a_[:,hx],(240,1372),interpolation=cv2.INTER_AREA)*hk; s_=np.concatenate([s_]+[s_[:,-1:]]*10,1)
            dst[y0:y0+h,x0:x0+250]=s_[:700]; dst[y0:y0+h,x0+252:x0+502]=s_[672:]; dst[y0:y0+h,x0+250:x0+252]=s_[672:,:1]
    # page edges: thin leaves, foxed
    r=np.random.default_rng(5); Hh=A-1400; ln=r.standard_normal((Hh,1)); ln=np.convolve(ln[:,0],[.25,.5,.25],"same")[:,None].astype(np.float32); ln/=ln.std(); wob=fb(A,A,300,31,4)[:Hh]; idx=np.clip(np.arange(Hh)[:,None]+wob*1.5,0,Hh-1).astype(int); L=ln[idx[:, :],0]
    ed=fb(A,A,200,37,5)[:Hh]; pg=c8(206,184,144)*(.78+.17*L[...,None]+.07*ed[...,None]); pg*=.86; col[1400:]=np.clip(pg,0.01,1); hg[1400:]=L*45e-6; ro[1400:]=.9
    sv('books_color',np.clip(col,.002,1),True); sv('books_normal',nrm(hg,.23/700)); orm('books_orm',ro,me)
def letters():
    W,Hh=2048,2048; r=np.random.default_rng(11); n=fb(W,Hh,600,1,6); f=gn(W,Hh,2.2,2)*.7+gn(W,Hh,9,3,1.6)*.5; col=c8(208,189,154)*(1+.03*n+.02*f)[...,None]; im=Image.new('L',(W,Hh),0); d=ImageDraw.Draw(im); fo=fnt('SnellRoundhand.ttc',84,0); fs=fnt('SnellRoundhand.ttc',104,0)
    L=['My dear Captain,','I have this day received your letter of','the 3rd inst. & was heartily glad to learn','that the Halcyon lies snug at her moorings','after so hard a passage round the Horn.','The owners speak well of her & wish to','know if she might be ready for the China','trade by the first week of November; the','riggers want ten days more for the fore','topmast, and the new suit of sails is','promised for Tuesday se\u2019nnight.','I remain, Sir, your obedient servant,']
    y=90
    for k,t in enumerate(L):
        x=80+(0 if k else 0)+r.uniform(-6,10)+(160 if k==len(L)-1 else 0); base=y
        for wd in t.split(' '): d.text((x,base+r.normal(0,2.2)),wd,font=fo,fill=int(r.uniform(185,250)),anchor='ls' if False else 'lm'); x+=fo.getlength(wd)+r.uniform(20,32)
        y+=94 if k else 118
    d.text((1050,1285),'Jas. Merriden',font=fs,fill=240,anchor='lm')
    # lower band: outside of the folded cover, addressed   (rows 1360..2048)
    d.rectangle((0,1380,W,Hh),fill=0)
    for t,x,yy,ff in (('Captn. Jno. Merriden,',420,1540,fs),('Ship Halcyon,',620,1655,fs),('East India Dock,',760,1765,fo),('London.',1060,1870,fs)): d.text((x,yy),t,font=ff,fill=235,anchor='lm')
    d.ellipse((1560,1420,1760,1620),outline=150,width=7); d.ellipse((1595,1455,1725,1585),outline=130,width=4); d.text((1660,1520),'OC 28',font=fnt('Didot.ttc',34,0),fill=140,anchor='mm')
    I=np.asarray(im.filter(ImageFilter.GaussianBlur(.6)),np.float32)/255*np.clip(.88+.10*n+.05*fb(W,Hh,26,41,3),0,1); I=np.clip(I**.62*1.05,0,1); col=col*(1-I[...,None]*.88)+c8(40,30,26)*I[...,None]*.88
    X,Y=np.meshgrid(np.arange(W),np.arange(Hh)); e=np.minimum(np.minimum(X,W-X),np.minimum(np.abs(Y-1380),np.minimum(Y,Hh-Y))); col*=(1-.22*np.exp(-e/28.))[...,None]; h=n*14e-6+f*1.3e-6
    for yy in (460,920): dd=np.abs(Y-yy); col*=(1-.16*np.exp(-dd/10.))[...,None]; h+=60e-6*np.exp(-dd/6.)
    sv('letters_color',np.clip(col,0,1),True); sv('letters_normal',nrm(h,.2/2048)); orm('letters_orm',np.full((256,256),.82,np.float32),0.)
def ebony():
    S=512; st=gn(S,S,40,1,.8); n=fb(S,S,120,2,4); col=c8(38,30,26)*(1+.20*st+.12*n)[...,None]; sc=scratches(S,S,160,3,20,200)*.7; col+=sc[...,None]*.012; sv('ebony_color',np.clip(col,.002,1),True); orm('ebony_orm',np.clip(.34+.05*n+.15*sc,0,1),0.); sv('ebony_normal',nrm(st*3e-6-sc*3e-6,100e-3/S,wrap=True))
allf=dict(desk=desk,brass=brass,cork=cork,cord=cord,felt=felt,standwood=standwood,books=books,letters=letters,ebony=ebony,wax=wax,spyleather=spyleather)
for k in (sys.argv[1:] or allf): allf[k](); print(k)
