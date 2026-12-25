# Stage 07: furled version of every sail (one Geo per sail -> build/furled/<sailId>.npz, plus build/furled.npz merged
# for previews).  Harbour stow: the canvas rolled up on top/forward of the yard and passed with gaskets.
import sys, os, json, numpy as np, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, 'lib'))
import geo, hullform as hf, plan
from geo import *
from plan import FORE, MAIN, MIZ, YARDS
ROOT = os.path.abspath(os.path.join(HERE, '../..')); ASSET = os.path.join(ROOT, 'public/assets/ship')
SAILS = json.load(open(os.path.join(ASSET, 'sails.json')))['sails']
STAYS = {k: (np.array(a), np.array(b)) for k, (a, b) in json.load(open(os.path.join(HERE, 'build', 'stays.json')))['stays'].items()}
os.makedirs(os.path.join(HERE, 'build', 'furled'), exist_ok=True)
MAT = 'canvas_furled'
GASK = (0.50, 0.40, 0.27)
TONE = 0.80            # rolled canvas is seen on its weathered outside: duller than a sail with light through it
rng = np.random.default_rng(11)

def hull2d(P):
    P = P[np.lexsort((P[:, 1], P[:, 0]))]
    def cr(o, a, b): return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo = []
    for p in P:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    up = []
    for p in P[::-1]:
        while len(up) >= 2 and cr(up[-2], up[-1], p) <= 0: up.pop()
        up.append(p)
    return np.array(lo[:-1] + up[:-1])

def bundle(g, path, rad, e1, e2, seed, sq=(1.12, 0.86), gaskets=(), nv=18, wrap=None, lump=0.14, twist=0.0, sit=None):
    """lumpy roll of canvas along `path` (n,3) with radius profile rad (n,), frame vectors e1 (forward-ish) / e2 (up-ish)
    per point.  gaskets: indices of stations pinched and wrapped.  wrap(i) -> extra 2D points (in e1,e2 coords relative
    to the path point) the gasket also goes round (the yard)."""
    n = len(path)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    th = np.linspace(0, 2 * np.pi, nv + 1)
    S, TH = np.meshgrid(s, th[:-1], indexing='ij')
    # folds run along the roll: a few big lobes + fine wrinkles that drift along the length
    lob = 0.10 * np.sin(3 * TH + 1.7 * np.sin(S * 0.9 + seed) + seed) + 0.06 * np.sin(5 * TH - 2.3 * np.sin(S * 1.7 + 2 * seed))
    fine = 0.05 * (vnoise(S * 4.0, TH * 2.2 + 7, seed + 3, 2) - 0.5) * 2
    lmp = lump * (vnoise(S * 1.3, TH * 0.6, seed + 9, 2) - 0.5) * 2
    R = rad[:, None] * (1 + lob + fine + lmp)
    pinch = np.ones(n)
    for gi in gaskets:
        pinch *= 1 - 0.20 * np.exp(-((s - s[gi]) / 0.09) ** 2)
    R *= pinch[:, None]
    c, sn = np.cos(TH + twist), np.sin(TH + twist)
    A = R * c * sq[0]; B = R * sn * sq[1]
    if sit is not None:                                    # flatten the underside where the roll lies on the spar
        B = np.maximum(B, -sit[:, None] * rad[:, None])
    P = path[:, None, :] + A[..., None] * e1[:, None, :] + B[..., None] * e2[:, None, :]
    P = np.concatenate([P, P[:, :1]], 1)
    UV = np.stack(np.broadcast_arrays(s[:, None], np.concatenate([th[:-1], [2 * np.pi]])[None, :] * float(rad.mean())), -1)
    col = TONE * (0.86 + 0.14 * vnoise(S * 0.7, TH * 0.9, seed + 21, 2))
    col = np.concatenate([col, col[:, :1]], 1)
    C = np.stack([col, col * 0.985, col * 0.95], -1).reshape(-1, 3)
    # outward winding needs e1 x e2 = -tangent; otherwise flip the skin and the end caps
    tg = np.gradient(path, axis=0); hand = float(np.einsum('ij,ij->', np.cross(e1, e2), tg))
    inv = hand > 0
    g.grid(MAT, P, UV, flip=inv, smooth=70, C=C)
    for end in (0, n - 1):                                 # close the ends
        ring = P[end, :-1]; cen = ring.mean(0) + (path[end] - path[min(max(end + (1 if end == 0 else -1), 0), n - 1)]) * 0.6
        V = np.concatenate([ring, [cen]]); k = len(ring)
        tri = np.stack([np.arange(k), (np.arange(k) + 1) % k, np.full(k, k)], 1)
        if (end != 0) != inv: tri = tri[:, ::-1]
        g.add(MAT, V, tri, np.concatenate([UV[end, :-1], [[UV[end, 0, 0], 0]]]), smooth=80, C=(0.88 * TONE, 0.87 * TONE, 0.84 * TONE))
    for gi in gaskets:
        pts2 = np.stack([A[gi], B[gi]], 1)
        if wrap is not None: pts2 = np.concatenate([pts2, wrap(gi)])
        h = hull2d(pts2)
        h = resample(np.concatenate([h, h[:1]]), n=17)[:-1]
        cen = h.mean(0); h = cen + (h - cen) * 1.0 + unit(h - cen) * 0.012
        ring3 = path[gi] + h[:, :1] * e1[gi] + h[:, 1:2] * e2[gi]
        g.tube(MAT, ring3, 0.012, nseg=5, closed=True, lm=False, C=GASK, uvs=0.5)
        # the gasket's hitch and tail
        top = ring3[np.argmax(h[:, 1])]
        tdir = unit(path[min(gi + 1, n - 1)] - path[max(gi - 1, 0)])
        g.tube(MAT, [top, top + tdir * 0.10 + e2[gi] * 0.015, top + tdir * 0.22 - e2[gi] * 0.02 + e1[gi] * 0.03], 0.010, nseg=4, lm=False, C=GASK)

