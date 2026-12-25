# Stage 04: deck fittings: belaying pins, fife rails, windlass, capstans, pumps, wheel, binnacle, boats, anchors,
# catheads, chain, bollards, bitts, casks, hen coop, bucket rack, ventilators, bell, lanterns.
import sys, os, json, numpy as np, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, 'lib'))
import geo, hullform as hf, plan, parts
from geo import *
from hullform import *
from parts import *
from plan import FORE, MAIN, MIZ, deck_y

g = Geo('fittings', seed=41)
LIGHTS = []; ROPES = []
def rope(id, kind, pts, r=0.012, color='manila'):
    ROPES.append(dict(id=id, kind=kind, radius=r, color=color, points=np.round(np.asarray(pts, float), 3).tolist()))

# ------------------------------------------------------------------ belaying pins in every rail
PIN = pin_tpl()
mats = []
for name, pts in plan.PINS.rails.items():
    for p in pts: mats.append(T(p[0], p[1] - 0.035, p[2]))
g.place(PIN, mats)

# ------------------------------------------------------------------ fife rails
FST = [(0.075, 0.0), (0.075, 0.06), (0.05, 0.09), (0.05, 0.16), (0.07, 0.26), (0.078, 0.40), (0.066, 0.58), (0.045, 0.72), (0.045, 0.76), (0.062, 0.79), (0.062, 0.84), (0.05, 0.875)]
def fife(m, w):
    yd = m.yd
    xa = m.xd - 1.05; xb = m.xd + 0.42
    corner = 0.12
    path = np.array([[xb, 0, -w], [xa + corner, 0, -w], [xa, 0, -w + corner], [xa, 0, w - corner], [xa + corner, 0, w], [xb, 0, w]], float)
    path[:, 1] = [deck_y(p[0], p[2]) + 0.91 for p in path]
    g.sweep('wood_teak', rrect(0.17, 0.07, 0.02, 3), path, up=(0, 1, 0), smooth=50)
    posts = [(xb - 0.06, -w), (xa + 0.05, -w + 0.03), (xa + 0.05, w - 0.03), (xb - 0.06, w), (xa, 0.0), ((xa + xb) / 2, -w), ((xa + xb) / 2, w)]
    for (x, z) in posts:
        h = 0.875
        g.lathe('wood_teak', FST, nseg=10, M=T(x, deck_y(x, z) - 0.01, z), lm=True)
    # sheaves in the after posts (brass discs)
    return xa, xb
for m in plan.MASTS: fife(m, plan.FIFE[m.name])

# ------------------------------------------------------------------ chain
def link_tpl(L=0.21, W=0.13, r=0.021):
    t = Geo(); a = np.linspace(0, 2 * np.pi, 11)[:-1]
    h = (L - W) / 2
    x = np.where(np.cos(a) >= 0, h, -h) + W / 2 * np.cos(a); z = W / 2 * np.sin(a)
    t.tube('iron', np.stack([x, np.zeros_like(x), z], 1), r, nseg=5, closed=True, lm=False)
    t.tube('iron', [[0, 0, -W / 2 + 0.3 * r], [0, 0, W / 2 - 0.3 * r]], r * 0.9, nseg=4, lm=False, caps=(False, False))      # ends buried in the link wire      # stud
    return t
LINK = link_tpl()
def chain(path, pitch=0.155, C=None):
    p = resample(np.asarray(path, float), step=pitch)
    tg = geo.path_tangents(p); mats = []
    for i in range(len(p)):
        M = align_y(p[i], tg[i]) @ Rz(-math.pi / 2)            # link long axis (local x) along the chain
        M = M @ Rx(math.pi / 2 * (i % 2))
        mats.append(M)
    g.place(LINK, mats, C=C)

# ------------------------------------------------------------------ windlass (Armstrong-patent, pump-brake) abaft the forecastle break
def windlass(xc):
    yd = deck_y(xc, 0)
    hb_ = 0.62            # barrel axis height
    # carrick bitts and pawl bitt
    for z in (-1.5, 1.5):
        g.box('wood_teak', (0.26, 1.05, 0.24), M=T(xc, deck_y(xc, z) - 0.02, z), base=True, bevel=0.02, C=(0.8, 0.75, 0.68))
        g.box('iron', (0.30, 0.06, 0.28), M=T(xc, deck_y(xc, z) + 1.03, z), base=True, bevel=0.01, lm=False)
        g.prism('wood_teak', [[0.0, 0.0], [0.55, 0.0], [0.13, 0.75], [0.0, 0.75]], 0.2, M=T(xc - 0.13, deck_y(xc - 0.68, z) - 0.02, z) @ Ry(math.pi), bevel=0.012)    # knee aft
    g.box('wood_teak', (0.30, 1.45, 0.30), M=T(xc + 0.42, yd - 0.02, 0), base=True, bevel=0.025, C=(0.8, 0.75, 0.68))
    g.box('iron', (0.34, 0.07, 0.34), M=T(xc + 0.42, yd + 1.43, 0), base=True, bevel=0.012, lm=False)
    # barrel: axis along z
    Mb = T(xc, yd + hb_, 0) @ Rx(math.pi / 2)
    prof = []
    def seg(z0, z1, r0, r1=None): prof.extend([(r0, z0), (r0 if r1 is None else r1, z1)])
    seg(-1.95, -1.90, 0.14); seg(-1.90, -1.62, 0.24, 0.20); seg(-1.62, -1.38, 0.10)                       # warping head + journal in the bitt
    seg(-1.38, -0.42, 0.265, 0.235); seg(-0.42, -0.34, 0.33); seg(-0.34, -0.10, 0.20); seg(-0.10, 0.10, 0.36)   # barrel, ratchet rim, pawl wheel
    seg(0.10, 0.34, 0.20); seg(0.34, 0.42, 0.33); seg(0.42, 1.38, 0.235, 0.265); seg(1.38, 1.62, 0.10); seg(1.62, 1.90, 0.20, 0.24); seg(1.90, 1.95, 0.14)
    prof = [(0.0, -1.95)] + prof + [(0.0, 1.95)]
    g.lathe('wood_teak', prof, nseg=36, M=Mb, lm=True, smooth=40, C=(0.62, 0.56, 0.5))
    for zz in (-0.38, 0.38, 0.0):
        g.lathe('iron', [(0.322, zz - 0.046), (0.34, zz - 0.04), (0.34, zz + 0.04), (0.322, zz + 0.046)] if zz else [(0.352, -0.106), (0.37, -0.10), (0.37, 0.10), (0.352, 0.106)], nseg=36, M=Mb)      # bands closed onto the drum
    # whelps on the barrel
    for zc in (-0.9, 0.9):
        for k in range(8):
            a = k * math.pi / 4
            g.box('iron', (0.035, 0.03, 0.90), M=T(xc, yd + hb_, zc) @ Rz(a) @ T(0, 0.255, 0), bevel=0.006, lm=False)
    # crosshead and brake levers on the pawl bitt
    g.box('iron', (0.12, 0.10, 1.9), M=T(xc + 0.42, yd + 1.50, 0), base=True, bevel=0.02)
    for z in (-0.95, 0.95):
        g.tube('iron', [[xc + 0.42, yd + 1.55, z], [xc + 0.12, yd + 0.98, z * 0.4]], 0.02, nseg=6, lm=False)     # connecting rods to the ratchet
        g.lathe('iron', [(0.05, 0), (0.05, 0.16), (0.035, 0.18), (0.0, 0.18)], nseg=8, M=T(xc + 0.42, yd + 1.55, z) @ Rx(math.pi / 2 * (1 if z > 0 else -1)), lm=False)
    # chain: from under the forecastle, over the barrel (two turns), down the spurling pipe
    for s in (1, -1):
        zc = s * 0.82
        pts = [[X_FO + 0.05, deck_y(X_FO + 0.05, zc) + 0.10, zc], [xc + 0.55, deck_y(xc, zc) + 0.16, zc], [xc + 0.30, yd + hb_ + 0.10, zc]]
        a = np.linspace(math.radians(60), math.radians(60 + 360 + 215), 40)
        rr = 0.305
        wrap = np.stack([xc + rr * np.cos(a), yd + hb_ + rr * np.sin(a), zc + s * 0.20 * (a - a[0]) / (a[-1] - a[0])], 1)
        tail = [[xc - 0.33, yd + 0.25, zc + s * 0.2], [xc - 0.36, yd + 0.05, zc + s * 0.2]]
        chain(np.concatenate([pts[:2], wrap, tail]))
        g.lathe('iron', [(0.16, 0.0), (0.16, 0.035), (0.12, 0.05), (0.11, 0.09), (0.09, 0.09), (0.09, 0.0)], nseg=12, M=T(xc - 0.36, deck_y(xc - 0.36, zc + s * 0.2) - 0.014, zc + s * 0.2))
        # chain opening in the forecastle bulkhead
        g.box('paint_black', (0.02, 0.26, 0.34), M=T(X_FO - 0.012, deck_y(X_FO, zc) - 0.01, zc), base=True, lm=False, C=(0.1, 0.1, 0.1))
        g.box('iron', (0.035, 0.035, 0.42), M=T(X_FO - 0.02, deck_y(X_FO, zc) + 0.26, zc), base=True, lm=False)
