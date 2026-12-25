# Stage 01: hull shell, backbone (keel/stem/sternpost), rudder, bulwarks, rails, mouldings.
import sys, os, numpy as np, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, 'lib'))
import geo, hullform as hf
from geo import *
from hullform import *

g = Geo('hull', seed=11)
hg = hf.hullgrid()
top, bot = hg.top, hg.bot

# ---------------------------------------------------------------- outer shell
def shell_side(sign):
    mir = np.array([1, 1, sign])
    # copper
    P = bot * mir
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(bot[:, -1], axis=0), axis=1))])
    d = np.linalg.norm(np.diff(bot, axis=1), axis=2)[:, ::-1]
    girth = np.concatenate([np.zeros((len(d), 1)), np.cumsum(d, 1)], 1)[:, ::-1]
    UV = np.stack(np.broadcast_arrays(arc[:, None], girth), -1).copy()
    x, y = bot[..., 0], bot[..., 1]
    n1 = vnoise(arc[:, None] / 7.0 + 3 * sign, girth / 2.5, 5, 3)
    n2 = vnoise(arc[:, None] / 1.7, girth / 0.6, 9, 2)
    near = np.exp(-girth / 0.9)                                  # wind-and-water strake
    bowwash = np.exp(-np.maximum(27.5 - x, 0) / 5.0) * np.exp(-girth / 3.0)
    val = 0.80 + 0.10 * (n1 - 0.5) + 0.04 * (n2 - 0.5) + 0.07 * bowwash - 0.06 * (girth / 9.0)
    green = np.clip(0.75 * near * (0.45 + 0.9 * n1) + 0.25 * (n1 - 0.55), 0, 1)
    C = np.stack([val * (1 - 0.30 * green), val * (1 - 0.06 * green), val * (1 - 0.16 * green)], -1)
    # weed along the waterline: a ragged dark green-brown band from about 0.1 m below to 0.2 m above it
    n3 = vnoise(arc[:, None] / 0.9 + 11 * sign, y / 0.9, 13, 3); top_ = 0.12 + 0.16 * n3
    weed = np.clip((top_ - y) / 0.10, 0, 1) * np.clip((y + 0.42) / 0.30, 0, 1) * (0.55 + 0.45 * n2)
    C = C * (1 - weed[..., None] * np.array([0.72, 0.52, 0.55]))
    g.grid('hull_copper', P, UV, flip=(sign < 0), smooth=180, C=np.clip(C, 0, 1).reshape(-1, 3), lm_split=3, uv_rand=False)
    # topsides
    P = top * mir
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(top[:, -1], axis=0), axis=1))])
    d = np.linalg.norm(np.diff(top, axis=1), axis=2)[:, ::-1]
    girth = np.concatenate([np.zeros((len(d), 1)), np.cumsum(d, 1)], 1)[:, ::-1]
    UV = np.stack(np.broadcast_arrays(arc[:, None], girth), -1).copy()
    x, y = top[..., 0], top[..., 1]
    h = y - y_cu(np.maximum(x, XQ))                               # height above copper line
    n1 = vnoise(arc[:, None] / 5.0 + 7 * sign, girth / 1.2, 21, 3)
    salt = np.exp(-np.maximum(h, 0) / 0.55) * (0.55 + 0.9 * n1) + 0.35 * np.exp(-np.maximum(29 - x, 0) / 6.0) * n1
    val = 0.62 + 0.30 * np.clip(salt, 0, 1) + 0.10 * (n1 - 0.5)
    C = np.repeat(np.clip(val, 0, 1)[..., None], 3, -1)
    g.grid('hull_topsides', P, UV, flip=(sign < 0), smooth=180, C=C.reshape(-1, 3), lm_split=3, uv_rand=False)
shell_side(1); shell_side(-1)

