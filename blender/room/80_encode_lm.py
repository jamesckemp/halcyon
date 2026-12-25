"""Stage 9a: lightmaps. cache/lm_<comp>_<seed>.npy -> OIDN -> gutter fill -> public/assets/room/lm_<comp>.webp + lightmaps.json"""
import numpy as np, cv2, json, os, subprocess, glob, sys
from pyoidn.denoise import denoise
H=os.path.dirname(os.path.abspath(__file__))+'/'; C=H+'cache/'; O=os.environ.get('ROOM_OUT') or os.path.normpath(H+'../../public/assets/room'); O+='/'; os.makedirs(O,exist_ok=True)
cov=np.load(C+'uvcover.npy')>0; J={}
def fill(a,m):                                    # push-pull hole filling from the covered texels
    L=[(a*m[...,None],m.astype(np.float32))]
    while min(L[-1][1].shape)>2: c,w=L[-1]; s=(c.shape[1]//2,c.shape[0]//2); L.append((cv2.resize(c,s,interpolation=cv2.INTER_AREA),cv2.resize(w,s,interpolation=cv2.INTER_AREA)))
    r=L[-1][0]/np.maximum(L[-1][1],1e-6)[...,None]
    for c,w in L[-2::-1]: r=cv2.resize(r,(c.shape[1],c.shape[0]),interpolation=cv2.INTER_LINEAR); k=np.minimum(w,1)[...,None]; r=np.where(k>0,(c/np.maximum(w,1e-6)[...,None])*k+r*(1-k),r)
    return r
def dilate(a,m,n):                                # exact neighbours first (bilinear/aniso taps), push-pull further out
    m=m.copy(); a=a*m[...,None]
    for _ in range(n):
        w=cv2.blur(m.astype(np.float32),(3,3)); s=cv2.blur(a,(3,3)); new=(~m)&(w>1e-4); a[new]=s[new]/w[new][:,None]; m|=new
    return a,m
for name in ('window','sun','lamp','sunind'):
    fs=sorted(glob.glob(C+f'lm_{name}_*.npy'))
    if not fs: print('missing',name); continue
    a=np.mean([np.load(f) for f in fs],0); inner=cv2.erode(cov.astype(np.uint8),np.ones((5,5),np.uint8),borderValue=0)>0; z=(cov&(a.max(-1)<=0)).astype(np.uint8); k,lb,stt,_=cv2.connectedComponentsWithStats(z); speck=(stt[:,4]<40)[lb]&(z>0); b=np.zeros_like(speck); b[3590:3630,525:565]=True; b&=(a.max(-1)<.75*np.median(a[3590:3630,525:565].max(-1))); speck|=cv2.dilate(b.astype(np.uint8),np.ones((3,3)))>0;     # two chart quads lie under their own back sheet at a fold
    m=cov&((a.max(-1)>0)|inner)&~speck;     # black inside an island is real occlusion, black on its rim is an unbaked texel
    a,m2=dilate(a,m,6); a=fill(a,m2)
    raw=a.copy(); a=np.maximum(np.ascontiguousarray(denoise(a.astype(np.float32),hdr=True,filter_type='RTLightmap')),0); d=np.abs(a-raw)[m].mean()/raw[m].mean()
    # texels straddling an island border carry partial samples: rebuild them from the inside
    a,m2=dilate(a,m,6); a=fill(a,m2); print(name,'files',len(fs),'mean',a[m].mean(0).round(4),'max',a[m].max(0).round(3),'p99.99',np.percentile(a[m].max(-1),99.99).round(3),'denoise delta %.3f'%d)
    if name=='sunind': a=cv2.resize(a,(1024,1024),interpolation=cv2.INTER_AREA)
    M=float(np.ceil(np.percentile(a[m].max(-1) if name!='sunind' else a.max(-1),99.995)*100)/100); M=3. if name=='lamp' else M; q=np.sqrt(np.clip(a/M,0,1))[::-1]; img=np.clip(q*255+np.random.default_rng(1).random(q.shape,np.float32),0,255).astype(np.uint8)   # dithered rounding: no banding in the dark falloff
    cv2.imwrite(C+'t_lm.png',img[...,::-1],[cv2.IMWRITE_PNG_COMPRESSION,1]); fn=f'lm_{name}.webp'
    subprocess.run(['cwebp','-quiet','-m','6','-q','93' if name!='sunind' else '95','-sharp_yuv','-sns','0','-f','0','-segments','1',C+'t_lm.png','-o',O+fn],check=True)
    b=(cv2.imread(O+fn)[::-1,:,::-1]/255.)**2*M; mm=m if name!='sunind' else cv2.resize(m.astype(np.uint8),(1024,1024))>0; e=np.abs(b-a)[mm]; print('   ',fn,os.path.getsize(O+fn)//1024,'kB  M',M,'abs err mean %.4f p99.9 %.4f'%(e.mean(),np.percentile(e,99.9))); np.save(C+f'lmf_{name}.npy',a.astype(np.float16))
    J[name]=dict(file=fn,M=M,size=list(img.shape[:2][::-1]))
json.dump(J,open(C+'lm_enc.json','w'),indent=1)