windlass(20.05)

# ------------------------------------------------------------------ capstans
def capstan(x, z, s=1.0):
    M = deck_frame(x, z, sink=0.012) @ Sc(s)          # square to the deck (the forecastle deck rises ~4.5 deg forward)
    g.lathe('iron', [(0.50, 0.0), (0.50, 0.035), (0.44, 0.05), (0.30, 0.07)], nseg=36, M=M)
    g.lathe('wood_teak', [(0.30, 0.07), (0.29, 0.12), (0.20, 0.30), (0.185, 0.50), (0.20, 0.68), (0.27, 0.80)], nseg=32, M=M, lm=True, C=(0.75, 0.7, 0.62))
    for k in range(8):
        a = k * math.pi / 4
        g.prism('wood_teak', [[0.27, 0.10], [0.345, 0.10], [0.265, 0.30], [0.25, 0.50], [0.265, 0.68], [0.345, 0.80], [0.27, 0.80], [0.20, 0.68], [0.185, 0.50], [0.20, 0.30]][::-1], 0.07, M=M @ Ry(a), bevel=0.008, C=(0.9, 0.85, 0.78))
    g.lathe('wood_teak', [(0.27, 0.80), (0.41, 0.82), (0.43, 0.86), (0.43, 0.99), (0.40, 1.03), (0.16, 1.05)], nseg=36, M=M, lm=True)
    g.lathe('brass', [(0.16, 1.045), (0.16, 1.06), (0.10, 1.085), (0.0, 1.09)], nseg=16, M=M)
    for k in range(8):   # capstan bar sockets
        a = k * math.pi / 4 + math.pi / 8
        g.box('paint_black', (0.012, 0.075, 0.075), M=M @ Ry(a) @ T(0.426, 0.925, 0), lm=False, C=(0.05, 0.05, 0.05))
    # pawls at the base
    for k in range(4):
        g.box('iron', (0.16, 0.03, 0.045), M=M @ Ry(k * math.pi / 2 + 0.4) @ T(0.40, 0.065, 0), bevel=0.006, lm=False)
capstan(24.55, 0.0)
capstan(-14.05, 0.0, 0.9)

# ------------------------------------------------------------------ pumps with flywheels (abaft the main fife rail)
def flywheel(M, R=0.58):
    # rim (axis = local z)
    a = np.linspace(0, 2 * np.pi, 33)[:-1]
    g.tube('iron', xf(M, np.stack([R * np.cos(a), R * np.sin(a), np.zeros_like(a)], 1)), 0.035, nseg=8, closed=True, sq=(1.25, 0.9))
    g.lathe('iron', [(0.0, -0.06), (0.075, -0.06), (0.09, -0.03), (0.09, 0.03), (0.075, 0.06), (0.0, 0.06)], nseg=12, M=M @ Rx(math.pi / 2))
    for k in range(6):
        ang = k * math.pi / 3
        p0 = np.array([0.07 * math.cos(ang), 0.07 * math.sin(ang), 0]); p1 = np.array([(R - 0.02) * math.cos(ang + 0.25), (R - 0.02) * math.sin(ang + 0.25), 0])
        mid = (p0 + p1) / 2 + np.array([-math.sin(ang), math.cos(ang), 0]) * 0.05
        g.tube('iron', xf(M, catmull([p0, mid, p1], 5)), 0.02, nseg=6, lm=False, sq=(0.8, 1.3))
def pumps(m):
    x = m.xd - 1.75; yd = deck_y(x, 0); ha = 0.92
    for z in (-0.52, 0.52):          # standards (A-frames) carrying the crankshaft
        g.prism('iron', [[-0.24, 0], [0.24, 0], [0.07, ha + 0.07], [-0.07, ha + 0.07]], 0.05, M=T(x, yd - 0.01, z), bevel=0.01)
        g.box('paint_black', (0.2, 0.5, 0.012), M=T(x, yd + 0.28, z + 0.027 * np.sign(z)), lm=False, C=(0.3, 0.05, 0.04))
    # crankshaft with two throws
    g.tube('iron', [[x, yd + ha, -1.02], [x, yd + ha, 1.02]], 0.032, nseg=8, lm=False)
    for z, ph in ((-0.22, 0.0), (0.22, math.pi)):
        cx = x + 0.13 * math.cos(ph); cy = yd + ha + 0.13 * math.sin(ph)
        g.box('iron', (0.06, 0.20, 0.03), M=T(x + 0.065 * math.cos(ph), yd + ha + 0.065 * math.sin(ph), z - 0.07) @ Rz(ph - math.pi / 2), lm=False)
        g.box('iron', (0.06, 0.20, 0.03), M=T(x + 0.065 * math.cos(ph), yd + ha + 0.065 * math.sin(ph), z + 0.07) @ Rz(ph - math.pi / 2), lm=False)
        g.tube('iron', [[cx, cy, z - 0.07], [cx, cy, z + 0.07]], 0.025, nseg=6, lm=False)
        g.tube('iron', [[cx, cy, z], [x, yd + 0.50, z]], 0.018, nseg=6, lm=False)                                         # pump rod
        g.lathe('brass', [(0.15, 0.0), (0.15, 0.04), (0.115, 0.055), (0.11, 0.40), (0.135, 0.42), (0.135, 0.46), (0.09, 0.47), (0.09, 0.35)], nseg=14, M=T(x, yd - 0.01, z), lm=True, C=(0.7, 0.62, 0.5))
        g.lathe('brass', [(0.0, 0.366), (0.05, 0.36), (0.093, 0.386)][::-1], nseg=14, M=T(x, yd - 0.01, z), C=(0.3, 0.3, 0.3))     # gland plate: closes the barrel
        g.tube('brass', [[x - 0.11, yd + 0.30, z], [x - 0.30, yd + 0.30, z], [x - 0.34, yd + 0.22, z]], 0.05, nseg=8, lm=False, C=(0.7, 0.62, 0.5))  # discharge spout
    for z, ph in ((-0.86, 0.9), (0.86, 2.4)):
        Mw = T(x, yd + ha, z) @ Rz(ph)
        flywheel(Mw)
        hz = z + 0.10 * np.sign(z)
        g.tube('iron', xf(Mw, np.array([[0.40, 0, 0.0], [0.40, 0, 0.14 * np.sign(z)]])), 0.016, nseg=6, lm=False)
        g.tube('wood_teak', xf(Mw, np.array([[0.40, 0, 0.14 * np.sign(z)], [0.40, 0, 0.36 * np.sign(z)]])), 0.022, nseg=7, lm=False)
pumps(MAIN)

