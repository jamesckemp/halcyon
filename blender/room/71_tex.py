"""Stage 8b: runtime textures -> cache/web/<material>_{color,normal,orm}.webp and cache/web/map.json (python venv + cwebp)."""
import os,json,subprocess,shutil
from PIL import Image; import numpy as np
Image.MAX_IMAGE_PIXELS=None; H=os.path.dirname(os.path.abspath(__file__))+'/'; C=H+'cache/'; T=H+'tex/'; W=C+'web/'; shutil.rmtree(W,ignore_errors=True); os.makedirs(W); M=json.load(open(C+'mats.json')); out={}; tot=0
def put(src,dst,size,q,kind,fix=None):
    global tot
    im=Image.open(src).convert('RGB')
    if im.size!=size:
        if kind=='color':                                       # resize in linear light
            a=(np.asarray(im)/255.)**2.2; im=Image.fromarray((np.stack([np.asarray(Image.fromarray(a[...,k].astype(np.float32)).resize(size,Image.LANCZOS)) for k in range(3)],-1).clip(0,1)**(1/2.2)*255+.5).astype(np.uint8))
        else: im=im.resize(size,Image.LANCZOS)
    a=np.asarray(im).copy()
    if fix: a=fix(a)
    if kind=='normal': n=a/127.5-1; n/=np.linalg.norm(n,axis=-1,keepdims=True)+1e-9; a=((n+1)*127.5+.5).astype(np.uint8)
    p=C+'t.png'; Image.fromarray(a).save(p,compress_level=1); subprocess.run(['cwebp','-quiet','-m','6','-q',str(q),'-sharp_yuv','-sns','40' if kind=='color' else '0','-f','0' if kind!='color' else '20',p,'-o',W+dst],check=True); s=os.path.getsize(W+dst); tot+=s; print(f'{dst:34s} {size} {s/1024:8.0f} kB',flush=True); return dst
def putn(name,dst,size,q):                                     # float normals, slopes amplified by k (8 bit would crush them); normalTexture.scale carries 1/k
    global tot
    import cv2; n=np.load(C+f'nrm/{name}_normal.npy'); s=n[...,:2]/np.maximum(n[...,2:],.05); s=cv2.resize(s,size,interpolation=cv2.INTER_AREA); k=float(np.clip(1.2/np.percentile(np.hypot(s[...,0],s[...,1]),99.8),1,20)); s=s*k; h=np.hypot(s[...,0],s[...,1])[...,None]; s=s*np.minimum(1,3/np.maximum(h,1e-6)); v=np.concatenate([s,np.ones_like(s[...,:1])],-1); v/=np.linalg.norm(v,axis=-1,keepdims=True)
    Image.fromarray(((v+1)*127.5+.5).astype(np.uint8)).save(C+'t.png',compress_level=1); subprocess.run(['cwebp','-quiet','-m','6','-q',str(q),'-sharp_yuv','-sns','0','-f','0',C+'t.png','-o',W+dst],check=True); s_=os.path.getsize(W+dst); tot+=s_; print(f'{dst:34s} {size} {s_/1024:8.0f} kB  k={k:.2f}',flush=True); return dst,1/k
S=dict(desk_wood=('desk',(4096,4096),88,(2048,2048),87,(1024,1024),84),chart_paper=('chart',(6144,4608),87,(1536,1152),74,(512,384),84),stand_wood=('stand',(2048,1024),95,(2048,1024),78,(1024,512),90),brass=('brass',(1024,1024),95,(1024,1024),92,(1024,1024),93),
  felt=('felt',(512,512),84,(512,512),86,None,0),cork=('cork',(1024,1024),86,(1024,1024),88,(512,512),84),cord=('cord',(1024,256),94,(1024,256),92,(512,128),86),book_leather=('books',(2048,2048),84,(2048,2048),82,(1024,1024),82),letter_paper=('letters',(2048,2048),84,(1024,1024),78,(256,256),84),ebony=('ebony',(512,512),90,(512,512),86,(512,512),84),
  sealing_wax=('wax',(512,512),90,(512,512),90,(512,512),88),spyglass_leather=('spyleather',(1024,1024),88,(512,512),88,(512,512),86))
for m,(n,cs,cq,ns,nq,os_,oq) in S.items():
    d=out[m]={}; d['color']=put(T+n+'_color.png',m+'_color.webp',cs,cq,'color'); d['normal'],d['nk']=putn(n,m+'_normal.webp',ns,nq)
    if os_: d['orm']=put(T+n+'_orm.png',m+'_orm.webp',os_,oq,'orm')
    else: d['rough']=float(np.asarray(Image.open(T+n+'_orm.png').convert('RGB'))[...,1].mean()/255)
def noao(a): a[...,0]=255; return a
def dial(a,f=1.):                                                 # watch: the chapter ring is fired enamel, not metal (ring centre and radii in the atlas)
    s=a.shape[0]; y,x=np.mgrid[0:s,0:s]; r=np.hypot(x/s-.6936,y/s-.7100); return (np.clip((r-.1035)/.002,0,1)*np.clip((.1535-r)/.002,0,1))[...,None]
def orm_watch(a): m=dial(a); return (noao(a)*(1-m)+np.array([255,36,0])*m+.5).astype(np.uint8)
def nrm_watch(a): m=dial(a); return (a*(1-m)+np.array([127.5,127.5,255])*m+.5).astype(np.uint8)
def orm_specs(a): a=noao(a); w=np.clip((a[...,2]-60.)/120,0,1); a[...,1]=(a[...,1]*(1-w)+(108+a[...,1]*.10)*w+.5).astype(np.uint8); return a      # frames: one even satin, soft edge to the non-metal parts
def col_specs(a):                                                 # two-tone plating with ragged edges -> one tone (neutral mid greys only; grooves, copper and black tips stay)
    f=a.astype(np.float32); v=f.mean(-1); sat=f.max(-1)-f.min(-1); w=np.clip((v-62)/25,0,1)*np.clip((185-v)/15,0,1)*np.clip((28-sat)/12,0,1); g=(140+(v-140)*.12)[...,None]; return (f*(1-w[...,None])+g*w[...,None]+.5).astype(np.uint8)
for m,s in (('seadogs_compass',1024),('vintage_pocket_watch',1024),('round_spectacles',1024)):
    ph=M[m]['ph']; g=lambda k:next(p for p in ph if k in p.split('/')[-1]); d=out[m]={}
    d['color']=put(g('_diff'),m+'_color.webp',(s,s),92,'color',col_specs if 'spect' in m else None); d['normal']=put(g('_nor'),m+'_normal.webp',(s,s),88,'normal',nrm_watch if 'watch' in m else None); d['orm']=put(g('_metal'),m+'_orm.webp',(s,s),90,'orm',orm_watch if 'watch' in m else orm_specs if 'spect' in m else noao); d['noao']=True
json.dump(out,open(W+'map.json','w'),indent=1); print('total',tot/1e6)
