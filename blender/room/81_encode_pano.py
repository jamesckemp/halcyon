"""Stage 9b: panoramas. cache/pano_<set>_<comp>.exr -> pano_<set>_<comp>.webp (rgb8) + pano_<set>_<comp>_g.webp (gain) + panos.json
decode:  maxL = exp2(g*log2(1+PEAK))-1 ;  L = rgb*rgb*maxL     (g sampled bilinearly from the half-size gain image)"""
import numpy as np, cv2, json, os, subprocess, sys
from tone import load
H=os.path.dirname(os.path.abspath(__file__))+'/'; C=H+'cache/'; O=(os.environ.get('ROOM_OUT') or os.path.normpath(H+'../../public/assets/room'))+'/'; os.makedirs(O,exist_ok=True); J={}
CLAMP=dict(env_lamp=256.,env_sun=64.)                          # glass glints and the flame itself (~4900) are clipped: its highlight is an analytic light at run time
sizes=dict(far=(4096,2048),env=(4096,2048)); Q=dict(far=88,env=86)
def upw(g,s):                                      # what the GPU does: texel-centred bilinear, wrap in u
    k=s[0]//g.shape[1]; p=np.concatenate([g[:,-2:],g,g[:,:2]],1); r=cv2.resize(p,(p.shape[1]*k,p.shape[0]*k),interpolation=cv2.INTER_LINEAR); return r[:,2*k:-2*k]
for st in ('far','env'):
    for c in ('window','sun','lamp'):
        n=f'{st}_{c}'; p=C+f'pano_{n}.exr'
        if not os.path.exists(p): print('missing',n); continue
        L=np.minimum(np.maximum(load(p),0),CLAMP.get(n,1e9)); s=sizes[st]
        if (L.shape[1],L.shape[0])!=s: L=cv2.resize(L,s,interpolation=cv2.INTER_AREA)
        P=float(np.ceil(L.max()*100)/100); lg=np.log2(1+P); m=L.max(-1); h=m.reshape(s[1]//2,2,s[0]//2,2).max((1,3)); w=np.concatenate([h[:,-4:],h,h[:,:4]],1); w=cv2.GaussianBlur(cv2.dilate(w,np.ones((3,3),np.uint8)),(0,0),.6)[:,4:-4]
        w=np.maximum(w,1e-4); g8=np.clip(np.ceil(np.log2(1+w)/lg*255),1,255).astype(np.uint8); mx=np.exp2(upw(g8.astype(np.float32)/255,s)*lg)-1
        q=np.sqrt(np.clip(L/mx[...,None],0,1)); clip=(L.max(-1)>mx*1.002).mean(); img=np.clip(q*255+np.random.default_rng(2).random(q.shape,np.float32),0,255).astype(np.uint8); cv2.imwrite(C+'t_p.png',img[...,::-1],[cv2.IMWRITE_PNG_COMPRESSION,1]); cv2.imwrite(C+'t_g.png',g8,[cv2.IMWRITE_PNG_COMPRESSION,1])
        a,b=f'pano_{n}.webp',f'pano_{n}_g.webp'; subprocess.run(['cwebp','-quiet','-m','6','-q',str(Q[st]),'-sharp_yuv','-sns','20','-f','10',C+'t_p.png','-o',O+a],check=True); subprocess.run(['cwebp','-quiet','-lossless','-z','9','-exact',C+'t_g.png','-o',O+b],check=True)
        dg=cv2.imread(O+b)[...,1].astype(np.float32)/255; D=(cv2.imread(O+a)[...,::-1]/255.)**2*(np.exp2(upw(dg,s)*lg)-1)[...,None]; e=np.abs(D-L).mean()/L.mean()
        print(f'{n:11s} PEAK {P:8.2f} mean {L.mean():.4f} clipped {clip:.5f} rel.err {e:.3f}  {os.path.getsize(O+a)//1024} + {os.path.getsize(O+b)//1024} kB',flush=True); J[n]=dict(rgb=a,gain=b,PEAK=P,size=list(s),gainSize=[s[0]//2,s[1]//2])
json.dump(J,open(C+'pano_enc.json','w'),indent=1)