# ------------------------------------------------------------------ steering: wheel, wheelbox, grating, binnacle
def wheel(x, R=0.56):
    yp = deck_y(x, 0); hub_y = yp + 0.96
    M = T(x, hub_y, 0) @ Ry(math.pi / 2)                         # wheel plane = local XY, axis local z -> ship x
    a = np.linspace(0, 2 * np.pi, 41)[:-1]
    ring = np.stack([R * np.cos(a), R * np.sin(a), np.zeros_like(a)], 1)
    g.sweep('wood_teak', rrect(0.075, 0.055, 0.012, 2), np.concatenate([xf(M, ring), xf(M, ring[:1])]), up=M[:3, 2], caps=(False, False), smooth=50, lm=False)
    for sgn in (1, -1):                                          # brass facing rings
        g.tube('brass', xf(M, ring + [0, 0, sgn * 0.029]), 0.012, nseg=4, closed=True, lm=False, sq=(2.2, 0.35))
    g.lathe('wood_teak', [(0.0, -0.07), (0.10, -0.07), (0.115, -0.04), (0.115, 0.04), (0.10, 0.07), (0.0, 0.07)], nseg=14, M=M @ Rx(math.pi / 2))
    g.lathe('brass', [(0.0, 0.07), (0.07, 0.07), (0.07, 0.085), (0.04, 0.10), (0.0, 0.105)][::-1][::-1], nseg=12, M=M @ Rx(math.pi / 2))
    spoke = [(0.02, 0.10), (0.026, 0.16), (0.018, 0.22), (0.026, 0.34), (0.03, 0.46), (0.03, R - 0.03), (0.024, R + 0.035), (0.016, R + 0.06), (0.024, R + 0.10), (0.027, R + 0.17), (0.022, R + 0.215), (0.0, R + 0.225)]
    sp = Geo(); sp.lathe('wood_teak', spoke, nseg=7, smooth=50, C=(0.9, 0.85, 0.78))
    g.place(sp, [M @ Rz(k * math.pi / 5 + 0.1) for k in range(10)])
    # standard (pedestal) carrying the forward end of the shaft
    g.prism('wood_teak', [[-0.20, 0], [0.20, 0], [0.09, 0.86], [-0.09, 0.86]], 0.12, M=T(x + 0.16, yp - 0.01, 0) @ Ry(math.pi / 2), bevel=0.015)
    g.tube('iron', [[x + 0.24, hub_y, 0], [plan.WHEELBOX['x1'] - 0.02, hub_y, 0]], 0.03, nseg=8, lm=False)
    return hub_y
wheel(plan.WHEEL_X)
def wheelbox():
    d = plan.WHEELBOX; L = d['x1'] - d['x0']; xc = 0.5 * (d['x0'] + d['x1']); w = d['w']; h = d['h']
    M = deck_frame(xc, 0, sink=0.03); Rm = M[:3, :3]
    for (o_l, ex_l, wl) in (((-L / 2, 0, w / 2), (1, 0, 0), L), ((L / 2, 0, -w / 2), (-1, 0, 0), L), ((L / 2, 0, w / 2), (0, 0, -1), w), ((-L / 2, 0, -w / 2), (0, 0, 1), w)):
        panel_wall(g, 'wood_teak', xf(M, np.array([o_l]))[0], Rm @ np.array(ex_l, float), Rm[:, 1], wl, h, ny=1, base=0.09, top=0.08, nx=2, panel_c=(0.88, 0.84, 0.78))
    n = 9; a = np.linspace(-1, 1, n)
    sec = np.concatenate([np.stack([a * (w / 2 + 0.05), h + 0.03 + 0.10 * (1 - a * a)], 1)[::-1], [[-w / 2 - 0.05, h - 0.01], [w / 2 + 0.05, h - 0.01]]])
    g.sweep('wood_teak', sec, xf(M, np.array([[-L / 2 - 0.05, 0, 0], [L / 2 + 0.05, 0, 0]])), up=M[:3, 1], side=M[:3, 2], smooth=30, C=(0.9, 0.86, 0.8))
wheelbox()
def grating(xc, zc, L, w, y, bar=0.032, pitch=0.075, mat='wood_teak'):
    """teak grating: frame + crossed battens"""
    for (cx, cz, sx, sz) in ((0, w / 2 - 0.035, L, 0.07), (0, -w / 2 + 0.035, L, 0.07), (L / 2 - 0.035, 0, 0.07, w - 0.14), (-L / 2 + 0.035, 0, 0.07, w - 0.14)):
        g.box(mat, (sx, 0.05, sz), M=T(xc + cx, y, zc + cz), base=True, bevel=0.006, lm=False)
    b = Geo(); b.box(mat, (L - 0.14, 0.022, bar), base=True, lm=False, C=(0.92, 0.88, 0.8))
    g.place(b, [T(xc, y + 0.026, zc + z) for z in np.arange(-w / 2 + 0.07 + pitch / 2, w / 2 - 0.07, pitch)])
    b = Geo(); b.box(mat, (bar, 0.022, w - 0.14), base=True, lm=False, C=(0.85, 0.8, 0.72))
    g.place(b, [T(xc + x, y + 0.004, zc) for x in np.arange(-L / 2 + 0.07 + pitch / 2, L / 2 - 0.07, pitch)])
grating(plan.WHEEL_X + 0.62, 0.0, 0.95, 1.7, deck_y(plan.WHEEL_X + 0.62, 0) - 0.004)
def binnacle(x):
    y = deck_y(x, 0)
    M = T(x, y - 0.01, 0)
    oct8 = lambda r, y0: (r, y0)
    g.lathe('wood_teak', [(0.24, 0.0), (0.24, 0.05), (0.19, 0.08), (0.15, 0.16), (0.135, 0.78), (0.17, 0.84), (0.20, 0.88), (0.20, 0.93)], nseg=8, M=M, smooth=20, lm=True)
    g.lathe('brass', [(0.20, 0.93), (0.205, 0.95), (0.205, 1.02), (0.19, 1.10), (0.13, 1.19), (0.05, 1.235), (0.05, 1.27), (0.03, 1.29), (0.0, 1.295)], nseg=16, M=M, lm=True)
    # viewing window (towards the helmsman, aft) and two side lamps
    Mw = M @ T(-0.185, 1.06, 0) @ Rz(math.radians(18)) @ Ry(-math.pi / 2)
    g.box('glow', (0.15, 0.085, 0.006), M=Mw, lm=False)
    LIGHTS.append(dict(id='binnacle', type='lamp', pos=[round(x, 3), round(y + 1.05, 3), 0.0], color='warm', intensity=0.3))
    for s in (1, -1):
        g.lathe('brass', [(0.0, 0.0), (0.045, 0.0), (0.045, 0.10), (0.03, 0.13), (0.012, 0.15), (0.012, 0.19), (0.0, 0.19)], nseg=10, M=M @ T(0, 0.98, s * 0.235), lm=False)
    g.tube('brass', [[x, y + 1.31, -0.07], [x, y + 1.36, 0.0], [x, y + 1.31, 0.07]], 0.008, nseg=5, lm=False)     # carrying handle
binnacle(-26.15)