def save(g, sid):
    g.save(os.path.join(HERE, 'build', 'furled', sid + '.npz'))
ALL = Geo('furled')
YBY = {y.id: y for y in plan.ALL_YARDS}
tot = 0
for si, s in enumerate(SAILS):
    g = Geo('furled_' + s['id'], seed=100 + si)
    c = {k: np.array(v, float) for k, v in s['corners'].items()}
    if s['type'] == 'square':
        y = YBY[s['yard']]
        n = int(y.L * 0.93 / 0.13) | 1
        t = np.linspace(-0.925, 0.925, n)
        ry = y.r(t)
        # volume of canvas: more in the bunt (middle), thinning to the yardarms
        depth = float(np.linalg.norm(c['headP'] - c['clewP']))
        r0 = 0.115 + 0.0135 * depth * (1.0 if y.kind != 'course' else 1.08)
        rb = r0 * (0.52 + 0.48 * (1 - np.abs(t) ** 1.6)) * (1 + 0.06 * np.sin(t * 9 + si))
        rb *= np.clip((0.955 - np.abs(t)) / 0.06, 0.45, 1.0)
        e1 = np.tile(y.f, (n, 1)); e2 = np.tile([0.0, 1.0, 0.0], (n, 1))
        path = np.array([y.pt(tt) for tt in t]) + e2 * (ry + rb * 0.66)[:, None] + e1 * (ry * 0.42)[:, None]
        ng = max(int(y.L / 1.25), 5); gi = np.unique(np.round(np.linspace(2, n - 3, ng)).astype(int))
        def wrap(i, y=y, t=t, ry=ry, rb=rb):
            a = np.linspace(0, 2 * np.pi, 13)[:-1]
            return np.stack([-ry[i] * 0.42 + ry[i] * np.cos(a), -(ry[i] + rb[i] * 0.66) + ry[i] * np.sin(a)], 1)
        bundle(g, path, rb, e1, e2, seed=si * 7.3 + 1, gaskets=list(gi), wrap=wrap, nv=18, sit=np.full(n, 0.62))
    elif s['type'] == 'stay':
        a, b = STAYS[s['stay']]; u = unit(a - b)
        luff = float(np.linalg.norm(c['head'] - c['tack'])); foot = float(np.linalg.norm(c['clew'] - c['tack']))
        r0 = 0.085 + 0.0042 * luff
        if s['group'] == 'headsails':
            # hauled down and stowed along the jibboom / bowsprit, abaft its tack
            Lb = min(0.62 * foot + 1.2, 5.2)
            jd = unit(plan.JB_TIP - plan.JB_HEEL); ju = plan.JB_UP
            k_ = ['flying_jib', 'outer_jib', 'inner_jib', 'fore_topmast_staysail'].index(s['id'])
            zoff = (0.11, -0.11, 0.11, 0.0)[k_]
            n = int(Lb / 0.12) | 1
            d = np.linspace(0.25, Lb, n)
            base = c['tack'] - jd * d[:, None]
            # height of the boom top under each station
            if s['id'] == 'fore_topmast_staysail':
                bdir = plan.BS_DIR
                base = plan.BS_CAP - bdir * (d[:, None] + 0.15)
                top = plan.BS_R * 0.86 * math.cos(math.radians(42)); zoff = -plan.BS_R * 0.86 * math.sin(math.radians(42)) - 0.05
                path = base + ju * (top + r0 * 0.5) + np.array([0, 0, zoff])
                e1 = np.tile([0, 0, 1.0], (n, 1)); e2 = np.tile(ju, (n, 1))
                def wrap(i):
                    a_ = np.linspace(0, 2 * np.pi, 13)[:-1]
                    return np.stack([-zoff + plan.BS_R * 0.84 * np.cos(a_), -(top + r0 * 0.5) + plan.BS_R * 0.84 * np.sin(a_)], 1)
            else:
                JL = float(np.linalg.norm(plan.JB_TIP - plan.JB_HEEL))
                fr = ((base - plan.JB_HEEL) @ jd) / JL
                rj = 0.205 * (1 - 0.62 * np.clip(fr, 0, 1) ** 1.3)
                axis = plan.JB_HEEL + jd * (fr * JL)[:, None]
                path = axis + ju * (rj * 0.80 + r0 * 0.55)[:, None] + np.array([0, 0, 1.0]) * (zoff + np.sign(zoff) * rj * 0.45)[:, None]
                e1 = np.tile([0, 0, 1.0], (n, 1)); e2 = np.tile(ju, (n, 1))
                def wrap(i, rj=rj, zoff=zoff):
                    a_ = np.linspace(0, 2 * np.pi, 13)[:-1]
                    return np.stack([-(zoff + np.sign(zoff) * rj[i] * 0.45) + rj[i] * np.cos(a_), -(rj[i] * 0.80 + r0 * 0.55) + rj[i] * np.sin(a_)], 1)
            rb = r0 * (0.62 + 0.38 * np.sin(np.pi * np.linspace(0.12, 0.95, n)) ** 0.7)
            ng = max(int(Lb / 1.0), 3); gi = np.unique(np.round(np.linspace(2, n - 3, ng)).astype(int))
            bundle(g, path, rb, e1, e2, seed=si * 5.1 + 2, gaskets=list(gi), wrap=wrap, nv=14, sit=np.full(n, 0.55))
        else:
            # staysail between the masts: hauled down and made up on the foot of its stay
            Lb = float(np.linalg.norm(np.array(s['furlTo']['b']) - np.array(s['furlTo']['a'])))
            n = int(Lb / 0.09) | 1
            d = np.linspace(0.0, Lb, n); q = d / Lb
            e2 = np.tile(unit(np.cross(np.cross(u, [0, 1, 0]), u)), (n, 1)); e1 = np.tile([0, 0, 1.0], (n, 1))
            ng = max(int(Lb / 0.62), 4); gi = np.unique(np.round(np.linspace(2, n - 3, ng)).astype(int))
            # fat in the middle, tapering to the head and the tack, swelling between the gaskets and hanging in small bights from the stay
            rb = (r0 * 1.62) * (0.25 + 0.75 * np.sin(np.pi * np.clip(q * 0.92 + 0.05, 0, 1)) ** 0.5) * (1 + 0.5 * (vnoise(d * 1.1, d * 0 + si, 31 + si, 2) - 0.5))
            bay = np.zeros(n)
            for ga, gb in zip(gi[:-1], gi[1:]): bay[ga:gb + 1] = np.sin(np.pi * np.linspace(0, 1, gb - ga + 1))
            sagb = 0.18 * np.sin(np.pi * q) + 0.055 * bay * (0.6 + 0.8 * rng.random())
            path = c['tack'] + u * d[:, None] - e2 * (rb * 0.75 + 0.02)[:, None] - np.array([0, 1.0, 0]) * sagb[:, None] + np.array([0, 0, 1.0]) * (0.05 * np.sin(q * 7 + si))[:, None]
            def wrap(i, rb=rb):
                a_ = np.linspace(0, 2 * np.pi, 9)[:-1]
                return np.stack([0.03 * np.cos(a_), rb[i] * 0.75 + 0.02 + sagb[i] * 0.8 + 0.03 * np.sin(a_)], 1)
            bundle(g, path, rb, e1, e2, seed=si * 5.1 + 2, gaskets=list(gi), wrap=wrap, nv=16, lump=0.22)
    else:
        # spanker brailed in to the gaff and the mast
        gt, gp = plan.GAFF_THROAT, plan.GAFF_PEAK; gdir = unit(gp - gt)
        side = unit(np.cross(gdir, [0, 1, 0])); gup = unit(np.cross(side, gdir))
        n = 61; d = np.linspace(0.75, 10.4, n)
        rg = 0.10 - 0.042 * d / 12.2 + 0.025 * np.sin(np.pi * d / 12.2)
        rb = 0.235 * (1 - 0.55 * (d / 10.4) ** 1.2)
        path = gt + gdir * d[:, None] - gup * (rg + rb * 0.70)[:, None]
        e1 = np.tile(side, (n, 1)); e2 = np.tile(gup, (n, 1))
        def wrap(i, rg=rg, rb=rb):
            a_ = np.linspace(0, 2 * np.pi, 13)[:-1]
            return np.stack([rg[i] * np.cos(a_), (rg[i] + rb[i] * 0.70) + rg[i] * np.sin(a_)], 1)
        bundle(g, path, rb, e1, e2, seed=3.3, gaskets=list(np.round(np.linspace(3, n - 4, 8)).astype(int)), wrap=wrap, nv=18)
        # along the mast, from the throat down to the tack
        yt = float(c['throat'][1]) - 0.35; yb = float(c['tack'][1]) + 0.15
        n2 = 45; ys = np.linspace(yt, yb, n2)
        rm = MIZ.r_lower(ys)
        rb2 = 0.25 * (0.75 + 0.25 * np.sin(np.pi * np.linspace(0.1, 0.9, n2)))
        aft = unit(np.array([-math.cos(plan.SPANK_ANG), 0, math.sin(plan.SPANK_ANG)]))
        path2 = np.array([MIZ.ax(yy) for yy in ys]) + aft * (rm + rb2 * 0.72)[:, None]
        e1b = np.tile(aft, (n2, 1)); e2b = np.tile(np.cross([0, 1, 0], aft), (n2, 1))
        def wrap2(i, rm=rm, rb2=rb2):
            a_ = np.linspace(0, 2 * np.pi, 13)[:-1]
            return np.stack([-(rm[i] + rb2[i] * 0.72) + rm[i] * np.cos(a_), rm[i] * np.sin(a_)], 1)
        bundle(g, path2, rb2, e1b, e2b, seed=8.8, gaskets=list(np.round(np.linspace(3, n2 - 4, 6)).astype(int)), wrap=wrap2, nv=18)
    save(g, s['id'])
    ALL.merge(g); tot += g.ntris()
ALL.save(os.path.join(HERE, 'build', 'furled.npz'))
print('furled sails', len(SAILS), 'tris', tot)
