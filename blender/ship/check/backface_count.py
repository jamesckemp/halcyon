# counts the magenta (back-facing) pixels of shots/ship/bf_*.png written by `10_render.py -- --backface --prefix bf_`
# and the pink-tinted ones (magenta light leaking out of a gap: a part that floats or an open edge nearby).
#   blender -b --factory-startup -P check/backface_count.py [-- name_filter]
import bpy, numpy as np, os, glob, sys
D = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../shots/ship'))
flt = sys.argv[sys.argv.index('--') + 1] if '--' in sys.argv else ''
for f in sorted(glob.glob(os.path.join(D, 'bf_*.png'))):
    if flt and not any(k in os.path.basename(f) for k in flt.split(',')): continue
    im = bpy.data.images.load(f); w, h = im.size; px = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(px); px = px.reshape(h, w, 4)[::-1]
    r, g_, b = px[..., 0], px[..., 1], px[..., 2]
    m = (r > 0.8) & (b > 0.8) & (g_ < 0.45)
    pk = (~m) & (r - g_ > 0.10) & (b - g_ > 0.06) & (r > 0.25)
    ys, xs = np.nonzero(m); msg = ('bbox x %d..%d y %d..%d' % (xs.min(), xs.max(), ys.min(), ys.max())) if m.any() else ''
    # coarse clusters of pink pixels (64 px cells)
    cy, cx = np.nonzero(pk); cl = ''
    if len(cx):
        key = (cy // 64) * 1000 + cx // 64; u, c = np.unique(key, return_counts=True); o = np.argsort(-c)[:6]
        cl = ' pink cells(x,y,n): ' + ' '.join('(%d,%d,%d)' % ((u[i] % 1000) * 64 + 32, (u[i] // 1000) * 64 + 32, c[i]) for i in o if c[i] >= 12)
    print('%-22s magenta %6d  pink %6d %s%s' % (os.path.basename(f), m.sum(), pk.sum(), msg, cl))
    bpy.data.images.remove(im)
