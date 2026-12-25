# Stage 05: masts, tops, crosstrees, caps, yards with their ironwork, bowsprit, jibboom, dolphin striker, boom and gaff.
import sys, os, json, numpy as np, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, 'lib'))
import geo, hullform as hf, plan, parts
from geo import *
from plan import FORE, MAIN, MIZ, MASTS, YARDS, deck_y

g = Geo('spars', seed=77)
WHITE = 'paint_white'; VARN = 'spar_varnish'; BLACK = 'paint_black'

def band(c, axis, r, w=0.07, t=0.012, mat='iron', nseg=16, hollow=False, **kw):
    prof = [(r - 0.002, -w / 2 - t * 0.4), (r + t, -w / 2), (r + t, w / 2), (r - 0.002, w / 2 + t * 0.4)]
    if hollow: prof = [(r - 0.002, -w / 2)] + prof[1:3] + [(r - 0.002, w / 2), (r - 0.002, -w / 2)]      # empty ring: give it its bore
    g.lathe(mat, prof, nseg=nseg, M=align_y(c, axis), **kw)

def spar(mat, p0, p1, r0, r1=None, n=2, nseg=14, belly=0.0, caps=(True, True), **kw):
    """straight tapered spar p0 -> p1; belly>0 swells the middle"""
    t = np.linspace(0, 1, n)
    path = np.asarray(p0, float)[None] * (1 - t[:, None]) + np.asarray(p1, float)[None] * t[:, None]
    r1 = r0 if r1 is None else r1
    r = r0 + (r1 - r0) * t + belly * np.sin(np.pi * t)
    g.tube(mat, path, r, nseg=nseg, caps=caps, **kw)

# ------------------------------------------------------------------ masts
def mast_frame(m, y, dx=0.0):
    return T(*m.ax(y, dx)) @ Rz(m.rake)

def top_outline(m):
    """half outline (z>=0) of the top platform in the mast frame (x forward, z out): from the after edge round to the nose"""
    w = m.topw; La = 0.66 * w; xs = 0.12 * w; xn = 0.80 * w
    a = np.linspace(0, np.pi / 2, 9)
    arc = np.stack([xs + (xn - xs) * np.sin(a), w * np.cos(a)], 1)                 # (x, z)
    return np.concatenate([[[-La, 0.0], [-La, w]], arc]), La, xs, xn

