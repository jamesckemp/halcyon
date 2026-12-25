# Winding check: geometric face normal (from index order) vs stored vertex normals, per material / stage.
#   blender -b --factory-startup -P check/winding.py [-- stage]
import numpy as np, os, glob, sys
HERE = os.path.dirname(os.path.abspath(__file__)); BUILD = os.path.join(HERE, '..', 'build')
def chk(name, V, N, T):
    p = V[T]; fn = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]); ar = np.linalg.norm(fn, axis=1) / 2
    vn = N[T].sum(1); d = (fn * vn).sum(1) / np.maximum(np.linalg.norm(fn, axis=1) * np.linalg.norm(vn, axis=1), 1e-20)
    bad = d < -0.2; deg = ar < 1e-10
    print('%-34s tris %7d  area %8.1f  flipped %6d (%5.2f%% area)  degenerate %d' % (name, len(T), ar.sum(), bad.sum(), 100 * ar[bad].sum() / max(ar.sum(), 1e-9), deg.sum()))
    return bad, p.mean(1), ar
for f in sorted(glob.glob(os.path.join(BUILD, 'final', '*.npz'))):
    d = np.load(f); bad, cen, ar = chk(os.path.basename(f)[:-4], d['V'], d['N'], d['T'])
    if ar[bad].sum() > 0.5:
        c = cen[bad]
        # coarse clusters in x (2 m)
        k = np.round(c[:, 0] / 2).astype(int)
        for u in np.unique(k):
            m = k == u
            if ar[bad][m].sum() > 0.3: print('      x~%5.0f: %6.2f m2  y %.2f..%.2f  z %.2f..%.2f' % (u * 2, ar[bad][m].sum(), c[m, 1].min(), c[m, 1].max(), c[m, 2].min(), c[m, 2].max()))
