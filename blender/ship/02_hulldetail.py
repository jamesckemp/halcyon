# Stage 02: hull details: channels/chainplates, bulwark stanchions, main rail, wash ports, scuppers, hawse pipes,
# portholes, names, draught marks, head (cheeks, trailboards, scrolls, figurehead), stern carving.
import sys, os, json, numpy as np, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, 'lib'))
import geo, hullform as hf, plan, btext
from geo import *
from hullform import *

g = Geo('hulldetail', seed=21)
sb = Geo('sb', seed=22)
hg = hf.hullgrid(); top = hg.top; NT = hg.top_normals()
LIGHTS = []
FONT = '/System/Library/Fonts/Supplemental/Times New Roman Bold.ttf'
BLK = (0.62, 0.62, 0.62)

def side_map(x, y, h=0.0, side=1):
    """points on the outer shell forward of the sternpost with outward offset h. returns P, N"""
    x = np.asarray(x, float); y = np.asarray(y, float)
    e = 2e-3
    b = hb(x, y)
    dbx = (hb(x + e, y) - hb(x - e, y)) / (2 * e); dby = (hb(x, y + e) - hb(x, y - e)) / (2 * e)
    n = unit(np.stack([-dbx, -dby, np.ones_like(b)], -1))
    P = np.stack([x, y, b], -1) + n * np.asarray(h, float)[..., None]
    m = np.array([1, 1, side])
    return P * m, n * m

# ---- stern band mapper: (s = signed arc from the centreline, v = girth offset above row jref) --------------
JREF = hg.jk + 10
_A = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(top[:, JREF], axis=0), axis=1))])
_dv = np.linalg.norm(np.diff(top, axis=1), axis=2)
_G = np.concatenate([np.zeros((len(top), 1)), np.cumsum(_dv, 1)], 1); _G = _G - _G[:, JREF:JREF + 1]
def stern_map(s, v, h=0.0):
    s = np.atleast_1d(np.asarray(s, float)); v = np.broadcast_to(np.asarray(v, float), s.shape); h = np.broadcast_to(np.asarray(h, float), s.shape)
    P = np.zeros((len(s), 3)); N = np.zeros((len(s), 3))
    nj = top.shape[1]
    for k in range(len(s)):
        fi = np.interp(abs(s[k]), _A, np.arange(len(_A)))
        i0 = int(min(math.floor(fi), len(_A) - 2)); a = fi - i0
        gg = _G[i0] * (1 - a) + _G[i0 + 1] * a
        fj = np.interp(v[k], gg, np.arange(nj))
        j0 = int(min(math.floor(fj), nj - 2)); b = fj - j0
        def bil(F): return (F[i0, j0] * (1 - a) + F[i0 + 1, j0] * a) * (1 - b) + (F[i0, j0 + 1] * (1 - a) + F[i0 + 1, j0 + 1] * a) * b
        p = bil(top); n = unit(bil(NT))
        sg = 1.0 if s[k] >= 0 else -1.0
        P[k] = (p + n * h[k]) * [1, 1, sg]; N[k] = n * [1, 1, sg]
    return P, N

def add_relief(mat, V2, T, depth, mapper, lift=0.008, **kw):
    V3, T3 = btext.relief(V2, T, depth)
    P, _ = mapper(V3[:, 0], V3[:, 1], V3[:, 2] + lift)
    g.add(mat, P, T3, V3[:, :2], smooth=40, **kw)

# ================================================================ names
V2, TX = btext.text2d('HALCYON', FONT, size=0.40, spacing=1.18)
V2 = V2 - [0, 0.5 * (V2[:, 1].min() + V2[:, 1].max())]
def bow_mapper(side):
    def f(u, v, h):
        x = 19.3 + side * u * 1.0            # abaft the anchor and forward of the fore channel, where nothing hangs in front of it
        y = y_dc(x) + 1.075 + v
        return side_map(x, y, h, side)
    return f
add_relief('gold_leaf', V2, TX, 0.012, bow_mapper(1)); add_relief('gold_leaf', V2, TX, 0.012, bow_mapper(-1))
# stern: name and port of registry
V2, TX = btext.text2d('HALCYON', FONT, size=0.36, spacing=1.2); V2 = V2 - [0, V2[:, 1].min()]
add_relief('gold_leaf', V2, TX, 0.014, lambda u, v, h: stern_map(u, v + 0.22, h))
V2, TX = btext.text2d('LONDON', FONT, size=0.22, spacing=1.25); V2 = V2 - [0, V2[:, 1].min()]
add_relief('gold_leaf', V2, TX, 0.011, lambda u, v, h: stern_map(u, v - 0.16, h))