def build_mast(m):
    k = m.k; up = m.up(); yd = m.yd
    # ---- lower mast (white), hoops, coat
    ys = np.concatenate([[yd - 0.25], np.linspace(yd, m.top - 0.30, 12)])
    g.tube(WHITE, [m.ax(y) for y in ys], m.r_lower(ys), nseg=24, caps=(False, False), C=(0.97, 0.96, 0.93))
    for y in np.arange(yd + 1.7, m.top - 1.9, 1.45):
        band(m.ax(y), up, float(m.r_lower(y)), w=0.085, t=0.009, mat=WHITE, nseg=24, C=(0.9, 0.89, 0.86))
    r0 = float(m.r_lower(yd))
    g.lathe('canvas', [(r0 + 0.17, -0.02), (r0 + 0.16, 0.035), (r0 + 0.045, 0.21), (r0 + 0.03, 0.27), (r0 - 0.005, 0.275)], nseg=24, M=mast_frame(m, yd), C=(0.7, 0.68, 0.62), lm=True)
    g.lathe('wood_teak', [(r0 + 0.26, -0.03), (r0 + 0.26, 0.02), (r0 + 0.23, 0.045), (r0 + 0.15, 0.045)], nseg=24, M=mast_frame(m, yd))
    band(m.ax(yd + 0.285), up, r0, w=0.03, t=0.008, nseg=24)
    # spider band with eyes above the fife rail
    band(m.ax(yd + 1.35), up, float(m.r_lower(yd + 1.35)), w=0.10, t=0.014, nseg=24)
    # futtock band
    yfb = m.top - 2.25
    band(m.ax(yfb), up, float(m.r_lower(yfb)), w=0.11, t=0.016, nseg=24)
    # ---- masthead (square, white) from the hounds to the cap
    hs = 2 * m.head
    g.sweep(WHITE, rrect(hs, hs, 0.045, 2), [m.ax(m.top - 0.30), m.ax(m.top - 0.05), m.ax(m.cap + 0.10)], up=(0, 0, 1), scale=[1.0, 1.0, 0.86], smooth=50)
    g.lathe(WHITE, [(float(m.r_lower(m.top - 0.30)), -0.02), (m.head * 1.38, 0.12)], nseg=24, M=mast_frame(m, m.top - 0.42))   # hounds swelling
    # ---- cheeks, trestletrees, crosstrees, platform
    Mt = mast_frame(m, m.top)
    zt = m.head + 0.075
    out, La, xs, xn = top_outline(m)
    w = m.topw
    for s in (1, -1):
        g.prism(WHITE, [[-0.13 * k, -1.75], [0.13 * k, -1.75], [0.78 * k, -0.34], [-0.60 * k, -0.34]], 0.13, M=Mt @ T(0, 0, s * zt), bevel=0.012)
        g.box(WHITE, (La + xn - 0.16, 0.24, 0.15), M=Mt @ T((xn - La) / 2 - 0.02, -0.22, s * zt), bevel=0.015)
    xa = -m.head - 0.10; xf_ = m.dxt + 0.235 * k + 0.11
    for x in (xa, xf_):
        zmax = float(np.interp(x, out[2:, 0][::-1], out[2:, 1][::-1])) if x > xs else w
        g.box(WHITE, (0.13, 0.11, 2 * zmax - 0.10), M=Mt @ T(x, -0.055, 0), bevel=0.012)
    # platform: after strip, two side strips, fore piece (around the lubber hole) + rim
    hz = zt + 0.075 + 0.40                                  # lubber hole half width
    hx0, hx1 = xa + 0.065, xf_ - 0.065
    th = 0.045
    PL = dict(C=(0.9, 0.89, 0.85))
    def slab(poly_xz):
        P = np.asarray(poly_xz, float)
        g.prism(WHITE, np.stack([P[:, 0], -P[:, 1]], 1), th, M=Mt @ T(0, th / 2, 0) @ Rx(math.pi / 2), **PL)
    slab([[-La, -w], [hx0, -w], [hx0, w], [-La, w]])
    arc = out[2:]
    for s in (1, -1):
        side = [[hx0, s * hz], [hx1, s * hz]]
        edge = [[x, s * z] for x, z in arc if x <= hx1 + 1e-6]
        zc = float(np.interp(hx1, arc[:, 0], arc[:, 1]))
        poly = [[hx0, s * hz], [hx1, s * hz], [hx1, s * zc]] + edge[::-1] + [[hx0, s * w]]
        slab(poly)
    zc = float(np.interp(hx1, arc[:, 0], arc[:, 1]))
    fore = [[hx1, -zc]] + [[x, -z] for x, z in arc if x > hx1 + 1e-6] + [[x, z] for x, z in arc[::-1] if x > hx1 + 1e-6][1:] + [[hx1, zc]]
    slab(fore)
    # rim
    full = np.concatenate([out[1:] * [1, -1], out[::-1][:-1]])                     # port aft corner .. nose .. stbd aft corner
    rim3 = xf(Mt, np.stack([full[:, 0], np.full(len(full), th + 0.02), full[:, 1]], 1))
    g.sweep(WHITE, rrect(0.075, 0.07, 0.015, 2), rim3, up=Mt[:3, 1], smooth=60, C=(0.96, 0.95, 0.92))
    g.box(WHITE, (0.075, 0.07, 2 * w), M=Mt @ T(-La, th + 0.02, 0), bevel=0.012)
    # radial battens on the platform (non-slip)
    for s in (1, -1):
        for x in np.linspace(-La + 0.25, hx1 + 0.05, 5):
            g.box(WHITE, (0.035, 0.014, w - hz - 0.12), M=Mt @ T(x, th + 0.007, s * (hz + w) / 2), lm=False)
    # top rail aft: three iron stanchions and a rail
    for z in (-w + 0.05, 0.0, w - 0.05):
        g.tube('iron', xf(Mt, np.array([[-La, th, z], [-La, th + 1.0, z]])), 0.016, nseg=6, lm=False)
    g.tube('iron', xf(Mt, np.array([[-La, th + 1.0, -w + 0.05], [-La, th + 1.0, w - 0.05]])), 0.014, nseg=6, lm=False)
    g.tube('iron', xf(Mt, np.array([[-La, th + 0.52, -w + 0.05], [-La, th + 0.52, w - 0.05]])), 0.010, nseg=5, lm=False)
    # ---- lower cap
    capL = m.dxt + (0.235 + 0.11) * k + m.head + 0.10
    g.box(WHITE, (capL, 0.22, 2 * m.head + 0.16), M=mast_frame(m, m.cap) @ T(capL / 2 - m.head - 0.10, 0, 0), bevel=0.035, C=(0.93, 0.92, 0.9))
    # ---- topmast: square heel, round, square head
    dxt = m.dxt
    hh = 0.43 * k
    g.sweep(VARN, rrect(hh, hh, 0.04, 2), [m.ax(m.top - 0.36, dxt), m.ax(m.top + 0.55, dxt)], up=(0, 0, 1), smooth=50)
    g.tube('iron', xf(mast_frame(m, m.top - 0.16, dxt), np.array([[0, 0, -zt - 0.12], [0, 0, zt + 0.12]])), 0.03, nseg=6, sq=(1.0, 1.6), lm=False)      # fid
    ys = np.linspace(m.top + 0.55, m.hounds - 0.25, 9)
    g.tube(VARN, [m.ax(y, dxt) for y in ys], m.r_topmast(ys), nseg=18, caps=(False, False))
    g.lathe(VARN, [(hh / 2 * 1.18, 0.0), (float(m.r_topmast(m.top + 0.6)), 0.14)], nseg=18, M=mast_frame(m, m.top + 0.50, dxt))
    th2 = 2 * m.thead
    g.lathe(WHITE, [(float(m.r_topmast(m.hounds - 0.25)), -0.02), (m.thead * 1.40, 0.10)], nseg=18, M=mast_frame(m, m.hounds - 0.35, dxt))
    g.sweep(WHITE, rrect(th2, th2, 0.03, 2), [m.ax(m.hounds - 0.27, dxt), m.ax(m.tcap + 0.08, dxt)], up=(0, 0, 1), scale=[1.0, 0.88], smooth=50)
    # sheave slot for the upper topsail tye
    g.box(BLACK, (0.012, 0.26, 0.05), M=mast_frame(m, m.hounds - 0.55, dxt) @ T(float(m.r_topmast(m.hounds - 0.55)) - 0.004, 0, 0), lm=False, C=(0.1, 0.1, 0.1))
    # ---- topmast crosstrees (iron spreaders on wooden trestletrees)
    Mh = mast_frame(m, m.hounds, dxt)
    zt2 = m.thead + 0.05
    sp = 0.60 * w                                           # half spread
    dg = m.dxg - m.dxt
    for s in (1, -1):
        g.box(WHITE, (1.25 * k, 0.15, 0.09), M=Mh @ T(0.12 * k, -0.075, s * zt2), bevel=0.012)
    for x, sweepb in ((dg + 0.155 * k + 0.07, -0.46), (-m.thead - 0.07, -0.50), (-m.thead - 0.36 * k, -0.62)):
        for s in (1, -1):
            pts = np.array([[x, 0.02, 0], [x + sweepb * 0.25, 0.02, s * sp * 0.5], [x + sweepb, 0.02, s * sp]])
            g.tube('iron', xf(Mh, catmull(pts, 4)), 0.022, nseg=6, sq=(1.5, 0.9), lm=False, caps=(False, True))
    # outer bar joining the spreader ends
    for s in (1, -1):
        g.tube('iron', xf(Mh, np.array([[dg + 0.155 * k + 0.07 - 0.46, 0.02, s * sp], [-m.thead - 0.07 - 0.50, 0.02, s * sp], [-m.thead - 0.36 * k - 0.62, 0.02, s * sp]])), 0.012, nseg=5, lm=False)
    band(m.ax(m.hounds - 1.55, dxt), up, float(m.r_topmast(m.hounds - 1.55)), w=0.07, t=0.012)           # topmast futtock band
    # topmast cap
    capL2 = dg + (0.155 + 0.08) * k + m.thead + 0.07
    g.box('iron', (capL2, 0.12, 2 * m.thead + 0.10), M=mast_frame(m, m.tcap, dxt) @ T(capL2 / 2 - m.thead - 0.07, 0, 0), bevel=0.025)
    # ---- topgallant / royal pole
    dxg = m.dxg
    hg = 0.29 * k
    g.sweep(VARN, rrect(hg, hg, 0.03, 2), [m.ax(m.hounds - 0.22, dxg), m.ax(m.hounds + 0.40, dxg)], up=(0, 0, 1), smooth=50)
    g.tube('iron', xf(mast_frame(m, m.hounds - 0.07, dxg), np.array([[0, 0, -zt2 - 0.08], [0, 0, zt2 + 0.08]])), 0.02, nseg=6, sq=(1.0, 1.5), lm=False)
    ys = np.concatenate([np.linspace(m.hounds + 0.40, m.tg, 5), np.linspace(m.tg + 0.02, m.roy, 5), np.linspace(m.roy + 0.02, m.truck, 4)])
    rr = m.r_tg(ys).copy()
    rr[5:] *= 0.93; rr[10:] *= 0.92                         # shoulders (stops) at the topgallant and royal hounds
    g.tube(VARN, [m.ax(y, dxg) for y in ys], rr, nseg=14, caps=(False, False))
    for y in (m.tg, m.roy):
        band(m.ax(y + 0.05, dxg), up, float(m.r_tg(y)) * 0.95, w=0.06, t=0.014, nseg=12)
    # truck
    rt = float(rr[-1])
    g.lathe('gold_leaf', [(rt, -0.03), (0.085, 0.0), (0.095, 0.022), (0.075, 0.045), (0.0, 0.055)], nseg=14, M=mast_frame(m, m.truck, dxg), smooth=70)
    # lightning spindle
    g.tube('brass', [m.ax(m.truck + 0.05, dxg), m.ax(m.truck + 0.38, dxg)], [0.008, 0.002], nseg=4, lm=False)
