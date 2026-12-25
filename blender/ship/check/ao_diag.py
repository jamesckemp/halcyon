# AO diagnostic: per material, area fraction of dark lightmap, and where the dark surface is.
#   blender -b --factory-startup -P check/ao_diag.py
import bpy, numpy as np, os, glob, sys
HERE = os.path.dirname(os.path.abspath(__file__)); BUILD = os.path.join(HERE, '..', 'build'); FINAL = os.path.join(BUILD, 'final')
AO = []
for a in (0, 1):
    im = bpy.data.images.load(os.path.join(BUILD, 'ao_%d.png' % a)); S = im.size[0]
    px = np.empty(S * S * 4, np.float32); im.pixels.foreach_get(px); AO.append(px.reshape(S, S, 4)[::-1, :, 0])
tot = {}
for f in sorted(glob.glob(os.path.join(FINAL, '*.npz'))):
    d = np.load(f); V, T, UV2, N = d['V'], d['T'], d['UV2'], d['N']; a = int(d['atlas'][0]); S = AO[a].shape[0]
    p = V[T]; cen = p.mean(1); fn = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]); ar = np.linalg.norm(fn, axis=1) / 2
    uv = UV2[T].mean(1); ix = np.clip((uv[:, 0] * S).astype(int), 0, S - 1); iy = np.clip((uv[:, 1] * S).astype(int), 0, S - 1)
    ao = AO[a][iy, ix]; pal = UV2[T][:, :, 1].max(1) < 24.5 / S
    dark = (ao < 0.04) & ~pal
    name = os.path.basename(f)[:-4]
    print('%-34s atlas %d  area %8.1f  mean ao %.3f  dark %5.1f%%  palette-area %5.1f%%' % (name, a, ar.sum(), (ao * ar).sum() / ar.sum(), 100 * ar[dark].sum() / ar.sum(), 100 * ar[pal].sum() / ar.sum()))
    if ar[dark].sum() > 3 and not name.startswith('furled'):
        # where: bucket dark area by dominant normal axis and coarse x
        nrm = fn[dark] / np.maximum(np.linalg.norm(fn[dark], axis=1, keepdims=True), 1e-12); ax = np.abs(nrm).argmax(1); sg = np.sign(nrm[np.arange(len(ax)), ax])
        for A, lab in enumerate('xyz'):
            for s in (-1, 1):
                m = (ax == A) & (sg == s)
                if ar[dark][m].sum() > 2:
                    c = cen[dark][m]
                    print('      dark facing %s%s: %7.1f m2  x %.1f..%.1f  y %.2f..%.2f  z %.2f..%.2f' % ('+' if s > 0 else '-', lab, ar[dark][m].sum(), c[:, 0].min(), c[:, 0].max(), c[:, 1].min(), c[:, 1].max(), c[:, 2].min(), c[:, 2].max()))