# ================================================================ draught marks (feet, roman numerals)
ROM = {12: 'XII', 13: 'XIII', 14: 'XIV', 15: 'XV', 16: 'XVI', 17: 'XVII', 18: 'XVIII', 19: 'XIX', 20: 'XX', 21: 'XXI', 22: 'XXII'}
FT = 0.3048
for ft, s in ROM.items():
    y0 = YK + ft * FT
    V2, TX = btext.text2d(s, FONT, size=0.215, spacing=1.05)
    V2 = V2 - [0.5 * (V2[:, 0].min() + V2[:, 0].max()), V2[:, 1].min()]
    V2 = V2 * (0.1524 / V2[:, 1].max())
    for side in (1, -1):
        # bow: just abaft the stem rabbet;  stern: just forward of the sternpost
        xb = float(x_stem(y0 + 0.07)) - 0.55
        add_relief('paint_white', V2, TX, 0.004, lambda u, v, h: side_map(xb + side * u, y0 + v, h, side), lift=0.006)
        if y0 < YT - 0.2:
            xs = float(x_post(y0)) + 1.30          # clear of the gudgeon braces (they run to +0.85)
            add_relief('paint_white', V2, TX, 0.004, lambda u, v, h: side_map(xs + side * u, y0 + v, h, side), lift=0.006)

# ================================================================ channels, chainplates, lower deadeyes
def deadeye_tpl():
    t = Geo()
    R = plan.DEADEYE_R; w = 0.052
    prof = [(0.0, -w), (R * 0.72, -w), (R * 0.93, -w * 0.72), (R, -w * 0.3), (R * 0.93, 0), (R, w * 0.3), (R * 0.93, w * 0.72), (R * 0.72, w), (0.0, w)]
    t.lathe('wood_dark', prof, nseg=14, M=Rx(math.pi / 2), smooth=50)
    for a in (90, 210, 330):       # the three lanyard holes
        c = np.array([0.058 * math.cos(math.radians(a)), 0.058 * math.sin(math.radians(a))])
        for sg in (1, -1):
            ang = np.linspace(0, 2 * np.pi, 7)[:-1]
            P3 = np.stack([c[0] + 0.016 * np.cos(ang), c[1] + 0.016 * np.sin(ang), np.full(6, sg * (w + 0.002))], 1)
            t.poly('paint_black', P3 if sg > 0 else P3[::-1], normal=(0, 0, sg), C=(0.3, 0.3, 0.3))
    # iron strap round the deadeye
    ang = np.linspace(0, 2 * np.pi, 17)[:-1]
    t.tube('iron', np.stack([(R * 0.95) * np.cos(ang), (R * 0.95) * np.sin(ang), np.zeros(16)], 1), 0.016, nseg=5, closed=True, lm=False)
    return t
