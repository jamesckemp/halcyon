# Debug: draw the lines plan (body plan, sheer profile, half-breadth plan) and quick hydrostatics.
import sys, os, numpy as np, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, 'lib'))
import importlib, geo, hullform as hf
from geo import write_png

W, H = 1600, 1500
img = np.full((H, W, 3), 255, np.uint8)
def line(pts, col=(0, 0, 0)):
    pts = np.asarray(pts, float)
    for a, b in zip(pts[:-1], pts[1:]):
        if not (np.isfinite(a).all() and np.isfinite(b).all()): continue
        n = int(max(abs(b - a).max(), 1)) + 1
        t = np.linspace(0, 1, n)[:, None]
        p = (a + (b - a) * t).round().astype(int)
        ok = (p[:, 0] >= 0) & (p[:, 0] < W) & (p[:, 1] >= 0) & (p[:, 1] < H)
        img[p[ok, 1], p[ok, 0]] = col
S = 22.0
def prof(x, y): return np.stack([800 + np.asarray(x) * S, 330 - np.asarray(y) * S], -1)
def plan(x, z): return np.stack([800 + np.asarray(x) * S, 480 + np.asarray(z) * S], -1)
SB = 48.0
def body(z, y): return np.stack([800 + np.asarray(z) * SB, 1150 - np.asarray(y) * SB], -1)

hg = hf.hullgrid()
# profile
yy = np.linspace(hf.YR, 4.8, 200)
line(prof(hf.x_stem(yy), yy)); line(prof([hf.XQ + 0.035 * (hf.YT - hf.YR), 25.0], [hf.YR, hf.YR]))
line(prof(hf.x_post(np.linspace(hf.YR, hf.YT, 20)), np.linspace(hf.YR, hf.YT, 20)))
sp = hf.stern_profile(np.linspace(0, 1, 80), hg.tau_k); line(prof(sp[:, 0], sp[:, 1]))
xx = np.linspace(-31, 30.6, 300)
line(prof(xx, hf.y_top(xx)), (0, 0, 200)); line(prof(xx, hf.y_dc(xx)), (0, 150, 0)); line(prof(xx, hf.y_cu(xx)), (200, 100, 0))
line(prof([-32, 33], [0, 0]), (150, 150, 255))
for j in range(0, hg.top.shape[1], 6): line(prof(hg.top[:, j, 0], hg.top[:, j, 1]), (170, 170, 170))
for j in range(0, hg.bot.shape[1], 6): line(prof(hg.bot[:, j, 0], hg.bot[:, j, 1]), (200, 170, 170))
# half-breadth plan: waterlines
for wl, col in ((-4.5, (120, 0, 0)), (-4, (160, 0, 0)), (-3, (200, 0, 0)), (-2, (230, 60, 0)), (-1, (230, 120, 0)), (0, (0, 0, 255)), (1, (0, 130, 130)), (2, (0, 150, 0))):
    x = np.linspace(hf.XQ, float(hf.x_stem(wl)), 400)
    line(plan(x, hf.hb(x, np.full_like(x, wl))), col)
line(plan(hg.top[:, -1, 0], hg.top[:, -1, 2]), (0, 0, 0))
line(plan(hg.top[:, hg.jk, 0], hg.top[:, hg.jk, 2]), (120, 120, 120))
line(plan([-32, 33], [0, 0]), (150, 150, 150))
# body plan
for x in np.arange(-27.5, 30.6, 2.5):
    y = np.linspace(hf.YR, float(hf.y_top(x)), 200)
    ok = hf.x_stem(y) >= x
    z = hf.hb(np.full_like(y, x), y)
    sgn = 1 if x >= 0 else -1
    line(body(sgn * z[ok], y[ok]), (0, 0, 0) if abs(x) > 0.1 else (255, 0, 0))
# fan frames in body plan (stern, drawn on the left)
for i in range(0, hg.nf_fan, 5): line(body(-hg.fan[i, :, 2], hg.fan[i, :, 1]), (0, 120, 200))
line(body([-6, 6], [0, 0]), (150, 150, 255)); line(body([0, 0], [-5.5, 5]), (200, 200, 200))
out = os.path.join(HERE, '../../shots/ship/lines.png')
write_png(out, img); print('wrote', out)
# hydrostatics from the analytic surface
xs = np.linspace(hf.XQ, 28.5, 600); ys = np.linspace(hf.YR, 0, 200)
Xg, Yg = np.meshgrid(xs, ys, indexing='ij')
Z = hf.hb(Xg, Yg) * (hf.x_stem(Yg) >= Xg)
A = 2 * np.trapezoid(Z, ys, axis=1)
vol = np.trapezoid(A, xs)
wl = hf.hb(xs, 0 * xs) * (hf.x_stem(0.0) >= xs)
Awp = 2 * np.trapezoid(wl, xs)
LWL = float(hf.x_stem(0.0)) - hf.XQ
print('LWL (rabbet) %.2f  vol %.0f m3  Amid %.1f  Cb %.3f Cp %.3f Cm %.3f  Awp %.0f Cwp %.3f' % (
    LWL, vol, A.max(), vol / (LWL * 10.6 * 5.4), vol / (A.max() * LWL), A.max() / (10.6 * 5.4), Awp, Awp / (LWL * 10.6)))
print('LCB %.2f' % (np.trapezoid(A * xs, xs) / vol), 'entrance half-angle at WL: %.1f deg' % math.degrees(math.atan((hf.hb(27.3, 0.0) - hf.HS) / (float(hf.x_stem(0.0)) - 27.3))))
print('top at bow', hf.y_top(30.6), 'stem top x', hf.x_stem(hf.y_top(30.6)), 'tau_k', hg.tau_k, 'jk', hg.jk)