for m in MASTS: build_mast(m)

# ------------------------------------------------------------------ yards
def build_yard(y):
    m = y.mast; k = m.k
    black = y.kind in ('course', 'lower_topsail', 'upper_topsail')
    mat = BLACK if black else VARN
    t = np.concatenate([np.linspace(-1, -0.12, 11), np.linspace(0.12, 1, 11)])
    path = np.array([y.pt(tt) for tt in t])
    g.tube(mat, path, y.r(t), nseg=16, C=(0.16, 0.16, 0.16) if black else None)
    R0 = y.dia / 2
    # yardarm ends painted white
    for s in (1, -1):
        g.tube(WHITE, [y.pt(s * 0.972), y.pt(s * 1.001)], [float(y.r(0.972)) + 0.004, float(y.r(1.0)) + 0.004], nseg=16)
    # bands: sling band, quarter bands, yardarm bands
    for tt, wd in ((0.0, 0.16), (-0.07, 0.06), (0.07, 0.06), (-0.27, 0.06), (0.27, 0.06), (-0.55, 0.05), (0.55, 0.05), (-0.93, 0.05), (0.93, 0.05)):
        band(y.pt(tt), y.d, float(y.r(tt)), w=wd, t=0.010, nseg=16)
    # jackstay: iron rod on eyebolts along the forward side of the yard, a little above its middle
    ja = plan.JACK_ANG
    jdir = np.array([0, math.sin(ja), 0]) + y.f * math.cos(ja)
    n_eye = max(int(y.L / 0.85), 6)
    for s in (1, -1):
        ts = np.linspace(0.085, 0.945, n_eye) * s
        pts = np.array([y.pt(tt) + jdir * (float(y.r(tt)) + 0.045) for tt in ts])
        g.tube('iron', pts, 0.011, nseg=5, lm=False)
        for tt, p in zip(ts, pts):
            g.tube('iron', [y.pt(tt) + jdir * (float(y.r(tt)) - 0.005), p + jdir * 0.012], 0.008, nseg=4, lm=False, caps=(False, True))
    # cleats at the yardarms (stop the head earings)
    for s in (1, -1):
        g.box(mat, (0.04, 0.05, 0.22), M=frame(y.pt(s * 0.955) + np.array([0, float(y.r(0.955)) + 0.012, 0]), ex=y.f, ey=(0, 1, 0)), bevel=0.012, lm=False, C=(0.16, 0.16, 0.16) if black else None)
    # studding sail boom irons (course, upper topsail, topgallant on fore and main)
    if m is not MIZ and y.kind in ('course', 'upper_topsail', 'topgallant'):
        rb = {'course': 0.075, 'upper_topsail': 0.058, 'topgallant': 0.045}[y.kind] * k
        bdir = unit(np.array([0, 0.72, 0]) + y.f * 0.70)
        for s in (1, -1):
            for tt in (0.985, 0.60):
                c = y.pt(s * tt) + bdir * (float(y.r(tt)) + rb + 0.035)
                band(c, y.d, rb + 0.004, w=0.05, t=0.012, nseg=12, hollow=(y.kind == 'topgallant'))
                g.tube('iron', [y.pt(s * tt) + bdir * (float(y.r(tt)) - 0.01), c - bdir * (rb + 0.004)], 0.018, nseg=5, lm=False, caps=(False, False))
                band(y.pt(s * tt), y.d, float(y.r(tt)), w=0.05, t=0.011, nseg=16)
            if y.kind != 'topgallant':        # boom rigged in along the yard
                a = y.pt(s * 0.16) + bdir * (float(y.r(0.6)) + rb + 0.035); b = y.pt(s * 1.03) + bdir * (float(y.r(0.985)) + rb + 0.035)
                a = b + (y.pt(s * 0.60) + bdir * (float(y.r(0.60)) + rb + 0.035) - b) * (0.87 / 0.43)
                spar(VARN, a, b, rb * 0.82, rb * 0.78, n=5, nseg=10, belly=rb * 0.2)
    # truss / crane / parrel
    c = y.c
    ma = m.sax(y.y)                                         # mast axis at the yard
    rm = float(m.spar_r(y.y))
    aft = -y.f
    if y.kind == 'course':
        band(ma, m.up(), rm, w=0.16, t=0.02, nseg=24)
        hinge = ma + np.array([rm + 0.16, 0, 0])
        g.box('iron', (0.22, 0.14, 0.16), M=T(*(ma + np.array([rm + 0.09, 0, 0]))), bevel=0.02, lm=False)
        for s in (1, -1):
            g.tube('iron', catmull(np.array([hinge, hinge + np.array([0.12, 0, 0]) + y.d * s * 0.25, y.pt(s * 0.07) + aft * (R0 + 0.01)]), 4), 0.035, nseg=8, lm=False)
        g.ball('iron', 0.07, M=T(*hinge), n=8)
        # chain sling from the masthead under the top to the sling band
        top_pt = m.ax(m.top - 0.42, dx=m.head + 0.10)
        a = y.pt(0) + np.array([0, R0 + 0.01, 0])
        g.tube('iron', [a, top_pt], 0.022, nseg=6, lm=False)
        g.box('iron', (0.10, 0.10, 0.10), M=T(*top_pt), bevel=0.02, lm=False)
    elif y.kind == 'lower_topsail':
        # iron crane standing on the lower cap
        capf = m.ax(m.cap + 0.11, dx=m.dxt + 0.235 * k + 0.16)
        g.tube('iron', catmull(np.array([capf, capf + [0.10, 0.22, 0], c + np.array([-R0 - 0.20, -0.05, 0]), c + np.array([-R0 - 0.02, 0, 0])]), 4), 0.04, nseg=8, lm=False)
        g.tube('iron', [m.ax(m.cap + 0.11, dx=m.dxt + 0.235 * k + 0.05), c + np.array([-R0 - 0.20, -0.05, 0])], 0.02, nseg=6, lm=False)
        for s in (1, -1):
            g.tube('iron', [c + np.array([-R0 - 0.18, -0.05, 0]), y.pt(s * 0.07) + aft * (R0 + 0.005)], 0.022, nseg=6, lm=False)
    else:
        # parrel: iron hoop round the mast, yoke to the yard
        band(ma, m.up(), rm + 0.012, w=0.12, t=0.014, nseg=16)
        for s in (1, -1):
            g.tube('iron', catmull(np.array([ma + np.array([0.3 * rm, 0, s * (rm + 0.02)]), ma + np.array([rm + 0.05, 0, s * (rm + 0.03)]) , y.pt(s * 0.07) + aft * (R0 + 0.005)]), 4), 0.018, nseg=6, lm=False)
