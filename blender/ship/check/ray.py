# Ray probe: list the first surfaces hit along a ray (ship coords), with stage / material / facing.
#   blender -b --factory-startup -P check/ray.py -- ox,oy,oz tx,ty,tz [n]
import numpy as np, os, sys, glob
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..'))
from lib.geo import load_stage
a = sys.argv[sys.argv.index('--') + 1:]
o = np.array([float(v) for v in a[0].split(',')]); t = np.array([float(v) for v in a[1].split(',')]); nmax = int(a[2]) if len(a) > 2 else 8
d = t - o; d /= np.linalg.norm(d); hits = []
for f in sorted(glob.glob(os.path.join(HERE, '..', 'build', '*.npz'))):
    st, _ = load_stage(f)
    for m, g in st.items():
        V = g['V'].astype(np.float64); T = g['T']; p0 = V[T[:, 0]]; e1 = V[T[:, 1]] - p0; e2 = V[T[:, 2]] - p0
        h = np.cross(d, e2); det = (e1 * h).sum(1); ok = np.abs(det) > 1e-14; inv = np.where(ok, 1.0 / np.where(ok, det, 1), 0)
        s = o - p0; u = (s * h).sum(1) * inv; q = np.cross(s, e1); v = (q @ d) * inv; tt = (q * e2).sum(1) * inv
        sel = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (tt > 1e-6)
        for i in np.nonzero(sel)[0]:
            n = np.cross(e1[i], e2[i]); n /= np.linalg.norm(n)
            hits.append((tt[i], os.path.basename(f)[:-4], m, 'FRONT' if n @ d < 0 else 'BACK ', n, o + d * tt[i]))
for h in sorted(hits, key=lambda x: x[0])[:nmax]:
    print('HIT t %8.4f  %-11s %-14s %s  n %5.2f %5.2f %5.2f  p %7.3f %7.3f %7.3f' % (h[0], h[1], h[2], h[3], *h[4], *h[5]))