DE = deadeye_tpl()
DE_MATS = []           # collected for both sides
for m in plan.MASTS:
    x0, x1 = plan.channel_extent(m)
    xs = np.linspace(x0, x1, int((x1 - x0) / 0.25) + 2)
    yc = y_top(xs) + 0.065
    P, N = side_map(xs, y_top(xs), 0.0, 1); P[:, 1] = yc
    Nh = N.copy(); Nh[:, 1] = 0; Nh = unit(Nh)
    sec = np.array([[-0.03, -0.035], [plan.CHAN_W - 0.02, -0.035], [plan.CHAN_W, -0.012], [plan.CHAN_W, 0.012], [plan.CHAN_W - 0.02, 0.035], [-0.03, 0.035]])
    sb.sweep('paint_black', sec, P, up=(0, 1, 0), side=Nh, smooth=40)
    # knees under the channel
    for xk in np.linspace(x0 + 0.25, x1 - 0.25, max(3, int((x1 - x0) / 1.2))):
        pk, nk = side_map(xk, float(y_top(xk)) + 0.03, 0.0, 1); nk[1] = 0; nk = unit(nk)
        M = frame(pk, ex=nk, ey=(0, 1, 0))
        sb.prism('paint_black', [[-0.01, 0.0], [-0.01, -0.34], [0.03, -0.34], [plan.CHAN_W - 0.05, -0.05], [plan.CHAN_W - 0.05, 0.0]], 0.05, M=M, bevel=0.006)
    for o in plan.shroud_set(m, 1):
        D, H = o['D'], o['H']
        v = unit(H - D)
        # deadeye disc in the plane spanned by the shroud direction and the fore-aft axis
        ez = unit(np.cross([1, 0, 0], v)); ez = ez if ez[2] > 0 else -ez
        M = frame(D, ey=v, ez=ez)
        DE_MATS.append(M)
        # chainplate: from under the deadeye down to the hull
        a = D - v * (plan.DEADEYE_R + 0.01)
        drop = 1.05
        xl = D[0] - v[0] / v[1] * drop; yl = float(y_top(xl)) - 0.92
        b, nb = side_map(xl, yl, 0.014, 1)
        mid = a + (b - a) * 0.22 + np.array([0, 0, 0.0])
        mid[2] = max(mid[2], a[2] - 0.02)
        pth = np.array([a, mid, a + (b - a) * 0.6 + [0, 0, 0.03], b])
        sb.sweep('iron', rrect(0.016, 0.05, 0.004, 1), pth, up=(1, 0, 0), smooth=40, lm=False)
        sb.ball('iron', 0.028, M=T(*(b + nb * 0.006)), n=6)
        # preventer plate
        b2, nb2 = side_map(xl - v[0] / v[1] * 0.3, yl - 0.3, 0.012, 1)
        sb.sweep('iron', rrect(0.012, 0.045, 0.003, 1), np.array([b, b2]), up=(1, 0, 0), smooth=40, lm=False)
        sb.ball('iron', 0.024, M=T(*(b2 + nb2 * 0.006)), n=6)
sb.place(DE, DE_MATS)

# ================================================================ bulwark interior: stanchions, main rail, wash ports
def inner_pt(x, y):
    P, N = side_map(x, y, -BULW_T, 1); return P, N
xs = np.arange(X_PB + 0.75, X_FO - 0.3, 1.22)
for x in xs:
    y0 = float(y_deck(x, hb(x, y_dc(x)))) - 0.02; y1 = float(y_dc(x)) + H_MAIN - 0.055
    p0, n0 = inner_pt(x, y0); p1, n1 = inner_pt(x, y1)
    ax_ = unit(p1 - p0)
    inb = -np.array([n0[0], 0, n0[2]]); inb = unit(inb)
    M = frame(p0 + inb * 0.05, ey=ax_, ez=np.cross(np.cross(ax_, inb), ax_))
    sb.box('paint_white', (0.10, np.linalg.norm(p1 - p0), 0.10), M=M, base=True, bevel=0.012, skip=('-y', '+y'), lm=False)
    # topgallant bulwark stanchion above the main rail
    y2 = float(y_top(x)) + 0.012                       # housed 12 mm into the rail cap above and 12 mm into the main rail below
    p2, _ = inner_pt(x, y1 + 0.043); p3, _ = inner_pt(x, y2)
    M = frame(p2 + inb * 0.03, ey=unit(p3 - p2), ez=np.cross(np.cross(unit(p3 - p2), inb), unit(p3 - p2)))
    sb.box('paint_white', (0.07, np.linalg.norm(p3 - p2), 0.06), M=M, base=True, bevel=0.008, skip=('-y',), lm=False)
