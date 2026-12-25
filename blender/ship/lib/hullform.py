# Hull form of the composite clipper "Halcyon" (c.1869).  All functions vectorised numpy.
# Frame: x forward, y up (0 = design waterline), z starboard.
import numpy as np, math
from geo import Spline, smoothstep, unit

YR = -4.95      # rabbet line (bottom of planking at the keel)
YK = -5.40      # underside of keel -> draught 5.40
HS = 0.18       # half siding of keel / stem / sternpost at the rabbet
BMAX = 5.30     # half beam (moulded) -> beam 10.6
XQ = -27.60     # sternpost (rabbet) at the tuck
YT = 0.75       # tuck: top of sternpost, start of counter
XF0 = 28.20
X_FO = 21.2     # forecastle break (aft edge of topgallant forecastle)
X_PB = -17.0    # poop break (forward edge of poop)
H_MAIN = 1.05   # main rail above deck centreline sheer
H_TG = 1.42     # topgallant rail top above deck centreline sheer (also forecastle deck)
H_SHELL = 1.35  # top of the shell plating / bulwark (underside of topgallant rail)
H_POOP = 1.05   # poop deck above main deck sheer line
CAMBER = 0.18
BULW_T = 0.13   # bulwark thickness

def y_dc(x):
    """main deck sheer at the centreline (continues under forecastle and poop)."""
    x = np.asarray(x, float)
    return np.where(x > -3, 1.95 + 1.45 * ((x + 3) / 34.0) ** 2, 1.95 + 0.85 * ((x + 3) / 28.0) ** 2)
def camber(z): return CAMBER * (np.asarray(z, float) / BMAX) ** 2
def y_deck(x, z=0.0): return y_dc(x) - camber(z)
def y_fo(x, z=0.0): return y_dc(x) + H_TG - 0.8 * camber(z)
def y_poop(x, z=0.0): return y_dc(x) + H_POOP - 0.8 * camber(z)
def y_top(x):
    """top edge of the outer shell (bulwark). Drops to a low toe-bulwark along the poop."""
    x = np.asarray(x, float)
    k = smoothstep((x - (X_PB - 1.3)) / 1.5)
    return y_dc(x) + (H_POOP + 0.14) + (H_SHELL - H_POOP - 0.14) * k
def y_cu(x):
    """upper edge of the metal sheathing (rises towards the ends)."""
    x = np.asarray(x, float)
    return 0.40 + 0.35 * ((x + 2.0) / 25.6) ** 2
def x_stem(y):
    """stem rabbet (fore end of the planking) as a function of height: rounded forefoot, hollow clipper rake."""
    y = np.asarray(y, float)
    p = np.maximum(y + 2.0, 0.0)
    return XF0 + 0.0045 * p ** 3 + 0.022 * p ** 2 - 3.5 * np.exp(-(y - YR) / 0.72)
def x_post(y):
    """sternpost rabbet below the tuck (slight rake)."""
    return XQ + 0.035 * (YT - np.asarray(y, float))

def _smin(a, b, p):
    a = np.maximum(a, 1e-6); b = np.maximum(b, 1e-6)
    return (a ** -p + b ** -p) ** (-1.0 / p)

DEADRISE = math.radians(14.0)
_MSCALE = None
def midship(y):
    """half-breadth of the midship section."""
    global _MSCALE
    y = np.asarray(y, float)
    zf = HS + np.maximum(y - YR, 0) / math.tan(DEADRISE)
    zs = BMAX - 0.024 * np.maximum(y - 0.5, 0) ** 2 - 0.004 * np.maximum(0.5 - y, 0) ** 2
    m = _smin(zf, zs, 3.4)
    if _MSCALE is None:
        _MSCALE = 1.0
        yy = np.linspace(-1, 2, 301)
        _MSCALE = (BMAX - HS) / (midship(yy).max() - HS)
    return HS + (m - HS) * _MSCALE