for y in plan.ALL_YARDS: build_yard(y)

# ------------------------------------------------------------------ bowsprit, jibboom, dolphin striker, whiskers
bd = plan.BS_DIR; ju = plan.JB_UP
ts = np.linspace(0, 1, 7)
bsL = float(np.linalg.norm(plan.BS_CAP + bd * 0.05 - plan.BS_HEEL)); tk_ = 4.45 / bsL            # black inboard and through the bow, white from the collar out
for mat_, ta, tb, cc in ((BLACK, 0.0, tk_, (0.16, 0.16, 0.16)), (WHITE, tk_, 1.0, (0.97, 0.96, 0.93))):
    tt_ = np.linspace(ta, tb, 5)
    g.tube(mat_, [plan.BS_HEEL + (plan.BS_CAP + bd * 0.05 - plan.BS_HEEL) * t for t in tt_], plan.BS_R * (1 - 0.20 * tt_ ** 1.5), nseg=22, C=cc)
band(plan.BS_STEM + bd * 0.15, bd, plan.BS_R * (1 - 0.20 * tk_ ** 1.5), w=0.12, t=0.03, mat=BLACK, nseg=22, C=(0.16, 0.16, 0.16))   # collar
for dd in (1.2, 2.0):                                        # gammoning irons
    band(plan.BS_STEM + bd * dd, bd, plan.BS_R * (1 - 0.2 * ((4.3 + dd) / 11.05) ** 1.5), w=0.10, t=0.014, nseg=22)