# main rail (pin rail shelf) along the inside
xr = np.linspace(X_PB - 0.2, X_FO + 0.2, 150)
P, N = side_map(xr, y_dc(xr) + H_MAIN - 0.03, -BULW_T, 1)
Nh = N.copy(); Nh[:, 1] = 0; Nh = unit(Nh)
sec = np.array([[0.01, -0.03], [0.01, 0.03], [-0.225, 0.03], [-0.25, 0.012], [-0.25, -0.012], [-0.225, -0.03]])      # CCW in (outboard, up)
sb.sweep('wood_teak', sec, P, up=(0, 1, 0), side=Nh, smooth=40, lm_split=2)
# wash ports: outside flap + inside frame
for x in (12.6, 5.5, -3.6, -10.6):
    yb = float(y_deck(x, 5.2)) + 0.10
    # outside flap, hinged at the top
    c, n = side_map(x, yb + 0.26, 0.0, 1)
    tx = unit(np.cross([0, 1, 0], n)); up_ = np.cross(n, tx)
    M = frame(c + n * 0.012, ex=tx if tx[0] > 0 else -tx, ey=up_ if up_[1] > 0 else -up_)
    sb.box('hull_topsides', (0.92, 0.50, 0.03), M=M, bevel=0.008, skip=('-z',), C=BLK, lm=False)
    for dx in (-0.3, 0.3):
        sb.box('iron', (0.05, 0.16, 0.012), M=M @ T(dx, 0.21, 0.02), lm=False)
    # inside frame with bars
    ci, ni = inner_pt(x, yb + 0.26)
    inb = -unit(np.array([ni[0], 0, ni[2]]))
    Mi = frame(ci + inb * 0.004, ex=(1, 0, 0), ey=(0, 1, 0))
    for (sx, sy, ox, oy) in ((0.98, 0.05, 0, 0.275), (0.98, 0.05, 0, -0.275), (0.05, 0.50, -0.465, 0), (0.05, 0.50, 0.465, 0)):
        sb.box('paint_white', (sx, sy, 0.04), M=Mi @ T(ox, oy, 0), bevel=0.006, lm=False)
    sb.box('paint_black', (0.88, 0.50, 0.01), M=Mi @ T(0, 0, 0.012), lm=False, C=(0.25, 0.25, 0.25))
    for dx in np.linspace(-0.33, 0.33, 4):
        sb.tube('iron', [Mi[:3, 3] + Mi[:3, 0] * dx + Mi[:3, 1] * -0.25 + Mi[:3, 2] * -0.03, Mi[:3, 3] + Mi[:3, 0] * dx + Mi[:3, 1] * 0.25 + Mi[:3, 2] * -0.03], 0.011, nseg=5, lm=False)
# scuppers: lead pipes through the side at deck level, with a faint stain handled in the hull colours
for x in np.arange(-15.5, 20.5, 3.05):
    c, n = side_map(x, float(y_deck(x, 5.2)) - 0.09, 0.0, 1)
    M = align_y(c - n * 0.01, n)
    sb.lathe('iron', [(0.028, 0.0), (0.045, 0.0), (0.05, 0.012), (0.045, 0.022), (0.03, 0.022), (0.028, 0.012)], nseg=10, M=M)
    sb.lathe('paint_black', [(0.03, 0.013), (0.0, 0.013)], nseg=10, M=M, C=(0.1, 0.1, 0.1))
# mooring pipes through the bulwark
for x in (19.3, -15.2):
    c, n = side_map(x, float(y_deck(x, 5.2)) + 0.42, 0.0, 1)
    tx = unit(np.cross([0, 1, 0], n)); up_ = unit(np.cross(n, tx))
    a = np.linspace(0, 2 * np.pi, 21)[:-1]
    for off, nn in ((0.0, n), (-BULW_T, -n)):
        ring = c + n * off + nn * 0.012 + tx * (0.21 * np.cos(a))[:, None] + up_ * (0.13 * np.sin(a))[:, None]
        sb.tube('iron', ring, 0.04, nseg=7, closed=True, lm=False)
        sb.poly('paint_black', (c + n * off + nn * 0.008 + tx * (0.2 * np.cos(a))[:, None] + up_ * (0.12 * np.sin(a))[:, None])[::(1 if off == 0 else -1)], normal=nn, C=(0.08, 0.08, 0.08))