# ---------------------------------------------------------------- backbone: keel, stem, sternpost
YCS = float(y_cu(28.4))          # copper line on the stem
def x_cut(y):
    y = np.asarray(y, float)
    return x_stem(y) + 0.34 + 0.20 * np.maximum(y - YCS, 0) ** 2
KNEE_TIP = np.array([float(x_cut(4.22)), 4.22])
def backbone():
    # rabbet polyline: keel then stem up to the copper line
    xk = np.linspace(float(x_post(YR)), float(x_stem(YR)), 60)
    ys = np.concatenate([YR + (YCS - YR) * np.linspace(0, 1, 70)[1:] ** 1.6])
    rab = np.concatenate([np.stack([xk, np.full_like(xk, YR)], 1), np.stack([x_stem(ys), ys], 1)])
    tg = geo.path_tangents(np.concatenate([rab, np.zeros((len(rab), 1))], 1))[:, :2]
    nrm = np.stack([tg[:, 1], -tg[:, 0]], 1)
    dist = 0.34 + 0.11 * (1 - smoothstep((rab[:, 1] - YR) / 1.6)) * 1.0
    dist = np.where(rab[:, 1] <= YR + 1e-9, 0.45, 0.34 + 0.11 * (1 - smoothstep((rab[:, 1] - YR) / 1.2)))
    outer = rab + nrm * dist[:, None]
    outer[0] = [float(x_post(YR)) - 0.44, YK]
    inner = (rab - nrm * 0.22)[::-1]
    yp = np.linspace(YR + 0.22, YT + 0.10, 14)
    post_in = np.stack([x_post(yp) + 0.22, yp], 1)
    post_out = np.stack([x_post(yp[::-1]) - 0.44, yp[::-1]], 1)
    post_out = np.concatenate([post_out, [[float(x_post(YR)) - 0.44, YR - 0.2]]])
    lower = np.concatenate([outer, inner[:-1], post_in, post_out])
    t = Geo(); t.prism('hull_copper', lower, 2 * HS, bevel=0.02, smooth=40)
    def copper_uv(geo_):
        for p in geo_.parts['hull_copper']:
            V = p['V']; side = np.abs(V[:, 2]) > HS - 0.03
            uv = np.where(side[:, None], np.stack([V[:, 0], -V[:, 1]], 1), np.stack([V[:, 0] + V[:, 1], V[:, 2]], 1))
            p['UV'] = (uv / np.array(TILE['hull_copper'])).astype(np.float32)
            n = vnoise(V[:, 0] / 3.0, V[:, 1] / 1.2, 5, 2); c = 0.78 + 0.14 * (n - 0.5)
            p['C'] = np.stack([c, c, c], 1).astype(np.float32)
    copper_uv(t); g.merge(t)
    # upper stem + knee of the head
    yu = np.linspace(YCS, 4.22, 40)
    cut = np.stack([x_cut(yu), yu], 1)
    stem_face_top = np.array([float(x_stem(float(y_top(30.5)))) + 0.34, float(y_top(30.5)) + 0.02])
    topedge = np.array([[float(x_cut(4.22)) - 0.25, 4.36], [float(x_stem(3.95)) + 0.95, 4.02], [float(x_stem(3.9)) + 0.36, 3.90], stem_face_top])
    yi = np.linspace(stem_face_top[1], YCS, 30)
    inn = np.stack([x_stem(yi) - 0.22, yi], 1)
    upper = np.concatenate([cut, topedge, inn])
    t = Geo(); t.prism('hull_topsides', upper, 2 * HS, bevel=0.02, smooth=40)
    def taper(V):
        f = np.clip((V[:, 0] - (x_stem(V[:, 1]) + 0.34)) / 2.0, 0, 1)
        V[:, 2] *= 1 - 0.50 * smoothstep(f); return V
    deform(t, taper)
    for p in t.parts['hull_topsides']: p['C'][:] = 0.62
    g.merge(t)
backbone()