rcap = plan.BS_R * 0.80
# cap: iron plate with two eyes
capc = plan.BS_CAP + ju * 0.30
g.box('iron', (0.14, 0.60 + rcap + 0.30, 2 * rcap + 0.14), M=frame(plan.BS_CAP + ju * ((0.60 + 0.22 - rcap) / 2), ex=bd, ey=ju), bevel=0.04)
# jibboom
JL = float(np.linalg.norm(plan.JB_TIP - plan.JB_HEEL)); jd = unit(plan.JB_TIP - plan.JB_HEEL)
tj = np.linspace(0, 1, 13)
rj = 0.205 * (1 - 0.62 * tj ** 1.3)
STOPS = {}
g.tube(VARN, [plan.JB_HEEL + jd * JL * t for t in tj], rj, nseg=16)
g.sweep(VARN, rrect(0.42, 0.42, 0.04, 2), [plan.JB_HEEL - jd * 0.05, plan.JB_HEEL + jd * 0.5], up=(0, 0, 1), smooth=50)      # heel
g.box('iron', (0.16, 0.5, 0.56), M=frame(plan.JB_HEEL + jd * 0.2 - ju * 0.18, ex=bd, ey=ju), bevel=0.03)                      # heel saddle / crupper
g.box(WHITE, (0.5, 0.22, 0.36), M=frame(plan.BS_STEM + bd * 4.6 + ju * (0.28 + 0.06), ex=bd, ey=ju), bevel=0.03)              # jibboom saddle
for frac in (0.55, 0.80, 0.975):
    p = plan.JB_HEEL + jd * JL * frac
    band(p, jd, float(np.interp(frac, tj, rj)), w=0.07, t=0.012, nseg=14)
