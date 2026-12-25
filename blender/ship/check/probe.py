# Probe: list triangles of a stage inside a box, grouped by material and geometric-normal direction.
#   blender -b --factory-startup -P check/probe.py -- stage xmin xmax ymin ymax zmin zmax
import numpy as np, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..'))
from lib.geo import load_stage
a = sys.argv[sys.argv.index('--') + 1:]
st, _ = load_stage(os.path.join(HERE, '..', 'build', a[0] + '.npz')); lo = np.array([float(a[1]), float(a[3]), float(a[5])]); hi = np.array([float(a[2]), float(a[4]), float(a[6])])
for m, d in st.items():
    V, T, N = d['V'], d['T'], d['N']; p = V[T]; c = p.mean(1)
    sel = np.all((c >= lo) & (c <= hi), 1)
    if not sel.any(): continue
    fn = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]); ar = np.linalg.norm(fn, axis=1) / 2; fn = fn / np.maximum(2 * ar[:, None], 1e-20)
    vn = N[T].mean(1)
    print('PROBE', m, 'tris', sel.sum())
    for i in np.nonzero(sel)[0][:60]:
        print('   c %7.3f %7.3f %7.3f  fn %5.2f %5.2f %5.2f  vn %5.2f %5.2f %5.2f  area %.5f' % (*c[i], *fn[i], *vn[i], ar[i]))