# ---------------------------------------------------------------- rudder
def rudder():
    yb = np.linspace(YK + 0.07, YT - 0.05, 30)
    fwd = np.stack([x_post(yb) - 0.44 - 0.035, yb], 1)
    w = 1.32 + 0.06 * smoothstep((yb - YK) / 2.5) - 0.98 * smoothstep((yb + 2.6) / 2.9)
    aft = np.stack([fwd[:, 0] - w, yb], 1)
    outline = np.concatenate([aft, fwd[::-1]])          # aft edge going up, forward edge going down -> clockwise; prism fixes
    t = Geo(); t.prism('hull_copper', outline, 0.34, bevel=0.03, smooth=40)
    def thin(V):
        xf0 = x_post(V[:, 1]) - 0.48
        f = np.clip((xf0 - V[:, 0]) / 1.3, 0, 1)
        V[:, 2] *= 1 - 0.68 * f; return V
    deform(t, thin)
    for p in t.parts['hull_copper']:
        V = p['V']; p['UV'] = (np.stack([V[:, 0], -V[:, 1]], 1) / np.array(TILE['hull_copper'])).astype(np.float32)
        n = vnoise(V[:, 0] / 2.0, V[:, 1] / 1.2, 15, 2); c = 0.80 + 0.14 * (n - 0.5)
        p['C'] = np.stack([c * 0.97, c, c * 0.98], 1).astype(np.float32)
    g.merge(t)
    # internal diaphragm 0.3 m forward of the sternpost rabbet: backs the hairline seam where the hood ends land on the post at the tuck
    xd_ = XQ + 0.30; yd_ = np.linspace(-1.2, YT + 0.5, 28); zd_ = np.maximum(hb(xd_, yd_) - 0.012, 0.02)
    Pd = np.stack([np.stack([np.full_like(yd_, xd_), yd_, -zd_], 1), np.stack([np.full_like(yd_, xd_), yd_, zd_], 1)], 1)
    g.grid('paint_black', Pd, flip=True, smooth=180, lm=False, C=(0.15, 0.15, 0.15))
    # rudder stock up into the trunk
    g.tube('hull_copper', [[XQ - 0.50, -0.3, 0], [XQ - 0.50, YT + 0.75, 0]], 0.16, nseg=14, C=(0.7, 0.7, 0.7))
    # pintle / gudgeon braces
    for yb_ in (-4.75, -3.6, -2.45, -1.3, -0.15):
        xp = float(x_post(yb_))
        for sgn in (1, -1):
            # on the rudder
            wloc = float(np.interp(yb_, yb, w))
            L = min(0.75, wloc - 0.12)
            xs = np.linspace(xp - 0.50, xp - 0.50 - L, 6)
            zz = 0.17 * (1 - 0.68 * np.clip((xp - 0.48 - xs) / 1.3, 0, 1)) + 0.012
            path = np.stack([xs, np.full_like(xs, yb_), sgn * zz], 1)
            g.sweep('brass', rrect(0.024, 0.085, 0.006, 2), path, up=(0, 1, 0), side=(0, 0, sgn), C=(0.55, 0.5, 0.42), lm=False)
            # on the sternpost and deadwood
            xs = np.linspace(xp - 0.42, xp + 0.85, 8)
            zz = np.maximum(hb(np.maximum(xs, xp), np.full_like(xs, yb_)), HS) + 0.012
            path = np.stack([xs, np.full_like(xs, yb_), sgn * zz], 1)
            g.sweep('brass', rrect(0.024, 0.085, 0.006, 2), path, up=(0, 1, 0), side=(0, 0, sgn), C=(0.55, 0.5, 0.42), lm=False)
        g.tube('brass', [[xp - 0.46, yb_ - 0.09, 0], [xp - 0.46, yb_ + 0.09, 0]], 0.05, nseg=10, C=(0.55, 0.5, 0.42), lm=False)
rudder()