# ------------------------------------------------------------------ boats
def boat_shell(L, B, D, transom=0.0, ns=25, nstrake=9, sheer=0.16, fine=1.0):
    """returns outer points P[s, row, 3] (local: x along boat stern->bow centred, y up from keel, z to starboard),
    row index groups per strake (clinker lands duplicated)."""
    s = np.linspace(0, 1, ns)
    xx = (s - 0.5) * L
    # plan form of the gunwale
    fb = np.sin(np.pi * np.clip(0.5 + (s - 0.5) * 0.9985, 0, 1)) ** (0.62 * fine)      # hood ends close on the stem
    aft = transom + (1 - transom) * np.sin(np.pi / 2 * np.clip(s / 0.5, 0, 1)) ** 0.7
    bw = B / 2 * np.where(s < 0.5, np.maximum(aft, 0) * 1.0, fb)
    bw = np.where(s < 0.5, B / 2 * aft, bw)
    gun = D + sheer * (2 * s - 1) ** 2 + 0.06 * np.maximum(s - 0.5, 0) * 2          # sheer of the gunwale
    keel = 0.10 * np.maximum((s - 0.82) / 0.18, 0) ** 2 * D + 0.0                    # rise of the forefoot
    keel = keel + (0.25 * D * np.maximum((0.12 - s) / 0.12, 0) ** 2 if transom == 0 else 0)
    rows_t = []
    tk = np.linspace(0, 1, nstrake + 1) ** 0.9
    for k in range(nstrake):
        for t, off in ((tk[k], 1.0), (0.5 * (tk[k] + tk[k + 1]), 0.5), (tk[k + 1], 0.0)): rows_t.append((t, off))
    P = np.zeros((ns, len(rows_t), 3)); Nrm = np.zeros_like(P)
    for j, (t, off) in enumerate(rows_t):
        a = t * np.pi / 2
        # section: full round bilge amidships, V'd towards the ends
        full = np.sin(np.pi * s) ** 0.6
        pz = (np.sin(a) ** (0.75 + 0.9 * (1 - full)))
        py = (1 - np.cos(a)) ** (1.05 - 0.25 * (1 - full))
        P[:, j, 0] = xx; P[:, j, 1] = keel + (gun - keel) * py; P[:, j, 2] = bw * pz + 0.02 * (1 - t)
    # stem: pull the bow rows forward with height (raked stem), pinch to the stem thickness
    return P, rows_t, gun, bw, keel

def clinker(P, rows_t, lap=0.013):
    du = np.gradient(P, axis=0); dv = np.gradient(P, axis=1)
    n = unit(np.cross(du, dv))
    n = np.where((n[..., 2:3] < 0), -n, n)
    off = np.array([o for _, o in rows_t])
    return P + n * (off * lap)[None, :, None]