g.lathe('gold_leaf', [(float(rj[-1]), -0.02), (0.06, 0.0), (0.065, 0.02), (0.0, 0.05)], nseg=12, M=align_y(plan.JB_TIP, jd), smooth=70)
# dolphin striker
ds = unit(plan.DOLPHIN_END - plan.DOLPHIN_TOP); DL = float(np.linalg.norm(plan.DOLPHIN_END - plan.DOLPHIN_TOP))
g.tube('iron', [plan.DOLPHIN_TOP + ju * 0.12, plan.DOLPHIN_TOP + ds * DL * 0.5, plan.DOLPHIN_END], [0.055, 0.048, 0.032], nseg=10)
g.lathe('iron', [(0.032, 0.0), (0.06, 0.03), (0.0, 0.20)], nseg=8, M=align_y(plan.DOLPHIN_END, ds))
band(plan.DOLPHIN_TOP + ds * DL * 0.93, ds, 0.035, w=0.05, t=0.012, nseg=10)
band(plan.DOLPHIN_TOP + ds * DL * 0.62, ds, 0.044, w=0.05, t=0.012, nseg=10)
# whisker booms
for s in (1, -1):
    p0 = plan.BS_CAP + np.array([0, 0.05, s * (rcap + 0.05)]); p1 = plan.BS_CAP + np.array([-0.35, -0.10, s * plan.WHISKER])
    g.tube('iron', [p0, p1], [0.04, 0.028], nseg=8)
    g.ball('iron', 0.045, M=T(*p1), n=6)