# ================================================================ hawse pipes, portholes
HAWSE = (27.55, float(y_dc(27.55)) + 0.46)
c, n = side_map(HAWSE[0], HAWSE[1], 0.0, 1)
tx = unit(np.cross([0, 1, 0], n)); tx = tx if tx[0] > 0 else -tx; up_ = unit(np.cross(tx, n)); up_ = up_ if up_[1] > 0 else -up_
a = np.linspace(0, 2 * np.pi, 25)[:-1]
ring = c + n * 0.02 + tx * (0.27 * np.cos(a))[:, None] + up_ * (0.19 * np.sin(a))[:, None]
sb.tube('iron', ring, 0.042, nseg=8, closed=True, lm=False, sq=(1.0, 0.6))
disc = c + n * 0.012 + tx * (0.25 * np.cos(a))[:, None] + up_ * (0.17 * np.sin(a))[:, None]
sb.poly('paint_black', disc if np.dot(np.cross(disc[1] - disc[0], disc[2] - disc[0]), n) > 0 else disc[::-1], normal=n, C=(0.06, 0.06, 0.06))
# bolster under the hawse (wooden pad)
def porthole(x, y, tag, R=0.13):
    c, n = side_map(x, y, 0.0, 1)
    M = align_y(c, n)
    sb.lathe('brass', [(R - 0.03, 0.004), (R - 0.03, 0.022), (R - 0.012, 0.03), (R + 0.012, 0.026), (R + 0.022, 0.012), (R + 0.022, 0.0)][::-1], nseg=18, M=M, smooth=50)
    sb.lathe('glow', [(R - 0.028, 0.008), (0.0, 0.008)], nseg=18, M=M)
    for side in (1, -1):
        LIGHTS.append(dict(id='port_%s_%s' % (tag, 'S' if side > 0 else 'P'), type='porthole', pos=(c * [1, 1, side]).round(3).tolist(), dir=(n * [1, 1, side]).round(3).tolist(), radius=R - 0.03, color='warm'))
for k, x in enumerate((-18.9, -20.7, -22.5, -24.3, -26.1)):
    porthole(x, float(y_dc(x)) + 0.40, 'cabin%d' % k)
for k, x in enumerate((22.9, 24.7)):
    porthole(x, float(y_dc(x)) + 0.80, 'focsle%d' % k, R=0.11)

# ================================================================ head: cheeks, trailboards, scrolls
YCS = float(y_cu(28.4))
def x_cut(y): return x_stem(y) + 0.34 + 0.20 * np.maximum(np.asarray(y, float) - YCS, 0) ** 2
def z_head(x, y):
    """half thickness of the hull / knee side surface in the head region"""
    xs_ = x_stem(y)
    f = np.clip((x - (xs_ + 0.34)) / 2.0, 0, 1)
    knee = HS * (1 - 0.50 * smoothstep(f))
    hull = hb(np.minimum(x, xs_), y)
    return np.where(x <= xs_, hull, knee)
def head_pt(xy, h=0.0):
    xy = np.asarray(xy, float)
    z = z_head(xy[:, 0], xy[:, 1])
    return np.stack([xy[:, 0], xy[:, 1], z + h], 1)
TIP = np.array([float(x_cut(4.22)), 4.22])
up_prof = catmull(np.array([[28.55, 3.74], [29.3, 3.78], [30.25, 3.84], [31.3, 4.02], [TIP[0] - 0.30, 4.25]]), 10)
yl = np.linspace(3.22, 4.02, 7)
lo_prof = catmull(np.concatenate([[[28.55, 2.98], [29.3, 3.03], [30.2, 3.12]], np.stack([x_cut(yl) - 0.17 - 0.1 * (4.02 - yl), yl], 1)]), 10)
up_prof = resample(up_prof, 40); lo_prof = resample(lo_prof, 40)
for prof in (up_prof, lo_prof):
    P = head_pt(prof, 0.0)
    sb.sweep('gold_leaf', half := np.concatenate([[[-0.02, -0.035]], np.stack([0.032 * np.sin(np.linspace(0, np.pi, 7)), -0.035 * np.cos(np.linspace(0, np.pi, 7))], 1), [[-0.02, 0.035]]]),
             P, up=(0, 1, 0), side=(0, 0, 1), smooth=60, lm=False, scale=np.linspace(1.15, 0.6, len(P)))
# trailboard panel between the cheeks (black ground)
nw = 6
TB = np.stack([head_pt(lo_prof * (1 - w) + up_prof * w, 0.012) for w in np.linspace(0.06, 0.94, nw)], 1)
sb.grid('hull_topsides', TB, flip=False, smooth=180, C=BLK, lm=False)
def tb_map(u, v, h):
    """u in [0,1] along the board from aft to the tip, v in [-0.5,0.5] across"""
    u = np.clip(np.asarray(u, float), 0, 1); v = np.asarray(v, float)
    fi = u * (len(lo_prof) - 1); i0 = np.minimum(np.floor(fi).astype(int), len(lo_prof) - 2); a = (fi - i0)[:, None]
    lo = lo_prof[i0] * (1 - a) + lo_prof[i0 + 1] * a; up = up_prof[i0] * (1 - a) + up_prof[i0 + 1] * a
    w = (0.5 + v)[:, None]
    return head_pt(lo * (1 - w) + up * w, 0.012 + np.asarray(h, float))