def build_boat(M, L, B, D, transom=0.0, cover=False, inside=True, hull_mat='paint_white', nstrake=9, keel_up=False, oars=True, tag='boat', sheer_strake='wood_teak'):
    b = Geo()
    P, rows_t, gun, bw, keel = boat_shell(L, B, D, transom, nstrake=nstrake)
    O = clinker(P, rows_t)
    ns = len(P)
    for side in (1, -1):
        Q = O * [1, 1, side]
        b.grid(hull_mat, Q, flip=(side < 0), smooth=38)          # du x dv (fwd x up-and-out) is outward on the +z side
    # keel, stem and sternpost
    xs_ = P[:, 0, 0]
    kp = np.stack([xs_, keel - 0.0225, np.zeros(ns)], 1)       # keel 85 deep x 70 sided; its top stands above the garboard edges (no slit along the rabbet)
    stem_top = np.array([P[-1, -1, 0] + 0.022, gun[-1] + 0.05, 0.0])      # the plank ends are housed in the stem (no gap)
    kpath = np.concatenate([[[P[0, 0, 0] - 0.03, gun[0] + 0.02, 0]] if transom == 0 else [[P[0, 0, 0] - 0.02, keel[0] - 0.0225, 0]], kp[1:-1] if transom == 0 else kp[:-1], [[P[-1, 0, 0] + 0.018, keel[-1] + 0.05, 0], stem_top]])
    b.sweep('wood_teak', rrect(0.085, 0.07, 0.01, 1), kpath, up=(0, 0, 1), side=None, smooth=50, lm=False)
    # gunwale / rubbing strake
    for side in (1, -1):
        gp = np.stack([P[:, -1, 0], gun + 0.012, side * (P[:, -1, 2] + 0.012)], 1)
        b.sweep(sheer_strake, rrect(0.045, 0.06, 0.012, 2), gp if side > 0 else gp[::-1], up=(0, 1, 0), smooth=50, lm=False)
    if transom > 0:
        tr = np.concatenate([O[0, :] * [1, 1, 1], (O[0, :] * [1, 1, -1])[::-1]])          # every row: the transom follows the lands exactly
        tr[:, 0] -= 0.0
        b.poly(hull_mat, tr[::-1], normal=(-1, 0, 0))
        b.poly(hull_mat, tr + [0.03, 0, 0], normal=(1, 0, 0))
        _a = O[0, -1] * [1, 1, 1]; _b = O[0, -1] * [1, 1, -1]             # top edge of the transom (closed, teak capping)
        b.box(sheer_strake, (0.05, 0.02, 2 * float(_a[2]) - 0.02), M=T(float(_a[0]) + 0.015, float(_a[1]) + 0.004, 0), bevel=0.006, lm=False)
    # inner skin, always: a boat stowed keel-up or seen under its cover must not show the back of its planking
    du = np.gradient(P, axis=0); dv = np.gradient(P, axis=1); n = unit(np.cross(du, dv)); n = np.where((n[..., 2:3] < 0), -n, n)
    I = P - n * 0.022
    I[..., 2] = np.maximum(I[..., 2], 0.0015)              # the two sides meet on the centreline, they do not cross
    for side in (1, -1):
        b.grid('paint_white', I * [1, 1, side], flip=(side > 0), smooth=60, C=(0.86, 0.87, 0.84))
        cap = np.stack([O[:, -1] * [1, 1, side], I[:, -1] * [1, 1, side]], 1)      # capping between inner and outer skin
        b.grid(sheer_strake, cap, flip=(side < 0), smooth=180, lm=False)
    # keelson and aprons (inner stem / sternpost) over the centreline seam
    kin = [[xs_[i], I[i, 0, 1] + 0.010, 0.0] for i in range(1, ns - 1)]
    bow_in = [[P[-1, 0, 0] - 0.022, yy, 0.0] for yy in np.linspace(I[-1, 0, 1] + 0.03, gun[-1] - 0.01, 6)]
    st_in = [[P[0, 0, 0] + 0.022, yy, 0.0] for yy in np.linspace(gun[0] - 0.01, I[0, 0, 1] + 0.03, 6)] if transom == 0 else []
    b.sweep('wood_teak', rrect(0.036, 0.10, 0.008, 1), np.array(st_in + kin + bow_in), up=(0, 0, 1), side=None, smooth=50, lm=False, C=(0.9, 0.85, 0.78))
    if cover:
        # canvas cover over a ridge (strongback), laced down below the gunwale
        nu, nv = ns, 13
        ridge = gun + 0.30 * np.sin(np.pi * np.linspace(0, 1, ns)) ** 0.5 + 0.02
        Pc = np.zeros((nu, nv, 3)); Pc[:, :, 0] = P[:, -1, 0][:, None]
        for j in range(nv):
            t = -1 + 2 * j / (nv - 1); a = abs(t)
            if a <= 0.82:
                f = a / 0.82
                zz = (bw + 0.03) * f; yy = ridge - (ridge - gun - 0.04) * f ** 1.25
            else:
                f = (a - 0.82) / 0.18
                zz = bw + 0.03 + 0.012 * f; yy = gun + 0.04 - 0.19 * f
            Pc[:, j, 2] = np.sign(t) * zz; Pc[:, j, 1] = yy
        wr = 0.012 * (vnoise(Pc[..., 0] * 2.2, Pc[..., 2] * 2.6 + 5, 3, 3) - 0.5) * 2 * (np.abs(Pc[..., 2]) < (bw[:, None] - 0.02))
        Pc[..., 1] += wr
        Pc[0, :, 2] *= 0.9 if transom == 0 else 1.0
        b.grid('canvas', Pc, flip=True, smooth=75, C=(0.85, 0.84, 0.80))
        # end closures
        for e in (0, -1):
            cen = Pc[e].mean(0); pts = Pc[e]
            ring = np.concatenate([pts, [cen]]); k = len(pts)
            tri = np.stack([np.arange(k - 1), np.arange(1, k), np.full(k - 1, k)], 1)
            if e == 0: tri = tri[:, ::-1]                    # stern closure faces aft, bow closure forward
            b.add('canvas', ring, tri, np.stack([ring[:, 2], ring[:, 1]], 1), smooth=75, C=(0.85, 0.84, 0.80))
        # the skirt is tucked in under the rubbing strake (nothing to see up under the cover)
        for sgn, j in ((1, nv - 1), (-1, 0)):
            tuck = np.stack([Pc[:, j], np.stack([P[:, -1, 0], gun - 0.035, sgn * (P[:, -1, 2] + 0.004)], 1)], 1)
            nrm = np.cross(tuck[ns // 2 + 1, 0] - tuck[ns // 2, 0], tuck[ns // 2, 1] - tuck[ns // 2, 0])
            b.grid('canvas', tuck, flip=bool(nrm[1] > 0), smooth=180, lm=False, C=(0.70, 0.69, 0.66))
    if inside and not cover:
        # timbers (ribs)
        for i in range(2, ns - 2, 2):
            rib = I[i, ::2] - n[i, ::2] * 0.012
            for side in (1, -1):
                b.sweep('wood_teak', rrect(0.035, 0.025, 0.005, 1), rib * [1, 1, side] if side > 0 else (rib * [1, 1, side])[::-1], up=(1, 0, 0), smooth=50, lm=False, C=(0.9, 0.85, 0.78))
        # bottom boards
        j_b = 7
        for side in (1, -1):
            bb = np.stack([I[3:-3, 2] * [1, 1, side], I[3:-3, j_b] * [1, 1, side]], 1); bb[..., 1] += 0.035
            b.grid('wood_teak', bb, flip=(side > 0), smooth=180, C=(0.9, 0.85, 0.78), lm=False)
        # thwarts and risers
        for i in (5, 9, 13, 17, 20):
            if i >= ns - 2: continue
            yt = gun[i] - 0.22; zt = float(np.interp(yt, I[i, :, 1], I[i, :, 2]))
            b.box('wood_teak', (0.22, 0.032, 2 * zt), M=T(P[i, 0, 0], yt, 0), bevel=0.006, C=(0.9, 0.85, 0.78), lm=False)
        if oars:
            ot = Geo(); ot.lathe('wood_teak', [(0.0, 0), (0.022, 0.0), (0.022, 0.5), (0.027, 2.1), (0.024, 2.7), (0.012, 2.95), (0.0, 2.95)], nseg=6, C=(1, 0.95, 0.85))
            ot.box('wood_teak', (0.14, 0.95, 0.018), M=T(0, 3.15, 0), bevel=0.006, C=(1, 0.95, 0.85), lm=False)
            for k, zz in enumerate((-0.22, -0.10, 0.10, 0.22)):
                b.merge(ot, T(-L * 0.36 + 0.05 * k, gun.min() - 0.19 + 0.02 * (k % 2), zz) @ Rz(-math.pi / 2))
    Mb = M @ (Rx(math.pi) @ T(0, -D - 0.2, 0) if keel_up else np.eye(4))
    g.merge(b, Mb)
    return P, gun, keel

def chock(M, P_row, w=0.1):
    """cradle under a boat: P_row = section points (z, y) of the hull at that station"""
    zz = P_row[:, 2]; yy = P_row[:, 1]
    sel = yy < 0.42
    zs = zz[sel]; ys = yy[sel]
    top = np.concatenate([np.stack([-zs[::-1], ys[::-1]], 1), np.stack([zs, ys], 1)])
    out = np.concatenate([[[top[0, 0] - 0.08, -0.14], [top[0, 0] - 0.08, top[0, 1]]], top + [0, 0.004], [[top[-1, 0] + 0.08, top[-1, 1]], [top[-1, 0] + 0.08, -0.14]]])
    g.prism('wood_teak', out[::-1], w, M=M @ Ry(-math.pi / 2), bevel=0.01)

# boat skids over the after house, two lifeboats
HA = plan.HOUSE_A
SK_X = (HA['x0'] + 0.95, HA['x1'] - 0.75)
ysk = lambda x: deck_y(x, 0) + HA['h'] + 0.05 + 0.06 + 0.07 + 0.085
for x in SK_X:
    zr = float(hb(x, y_top(x))) - 0.06
    g.sweep('wood_teak', rrect(0.14, 0.17, 0.02, 2), np.array([[x, ysk(x), -zr - 0.25], [x, ysk(x), zr + 0.25]]), up=(0, 1, 0), smooth=50)
    for s in (1, -1):
        g.tube('iron', [[x, float(y_top(x)) + 0.07, s * (zr - 0.02)], [x, ysk(x) - 0.07, s * (zr - 0.02)]], 0.035, nseg=8)
        g.tube('iron', [[x, float(y_top(x)) + 0.5, s * (zr - 0.02)], [x, ysk(x) - 0.07, s * (zr - 0.75)]], 0.018, nseg=6, lm=False)
LBL, LBB, LBD = 6.7, 2.05, 0.86
xcb = 0.5 * (SK_X[0] + SK_X[1])
for s, cov in ((1, True), (-1, False)):
    Mb = T(xcb, ysk(xcb) + 0.085 + 0.13, s * 2.95)
    P, gun, keel = build_boat(Mb, LBL, LBB, LBD, transom=0.0, cover=cov, inside=not cov, tag='lifeboat')
    for x in SK_X:
        i = int(np.argmin(np.abs(P[:, 0, 0] + xcb - x)))
        chock(T(x, ysk(x) + 0.085 + 0.13, s * 2.95), P[i], 0.11)
    # gripes
    for x in (xcb - 1.6, xcb + 1.6):
        i = int(np.argmin(np.abs(P[:, 0, 0] + xcb - x)))
        top = gun[i] + (0.33 if cov else 0.02)
        pts = [[x, ysk(x) + 0.09, s * 2.95 - LBB / 2 - 0.12], [x, ysk(x) + 0.2 + gun[i], s * 2.95 - P[i, -1, 2] - 0.035], [x, ysk(x) + 0.22 + top, s * 2.95], [x, ysk(x) + 0.2 + gun[i], s * 2.95 + P[i, -1, 2] + 0.035], [x, ysk(x) + 0.09, s * 2.95 + LBB / 2 + 0.12]]
        rope('gripe_%s_%d' % ('S' if s > 0 else 'P', int(x * 10)), 'lashing', pts if cov else [pts[0], pts[1]], 0.012)
        if not cov: rope('gripe_%s_%db' % ('S' if s > 0 else 'P', int(x * 10)), 'lashing', [pts[3], pts[4]], 0.012)
# jolly boat stowed keel-up on the forward house
HF = plan.HOUSE_F
xj = HF['x0'] + 3.0; yj = deck_y(xj, 0) + HF['h'] + 0.05 + 0.06 + 0.07
build_boat(T(xj, yj + 0.10, -0.75), 4.9, 1.65, 0.68, transom=0.62, cover=False, inside=False, keel_up=True, nstrake=8)
for dx in (-1.4, 1.4):
    g.box('wood_teak', (0.12, 0.12, 1.9), M=T(xj + dx, yj + 0.02, -0.75), base=True, bevel=0.012)
    rope('jolly_gripe_%d' % int(dx * 10), 'lashing', [[xj + dx, yj + 0.1, -0.75 - 0.92], [xj + dx, yj + 0.86, -0.75 - 0.45], [xj + dx, yj + 0.98, -0.75], [xj + dx, yj + 0.86, -0.75 + 0.45], [xj + dx, yj + 0.1, -0.75 + 0.92]], 0.012)
# gig on quarter davits, starboard
GX0, GX1 = -26.6, -21.0
xg = 0.5 * (GX0 + GX1); zrail = float(np.interp(xg, plan._PR[:, 0], plan._PR[:, 2]))
zg = zrail + 1.22; yg = float(y_poop(xg)) + 0.55
Pg, gung, keelg = build_boat(T(xg, yg, zg), GX1 - GX0, 1.5, 0.62, transom=0.55, cover=False, inside=True, nstrake=8, oars=True)
for xd in (xg - 1.75, xg + 1.75):
    zr = float(np.interp(xd, plan._PR[:, 0], plan._PR[:, 2])) + 0.03
    yb = float(y_top(xd)) - 0.55
    dav = catmull(np.array([[xd, yb, zr + 0.14], [xd, yb + 1.6, zr + 0.14], [xd, yb + 2.75, zr + 0.22], [xd, yb + 3.35, zr + 0.62], [xd, yb + 3.5, zg - zrail + zr - 0.05]]), 7)
    g.tube('iron', dav, np.linspace(0.055, 0.04, len(dav)), nseg=8)
    for yy in (yb + 0.1, yb + 0.62):
        g.box('iron', (0.16, 0.09, 0.18), M=T(xd, yy, zr + 0.11), bevel=0.01, lm=False)
    head = dav[-1]
    g.ball('iron', 0.06, M=T(*head), n=8)
    hook = np.array([xd, yg + float(np.interp(xd - xg, Pg[:, 0, 0], gung)) - 0.25, zg])
    for k in (-1, 1):
        rope('gig_fall_%d_%d' % (int(xd * 10), k), 'fall', [head + [0.03 * k, -0.08, 0], hook + [0.03 * k, 0.3, 0]], 0.009)
    g.box('wood_dark', (0.07, 0.17, 0.10), M=T(*(head + [0, -0.17, 0])), bevel=0.02, lm=False)
    g.box('wood_dark', (0.07, 0.17, 0.10), M=T(*(hook + [0, 0.22, 0])), bevel=0.02, lm=False)
    rope('gig_fall_run_%d' % int(xd * 10), 'fall', [head + [0, -0.1, 0], [xd, yb + 1.9, zr + 0.2], [xd, yb + 0.95, zr + 0.14]], 0.009)
    g.box('iron', (0.05, 0.035, 0.22), M=T(xd, yb + 0.95, zr + 0.2), lm=False)          # cleat
    # gripe round the boat to the davit
    rope('gig_gripe_%d' % int(xd * 10), 'lashing', [[xd, yb + 1.5, zr + 0.17], [xd, yg + 0.25, zg - 0.78], [xd, yg - 0.08, zg], [xd, yg + 0.25, zg + 0.78], head + [0, -0.3, 0.1]], 0.011)

# ------------------------------------------------------------------ anchors, catheads
def anchor(M, shank=3.3, span=2.1):
    A = Geo()
    A.sweep('iron', rrect(1, 1, 0.22, 2) * 0.13, np.array([[0, 0.02, 0], [0, shank * 0.55, 0], [0, shank, 0]]), up=(0, 0, 1), scale=np.array([1.25, 1.0, 0.72]), smooth=50)
    R = span / 2
    for s in (1, -1):
        a = np.linspace(0, math.radians(68), 9)
        cx = s * 0.0; arm = np.stack([s * (R * 1.05) * np.sin(a) * 1.0, R * 1.05 * (1 - np.cos(a)) * 1.05, np.zeros_like(a)], 1)
        A.sweep('iron', rrect(1, 1, 0.22, 2) * 0.12, arm if s > 0 else arm, up=(0, 0, 1), scale=np.linspace(1.15, 0.62, len(a)), smooth=50)
        tip = arm[-1]; tdir = unit(arm[-1] - arm[-2])
        # palm (fluke): shield-shaped plate facing the shank
        nrm = unit(np.array([-s * tdir[1], tdir[0] * s, 0]) * 1.0)
        nrm = unit(np.cross([0, 0, 1], tdir)) * (1 if s > 0 else -1)
        Mp = frame(tip - tdir * 0.26, ex=(0, 0, 1), ey=tdir)
        A.prism('iron', [[-0.02, -0.26], [0.02, -0.26], [0.26, 0.06], [0.17, 0.30], [0.0, 0.44], [-0.17, 0.30], [-0.26, 0.06]], 0.05, M=Mp, bevel=0.012)
    A.ball('iron', 0.11, M=T(0, 0.02, 0) @ Sc(1.25, 0.9, 1.0), n=10)                # crown
    # stock: iron bar with ball ends through the shank eye, one end bent in real life; straight here
    ys = shank - 0.42
    A.tube('iron', [[0, ys, -span * 0.74], [0, ys, span * 0.74]], np.array([0.038, 0.052, 0.052, 0.038])[[0, 3]], nseg=8)
    for s in (1, -1): A.ball('iron', 0.085, M=T(0, ys, s * span * 0.74), n=8)
    A.lathe('iron', [(0.0, -0.05), (0.09, -0.05), (0.09, 0.05), (0.0, 0.05)], nseg=10, M=T(0, ys, 0.11) @ Rx(math.pi / 2))
    # ring (shackle)
    a = np.linspace(0, 2 * np.pi, 17)[:-1]
    A.tube('iron', np.stack([0.17 * np.cos(a), shank + 0.13 + 0.17 * np.sin(a), np.zeros_like(a)], 1), 0.03, nseg=6, closed=True)
    g.merge(A, M)
HAWSE_P = None
for s in (1, -1):
    xc_ = 26.35
    edge = float(hb(xc_, y_top(xc_)))
    yfo = float(y_fo(xc_, edge))
    # cathead: stout timber projecting over the bow
    inb = np.array([xc_ - 0.55, yfo + 0.13, s * (edge - 1.15)]); out = np.array([xc_ + 0.35, yfo + 0.30, s * (edge + 1.25)])
    dr = unit(out - inb)
    Mc = frame(inb, ex=dr, ey=(0, 1, 0))
    Lc = float(np.linalg.norm(out - inb))
    g.box('wood_teak', (Lc, 0.27, 0.27), M=Mc @ T(Lc / 2, 0, 0), bevel=0.025, C=(0.75, 0.7, 0.64))
    g.box('gold_leaf', (0.012, 0.19, 0.19), M=Mc @ T(Lc + 0.006, 0, 0), lm=False)                 # gilt cat face plate
    g.lathe('gold_leaf', [(0.0, 0.0), (0.05, 0.0), (0.062, 0.012), (0.03, 0.03), (0.0, 0.033)], nseg=10, M=Mc @ T(Lc + 0.012, 0, 0) @ Rz(-math.pi / 2), smooth=60)
    for k in (-1, 1):
        g.box('iron', (0.05, 0.285, 0.285), M=Mc @ T(Lc - 0.12 - 0.3 * (k > 0), 0, 0), bevel=0.004, lm=False)
    g.box('paint_black', (0.22, 0.012, 0.05), M=Mc @ T(Lc - 0.30, 0.137, 0.055), lm=False, C=(0.05, 0.05, 0.05))   # sheave slots
    g.box('paint_black', (0.22, 0.012, 0.05), M=Mc @ T(Lc - 0.30, 0.137, -0.055), lm=False, C=(0.05, 0.05, 0.05))
    # knee under the cathead against the bow
    cp, cn = (np.array([xc_ + 0.05, yfo - 0.55, s * (edge + 0.02)]), np.array([0, 0, s]))
    g.prism('wood_teak', [[0, 0], [0.0, 0.62], [0.95, 0.72], [0.9, 0.55], [0.2, 0.42]], 0.16, M=frame(cp, ex=(dr * [1, 0, 1]), ey=(0, 1, 0)), bevel=0.015, C=(0.75, 0.7, 0.64))
    # anchor: ring below the cathead end, shank lying aft along the bow, inboard fluke on the billboard
    ring = out + np.array([-0.18, -0.62, -0.10 * s])
    xcr = 23.15; ecr = float(hb(xcr, y_top(xcr)))
    crown = np.array([xcr, float(y_fo(xcr, ecr)) + 0.02, s * (ecr + 0.30)])
    sh = unit(ring - crown); Ls = float(np.linalg.norm(ring - crown))
    arms = unit(np.cross([0, 1, 0], sh)) * (s if np.cross([0, 1, 0], sh)[2] * s > 0 else -s)
    arms = unit(np.array([sh[2], 0, -sh[0]])); arms = arms if arms[2] * s > 0 else -arms
    arms = unit(arms + np.array([0, -0.32, 0]))
    Ma = frame(crown, ex=arms, ey=sh)
    anchor(Ma, shank=Ls - 0.3)
    # billboard (anchor bed) on the forecastle edge and lashing
    g.box('wood_teak', (1.5, 0.05, 0.42), M=T(xcr + 0.25, float(y_fo(xcr, ecr)) + 0.06, s * (ecr - 0.16)), bevel=0.01, C=(0.7, 0.66, 0.6))
    rope('cat_stopper_' + ('S' if s > 0 else 'P'), 'lashing', [out + dr * -0.25 + [0, 0.14, 0], ring + [0, 0.17, 0], out + dr * -0.25 + [0, -0.14, 0]], 0.02, 'tarred')
    rope('shank_painter_' + ('S' if s > 0 else 'P'), 'lashing', [[xcr + 0.5, float(y_fo(xcr, ecr)) + 0.1, s * (ecr - 0.3)], crown + sh * 0.55 + [0, 0.1, 0], [xcr + 0.55, float(y_top(xcr)) - 0.2, s * (ecr + 0.05)]], 0.018, 'tarred')
    # chain from the hawse pipe to the ring
    hx = 27.55; hyy = float(y_dc(hx)) + 0.46
    hp = np.array([hx, hyy, s * (float(hb(hx, hyy)) + 0.03)])
    midc = 0.5 * (hp + ring) + np.array([0.25, -0.55, s * 0.35])
    chain(catmull(np.array([hp - [0.25, 0.02, s * 0.2], hp, midc, ring + sh * 0.2]), 8))

# ------------------------------------------------------------------ bollards, bitts, fairleads
for (x, z, yaw) in ((19.0, 3.75, 0), (-15.3, 3.95, 0), (-0.5, 4.75, 0)):
    for s in (1, -1): bollard_pair(g, deck_frame(x, s * z))
for (x, z) in ((27.3, 1.25), (-29.0, 1.9)):
    for s in (1, -1): bollard_pair(g, deck_frame(x, s * z), r=0.10, h=0.44, sep=0.56)
def bitts(x, w=0.62, h=0.72):
    for s in (1, -1):
        g.box('wood_teak', (0.2, h + 0.03, 0.2), M=T(x, deck_y(x, s * w / 2) - 0.03, s * w / 2), base=True, bevel=0.02, C=(0.78, 0.73, 0.66))
        g.box('brass', (0.215, 0.02, 0.215), M=T(x, deck_y(x, 0) + h, s * w / 2), base=True, bevel=0.004, lm=False)
    g.box('wood_teak', (0.16, 0.16, w + 0.62), M=T(x - 0.18, deck_y(x, 0) + h * 0.62, 0), bevel=0.02, C=(0.78, 0.73, 0.66))
bitts(28.25, 0.9, 0.7)       # knightheads / bowsprit bitts
bitts(-29.75, 0.7, 0.6)
def fairlead(x, zsign, edge_fn_, yfun):
    z = zsign * edge_fn_(x)
    M = T(x, yfun, z)
    g.box('iron', (0.52, 0.05, 0.20), M=M, base=True, bevel=0.012, lm=False)
    for dx in (-0.2, 0.2):
        g.lathe('iron', [(0.05, 0.04), (0.05, 0.06), (0.04, 0.09), (0.045, 0.2), (0.07, 0.24), (0.06, 0.27), (0.0, 0.275)], nseg=8, M=M @ T(dx, 0, 0), lm=False)
for s in (1, -1):
    for x in (27.9, 22.2):
        fairlead(x, s, lambda xx: float(hb(xx, y_top(xx))) - 0.05, float(y_top(x)) + 0.075)

# ------------------------------------------------------------------ water casks, hen coop, bucket rack
for s in (1, -1):
    xck = plan.HOUSE_F['x0'] - 0.62; zck = s * 1.05
    yck = deck_y(xck, zck)
    cask(g, T(xck, yck + 0.44, zck) @ Ry(math.pi / 2), L=1.15, r=0.37)
    for dz in (-0.33, 0.33):
        g.prism('wood_teak', [[-0.40, 0.0], [0.40, 0.0], [0.40, 0.22], [0.26, 0.22], [0.13, 0.085], [-0.13, 0.085], [-0.26, 0.22], [-0.40, 0.22]], 0.09, M=T(xck, yck - 0.01, zck + dz), bevel=0.008)
    rope('cask_lashing_%s' % ('S' if s > 0 else 'P'), 'lashing', [[xck - 0.42, yck + 0.05, zck], [xck - 0.33, yck + 0.62, zck], [xck, yck + 0.82, zck], [xck + 0.33, yck + 0.62, zck], [xck + 0.42, yck + 0.05, zck]], 0.012)
def hen_coop(x, z, L=1.7, w=0.56, h=0.62):
    M = deck_frame(x, z)
    for sx in (-1, 1):
        for sz in (-1, 1): g.box('wood_teak', (0.06, 0.16, 0.06), M=M @ T(sx * (L / 2 - 0.05), 0, sz * (w / 2 - 0.05)), base=True, lm=False)
    g.box('wood_teak', (L, 0.04, w), M=M @ T(0, 0.15, 0), base=True, bevel=0.006)
    g.box('wood_teak', (L + 0.06, 0.035, w + 0.06), M=M @ T(0, 0.15 + h, 0), base=True, bevel=0.008)
    g.box('wood_teak', (L, h, 0.025), M=M @ T(0, 0.17, w / 2 - 0.0125), base=True, lm=True)          # back (towards the house)
    for sx in (-1, 0, 1): g.box('wood_teak', (0.035, h, w), M=M @ T(sx * (L / 2 - 0.0175), 0.17, 0), base=True, lm=False)
    bar = Geo(); bar.tube('wood_teak', [[0, 0, 0], [0, h - 0.02, 0]], 0.009, nseg=5, lm=False, caps=(False, False), C=(1, 0.95, 0.85))
    g.place(bar, [M @ T(xx, 0.18, -w / 2 + 0.02) for xx in np.arange(-L / 2 + 0.06, L / 2 - 0.03, 0.055)])
    g.box('wood_teak', (L, 0.07, 0.11), M=M @ T(0, 0.19, -w / 2 - 0.05), base=True, bevel=0.006, lm=False)    # feeding trough
    g.box('paint_black', (L - 0.08, h - 0.06, 0.01), M=M @ T(0, 0.2, w / 2 - 0.035), base=True, lm=False, C=(0.12, 0.1, 0.08))
hen_coop(-10.3, -(plan.HOUSE_A['w'] / 2 + 0.36))
def bucket_tpl():
    t = Geo()
    t.lathe('wood_teak', [(0.0, 0.012), (0.105, 0.012), (0.105, 0.0), (0.115, 0.0), (0.145, 0.27), (0.132, 0.27), (0.105, 0.03), (0.0, 0.03)], nseg=18, C=(0.95, 0.9, 0.8))
    for yy, rr in ((0.05, 0.123), (0.22, 0.142)):
        rw = lambda y_: 0.115 + 0.03 * y_ / 0.27 - 0.002          # just inside the stave surface: the hoop is closed onto the bucket
        t.lathe('brass', [(rw(yy - 0.013), yy - 0.013), (rr + 0.003, yy - 0.012), (rr + 0.005, yy - 0.006), (rr + 0.005, yy + 0.006), (rr + 0.003, yy + 0.012), (rw(yy + 0.013), yy + 0.013)], nseg=18)
    a = np.linspace(0, np.pi, 9)
    t.tube('rope_coil', np.stack([0.135 * np.cos(a), 0.26 + 0.07 * np.sin(a) - 0.02, 0.05 * np.sin(a)], 1), 0.009, nseg=4, lm=False)
    return t
BK = bucket_tpl()
xb_ = X_PB - 0.46
g.box('wood_teak', (0.36, 0.03, 2.3), M=T(xb_, deck_y(xb_, 0) + 0.34, 0), bevel=0.006)
g.box('wood_teak', (0.36, 0.03, 2.3), M=T(xb_, deck_y(xb_, 0) + 0.05, 0), bevel=0.006)
for z in (-1.13, 0, 1.13): g.box('wood_teak', (0.36, 0.42, 0.04), M=T(xb_, deck_y(xb_, z) - 0.01, z), base=True, bevel=0.006, lm=False)
g.place(BK, [T(xb_, deck_y(xb_, 0) + 0.075, z) for z in np.linspace(-0.9, 0.9, 6)])

# ------------------------------------------------------------------ ventilators
for (x, z, yaw, h) in ((23.4, 1.35, 0.0, 1.25), (23.4, -1.35, 0.0, 1.25), (-25.0, 2.25, 0.3, 1.2), (-25.0, -2.25, -0.3, 1.2)):
    cowl_vent(g, T(x, deck_y(x, z) - 0.03, z), h=h + 0.02, r=0.15, yaw=yaw)
cowl_vent(g, T(HF['x1'] - 1.0, deck_y(HF['x1'] - 1.0, 0) + HF['h'] + 0.085, 0.9), h=0.875, r=0.12, yaw=0.0)

# ------------------------------------------------------------------ ship's bell on a belfry at the forecastle break
def belfry(x, z=0.0):
    y = deck_y(x, z)
    for s in (1, -1):
        g.lathe('wood_teak', [(0.045, 0), (0.045, 0.06), (0.03, 0.09), (0.036, 0.30), (0.028, 0.52), (0.04, 0.56), (0.04, 0.60), (0.03, 0.62)], nseg=8, M=T(x, y - 0.01, z + s * 0.24))
    arch = np.stack([np.full(9, x), y + 0.60 + 0.16 * np.sin(np.linspace(0, np.pi, 9)), z + 0.24 * np.cos(np.linspace(0, np.pi, 9)) * -1], 1)
    g.sweep('wood_teak', rrect(0.07, 0.06, 0.012, 2), arch, up=(1, 0, 0), smooth=60, lm=False)
    yb = y + 0.70
    g.lathe('brass', [(0.0, -0.20), (0.012, -0.20), (0.012, -0.02), (0.045, 0.0), (0.075, -0.04), (0.09, -0.16), (0.12, -0.255), (0.145, -0.285), (0.15, -0.30), (0.135, -0.30), (0.115, -0.26), (0.085, -0.16), (0.07, -0.05), (0.0, -0.03)][::-1], nseg=16, M=T(x, yb, z), smooth=60, lm=True)
    g.ball('brass', 0.03, M=T(x, yb - 0.27, z), n=6)
    rope('bell_lanyard', 'lanyard', [[x, yb - 0.28, z], [x - 0.02, yb - 0.52, z + 0.01]], 0.008)
belfry(X_FO + 0.42)

# ------------------------------------------------------------------ lanterns: stern lantern, sidelights, deck lamps
def lantern(M, s=1.0, color=(1.0, 0.75, 0.42), lid='lamp', ltype='lamp', glass_mat='glow'):
    Ms = M @ Sc(s)
    g.lathe('brass', [(0.0, 0.0), (0.085, 0.0), (0.085, 0.025), (0.07, 0.035), (0.055, 0.035)], nseg=6, M=Ms, smooth=20)
    g.lathe(glass_mat, [(0.065, 0.035), (0.075, 0.20)], nseg=6, M=Ms, smooth=20, C=color)
    for k in range(6):
        a = k * math.pi / 3
        g.tube('brass', xf(Ms, np.array([[0.07 * math.cos(a), 0.035, -0.07 * math.sin(a)], [0.08 * math.cos(a), 0.20, -0.08 * math.sin(a)]])), 0.006 * s, nseg=4, lm=False)
    g.lathe('brass', [(0.06, 0.20), (0.095, 0.20), (0.095, 0.215), (0.05, 0.27), (0.03, 0.275), (0.03, 0.30), (0.045, 0.31), (0.02, 0.33), (0.0, 0.33)], nseg=6, M=Ms, smooth=20)
    a = np.linspace(0, 2 * np.pi, 9)[:-1]
    g.tube('brass', xf(Ms, np.stack([0.035 * np.cos(a), 0.36 + 0.035 * np.sin(a), np.zeros(8)], 1)), 0.005 * s, nseg=4, closed=True, lm=False)
    pos = xf(Ms, np.array([[0, 0.12, 0]]))[0]
    LIGHTS.append(dict(id=lid, type=ltype, pos=np.round(pos, 3).tolist(), color=[round(c, 3) for c in color], radius=round(0.08 * s, 3)))
# stern lantern on a bracket at the taffrail
xs_ = XTAFF + 0.10; ys_ = float(y_poop(xs_)) + 0.93
g.tube('brass', [[xs_ + 0.05, ys_ - 0.02, 0], [xs_ + 0.02, ys_ + 0.22, 0], [xs_ - 0.06, ys_ + 0.36, 0]], 0.016, nseg=6, lm=False)
lantern(T(xs_ - 0.06, ys_ + 0.36, 0), s=1.5, color=(1.0, 0.86, 0.62), lid='stern_lantern', ltype='stern')
# sidelights in their screens on the forecastle rail
for s, col, name in ((1, (0.05, 1.0, 0.35), 'S'), (-1, (1.0, 0.06, 0.03), 'P')):
    x = 22.55; e = float(hb(x, y_top(x))) - 0.075
    y = float(y_top(x)) + 0.075 + 1.0
    Ms = T(x, y, s * e)
    scr = (0.42, 0.045, 0.03) if s < 0 else (0.03, 0.20, 0.08)
    g.box('paint_color', (0.95, 0.52, 0.03), M=Ms @ T(-0.05, 0.22, -s * 0.13), bevel=0.004, C=scr)            # screen (inboard side)
    g.box('paint_color', (0.95, 0.03, 0.30), M=Ms @ T(-0.05, -0.025, 0.0), bevel=0.004, C=scr)                 # shelf
    g.box('paint_color', (0.03, 0.52, 0.30), M=Ms @ T(-0.51, 0.22, 0.0), bevel=0.004, C=scr)                   # after chock
    g.box('paint_color', (0.95, 0.03, 0.30), M=Ms @ T(-0.05, 0.47, 0.0), bevel=0.004, C=scr)
    g.box('iron', (0.04, 0.9, 0.04), M=Ms @ T(-0.3, -0.5, -s * 0.13), lm=False); g.box('iron', (0.04, 0.9, 0.04), M=Ms @ T(0.25, -0.5, -s * 0.13), lm=False)
    lantern(Ms @ T(0.05, 0.0, 0.02 * s), s=1.25, color=col, lid='sidelight_' + name, ltype='sidelight', glass_mat='glow_starboard' if s > 0 else 'glow_port')
# deck lamps: one each side of the poop bulkhead doors, one on the after end of each deckhouse
for k, (x, z, fx) in enumerate(((X_PB + 0.08, 2.35, 1), (X_PB + 0.08, -2.35, 1), (plan.HOUSE_F['x0'] - 0.1, 0.0, -1), (plan.HOUSE_A['x0'] - 0.1, 1.2, -1), (X_FO - 0.1, 0.0, -1))):
    y = deck_y(x + 0.3 * fx, z) + (0.72 if abs(x - X_PB) < 0.3 else 1.55 if x < X_FO - 1 else 0.95)
    g.tube('brass', [[x, y + 0.42, z], [x + fx * 0.14, y + 0.46, z], [x + fx * 0.16, y + 0.40, z]], 0.008, nseg=5, lm=False)
    lantern(T(x + fx * 0.16, y, z), s=1.0, lid='deck_lamp_%d' % k, ltype='deck')

g.save(os.path.join(HERE, 'build', 'fittings.npz'))
json.dump(LIGHTS, open(os.path.join(HERE, 'build', 'lights_fittings.json'), 'w'))
json.dump(ROPES, open(os.path.join(HERE, 'build', 'ropes_fittings.json'), 'w'))