_YK = np.array([-4.95, -3.5, -2.0, -0.5, 1.0, 2.5, 4.0, 5.5])
_Le = Spline(_YK, [30, 28.5, 26.8, 25.2, 23.5, 22.0, 20.5, 19.5])
_ce = Spline(_YK, [2.3, 1.9, 1.62, 1.42, 1.26, 1.12, 1.02, 0.97])
_ae = Spline(_YK, [2.4, 2.4, 2.35, 2.3, 2.2, 2.1, 2.0, 2.0])
_Lr = Spline(_YK, [33, 31.5, 29.5, 27.5, 23.0, 17.5, 16.0, 16.0])
_cr = Spline(_YK, [2.5, 2.0, 1.55, 1.28, 1.15, 1.2, 1.2, 1.2])
_ar = Spline(_YK, [2.4, 2.4, 2.3, 2.3, 2.3, 2.5, 2.5, 2.5])

def _F(t, a, c):
    t = np.clip(t, 0.0, 1.0)
    return np.power(np.maximum(1.0 - np.power(1.0 - t, a), 0.0), c)

COUNTER_FLOOR = math.radians(21.0)
def stern_section(y):
    """half-breadth of the section at the sternpost station (the fashion frame of the counter)."""
    y = np.asarray(y, float)
    w = 0.42
    s = (y - YT - 0.30) / w
    sp = np.where(s > 30, s, np.log1p(np.exp(np.minimum(s, 30)))) * w
    # the counter floor springs from the post only at the tuck: below it the run closes on the rabbet (z = HS)
    g = np.clip((y - (YT - 0.05)) / 0.45, 0.0, 1.0); g = g * g * (3 - 2 * g)
    zf = HS + g * sp / math.tan(COUNTER_FLOOR)
    zs = 4.02 - 0.03 * np.maximum(y - 2.6, 0) ** 2
    return _smin(zf, zs, 3.5)

def x_end(y):
    y = np.asarray(y, float)
    return np.where(y < YT, x_post(y), XQ)

def hb(x, y):
    """half-breadth of the moulded hull surface, valid for XQ <= x <= x_stem(y)."""
    x = np.asarray(x, float); y = np.asarray(y, float)
    yc = np.clip(y, YR, 6.5)
    M = midship(yc)
    E = _F((x_stem(yc) - x) / _Le(yc), _ae(yc), _ce(yc))
    R = _F((x - x_end(yc)) / _Lr(yc), _ar(yc), _cr(yc))
    Sq = stern_section(yc)
    return HS + (M - HS) * E * R + (Sq - HS) * (1.0 - R) * E

# ---- centreline profile of the counter / round stern ---------------------------------
XK, YKN = -30.30, 2.52      # knuckle on the centreline
XTAFF = -30.98
def stern_profile(tau, tau_k):
    """point (x, y) on the centreline profile from the tuck (tau=0) via the knuckle (tau_k) to the taffrail (1)."""
    tau = np.asarray(tau, float)
    ytt = float(y_top(XTAFF))
    T0 = np.array([XQ, YT]); K = np.array([XK, YKN]); TT = np.array([XTAFF, ytt])
    ctrl = np.array([XQ - 1.55, YT + 0.62])           # gentle hollow of the counter
    u = np.clip(tau / tau_k, 0, 1)
    lo = ((1 - u) ** 2)[..., None] * T0 + (2 * u * (1 - u))[..., None] * ctrl + (u ** 2)[..., None] * K
    v = np.clip((tau - tau_k) / (1 - tau_k), 0, 1)
    ctrl2 = K + (TT - K) * 0.5 + np.array([-0.05, 0.0])
    hi = ((1 - v) ** 2)[..., None] * K + (2 * v * (1 - v))[..., None] * ctrl2 + (v ** 2)[..., None] * TT
    return np.where((tau <= tau_k)[..., None], lo, hi)