def scroll_tube(geo_, mapper, uv, w0, w1, mat='gold_leaf', relief=0.6):
    """half-round gilded moulding along a mapped 2D polyline; width tapers w0 -> w1"""
    uv = np.asarray(uv, float); n = len(uv)
    mapper0 = mapper
    mapper = lambda u, v, h: (lambda r: r[0] if isinstance(r, tuple) else r)(mapper0(u, v, h))
    wd = np.linspace(w0, w1, n)
    c = mapper(uv[:, 0], uv[:, 1], np.zeros(n))
    e = 1e-3
    tg2 = np.gradient(uv, axis=0); tg2 = unit(tg2); nr2 = np.stack([-tg2[:, 1], tg2[:, 0]], 1)
    cu = mapper(uv[:, 0] + nr2[:, 0] * e, uv[:, 1] + nr2[:, 1] * e, np.zeros(n))
    sd = unit(cu - c)
    ch = mapper(uv[:, 0], uv[:, 1], np.full(n, e)); nm = unit(ch - c)
    a = np.linspace(0, np.pi, 6)
    P = c[:, None, :] + sd[:, None, :] * (np.cos(a)[None, :, None] * wd[:, None, None] / 2) + nm[:, None, :] * (np.sin(a)[None, :, None] * wd[:, None, None] * relief / 2)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
    UV = np.stack(np.broadcast_arrays(s[:, None], a[None, :] * 0.05), -1)
    # grid(flip=False) winds du x dv: test it at the crown of the half-round against the surface normal
    jm = P.shape[1] // 2 - 1; im = n // 2
    inward = np.dot(np.cross(P[im + 1, jm] - P[im, jm], P[im, jm + 1] - P[im, jm]), nm[im]) < 0
    geo_.grid(mat, P, UV, flip=bool(inward), smooth=70, lm=False)

def volute(c, r0, turns, a0, ccw=1, n=40, r1=0.0):
    t = np.linspace(0, 1, n)
    r = r1 + (r0 - r1) * (1 - t) ** 1.15
    a = a0 + ccw * turns * 2 * np.pi * t
    return np.stack([c[0] + r * np.cos(a), c[1] + r * np.sin(a)], 1)

def vine(length, height, nwave, seed=0):
    """running scroll in a strip length x height (centred on v=0): returns list of (polyline, w0, w1)"""
    out = []
    lam = length / nwave
    u = np.linspace(0, length, nwave * 24)
    amp = 0.22 * height
    out.append((np.stack([u, amp * np.sin(2 * np.pi * u / lam)], 1), 0.16 * height, 0.10 * height))
    for k in range(nwave * 2):
        uc = (k + 0.5) * lam / 2
        sgn = 1 if k % 2 == 0 else -1
        # tendril leaves the stem and curls into a volute on the opposite side
        base = np.array([uc - 0.18 * lam, amp * math.sin(2 * math.pi * (uc - 0.18 * lam) / lam)])
        cen = np.array([uc + 0.05 * lam, -sgn * 0.14 * height])
        r0 = 0.27 * height
        vol = volute(cen, r0, 1.35, math.radians(180 if sgn > 0 else 180), ccw=sgn, n=36, r1=0.03 * height)
        stem = np.stack([np.linspace(base[0], vol[0, 0], 8), np.linspace(base[1], vol[0, 1], 8)], 1)
        out.append((np.concatenate([stem[:-1], vol]), 0.11 * height, 0.045 * height))
        # small leaf bud
        lb = np.array([uc + 0.24 * lam, amp * math.sin(2 * math.pi * (uc + 0.24 * lam) / lam)])
        out.append((np.stack([np.linspace(lb[0], lb[0] + 0.10 * lam, 6), lb[1] + sgn * np.linspace(0, 0.30, 6) ** 0.8 * height * 0.9], 1), 0.13 * height, 0.02 * height))
    return out

