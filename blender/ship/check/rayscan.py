# Ray scan: first hit along rays from o to points interpolated a..b; prints where the first hit is a back face.
#   blender -b --factory-startup -P check/rayscan.py -- ox,oy,oz ax,ay,az bx,by,bz n
import numpy as np, os, sys, glob
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..'))
from lib.geo import load_stage
a = sys.argv[sys.argv.index('--') + 1:]
o, A, B = [np.array([float(v) for v in s.split(',')]) for s in a[:3]]; n = int(a[3])
tris = []
for f in sorted(glob.glob(os.path.join(HERE, '..', 'build', '*.npz'))):
    st, _ = load_stage(f)
    for m, g in st.items():
        V = g['V'].astype(np.float64); T = g['T']; tris.append((os.path.basename(f)[:-4], m, V[T[:, 0]], V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]))
for k in range(n):
    t = A + (B - A) * k / max(n - 1, 1); d = t - o; d /= np.linalg.norm(d); best = (1e9,)
    for (stg, m, p0, e1, e2) in tris:
        h = np.cross(d, e2); det = (e1 * h).sum(1); ok = np.abs(det) > 1e-14; inv = np.where(ok, 1.0 / np.where(ok, det, 1), 0)
        s = o - p0; u = (s * h).sum(1) * inv; q = np.cross(s, e1); v = (q @ d) * inv; tt = (q * e2).sum(1) * inv
        sel = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (tt > 1e-6)
        if sel.any():
            i = np.nonzero(sel)[0][np.argmin(tt[sel])]
            if tt[i] < best[0]: nn = np.cross(e1[i], e2[i]); best = (tt[i], stg, m, 'FRONT' if nn @ d < 0 else 'BACK ', o + d * tt[i])
    if best[0] < 1e9: print('SCAN %3d tgt %7.3f %7.3f %7.3f  %-10s %-14s %s  p %7.3f %7.3f %7.3f' % (k, *t, best[1], best[2], best[3], *best[4]))
    else: print('SCAN %3d miss' % k)
