import numpy as np, cv2, os
C=os.path.dirname(os.path.abspath(__file__))+'/cache/'; d=np.load(C+'uvtris.npz'); t=d['t']; I=d['i']; N=4096; own=np.full((N,N),-1,np.int32); cnt=np.zeros((N,N),np.uint8); per={}
# conservative centre-sample raster with per-triangle shrink: count pixels strictly inside by more than one non-adjacent triangle
for q,i in zip(t,I):
    lo=np.floor(q.min(0)).astype(int); hi=np.ceil(q.max(0)).astype(int); lo=np.clip(lo,0,N-1); hi=np.clip(hi,1,N); X,Y=np.meshgrid(np.arange(lo[0],hi[0])+.5,np.arange(lo[1],hi[1])+.5)
    if X.size==0: continue
    a,b,c=q; D=(b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1])
    if abs(D)<1e-6: continue
    u=((X-a[0])*(c[1]-a[1])-(c[0]-a[0])*(Y-a[1]))/D; v=((b[0]-a[0])*(Y-a[1])-(X-a[0])*(b[1]-a[1]))/D; e=1e-4; m=(u>e)&(v>e)&(u+v<1-e); s=(slice(lo[1],hi[1]),slice(lo[0],hi[0])); o=m&(cnt[s]>0)
    if o.any(): per[d['n'][i]]=per.get(d['n'][i],0)+int(o.sum())
    cnt[s]+=m.astype(np.uint8)
print('covered %.1f%%  overlapping px %d'%(100*(cnt>0).mean(),(cnt>1).sum()),per); cv2.imwrite(C+'../../../shots/room/uv.png',cv2.resize((np.clip(cnt,0,3)*85)[::-1],(1400,1400),interpolation=cv2.INTER_AREA))
np.save(C+'uvcover.npy',cnt)
