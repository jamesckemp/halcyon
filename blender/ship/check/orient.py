# Inside-out detector for every stage mesh (what a back-face-culling renderer would show as holes).
# For each welded connected component, sample faces and shoot rays from just BEHIND the face into the back
# hemisphere. For correctly wound geometry those rays hit the part's own far side / what it sits on; if they
# escape to the sky the back of the face is visible from outside -> the component is inside-out (or a
# single-sided sheet seen from its back).   blender -b --factory-startup -P check/orient.py [-- --min 0.3]
import numpy as np, os, glob, sys
from mathutils.bvhtree import BVHTree
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__)); BUILD = os.path.join(HERE, '..', 'build'); sys.path.insert(0, os.path.join(HERE, '..'))
from lib.geo import load_stage
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
MINF = float(argv[argv.index('--min') + 1]) if '--min' in argv else 0.3
parts = []
for st in ['hull', 'hulldetail', 'deck', 'fittings', 'spars', 'rigfit']:
    d, _ = load_stage(os.path.join(BUILD, st + '.npz'))
    for m, a in d.items(): parts.append((st, m, a['V'].astype(np.float64), a['T'].astype(np.int64)))
for f in sorted(glob.glob(os.path.join(BUILD, 'furled', '*.npz'))):
    d, _ = load_stage(f)
    for m, a in d.items(): parts.append(('furled/' + os.path.basename(f)[:-4], m, a['V'].astype(np.float64), a['T'].astype(np.int64)))
allV = np.concatenate([p[2] for p in parts]); off = np.cumsum([0] + [len(p[2]) for p in parts]); allT = np.concatenate([p[3] + o for p, o in zip(parts, off)])
bvh = BVHTree.FromPolygons(allV.tolist(), allT.tolist())
rng = np.random.default_rng(3)
def components(V, T):
    q = np.round(V * 2e4).astype(np.int64); _, inv = np.unique(q, axis=0, return_inverse=True); inv = inv.ravel(); W = inv[T]
    lab = np.arange(inv.max() + 1)
    while True:
        mn = lab[W].min(1); new = lab.copy()
        for k in range(3): np.minimum.at(new, W[:, k], mn)
        while True:
            n2 = new[new]
            if (n2 == new).all(): break
            new = n2
        if (new == lab).all(): break
        lab = new
    return lab[W[:, 0]]
tot = 0.0; rows = []
for st, m, V, T in parts:
    p = V[T]; fn = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]); ar = np.linalg.norm(fn, axis=1) / 2; fu = fn / np.maximum(2 * ar[:, None], 1e-20); cen = p.mean(1)
    comp = components(V, T); order = np.argsort(comp, kind='stable'); cs = comp[order]; cut = np.r_[0, np.flatnonzero(np.diff(cs)) + 1, len(T)]
    for a, b in zip(cut[:-1], cut[1:]):
        idx = order[a:b]; idx = idx[ar[idx] > 1e-9]
        if len(idx) == 0: continue
        area = ar[idx].sum()
        sel = idx[np.unique(np.linspace(0, len(idx) - 1, min(len(idx), 40)).astype(int))]; esc = 0
        for i in sel:
            n = fu[i]; t1 = np.cross(n, [0.3, 0.5, 0.81]); t1 /= np.linalg.norm(t1); t2 = np.cross(n, t1); o = Vector((cen[i] - n * 3e-4).tolist()); out = False
            for k in range(5):
                if k == 0: d = -n
                else:
                    ph = (k + rng.random()) * 1.5708; d = -n * 0.6 + (t1 * np.cos(ph) + t2 * np.sin(ph)) * 0.8; d /= np.linalg.norm(d)
                if bvh.ray_cast(o, Vector(d.tolist()), 200.0)[0] is None: out = True; break
            esc += out
        f = esc / len(sel)
        if f >= MINF:
            tot += area; rows.append((area, st, m, f, len(idx), cen[idx].mean(0), cen[idx].max(0) - cen[idx].min(0)))
rows.sort(key=lambda r: -r[0])
for area, st, m, f, n, c, e in rows:
    if area > 0.004: print('BACK-VISIBLE %-22s %-14s area %8.3f  frac %.2f  tris %5d  c=(%.2f %.2f %.2f) ext=(%.2f %.2f %.2f)' % (st, m, area, f, n, *c, *e))
print('components with visible backs: %d, area %.2f m2' % (len(rows), tot))