# ---------------------------------------------------------------- bulwarks (inner face), rails, mouldings
N_top = hg.top_normals()
def frame_point_at_y(i, yq):
    yy = top[i, :, 1]
    jj = np.interp(yq, yy, np.arange(top.shape[1]))
    j0 = int(np.clip(math.floor(jj), 0, top.shape[1] - 2)); f = jj - j0
    return top[i, j0] * (1 - f) + top[i, j0 + 1] * f, unit(N_top[i, j0] * (1 - f) + N_top[i, j0 + 1] * f)

def hnorm(n):
    n = np.array(n, float); n[..., 1] = 0; return unit(n)

sb = Geo('sb', seed=5)       # starboard-side parts, mirrored to port afterwards
nfr = len(top)
# per-frame data: top point, deck-edge point, outward horizontal normal
TOPP = top[:, -1]; TOPN = hnorm(N_top[:, -1])
xfr = TOPP[:, 0]
def inner_bulwark():
    # main deck portion only (between poop break and forecastle break)
    # the frames rake forward going up, so the lining runs on ~0.9 m under the forecastle to reach the bulkhead at deck level
    ii = [i for i in range(nfr) if X_PB - 0.25 <= xfr[i] <= X_FO + 0.9 and i >= hg.nf_fan]
    nb = 7
    P = np.zeros((len(ii), nb, 3))
    for a, i in enumerate(ii):
        x = xfr[i]
        ytop = top[i, -1, 1]
        zs = top[i, -1, 2]
        ylo = float(y_deck(x, zs)) - 0.06
        for k in range(nb):
            yq = ylo + (ytop - ylo) * k / (nb - 1)
            p, n = frame_point_at_y(i, yq)
            P[a, k] = p - hnorm(n) * BULW_T
    sb.grid('paint_white', P, flip=True, smooth=180)
    return ii
ii_main = inner_bulwark()

# --- rail cap (topgallant rail) from the poop hance to the stem; teak, rounded
def rail_path(i0, i1, inset, dy):
    pts = TOPP[i0:i1 + 1] - TOPN[i0:i1 + 1] * inset + np.array([0, dy, 0])
    return pts, TOPN[i0:i1 + 1]
i_pb = int(np.argmin(np.abs(xfr[hg.nf_fan:] - (X_PB - 1.6)))) + hg.nf_fan
sec_cap = rrect(0.25, 0.075, 0.03, 3)
pts, nr = rail_path(i_pb, nfr - 1, BULW_T / 2 - 0.01, 0.0375)
sb.sweep('wood_teak', sec_cap, pts, up=(0, 1, 0), side=nr, lm_split=2, caps=(True, True))
# the two rails are joined over the stemhead by a teak breast piece (centreline part: not mirrored)
_e = pts[-1]
g.box('wood_teak', (0.30, 0.075, 2 * float(_e[2]) + 0.10), M=T(float(_e[0]) - 0.05, float(_e[1]) - 0.0375, 0), base=True, bevel=0.02, lm=True)
# poop: capping on the low toe bulwark, round the stern (centreline to hance)
pts, nr = rail_path(0, i_pb, BULW_T / 2 - 0.01, 0.03)
sb.sweep('wood_teak', rrect(0.22, 0.06, 0.025, 3), pts, up=(0, 1, 0), side=nr, caps=(False, False))
# inner face of the toe bulwark along the poop
i_brk = int(np.argmin(np.abs(xfr[hg.nf_fan:] - (X_PB + 0.04)))) + hg.nf_fan      # lining runs right up to the poop break
# (it follows the shell at a constant inboard offset, so it can never come out through the raked counter)
P = np.zeros((i_brk + 1, 4, 3))
for _i in range(i_brk + 1):
    for _k in range(4):
        _p, _n = frame_point_at_y(_i, float(TOPP[_i, 1]) - 0.34 * _k / 3.0)
        P[_i, _k] = _p - hnorm(_n) * BULW_T
