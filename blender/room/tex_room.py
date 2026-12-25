"""Stage 1d: textures for the far room (never shipped, only baked into the panoramas)."""
import os, json, math, numpy as np, cv2, sys
from PIL import Image, ImageDraw, ImageFont
sys.argv=[sys.argv[0],'none']
H0=os.path.dirname(os.path.abspath(__file__)); src=open(H0+'/tex_misc.py').read().split('allf=dict(')[0]; exec(src)
import OpenEXR
def panel():
    n=4096; s=cv2.resize(rd(D+'/wood_table_001/diff.jpg'),(n,n),interpolation=cv2.INTER_AREA)**2.2; d=cv2.resize(rd(D+'/wood_table_001/disp.png',gray=True),(n,n)); l=s.mean(-1); l/=l.mean(); big=fb(n,n,700,5,4); c=np.stack([.074*l**.62,.0355*l**.70,.0170*l**.78],-1)*(1+.12*big)[...,None]
    sv('panel_color',np.clip(c,.002,1),True); h=(d-cv2.GaussianBlur(d,(0,0),18))*90e-6; sv('panel_normal',nrm(h,1.5/n,wrap=True)); orm('panel_orm',np.clip(.40+.05*big+.06*(l<.6),0,1),0.)
    # floor: worn varnished boards
    f=rd(D+'/wood_cabinet_worn_long/diff.jpg',(2048,1024))**2.2; g=f.mean(-1,keepdims=True); f=(g+(f-g)*.7)*c8(214,196,186)*.62; sv('floor_color',np.clip(f,.002,1),True)
