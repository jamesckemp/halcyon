import sys, os, numpy as np, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, 'lib'))
from geo import *
def check(name, g, centre=None, expect_out=True):
    for mat in g.parts:
        f = g.flat(mat)
        V, N, Tr = f['V'].astype(float), f['N'].astype(float), f['T']
        gn = np.cross(V[Tr[:, 1]] - V[Tr[:, 0]], V[Tr[:, 2]] - V[Tr[:, 0]])
        vn = N[Tr].mean(1)
        agree = (np.einsum('ij,ij->i', gn, vn) > 0).mean()
        msg = '%-18s %-10s winding/normal agree %.3f' % (name, mat, agree)
        if centre is not None:
            c = V[Tr].mean(1) - np.asarray(centre)
            msg += '  outward %.3f' % (np.einsum('ij,ij->i', gn, c) > 0).mean()
        print(msg, 'tris', len(Tr), 'charts', sorted(set(f['CH'].tolist()))[:8])
g = Geo(); g.tube('a', [[0, 0, 0], [1, 0, 0], [2, 0.5, 0]], 0.2); check('tube', g, (1, 0.1, 0))
g = Geo(); g.lathe('a', [(0.5, 0), (0.5, 1)]); check('lathe cyl', g, (0, 0.5, 0))
g = Geo(); g.lathe('a', [(0.5, 1), (0.0, 1)]); check('lathe top disc(out->in at top)', g, (0, 0.5, 0))
g = Geo(); g.lathe('a', [(0.0, 0), (0.5, 0)]); check('lathe bottom disc(in->out at bottom)', g, (0, 0.5, 0))
g = Geo(); g.box('a', (1, 2, 3), bevel=0.05); check('box bevel', g, (0, 0, 0))
g = Geo(); g.box('a', (1, 2, 3), bevel=0.05, skip=('-y',), base=True); check('box skip', g, (0, 1, 0))
g = Geo(); g.box('a', (1, 2, 3)); check('box plain', g, (0, 0, 0))
g = Geo(); g.prism('a', [[0, 0], [1, 0], [1, 1], [0.5, 1.5], [0, 1]], 0.4, bevel=0.03); check('prism', g, (0.5, 0.6, 0))
g = Geo(); g.prism('a', [[0, 0], [0, 1], [1, 1], [1, 0]], 0.4); check('prism cw', g, (0.5, 0.5, 0))
g = Geo(); g.sweep('a', rrect(0.2, 0.1, 0.02), [[0, 0, 0], [1, 0, 0], [2, 0, 1]]); check('sweep', g, (1, 0, 0.3))
g = Geo(); g.ball('a', 0.5); check('ball', g, (0, 0, 0))
g = Geo(); g.poly('a', [[0, 0, 0], [1, 0, 0], [1, 0, 1], [0, 0, 1]], normal=(0, 1, 0)); check('poly up', g, (0.5, -1, 0.5))
V, Q = surface_nets(lambda P: np.linalg.norm(P, axis=1) - 0.5, (-0.7, -0.7, -0.7), (0.7, 0.7, 0.7), 0.1)
g = Geo(); g.add('a', V, Q, smooth=180); check('surfnets', g, (0, 0, 0))
t = Geo(); t.box('a', (1, 1, 1), bevel=0.05); g = Geo(); g.place(t, [T(3, 0, 0), T(0, 0, 0) @ MIRZ @ T(0, 0, 3)]); check('place+mirror', g)