# trailboard scroll: board length ~ arc of the profile
tb_len = float(np.linalg.norm(np.diff(lo_prof, axis=0), axis=1).sum())
TBH = 0.44
for poly, w0, w1 in vine(tb_len * 0.9, TBH, 5):
    scroll_tube(sb, lambda u, v, h: tb_map(0.05 + u / tb_len, v / TBH * 0.80, h), poly, w0 * (0.55 + 0.45 * (1 - poly[:, 0].mean() / tb_len)), w1 * 0.8)

g.place(sb, [I4, MIRZ])

# ================================================================ stern carving (gilded scrolls flanking the name)
for sgn in (1, -1):
    for poly, w0, w1 in vine(1.9, 0.52, 3):
        scroll_tube(g, lambda u, v, h: stern_map(sgn * (1.55 + u), v + 0.28, h), poly, w0, w1)
# star / sunburst between name and port of registry is omitted: plain rope moulding above the name instead
sarc = np.linspace(-3.9, 3.9, 120)
Pm, Nm = stern_map(sarc, 0.86, 0.0)
g.sweep('gold_leaf', np.concatenate([[[-0.012, -0.02]], np.stack([0.018 * np.sin(np.linspace(0, np.pi, 6)), -0.02 * np.cos(np.linspace(0, np.pi, 6))], 1), [[-0.012, 0.02]]]),
        Pm, up=(0, 1, 0), side=unit(Nm * [1, 0, 1]), caps=(True, True), lm=False)

# ================================================================ figurehead: a gilded halcyon (kingfisher)
def bird_sdf(P):
    pitch = math.radians(32)
    bd = np.array([math.cos(pitch), math.sin(pitch), 0])
    bc = np.array([TIP[0] + 0.10, TIP[1] + 0.02, 0.0])
    Rb = np.stack([bd, [-bd[1], bd[0], 0], [0, 0, 1]], 1)
    d = sd_ellipsoid(P, bc, (0.47, 0.215, 0.20), Rb)
    d = smin(d, sd_ellipsoid(P, bc + bd * 0.14 + np.array([0.06, -0.05, 0]), (0.27, 0.20, 0.185), Rb), 0.08)
    hc = bc + bd * 0.46 + np.array([0.03, 0.075, 0])
    d = smin(d, sd_ellipsoid(P, hc, (0.18, 0.15, 0.14)), 0.07)
    d = smin(d, sd_ellipsoid(P, hc + [-0.12, 0.075, 0], (0.20, 0.075, 0.085)), 0.09)      # crest
    bk0 = hc + np.array([0.12, -0.015, 0]); bk1 = hc + np.array([0.68, -0.115, 0])
    beak = sd_capsule(P, bk0, bk1, 0.060, 0.005)
    q = P - bk0
    beak = smax(beak, np.abs(q[:, 2]) - (0.048 - 0.066 * np.clip(q[:, 0], 0, 0.62)), 0.02)
    d = smin(d, beak, 0.03)
    for sg in (1, -1):
        d = smin(d, np.linalg.norm(P - (hc + [0.075, 0.03, sg * 0.118]), axis=1) - 0.032, 0.01)   # eyes
    # wing arms (the feathers themselves are separate carved shells)
    for sg in (1, -1):
        root, wd, wu, wn = wing_frame(sg)
        d = smin(d, sd_capsule(P, root + wu * 0.05, root + wd * 0.62 + wu * 0.13, 0.062, 0.034), 0.05)
    return d
def bird_frame():
    pitch = math.radians(32)
    bd = np.array([math.cos(pitch), math.sin(pitch), 0])
    bc = np.array([TIP[0] + 0.10, TIP[1] + 0.02, 0.0])
    return bc, bd
def wing_frame(sg):
    bc, bd = bird_frame()
    root = bc + bd * 0.19 + np.array([0, 0.07, sg * 0.165])
    wd = unit(np.array([-0.95, -0.17, sg * 0.10]))
    wu = unit(np.cross(np.cross(wd, [0, 1, 0]), wd)); wn = unit(np.cross(wd, wu) * 1.0)
    if wn[2] * sg < 0: wn = -wn
    return root, wd, wu, wn