def spines():
    W,Hh=4096,1024; N=40; r=np.random.default_rng(4); im=Image.new('RGB',(W,Hh)); lea=[rd(f'{D}/{k}/diff.jpg',(2048,2048))**2.2 for k in ('brown_leather','fabric_leather_01')]; w=W//N; out=np.zeros((Hh,W,3),np.float32); pal=[(92,44,30),(64,40,28),(44,34,30),(120,82,50),(58,66,48),(36,44,58),(110,40,34),(140,104,68),(74,56,42),(50,30,26),(150,122,88),(66,24,22)]
    ti=['HOMER','PLUTARCH','SHAKSPEARE','COOK','ANSON','DAMPIER','MOORE','NAVIGATION','TABLES','VOYAGES','ENGLAND','ROME','GIBBON','SCOTT','BYRON','MILTON','BIBLE','SERMONS','ATLAS','PILOT','COASTS','SIGNALS','LLOYD\u2019S','REGISTER','HORSBURGH','RAPER','NORIE','CHINA','INDIES','STARS']
    for k in range(N):
        L=lea[r.integers(2)]; x,y=r.integers(0,2048-w),r.integers(0,1024); c=L[y:y+Hh,x:x+w]; g=c.mean(-1,keepdims=True)/c.mean(); p=c8(*pal[r.integers(len(pal))]); c=p*g*(1+.12*r.normal())
        X=(np.arange(w)+.5)/w*2-1; Y=np.arange(Hh)[:,None]; wear=np.clip(fb(w,Hh,60,k,4)*.4-.35,0,1)+np.exp(-np.minimum(Y,Hh-Y)/14.)*.7; wear=np.clip(wear,0,1)[...,None]; c=c*(1-.5*wear)+c8(168,130,96)*.6*.5*wear
        g_=Image.new('L',(w,Hh),0); d=ImageDraw.Draw(g_); bands=np.linspace(.08,.93,r.integers(5,8))*Hh; 
        if r.random()<.85:
            for b in bands: d.line((4,b-7,w-4,b-7),fill=255,width=2); d.line((4,b+7,w-4,b+7),fill=255,width=2)
        lab=r.random()<.7; a,b=int(bands[1])+12,int(bands[2])-12
        if lab: q=c8(*[(80,20,18),(26,34,28),(20,18,20)][r.integers(3)]); c[a:b,4:-4]=c[a:b,4:-4]*.12+q*.88
        s=ti[r.integers(len(ti))]; f=fnt('Didot.ttc',28,0); t=Image.new('L',(int(f.getlength(s))+6,36),0); ImageDraw.Draw(t).text((3,18),s,font=f,fill=255,anchor='lm'); 
        t=t.resize((min(w-12,t.width),max(12,int(36*min(1,(w-12)/t.width)))),Image.LANCZOS); g_.paste(t,((w-t.width)//2,(a+b)//2-t.height//2))
        for q in range(2,len(bands)-1): cy=(bands[q]+bands[q+1])/2; d.polygon([(w/2,cy-20),(w/2+13,cy),(w/2,cy+20),(w/2-13,cy)],outline=230)
        G=np.asarray(g_,np.float32)[...,None]/255*(1-.7*wear); c=c*(1-G)+c8(196,148,72)*G; gm=c.mean(-1,keepdims=True); out[:,k*w:(k+1)*w]=(gm+(c-gm)*.78)*.8
    sv('spines_color',np.clip(out,.002,1),True)
def globe():
    W,Hh=4096,2048; g=json.load(open(H0+'/downloads/ne_50m_land.geojson')); m=Image.new('L',(W,Hh),0); d=ImageDraw.Draw(m); X=lambda lo,la:((lo+180)/360*W,(90-la)/180*Hh); line=Image.new('L',(W,Hh),0); ld=ImageDraw.Draw(line)
    for f in g['features']:
        G=f['geometry']; ps=[G['coordinates']] if G['type']=='Polygon' else G['coordinates']
        for p in ps:
            for i,rg in enumerate(p): q=[X(*c[:2]) for c in rg]; d.polygon(q,fill=255 if i==0 else 0); ld.line(q+[q[0]],fill=255,width=4)
    yc=int((90+63)/180*Hh); d.rectangle((0,yc,W,Hh),fill=0); ld.rectangle((0,yc,W,Hh),fill=0)
    for lo in range(-180,180,15): a,b=X(lo,85),X(lo,-85); ld.line((a,b),fill=110,width=2)
    for la in range(-75,90,15): ld.line((X(-180,la),X(180,la)),fill=110 if la else 220,width=2 if la else 5)
    L=np.asarray(m,np.float32)/255; I=np.asarray(line,np.float32)/255; n=fb(W,Hh,500,3,5); from scipy import ndimage as ndi
    di=ndi.distance_transform_edt(L>.5); do=ndi.distance_transform_edt(L<.5); sea=c8(148,146,112); land=c8(206,180,128); c=sea*(1-L[...,None])+land*L[...,None]; c*=(1-.25*np.exp(-di/14)*(L>.5))[...,None]*(1-.22*np.exp(-do/18)*(L<.5))[...,None]*(1+.10*n)[...,None]; c=c*(1-.75*I[...,None])+c8(50,36,24)*.75*I[...,None]
    sv('globe_color',np.clip(c*c8(235,214,176),.002,1),True)
def sky():
    """equirect radiance outside the window: soft overcast-bright sky, hazy harbour masts. u=0.5 looks to Blender +Y, v up"""
    W,Hh=4096,2048; u=(np.arange(W)+.5)/W; v=1-(np.arange(Hh)+.5)/Hh; az=(u-.5)*360; el=(v-.5)*180; A,E=np.meshgrid(az,el); s=np.sin(np.radians(np.clip(E,0,90)))
    base=1.10-.50*s**.7; sunside=np.exp(-((A+46)/38)**2-((E-32)/26)**2)*.42; n=fb(W,Hh,420,3,6,.55); n2=fb(W,Hh,1100,33,4,.5); cl=np.clip(1+.13*n+.12*n2,.55,1.6); L=(base+sunside)*cl; col=np.stack([L*(1.0-.05*s),L*1.0,L*(1.0+.09*s)],-1)
    se=np.where(E<0,.42-.10*np.clip(-E/40,0,1)+.02*n,0)[...,None]*np.array([.92,1.,1.04]); col=np.where((E<0)[...,None],se,col)
    # hills + roofs + masts in haze
    r=np.random.default_rng(8); hill=2.6+1.8*np.interp(az,np.linspace(-180,180,60),r.uniform(0,1,60)); col=np.where(((E<hill[None])&(E>=-.4))[...,None],col*.0+.62*np.array([.97,1.,1.03]),col)
    SS=1; m=Image.new('L',(W,Hh),0); d=ImageDraw.Draw(m); X=lambda a,e:((a/360+.5)*W,(.5-e/180)*Hh)
    for a0,h,sc,dens in ((-44.5,27,1.0,150),(-39,30,1.05,150),(-34.2,25.5,.95,150),(-25.5,19,.62,95),(-22.6,21,.66,95),(-20.1,17.5,.6,95),(-11,14,.45,70),(-9,15,.47,70),(-57,20,.7,95),(-54,22,.7,95)):
        d.line([X(a0,0),X(a0,h)],fill=dens,width=max(2,int(5*sc)))
        for f,wd in ((.34,6.4),(.52,5.2),(.68,4.1),(.81,3.0)): d.line([X(a0-wd*sc/2*1.3,h*f+.12),X(a0+wd*sc/2*1.3,h*f-.12)],fill=dens,width=max(2,int(4*sc)))
        for q in (-1,1):
            for f in (.40,.62,.95): d.line([X(a0,h*f),X(a0+q*3.6*sc*f*1.2,0)],fill=int(dens*.45),width=1)
    M=cv2.GaussianBlur(np.asarray(m,np.float32)/255,(0,0),1.6)[...,None]; col=col*(1-M)+.30*M
    OpenEXR.File({'type':OpenEXR.scanlineimage,'compression':OpenEXR.ZIP_COMPRESSION},{'RGB':col.astype(np.float32)}).write(T+'/sky.exr')
def damask():
    a=rd(D+'/floral_jacquard/diff.jpg',(2048,2048)); l=a.mean(-1); l=(l-l.mean())/l.std(); n=fb(2048,2048,500,4,4); c=c8(62,74,58)*(1+.17*np.clip(l,-2,2)+.10*n)[...,None]; sv('damask_color',np.clip(c,.002,1),True)
for f in (panel,spines,globe,sky,damask): f(); print(f.__name__)
