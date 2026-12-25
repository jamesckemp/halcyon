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
S=dict(desk_wood=('desk',(4096,4096),88,(2048,2048),82,(1024,1024),84),chart_paper=('chart',(6144,4608),87,(1536,1152),86,(512,384),84),stand_wood=('stand',(2048,1024),84,(1024,512),88,(1024,512),84),brass=('brass',(1024,1024),93,(1024,1024),88,(1024,1024),84),
  felt=('felt',(512,512),84,(512,512),86,None,0),cork=('cork',(1024,1024),86,(1024,1024),88,(512,512),84),cord=('cord',(1024,256),94,(1024,256),92,(512,128),86),book_leather=('books',(2048,2048),82,(1024,1024),86,(1024,1024),82),letter_paper=('letters',(1024,1024),86,(512,512),86,(256,256),84),ebony=('ebony',(512,512),84,(512,512),86,(512,512),84))
for m,(n,cs,cq,ns,nq,os_,oq) in S.items():
    d=out[m]={}; d['color']=put(T+n+'_color.png',m+'_color.webp',cs,cq,'color'); d['normal'],d['nk']=putn(n,m+'_normal.webp',ns,nq)
    if os_: d['orm']=put(T+n+'_orm.png',m+'_orm.webp',os_,oq,'orm')
    else: d['rough']=float(np.asarray(Image.open(T+n+'_orm.png').convert('RGB'))[...,1].mean()/255)
def noao(a): a[...,0]=255; return a
for m,s in (('seadogs_compass',1024),('vintage_pocket_watch',1024),('round_spectacles',512)):
    ph=M[m]['ph']; g=lambda k:next(p for p in ph if k in p.split('/')[-1]); d=out[m]={}
    d['color']=put(g('_diff'),m+'_color.webp',(s,s),84,'color'); d['normal']=put(g('_nor'),m+'_normal.webp',(s,s),88,'normal'); d['orm']=put(g('_metal'),m+'_orm.webp',(s,s),84,'orm',noao); d['noao']=True
def r2orm(a): a[...,1]=a[...,0]; a[...,0]=255; a[...,2]=0; return a
d=out['spyglass_leather']={}; d['color']=put(H+'downloads/tex/brown_leather/diff.jpg','spyglass_leather_color.webp',(1024,1024),82,'color'); d['orm']=put(H+'downloads/tex/brown_leather/rough.jpg','spyglass_leather_orm.webp',(512,512),82,'orm',r2orm); d['noao']=True
json.dump(out,open(W+'map.json','w'),indent=1); print('total',tot/1e6)