def feather(base, dr, perp, out, l, w, droop=0.0, ns=7, nc=7):
    sv = np.linspace(0, 1, ns)
    wid = w * np.sin(np.pi * np.clip(sv, 0.02, 0.985) ** 0.72) ** 0.5; wid[0] = w * 0.35
    q = np.linspace(-1, 1, nc)
    hq = 0.012 * np.sqrt(np.maximum(1 - q * q, 0)) + 0.007 * np.exp(-(q / 0.16) ** 2)
    loop_q = np.concatenate([q, [1.0, -1.0, -1.0]]); loop_h = np.concatenate([hq, [-0.004, -0.004, hq[0]]])
    P = (base + dr * (l * sv)[:, None] - perp * (droop * l * sv ** 2)[:, None])[:, None, :] \
        + perp[None, None, :] * (wid[:, None] * loop_q[None, :])[..., None] \
        + out[None, None, :] * (loop_h[None, :] * (0.55 + 0.45 * np.sin(np.pi * sv))[:, None] - 0.03 * sv[:, None] ** 1.5)[..., None]
    nrm = np.cross(P[1, 3] - P[0, 3], P[0, 4] - P[0, 3])
    g.grid('gold_leaf', P, flip=bool(np.dot(nrm, out) < 0), smooth=55, lm=False)
    g.poly('gold_leaf', P[0, :-1], normal=-dr, lm=False); g.poly('gold_leaf', P[-1, :-1], normal=dr, lm=False)      # quill and tip closed
def bird_feathers():
    for sg in (1, -1):
        root, wd, wu, wn = wing_frame(sg)
        def F(a_, b_, th, l, w, k, droop=0.0):
            th = math.radians(th)
            dr = wd * math.cos(th) + wu * math.sin(th); perp = -wd * math.sin(th) + wu * math.cos(th)
            feather(root + wd * a_ + wu * b_ + wn * (0.016 * k + 0.004), dr, perp, wn, l, w, droop)
        for i in range(7): F(0.50 + 0.028 * i, 0.03 - 0.022 * i, 5 - 5.5 * i, 0.74 - 0.045 * i, 0.058, 0, 0.05)       # primaries
        for i in range(7): F(0.05 + 0.072 * i, -0.02, -33 + 2.0 * i, 0.37 + 0.01 * i, 0.062, 1, 0.04)                # secondaries
        for i in range(8): F(0.01 + 0.068 * i, 0.035, -19, 0.225, 0.052, 2)                                           # greater coverts
        for i in range(8): F(-0.02 + 0.066 * i, 0.075 + 0.004 * i, -21, 0.20, 0.048, 3)
        for i in range(7): F(-0.03 + 0.07 * i, 0.105 + 0.008 * i, -17, 0.17, 0.044, 4)
    # tail: five long feathers laid back over the knee
    bc, bd = bird_frame()
    td = unit(np.array([-1.0, -0.33, 0])); tup = np.array([-td[1], td[0], 0.0])
    tb = bc - bd * 0.36 + tup * 0.02
    for i, ang in enumerate((-22, -11, 0, 11, 22)):
        a = math.radians(ang)
        dr = unit(td * math.cos(a) + np.array([0, 0, 1.0]) * math.sin(a)); perp = unit(np.cross(tup, dr))
        feather(tb + tup * (0.012 * (2 - abs(i - 2))), dr, perp, tup, 0.62 - 0.05 * abs(i - 2), 0.06, 0.0)
bird_feathers()
lo = np.array([TIP[0] - 1.75, TIP[1] - 0.75, -0.75]); hi = np.array([TIP[0] + 1.15, TIP[1] + 0.62, 0.75])
Vb, Qb = surface_nets(bird_sdf, lo, hi, 0.0165)
# keep clear of the bowsprit: nothing above its underside
g.add('gold_leaf', Vb, Qb, np.stack([Vb[:, 0] + Vb[:, 2], Vb[:, 1]], 1), smooth=75)
print('figurehead tris', len(Qb) * 2)
# billet scroll at the knee tip under the bird
for sg in (1, -1):
    vol = volute((TIP[0] - 0.42, TIP[1] - 0.20), 0.20, 1.6, math.radians(60), ccw=1, n=40, r1=0.02)
    P = np.stack([vol[:, 0], vol[:, 1], sg * (z_head(vol[:, 0], vol[:, 1]) + 0.012)], 1)
    g.tube('gold_leaf', P, np.linspace(0.035, 0.014, len(P)), nseg=6, lm=False, sq=(1.0, 0.6))

g.save(os.path.join(HERE, 'build', 'hulldetail.npz'))
json.dump(LIGHTS, open(os.path.join(HERE, 'build', 'lights_hull.json'), 'w'))