assert all(np.all(np.diff(top[_i, :, 1]) > 0) for _i in range(i_brk + 1)), 'frame columns must rise monotonically'
sb.grid('paint_white', P, flip=False, smooth=180)
# filling timbers where the poop / forecastle bulkheads land on the bulwark
for xb, ytop_fn, dx in ((X_PB, y_poop, 0.035), (X_FO, y_fo, -0.035)):
    i = int(np.argmin(np.abs(xfr[hg.nf_fan:] - xb))) + hg.nf_fan
    zs = float(top[i, -1, 2]); xc_ = xb + dx
    y0 = float(y_deck(xb, zs)) - 0.03; y1 = min(float(ytop_fn(xb, zs)) + 0.02, float(top[i, -1, 1]) - 0.005)
    # the timber follows the flare: its outboard face lies between the lining (~0.14 inboard of the shell) and the shell,
    # so it can never come out through the planking; inboard face plumb, 70 mm inside the lining
    yy_ = np.linspace(y0, y1, 7); zo_ = hb(xc_, yy_) - 0.08; zi_ = float((hb(xc_, yy_) - 0.14).min()) - 0.07
    outl = np.concatenate([np.stack([zo_, yy_], 1), [[zi_, y1], [zi_, y0]]])
    sb.prism('paint_white', outl, 0.16, M=T(xc_, 0, 0) @ Ry(-math.pi / 2), bevel=0.012, lm=True)

# --- outside mouldings
def moulding(mat, sec, dist=None, yoff=None, i0=0, i1=None, C=None, proud=0.0, lm=False, scale=None):
    if yoff is not None: pts, nr = hg.curve_below_top(0, y_abs=lambda x: float(y_dc(x)) + yoff)
    else: pts, nr = hg.curve_below_top(dist)
    i1 = nfr - 1 if i1 is None else i1
    kw = {} if C is None else dict(C=C)
    if scale is not None: kw['scale'] = scale[i0:i1 + 1]
    sb.sweep(mat, sec, pts[i0:i1 + 1] + nr[i0:i1 + 1] * proud, up=(0, 1, 0), side=nr[i0:i1 + 1], caps=(False, True), lm=lm, **kw)
def half_round(w, d, n=5):
    th = np.linspace(0, np.pi, n + 2)
    arc = np.stack([d * np.sin(th), -w / 2 * np.cos(th)], 1)
    return np.concatenate([[[-0.012, -w / 2]], arc, [[-0.012, w / 2]]])
BLK = (0.62, 0.62, 0.62)
# rail moulding right under the cap (black)
moulding('hull_topsides', half_round(0.07, 0.03), dist=0.06, C=BLK)
# gilded cove line
moulding('gold_leaf', half_round(0.038, 0.014, 3), yoff=0.80)
# planksheer moulding at deck level, running aft into the knuckle beading of the counter
pts, nr = hg.curve_below_top(0, y_abs=lambda x: float(y_dc(x)) - 0.10)
kf = hg.nf_fan
pts[:kf] = top[:kf, hg.jk]; nr[:kf] = hnorm(N_top[:kf, hg.jk])
for a in range(8):                                   # blend the first body frames onto the knuckle row
    f = a / 8.0; pts[kf + a] = top[kf + a, hg.jk] * (1 - f) + pts[kf + a] * f
nr = hnorm(nr)
sb.sweep('gold_leaf', half_round(0.055, 0.024, 4), pts[:kf + 4] - nr[:kf + 4] * 0.004, up=(0, 1, 0), side=nr[:kf + 4], caps=(False, True), lm=False)
sb.sweep('hull_topsides', half_round(0.09, 0.032), pts[kf + 3:] - nr[kf + 3:] * 0.004, up=(0, 1, 0), side=nr[kf + 3:], caps=(True, True), lm=False, C=BLK)

g.place(sb, [I4, MIRZ])
g.save(os.path.join(HERE, 'build', 'hull.npz'))
