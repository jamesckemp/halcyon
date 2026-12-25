"""tone.py out.png in.exr[*r,g,b] ... [exp=1]  : mixes linear component EXRs and tone-maps (AgX-like filmic) for viewing"""
import sys, numpy as np, OpenEXR
from PIL import Image
def load(p):
    c=OpenEXR.File(p).channels(); return (c['RGB'].pixels if 'RGB' in c else np.stack([c[k].pixels for k in 'RGB'],-1)).astype(np.float32)
def filmic(x):                                    # ACES fit (Hill), as three.js ACESFilmic (exposure/0.6 included)
    A=np.array([[.59719,.35458,.04823],[.076,.90834,.01566],[.0284,.13383,.83777]]); B=np.array([[1.60475,-.53108,-.07367],[-.10208,1.10813,-.00605],[-.00327,-.07276,1.07602]])
    v=(x/.6)@A.T; v=(v*(v+.0245786)-.000090537)/(v*(.983729*v+.4329510)+.238081); return np.clip(v@B.T,0,1)
def out(x,p,e=1.): v=filmic(np.maximum(x,0)*e); v=np.where(v<=.0031308,v*12.92,1.055*v**(1/2.4)-.055); Image.fromarray((v*255+.5).astype(np.uint8)).save(p)
if __name__=='__main__':
    e=1.; x=0
    for a in sys.argv[2:]:
        if a.startswith('exp='): e=float(a[4:]); continue
        f,_,m=a.partition('*'); m=np.array([float(v) for v in m.split(',')]) if m else 1.; x=x+load(f)*m
    out(x,sys.argv[1],e)
