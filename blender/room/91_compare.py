"""Stage 10b: numeric + visual comparison  Cycles ground truth  vs  room.glb + lightmaps + panos in three.js"""
import numpy as np, OpenEXR, json, os, sys, cv2
sys.argv=['x']; from mix import W,out; C='cache/'; V=json.load(open('verify/views.json')); row=[]
def ch(p):
    r={}
    for part in OpenEXR.File(p,separate_channels=True).parts:
        for k,c in part.channels.items(): r[k]=c.pixels
    return r
def g(r,n): 
    ks=[next(k for k in r if k.endswith(f'{n}.{q}')) for q in ('RGB' if n!='Object Index' else 'X')]; return np.stack([r[k] for k in ks],-1).astype(np.float32)
for v in V:
    n=v['name']
    A={};B={}
    for c in ('window','sun','lamp'):
        r=ch(C+f'ver_{n}_{c}.exr'); idx=g(r,'Object Index')[...,0]; near=g(r,'Diffuse Color')*(g(r,'Diffuse Direct')+g(r,'Diffuse Indirect')); m=(idx>.999)[...,None]; a=np.where(m,near,g(r,'Combined')) if n!='env' else np.minimum(g(r,'Combined'),256); b=np.fromfile(C+f'ver3_{n}_{c}.f32',np.float32).reshape(v['h'],v['w'],3); A[c],B[c]=a,b
        e=cv2.erode((idx>.999).astype(np.uint8),np.ones((5,5)))>0; f=cv2.erode((idx<.001).astype(np.uint8),np.ones((5,5)))>0; o=[]
        for q,nm in ((e,'near'),(f,'far')):
            if q.sum()<500: continue
            la,lb=cv2.blur(a,(5,5))[q].mean(-1),cv2.blur(b,(5,5))[q].mean(-1); o.append(f'{nm}: ratio of means {lb.mean()/la.mean():.3f} corr {np.corrcoef(la,lb)[0,1]:.4f} median|rel| {np.median(np.abs(lb-la)/(la+.002)):.3f}')
        print(n,c,' | '.join(o))
    s,w,l,ex=W['breeze'] if n!='def' else W['calm']; l=np.maximum(l,.35)
    for k,(X,t) in enumerate(((A,'cycles'),(B,'three'))): out(X['sun']*s+X['window']*w+X['lamp']*l,f'{C}cmp_{n}_{k}.png',ex*1.3)
    row.append(cv2.hconcat([cv2.imread(f'{C}cmp_{n}_{k}.png') for k in (0,1)]))
cv2.imwrite('../../shots/room/verify_cycles_vs_three.png',cv2.vconcat(row))