# knightheads: the two bow timbers that rise through the rail either side of the bowsprit, inside the planking
XKH = 28.7; ykh = float(hf.y_top(XKH)); zkh = max(float(hf.hb(XKH, ykh)) - 0.14 - 0.09, plan.BS_R + 0.10 + 0.09)
for s in (1, -1):
    g.box(BLACK, (0.22, 0.95, 0.18), M=T(XKH, ykh + 0.35 - 0.475, s * zkh), bevel=0.03, C=(0.16, 0.16, 0.16))

# ------------------------------------------------------------------ spanker boom and gaff
bg, be = plan.BOOM_GOOSE, plan.BOOM_END
spar(VARN, bg, be, 0.115, 0.095, n=9, nseg=16, belly=0.045)
bdir = unit(be - bg)
g.tube(WHITE, [be - bdir * 0.5, be + bdir * 0.005], [0.103, 0.097], nseg=16)
for d_ in (0.35, 6.0, 12.0, 18.3, 18.9):
    band(bg + bdir * d_, bdir, 0.118 + 0.045 * math.sin(math.pi * d_ / 19.2) - 0.02 * d_ / 19.2, w=0.06, t=0.012, nseg=16)
# gooseneck on a mast band
ymb = float(bg[1]); mb = MIZ.ax(ymb)
band(mb, MIZ.up(), float(MIZ.r_lower(ymb)), w=0.14, t=0.018, nseg=24)
g.tube('iron', [mb + np.array([-float(MIZ.r_lower(ymb)), 0, 0]), bg + bdir * 0.02], 0.045, nseg=8, lm=False)
g.ball('iron', 0.07, M=T(*(bg - bdir * 0.05)), n=8)
# boom crutch not shipped at sea.  gaff with jaws
gt, gp = plan.GAFF_THROAT, plan.GAFF_PEAK
gdir = unit(gp - gt)
spar(VARN, gt + gdir * 0.25, gp, 0.10, 0.058, n=7, nseg=14, belly=0.025)
g.tube(WHITE, [gp - gdir * 0.4, gp + gdir * 0.005], [0.066, 0.062], nseg=14)
rmz = float(MIZ.r_lower(float(gt[1])))
side = unit(np.cross(gdir, [0, 1, 0]))
for s in (1, -1):
    pts = np.array([gt + gdir * 0.85 + side * s * 0.07, gt + gdir * 0.25 + side * s * (rmz * 0.75), gt - gdir * 0.25 + side * s * (rmz + 0.07), gt - gdir * 0.55 + np.array([0, 0.0, 0]) + side * s * (rmz + 0.06)])
    g.sweep(VARN, rrect(0.10, 0.17, 0.025, 2), catmull(pts, 4), up=(0, 1, 0), smooth=50)
for d_ in (0.5, 0.9, 6.0, 11.6):
    band(gt + gdir * d_, gdir, 0.10 - 0.042 * d_ / 12.2 + 0.025 * math.sin(math.pi * d_ / 12.2), w=0.05, t=0.011, nseg=14)

g.save(os.path.join(HERE, 'build', 'spars.npz'))