class HullGrid:
    """structured grid of the starboard outer shell: P[i (stern -> bow), j (rabbet -> top)]."""
    def __init__(self, nf_fore=120, nf_mid=40, nf_aft=96, nf_fan=40, n_bot=46, n_top=46):
        XA1, XB1 = 6.0, -8.0
        self.XA1, self.XB1 = XA1, XB1
        # row parameters
        sig = np.linspace(0, 1, n_bot + 1) ** 1.35             # rabbet -> copper line
        ytopq = float(y_top(XQ))
        self.tau_k = (2.50 - YT) / (ytopq - YT)                # knuckle row fraction (matches section at XQ)
        base = np.linspace(0, 1, n_top + 1)
        # cluster rows at the knuckle
        tk = self.tau_k
        tau = base + 0.0
        jk = int(round(tk * n_top))
        tau[:jk + 1] = tk * (1 - (1 - np.linspace(0, 1, jk + 1)) ** 1.25)
        tau[jk:] = tk + (1 - tk) * (np.linspace(0, 1, n_top - jk + 1) ** 1.25)
        self.sig, self.tau, self.jk = sig, tau, jk
        self.n_bot, self.n_top = n_bot, n_top
        self.j_cu = n_bot                                         # row index of the copper line
        # frame parameters (aft body s: 1 -> 0 from sternpost to XB1)
        s_aft = 1 - (np.linspace(0, 1, nf_aft + 1)) ** 1.0
        s_aft = 1 - np.linspace(0, 1, nf_aft + 1) ** 1.15        # finer near the post
        x_mid = np.linspace(XB1, XA1, nf_mid + 1)[1:-1]
        s_fore = 1 - (1 - np.linspace(0, 1, nf_fore + 1)) ** 1.25  # finer near the stem
        frames = []
        for s in s_aft: frames.append(('aft', s))
        for x in x_mid: frames.append(('mid', x))
        for s in s_fore: frames.append(('fore', s))
        rows_y = []; rows_x = []
        for kind, p in frames:
            if kind == 'mid':
                x = np.full(n_bot + n_top + 1, p)
                yb = YR + (y_cu(p) - YR) * sig; yt = y_cu(p) + (y_top(p) - y_cu(p)) * tau
                y = np.concatenate([yb, yt[1:]])
            else:
                y = np.concatenate([YR + (0.6 - YR) * sig, 0.6 + 3.0 * tau[1:]])
                x = np.zeros_like(y)
                for it in range(8):
                    if kind == 'fore': x = XA1 + (x_stem(y) - XA1) * p
                    else: x = XB1 + (x_end(y) - XB1) * p
                    yb = YR + (y_cu(x[:n_bot + 1]) - YR) * sig
                    yt = y_cu(x[n_bot:]) + (y_top(x[n_bot:]) - y_cu(x[n_bot:])) * tau
                    y = np.concatenate([yb, yt[1:]])
            rows_x.append(x); rows_y.append(y)
        X = np.array(rows_x); Y = np.array(rows_y)
        Z = hb(X, Y)
        body = np.stack([X, Y, Z], -1)                           # (nframes, nrows, 3), i from stern
        # --- cant-frame fan of the counter (rows >= j_cu only) --------------------
        S = body[0, n_bot:]; Sprev = body[1, n_bot:]
        d = unit(S - Sprev)
        Cxy = stern_profile(tau, self.tau_k)
        C = np.concatenate([Cxy, np.zeros((len(tau), 1))], 1)
        ax = np.abs(C[:, 0] - S[:, 0]); bz = S[:, 2]
        m0 = d * (1.62 * ax)[:, None]
        m1 = np.zeros_like(S); m1[:, 2] = -1.75 * bz
        t = (np.linspace(0, 1, nf_fan + 1)[1:])                  # exclude t=0 (= S)
        t = t[:, None, None]
        h00 = 2 * t ** 3 - 3 * t ** 2 + 1; h10 = t ** 3 - 2 * t ** 2 + t; h01 = -2 * t ** 3 + 3 * t ** 2; h11 = t ** 3 - t ** 2
        fan = h00 * S[None] + h10 * m0[None] + h01 * C[None] + h11 * m1[None]      # (nf_fan, n_top+1, 3)
        fan[..., 2] = np.maximum(fan[..., 2], 0.0)
        fan[-1, :, 2] = 0.0
        self.body = body; self.fan = fan[::-1]                   # fan[0] = centreline
        self.nf_fan = nf_fan
        # full top-part grid: fan + body (rows j_cu..), bottom part: body only (rows 0..j_cu)
        self.top = np.concatenate([self.fan, body[:, n_bot:]], 0)   # (nf_fan + nframes, n_top+1, 3)
        self.bot = body[:, :n_bot + 1]
        self.frames = frames

    # ---- queries on the top part (rail-referenced) -------------------------------
    def top_frames_girth(self):
        """cumulative girth distance from the top row downwards, per frame of self.top"""
        d = np.linalg.norm(np.diff(self.top, axis=1), axis=2)[:, ::-1]
        g = np.concatenate([np.zeros((len(d), 1)), np.cumsum(d, 1)], 1)[:, ::-1]
        return g
    def curve_below_top(self, dist, y_abs=None):
        """polyline on the starboard shell at girth distance `dist` below the top row (per frame of self.top).
        returns points (n,3) and outward normals (n,3). If y_abs is given (function of x) use that height instead."""
        top = self.top; g = self.top_frames_girth()
        n = len(top); out = np.zeros((n, 3)); nr = np.zeros((n, 3))
        N = self.top_normals()
        for i in range(n):
            if y_abs is None: q = dist; key = g[i, ::-1]            # increasing with j reversed
            else: q = float(y_abs(top[i, -1, 0])) if callable(y_abs) else y_abs; key = None
            if key is not None:
                jj = np.interp(q, key, np.arange(top.shape[1])[::-1])
            else:
                yy = top[i, :, 1]
                jj = np.interp(q, yy, np.arange(top.shape[1]))
            j0 = int(np.clip(math.floor(jj), 0, top.shape[1] - 2)); f = jj - j0
            out[i] = top[i, j0] * (1 - f) + top[i, j0 + 1] * f
            nr[i] = unit(N[i, j0] * (1 - f) + N[i, j0 + 1] * f)
        return out, nr
    def top_normals(self):
        if getattr(self, '_tn', None) is None: self._tn = grid_normals(self.top)
        return self._tn

def grid_normals(P):
    du = np.gradient(P, axis=0); dv = np.gradient(P, axis=1)
    n = np.cross(du, dv)
    ln = np.linalg.norm(n, axis=2, keepdims=True)
    n = n / np.maximum(ln, 1e-12)
    return n

_HG = None
def hullgrid():
    global _HG
    if _HG is None: _HG = HullGrid()
    return _HG


def rail_inset(inset, dy=0.0):
    """polyline (stern centreline -> bow) following the top edge of the starboard shell, moved inboard by inset."""
    hg = hullgrid(); N = hg.top_normals()[:, -1].copy(); N[:, 1] = 0
    N = N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    P = hg.top[:, -1] - N * inset + np.array([0, dy, 0])
    return P
def edge_fn(poly):
    """half-breadth z(x) from a polyline that is monotone in x"""
    o = np.argsort(poly[:, 0]); xs = poly[o, 0]; zs = poly[o, 2]
    return lambda x: np.interp(x, xs, zs, left=0.0, right=0.0)
def bulwark_in(x, extra=0.0):
    """inside face of the main-deck bulwark at deck level"""
    x = np.asarray(x, float)
    b = hb(x, y_dc(x) - 0.12)
    return b - BULW_T - extra
