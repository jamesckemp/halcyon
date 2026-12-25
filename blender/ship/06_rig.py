# Stage 06: standing + running rigging centre-lines (ropes.json), sail definitions (sails.json) and the rigging
# hardware that must be mesh (upper deadeyes, sheer poles, blocks, hanks on the pins) -> build/rigfit.npz
import sys, os, json, numpy as np, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, 'lib'))
import geo, hullform as hf, plan, parts
from geo import *
from plan import FORE, MAIN, MIZ, MASTS, YARDS, deck_y
ROOT = os.path.abspath(os.path.join(HERE, '../..')); ASSET = os.path.join(ROOT, 'public/assets/ship')
os.makedirs(ASSET, exist_ok=True)

g = Geo('rigfit', seed=99)
ROPES = []; IDS = set()
BLOCKS = []            # (pos, axis dir, size)
HANKS = []             # (pin pos, rail name)
rng = np.random.default_rng(5)

def sag(a, b, s=None, n=None, k=0.004):
    """polyline a -> b with a parabolic sag (metres, default k * length)"""
    a = np.asarray(a, float); b = np.asarray(b, float); L = float(np.linalg.norm(b - a))
    if s is None: s = k * L
    if n is None: n = int(np.clip(L / 2.5, 2, 9)) + 1
    if s < 0.004: n = 2
    t = np.linspace(0, 1, n)[:, None]
    p = a + (b - a) * t
    p[:, 1] -= 4 * s * (t[:, 0] * (1 - t[:, 0]))
    return p

def chainp(*segs):
    out = [np.asarray(segs[0], float)]
    for s in segs[1:]: out.append(np.asarray(s, float)[1:])
    return np.concatenate(out)

def rope(id, kind, pts, r, color='manila', dyn=None, lead=None):
    """dyn = (sail, corner) the last point is made fast to; lead = index of the last fixed point (block): only the part after it moves"""
    k = 2
    base = id
    while id in IDS: id = '%s_%d' % (base, k); k += 1
    IDS.add(id)
    d = dict(id=id, kind=kind, radius=round(float(r), 4), color=color, points=np.round(np.asarray(pts, float), 3).tolist())
    if dyn: d['dynamicEnd'] = dict(sail=dyn[0], corner=dyn[1], lead=int(lead if lead is not None else 0))
    ROPES.append(d)

def led(id, kind, fixed, last, r, color='manila', dyn=None):
    """rope whose fixed part runs through blocks and whose last leg goes to a sail corner that moves"""
    P = chainp(*fixed, last)
    rope(id, kind, P, r, color, dyn=dyn, lead=len(P) - len(np.asarray(last)))

def block(p, d=(0, 1, 0), s=1.0):
    BLOCKS.append((np.asarray(p, float), unit(np.asarray(d, float)), s))

def belay(rail):
    p = plan.PINS.take(rail)
    HANKS.append((p, rail))
    return p

def mast_frame(m, y, dx=0.0):
    return T(*m.ax(y, dx)) @ Rz(m.rake)

def lubber(m, side, j=0):
    """way-point in the lubber hole of the top for lines led down from aloft"""
    return xf(mast_frame(m, m.top), np.array([[-0.34 + 0.055 * (j % 8), 0.0, side * (m.head + 0.30 + 0.05 * (j % 3))]]))[0]

def down(m, p, pin, side, j=0, s=0.01):
    """lead from a point near the mast down to a pin, through the lubber hole when coming from above the top"""
    p = np.asarray(p, float)
    if p[1] > m.top + 0.4 and abs(p[2]) < 1.2:
        w = lubber(m, side, j)
        return chainp(sag(p, w, 0.0), sag(w, pin, None, k=s))
    return sag(p, pin, None, k=s)

SD = {1: 'S', -1: 'P'}

# ================================================================== STANDING RIGGING
def deadeye_tpl(R=plan.DEADEYE_R):
    t = Geo(); w = 0.42 * R
    prof = [(0.0, -w), (R * 0.72, -w), (R * 0.93, -w * 0.72), (R, -w * 0.3), (R * 0.93, 0), (R, w * 0.3), (R * 0.93, w * 0.72), (R * 0.72, w), (0.0, w)]
    t.lathe('wood_dark', prof, nseg=12, M=Rx(math.pi / 2), smooth=50)
    for a in (270, 30, 150):
        c = np.array([0.46 * R * math.cos(math.radians(a)), 0.46 * R * math.sin(math.radians(a))])
        for sg in (1, -1):
            ang = np.linspace(0, 2 * np.pi, 7)[:-1]
            P3 = np.stack([c[0] + 0.13 * R * np.cos(ang), c[1] + 0.13 * R * np.sin(ang), np.full(6, sg * (w + 0.002))], 1)
            t.poly('paint_black', P3 if sg > 0 else P3[::-1], normal=(0, 0, sg), C=(0.3, 0.3, 0.3))
    ang = np.linspace(0, 2 * np.pi, 13)[:-1]
    t.tube('rope_coil', np.stack([(R * 0.97) * np.cos(ang), (R * 0.97) * np.sin(ang), np.zeros(12)], 1), 0.13 * R, nseg=4, closed=True, lm=False, C=(0.12, 0.11, 0.1))
    return t
DE = deadeye_tpl(); DE_S = deadeye_tpl(0.085)
DE_M = []; DES_M = []

def de_frame(D, v):
    ez = unit(np.cross([1, 0, 0], v)); ez = ez if ez[2] > 0 else -ez
    return frame(D, ey=v, ez=ez)

def lanyards(id, D, U, R, r=0.011):
    v = unit(U - D)
    ex = unit(np.cross(v, np.cross([1, 0, 0], v)) * -1)
    ex = unit(np.array([1.0, 0, 0]) - v * v[0])
    for j, o in enumerate((-0.46, 0.0, 0.46)):
        a = D + ex * o * R + v * (0.23 * R if o else -0.46 * R)
        b = U + ex * o * R - v * (0.23 * R if o else -0.46 * R)
        rope('%s_lanyard%d' % (id, j + 1), 'lanyard', [a, b], r, 'tarred')

def top_rim(m, x, side):
    w = m.topw; xs = 0.12 * w; xn = 0.80 * w
    z = w if x <= xs else w * math.sqrt(max(1 - ((x - xs) / (xn - xs)) ** 2, 0))
    return xf(mast_frame(m, m.top), np.array([[x, 0.065, side * (z - 0.01)]]))[0]

def ratlines(id, lines, y0, y1, step=0.38, r=0.008):
    """lines: list of (A, B) shroud segments ordered fore-aft; one ratline polyline per height"""
    k = 0
    for y in np.arange(y0, y1, step):
        pts = []
        for A, B in lines:
            if not (min(A[1], B[1]) - 1e-6 <= y <= max(A[1], B[1]) + 1e-6): continue
            t = (y - A[1]) / (B[1] - A[1]); pts.append(A + (B - A) * t)
        if len(pts) >= 2:
            pts = np.array(pts)
            # each ratline sags a little between the shrouds
            out = [pts[0]]
            for i in range(1, len(pts)):
                out.append((pts[i - 1] + pts[i]) / 2 - np.array([0, 0.012, 0])); out.append(pts[i])
            k += 1; rope('%s_ratline%02d' % (id, k), 'ratline', out, r, 'tarred')

for m in MASTS:
    k = m.k
    for side in (1, -1):
        tag = '%s_%s' % (m.name, SD[side])
        ss = plan.shroud_set(m, side)
        sh = [o for o in ss if o['kind'] == 'shroud']
        # lower shrouds + backstays, upper deadeyes, lanyards
        cnt = {}
        for o in ss:
            cnt[o['kind']] = cnt.get(o['kind'], 0) + 1
            id = '%s_%s%d' % (tag, o['kind'], cnt[o['kind']])
            v = unit(o['H'] - o['D'])
            DE_M.append(de_frame(o['U'], -v))
            a = o['U'] + v * plan.DEADEYE_R
            rope(id, 'shroud' if o['kind'] == 'shroud' else 'backstay', sag(a, o['H'], 0.0), o['r'], 'tarred')
            lanyards(id, o['D'], o['U'], plan.DEADEYE_R)
        # sheer pole
        v0 = unit(sh[0]['H'] - sh[0]['D']); v1 = unit(sh[-1]['H'] - sh[-1]['D'])
        g.tube('iron', [sh[0]['U'] + v0 * 0.22 + [0.12, 0, 0], sh[-1]['U'] + v1 * 0.22 - [0.12, 0, 0]], 0.014, nseg=6, lm=False)
        ratlines(tag + '_lower', [(o['U'], o['H']) for o in sh], sh[0]['U'][1] + 0.55, m.top - 0.75)
        # futtock shrouds and topmast shrouds
        xs_t = [m.dxt - 0.30 * k, m.dxt - 0.70 * k, m.dxt - 1.10 * k]
        yfb = m.top - 2.25
        tl = []; fl = []
        for i, x in enumerate(xs_t):
            Dt = top_rim(m, x, side) + np.array([0, 0.16, 0])
            H = m.ax(m.hounds + 0.28 + 0.03 * i, dx=m.dxt, z=side * (m.thead + 0.025))
            v = unit(H - Dt); Ut = Dt + v * 0.52
            DES_M.append(de_frame(Dt, v)); DES_M.append(de_frame(Ut, -v))
            rope('%s_topmast_shroud%d' % (tag, i + 1), 'shroud', sag(Ut + v * 0.085, H, 0.0), 0.030 * k ** 0.5, 'tarred')
            lanyards('%s_topmast_shroud%d' % (tag, i + 1), Dt, Ut, 0.085, r=0.008)
            tl.append((Ut, H))
            F0 = m.ax(yfb + 0.02 * i, dx=-0.05 + 0.10 * (1 - i), z=side * float(m.r_lower(yfb)) * 0.98)
            F1 = top_rim(m, x, side) - np.array([0, 0.10, 0])
            rope('%s_futtock%d' % (tag, i + 1), 'futtock', [F0, F1], 0.024, 'tarred')
            g.tube('iron', [F1, Dt - v * 0.085], 0.012, nseg=5, lm=False)                 # futtock plate through the rim
            fl.append((F0, F1))
        ratlines(tag + '_futtock', fl, yfb + 0.5, m.top - 0.15, step=0.40)
        ratlines(tag + '_topmast', tl, tl[0][0][1] + 0.45, m.hounds - 0.55)
        g.tube('iron', [tl[0][0] + [0.08, 0.16, 0], tl[-1][0] + [-0.08, 0.16, 0]], 0.010, nseg=5, lm=False)
        # topgallant shrouds over the crosstree spreaders
        Mh = mast_frame(m, m.hounds, m.dxt); sp = 0.60 * m.topw; dg = m.dxg - m.dxt
        gl = []
        for i, (xsp, sw) in enumerate(((dg + 0.155 * k + 0.07, -0.46), (-m.thead - 0.07, -0.50))):
            E = xf(Mh, np.array([[xsp + sw, 0.045, side * sp]]))[0]
            F0 = m.ax(m.hounds - 1.55, dx=m.dxt, z=side * float(m.r_topmast(m.hounds - 1.55)))
            H = m.ax(m.tg + 0.14 + 0.03 * i, dx=m.dxg, z=side * (float(m.r_tg(m.tg)) + 0.012))
            rope('%s_topgallant_shroud%d' % (tag, i + 1), 'shroud', chainp([F0, E], [E, H]), 0.018, 'tarred')
            gl.append((E, H))
        ratlines(tag + '_topgallant', gl, m.hounds + 0.5, m.tg - 0.35, step=0.40)
g.place(DE, DE_M); g.place(DE_S, DES_M)

# ---- stays -------------------------------------------------------------------------------------------------
STAYS = {}
def stay(id, a, b, r, legs=False, s=None):
    """a = upper end, b = lower end"""
    a = np.asarray(a, float); b = np.asarray(b, float)
    STAYS[id] = (a, b)
    if legs:
        for sd in (1, -1):
            rope('%s_%s' % (id, SD[sd]), 'stay', sag(a + [0, 0, sd * legs[0]], b + [0, 0, sd * legs[1]], s, k=0.002), r, 'tarred')
    else:
        rope(id, 'stay', sag(a, b, s, k=0.002), r, 'tarred')
bd, ju = plan.BS_DIR, plan.JB_UP
JL = float(np.linalg.norm(plan.JB_TIP - plan.JB_HEEL)); jd = unit(plan.JB_TIP - plan.JB_HEEL)
def jb(frac, up=0.0): return plan.JB_HEEL + jd * JL * frac + ju * up
rj = lambda f: 0.205 * (1 - 0.62 * f ** 1.3)
F, M_, Z = FORE, MAIN, MIZ
stay('fore_stay', F.ax(F.top + 0.85, dx=F.head + 0.05), plan.BS_STEM - bd * 0.35 + ju * (plan.BS_R + 0.06), 0.045, legs=(F.head + 0.03, 0.16))
stay('fore_topmast_stay', F.ax(F.hounds + 0.40, dx=F.dxt + F.thead + 0.03), plan.BS_CAP - bd * 0.25 + ju * (plan.BS_R * 0.8 + 0.03), 0.034)
stay('inner_jib_stay', F.ax(F.hounds + 0.62, dx=F.dxt + F.thead + 0.03), jb(0.55, rj(0.55) + 0.02), 0.030)
stay('outer_jib_stay', F.ax(F.hounds + 0.86, dx=F.dxt + F.thead + 0.03), jb(0.80, rj(0.80) + 0.02), 0.028)
stay('fore_topgallant_stay', F.ax(F.tg + 0.22, dx=F.dxg + float(F.r_tg(F.tg))), jb(0.975, rj(0.975) + 0.02), 0.024)
stay('fore_royal_stay', F.ax(F.roy + 0.14, dx=F.dxg + float(F.r_tg(F.roy))), jb(0.992, rj(0.99) + 0.02), 0.018)
ybm = F.yd + 3.3
stay('main_stay', M_.ax(M_.top + 0.85, dx=M_.head + 0.05), F.ax(ybm, dx=-float(F.r_lower(ybm)) - 0.05), 0.045, legs=(M_.head + 0.03, 0.14))
stay('main_topmast_stay', M_.ax(M_.hounds + 0.40, dx=M_.dxt + M_.thead + 0.03), F.ax(F.top + 0.55, dx=-F.head - 0.04), 0.034)
stay('main_topgallant_stay', M_.ax(M_.tg + 0.22, dx=M_.dxg + float(M_.r_tg(M_.tg))), F.ax(F.hounds + 0.55, dx=F.dxt - F.thead - 0.03), 0.024)
stay('main_royal_stay', M_.ax(M_.roy + 0.14, dx=M_.dxg + float(M_.r_tg(M_.roy))), F.ax(F.tg + 0.30, dx=F.dxg - float(F.r_tg(F.tg))), 0.018)
ybz = M_.yd + 3.1
stay('mizzen_stay', Z.ax(Z.top + 0.75, dx=Z.head + 0.05), M_.ax(ybz, dx=-float(M_.r_lower(ybz)) - 0.05), 0.040, legs=(Z.head + 0.03, 0.14))
stay('mizzen_topmast_stay', Z.ax(Z.hounds + 0.36, dx=Z.dxt + Z.thead + 0.03), M_.ax(M_.top + 0.55, dx=-M_.head - 0.04), 0.030)
stay('mizzen_topgallant_stay', Z.ax(Z.tg + 0.20, dx=Z.dxg + float(Z.r_tg(Z.tg))), M_.ax(M_.hounds + 0.55, dx=M_.dxt - M_.thead - 0.03), 0.022)
stay('mizzen_royal_stay', Z.ax(Z.roy + 0.12, dx=Z.dxg + float(Z.r_tg(Z.roy))), M_.ax(M_.tg + 0.30, dx=M_.dxg - float(M_.r_tg(M_.tg))), 0.016)
for mm, yb in ((F, ybm), (M_, ybz)):                       # mast bands taking the lower stays
    g.lathe('iron', [(float(mm.r_lower(yb)) - 0.002, -0.07), (float(mm.r_lower(yb)) + 0.02, -0.06), (float(mm.r_lower(yb)) + 0.02, 0.06), (float(mm.r_lower(yb)) - 0.002, 0.07)], nseg=24, M=mast_frame(mm, yb))

# ---- head gear ------------------------------------------------------------------------------------------------
YCS = float(hf.y_cu(28.4))
def stem_pt(y): return np.array([float(hf.x_stem(y)) + 0.34 + 0.20 * max(y - YCS, 0) ** 2 + 0.02, y, 0.0])
capu = plan.BS_CAP - ju * (plan.BS_R * 0.8 + 0.10)
rope('bobstay_outer', 'bobstay', sag(capu - bd * 0.2, stem_pt(0.55), 0.0), 0.032, 'wire')
rope('bobstay_inner', 'bobstay', sag(plan.BS_STEM + bd * 4.4 - ju * (plan.BS_R * 0.9), stem_pt(1.35), 0.0), 0.032, 'wire')
DE_END = plan.DOLPHIN_END
for f in (0.55, 0.80, 0.975):
    rope('martingale_stay_%d' % int(f * 100), 'martingale', [jb(f, -rj(f) - 0.02), DE_END + [0, 0.06, 0]], 0.022, 'wire')
for side in (1, -1):
    xb = 28.3; yb_ = float(hf.y_top(xb)) - 0.55
    hull = np.array([xb, yb_, side * (float(hf.hb(xb, yb_)) + 0.04)])
    rope('martingale_backrope_' + SD[side], 'martingale', sag(DE_END + [0, 0.05, 0], hull, 0.0), 0.022, 'wire')
    xs_ = 27.5; ys_ = float(hf.y_dc(xs_)) + 0.95
    rope('bowsprit_shroud_' + SD[side], 'guy', sag(plan.BS_CAP + np.array([-0.15, -0.05, side * plan.BS_R * 0.8]), [xs_, ys_, side * (float(hf.hb(xs_, ys_)) + 0.04)], 0.0), 0.03, 'wire')
    wk = plan.BS_CAP + np.array([-0.35, -0.10, side * plan.WHISKER])
    xc_ = 26.9; yc_ = float(hf.y_top(xc_)) - 0.25
    cat_ = np.array([xc_, yc_, side * (float(hf.hb(xc_, yc_)) + 0.05)])
    for f in (0.80, 0.975):
        rope('jibboom_guy_%d_%s' % (int(f * 100), SD[side]), 'guy', chainp(sag(jb(f) + [0, 0, side * (rj(f) + 0.02)], wk + [0.05 * (f > 0.9), 0.03, 0], 0.0), sag(wk + [0.05 * (f > 0.9), 0.03, 0], cat_ + [0.3 * (f > 0.9), 0, 0], 0.0)), 0.02, 'tarred')
    # footropes under the jibboom with stirrups
    a = plan.BS_CAP + ju * 0.35 + np.array([0.1, 0, side * 0.30]); b = jb(0.975) + np.array([0, -0.02, side * 0.06])
    fts = np.linspace(0, 1, 6)
    sup = [a + (b - a) * t + ju * (-0.85 * math.sin(math.pi * t) ** 0.7) for t in fts]
    rope('jibboom_footrope_' + SD[side], 'footrope', chainp(*[sag(sup[i], sup[i + 1], 0.07, n=4) for i in range(5)]), 0.014, 'tarred')
    for i in (1, 2, 3, 4):
        t = fts[i]; top = a + (b - a) * t; top[2] = side * 0.10; top = top + ju * 0.0
        rope('jibboom_stirrup_%s%d' % (SD[side], i), 'stirrup', [top, sup[i]], 0.011, 'tarred')

# ================================================================== SAILS
SAILS = []
def jack(y, t):
    """point on the jackstay (where the head of the sail is bent)"""
    ja = plan.JACK_ANG
    jdir = np.array([0, math.sin(ja), 0]) + y.f * math.cos(ja)
    return y.pt(t) + jdir * (float(y.r(t)) + 0.06)

def square_sail(y, below, group, clew_y=None, roach=0.5, reefs=(), nu=24, nv=14, fwd_set=0.0):
    sid = '%s_%s' % (y.mast.name, y.kind)
    hP, hS = jack(y, -0.935), jack(y, 0.935)
    if below is None:
        # course: clews hang below the yardarms, weather (port) clew boarded forward by the tack, lee clew sheeted aft
        cP = y.pt(-0.90) * [1, 0, 1] + np.array([0.70, clew_y, 0.25]) + y.f * 1.25
        cS = y.pt(0.90) * [1, 0, 1] + np.array([-0.10, clew_y, -0.25]) + y.f * 1.25
    else:
        up = np.array([0, float(below.r(0.955)) + 0.20, 0])
        cP = below.pt(-0.955) + up + below.f * 0.16; cS = below.pt(0.955) + up + below.f * 0.16
    width = float(np.linalg.norm(hS - hP))
    d = dict(id=sid, type='square', group=group, mast=y.mast.name, yard=y.id, nu=nu, nv=nv,
             corners=dict(headP=hP, headS=hS, clewP=cP, clewS=cS),
             headLine=[jack(y, t) for t in np.linspace(-0.935, 0.935, 13)],
             clewAnchors=dict(clewP=cP, clewS=cS),
             roach=roach, cloths=int(round(width / 0.61)), reefBands=list(reefs),
             furlTo=dict(node='furled_' + sid, a=y.pt(-0.93, up=float(y.r(0.93))), b=y.pt(0.93, up=float(y.r(0.93))), yard=y.id),
             normal=y.f, area=None)
    SAILS.append(d); return d

for m in MASTS:
    Y = YARDS[m.name]; k = m.k
    big = m is not MIZ
    if big:
        square_sail(Y['course'], None, 'courses', clew_y=(6.7 if m is FORE else 6.4), roach=0.55, reefs=(0.16,), nu=28, nv=20)
    # foot roaches sized so that the foot centre clears the top / the stays that leave the mast ahead of the sail
    r_lt = (m.top + 0.30) - (Y['course'].y + 0.45)
    square_sail(Y['lower_topsail'], Y['course'], 'topsails', roach=round(r_lt, 2), nu=24, nv=12)
    square_sail(Y['upper_topsail'], Y['lower_topsail'], 'topsails', roach=0.45 * k, reefs=(0.22,), nu=24, nv=14)
    r_tg = (m.hounds + (0.60 if m is FORE else 0.25)) - (Y['upper_topsail'].y + 0.4)
    square_sail(Y['topgallant'], Y['upper_topsail'], 'topgallants', roach=round(r_tg, 2), nu=20, nv=12)
    r_ro = (m.tg + (0.28 if m is MIZ else 0.20)) - (Y['topgallant'].y + 0.35)
    square_sail(Y['royal'], Y['topgallant'], 'royals', roach=round(max(r_ro, 0.3), 2), nu=16, nv=10)

def stowed(sid, group, tack, head, clew):
    """ends of the furled bundle: between the masts it is made up on the foot of the stay, a headsail lies along the boom abaft its tack (stage 07 builds the same)"""
    luff = float(np.linalg.norm(head - tack))
    if group != 'headsails': return dict(a=tack, b=tack + unit(head - tack) * min(0.15 * luff + 0.6, 2.8))
    Lb = min(0.62 * float(np.linalg.norm(clew - tack)) + 1.2, 5.2); r0 = 0.085 + 0.0042 * luff
    if sid == 'fore_topmast_staysail': p = [plan.BS_CAP - bd * (d + 0.15) + ju * (plan.BS_R * 0.64 + r0 * 0.5) - np.array([0, 0, plan.BS_R * 0.575 + 0.05]) for d in (0.25, Lb)]
    else: p = [plan.JB_HEEL + jd * float((tack - jd * d - plan.JB_HEEL) @ jd) + ju * (0.12 + r0 * 0.55) for d in (0.25, Lb)]
    return dict(a=p[0], b=p[1])

def stay_sail(sid, group, mast, stay_id, f_tack, f_head, clew, nu=14, nv=18, lead=None):
    a, b = STAYS[stay_id]                                   # a upper, b lower
    L = float(np.linalg.norm(a - b)); u = (a - b) / L
    off = np.array([0, -0.06, 0])
    tack = b + u * (f_tack * L) + off; head = b + u * (f_head * L) + off
    clew = np.asarray(clew, float)
    d = dict(id=sid, type='stay', group=group, mast=mast, stay=stay_id, nu=nu, nv=nv,
             corners=dict(head=head, tack=tack, clew=clew),
             headLine=[tack + (head - tack) * t for t in np.linspace(0, 1, 13)],
             clewAnchor=clew, sheetLead=lead, roach=0.0, cloths=int(round(float(np.linalg.norm(clew - tack)) / 0.61)), reefBands=[],
             furlTo=dict(node='furled_' + sid, **stowed(sid, group, tack, head, clew), stay=stay_id))
    SAILS.append(d); return d

def stay_pt(sid, f):
    a, b = STAYS[sid]; return b + (a - b) * f
LEE = 1.0     # lee side = starboard
def jib(sid, stay_id, f_tack, f_head, foot, rise, zc, lead):
    a, b = STAYS[stay_id]; L = float(np.linalg.norm(a - b)); tack = b + (a - b) * f_tack
    clew = tack + np.array([-foot, rise, LEE * zc])
    return stay_sail(sid, 'headsails', 'fore', stay_id, f_tack, f_head, clew, lead=lead)
fx = lambda x, inset=0.35: np.array([x, float(hf.y_fo(x)) + 0.12, LEE * (float(hf.hb(x, float(hf.y_top(x)))) - inset)])
jib('flying_jib', 'fore_topgallant_stay', 0.035, 0.66, 7.4, 2.3, 1.55, fx(24.0))
jib('outer_jib', 'outer_jib_stay', 0.04, 0.74, 7.2, 2.1, 1.50, fx(23.2))
jib('inner_jib', 'inner_jib_stay', 0.045, 0.78, 6.6, 1.9, 1.45, fx(22.4))
jib('fore_topmast_staysail', 'fore_topmast_stay', 0.06, 0.80, 5.6, 1.5, 1.35, fx(21.7))
rail_pt = lambda x: np.array([x, float(hf.y_dc(x)) + hf.H_MAIN + 0.05, LEE * (float(hf.hb(x, float(hf.y_dc(x)) + hf.H_MAIN)) - hf.BULW_T - 0.12)])
def between(sid, group, mast, stay_id, f_tack, f_head, dx, dy, zc, lead):
    old = stay_pt(stay_id, f_tack); f_tack = 0.45 / float(np.linalg.norm(STAYS[stay_id][0] - STAYS[stay_id][1])); tack = old          # tack 0.45 m from the mast; the clew stays where the old tack put it
    return stay_sail(sid, group, mast, stay_id, f_tack, f_head, tack + np.array([dx, dy, LEE * zc]), lead=lead, nu=14, nv=16)
between('main_topmast_staysail', 'staysails', 'main', 'main_topmast_stay', 0.10, 0.80, -8.6, -1.7, 1.5, rail_pt(1.5))
between('main_topgallant_staysail', 'staysails', 'main', 'main_topgallant_stay', 0.10, 0.80, -8.0, -1.3, 1.3, rail_pt(0.6))
between('mizzen_topmast_staysail', 'staysails', 'mizzen', 'mizzen_topmast_stay', 0.10, 0.80, -6.6, -1.6, 1.2, rail_pt(-13.6))
# spanker
bg, be, gt, gp = plan.BOOM_GOOSE, plan.BOOM_END, plan.GAFF_THROAT, plan.GAFF_PEAK
bdir = unit(be - bg); gdir = unit(gp - gt)
sp_th = gt + gdir * 0.55 - np.array([0, 0.14, 0]); sp_pk = gp - gdir * 0.30 - np.array([0, 0.10, 0])
sp_tk = bg + bdir * 0.55 + np.array([0, 0.22, 0]); sp_cl = be - bdir * 0.55 + np.array([0, 0.18, 0])
SAILS.append(dict(id='spanker', type='gaff', group='spanker', mast='mizzen', nu=18, nv=18,
                  corners=dict(throat=sp_th, peak=sp_pk, tack=sp_tk, clew=sp_cl),
                  headLine=[sp_th + (sp_pk - sp_th) * t for t in np.linspace(0, 1, 11)],
                  luffLine=[sp_tk + (sp_th - sp_tk) * t for t in np.linspace(0, 1, 9)],
                  clewAnchor=sp_cl, roach=0.35, cloths=int(round(float(np.linalg.norm(sp_cl - sp_tk)) / 0.61)), reefBands=[0.80],
                  furlTo=dict(node='furled_spanker', a=sp_th, b=sp_pk, mast_a=sp_tk, mast_b=sp_th)))
SBY = {s['id']: s for s in SAILS}
# what a square sail can touch besides its own yard and mast: capsules (a, b, r) with the side the canvas stays on (used by the cloth)
def touch(sid, a, b, r, side):
    a = np.asarray(a, float); b = np.asarray(b, float); u = unit(b - a); side = np.asarray(side, float); side = unit(side - u * float(side @ u))
    SBY[sid].setdefault('contacts', []).append(dict(a=a, b=b, r=r, side=side))
def on_stay(sid, stay_id, r, up):          # up: the foot rides over the stay;  else: the belly lies behind it
    a, b = STAYS[stay_id]; touch(sid, a, b, r, (0, 1, 0) if up else (0, -1, 0))
on_stay('fore_upper_topsail', 'fore_topmast_stay', 0.20, False); on_stay('fore_royal', 'fore_royal_stay', 0.14, False)
for m in MASTS:
    n_ = m.name; nose = 0.80 * m.topw
    for dx_ in (0.45, 0.95):                                              # the top: the foot of the lower topsail lies on its fore edge in light air
        touch(n_ + '_lower_topsail', m.ax(m.top + 0.10, dx=nose * dx_, z=-1.25 * m.k), m.ax(m.top + 0.10, dx=nose * dx_, z=1.25 * m.k), 0.20, (0, 1, 0))
    on_stay(n_ + '_lower_topsail', n_ + '_stay', 0.14, True)
    on_stay(n_ + '_topgallant', 'outer_jib_stay' if m is FORE else n_ + '_topmast_stay', 0.14, True)
    on_stay(n_ + '_royal', n_ + '_topgallant_stay', 0.10, True)
    if m is not MIZ:
        for sd in (1, -1):                                                # the course against the foremost shroud
            o = plan.shroud_set(m, sd)[0]; touch(n_ + '_course', o['U'], o['H'], 0.12, YARDS[n_]['course'].f)

# ================================================================== RUNNING RIGGING
RUN = 0.014
CLEW_BIGHT = 0.11     # depth of the bight of a slack clewline / its length
def yard_under(y, t, d=0.0):
    return y.pt(t) - np.array([0, float(y.r(t)) + d, 0])
def yard_aft(y, t, d=0.0):
    return y.pt(t) - y.f * (float(y.r(t)) + d)

# ---- footropes and stirrups on every yard
for y in plan.ALL_YARDS:
    drop = {'course': 0.85, 'lower_topsail': 0.80, 'upper_topsail': 0.78, 'topgallant': 0.72, 'royal': 0.66}[y.kind]
    for side in (1, -1):
        n_st = max(int(y.L / 2 / 2.0), 1)
        ts = np.linspace(0.05, 0.93, n_st + 2)
        sup = [yard_aft(y, -side * 0.04, 0.02) - [0, 0.5 * float(y.r(0)), 0]]
        for t in ts[1:-1]: sup.append(yard_aft(y, side * t, 0.10) - [0, drop, 0])
        sup.append(yard_aft(y, side * 0.94, 0.01))
        rope('%s_footrope_%s' % (y.id, SD[side]), 'footrope', chainp(*[sag(sup[i], sup[i + 1], 0.05 if 0 < i < len(sup) - 2 else 0.10, n=4) for i in range(len(sup) - 1)]), 0.014, 'tarred')
        for i, t in enumerate(ts[1:-1]):
            rope('%s_stirrup_%s%d' % (y.id, SD[side], i + 1), 'stirrup', [y.pt(side * t) + [0, float(y.r(t)) * 0.7, 0] - y.f * float(y.r(t)) * 0.75, yard_aft(y, side * t, 0.05) - [0, 0.25, 0], sup[i + 1]], 0.011, 'tarred')

# ---- brace leads (see the gaps under the roached feet of the sails of the mast the brace leads to)
def mast_lead(m, y, side, dx):
    return m.sax(y, dx=dx, z=side * (float(m.spar_r(y)) + 0.14))
def stay_lead(sid, f, side):
    """block seized to the legs of a lower stay, ahead of the sails of the mast the stay belongs to (the feet of its topsails leave no gap for a brace)"""
    a, b = STAYS[sid]; return b + (a - b) * f + np.array([0, -0.12, side * 0.30])
rail_out = lambda x, side: np.array([x, float(hf.y_top(x)) + 0.16, side * (float(hf.hb(x, float(hf.y_top(x)))) - 0.02)])
BR = {
    ('fore', 'course'): lambda s: (rail_out(M_.xd + 8.3, s), 'waist_' + SD[s], None),
    ('fore', 'lower_topsail'): lambda s: (mast_lead(M_, M_.top - 1.10, s, 0.0), 'fife_main', M_),
    ('fore', 'upper_topsail'): lambda s: (stay_lead('main_stay', 0.44, s), 'fife_fore', None),
    ('fore', 'topgallant'): lambda s: (M_.ax(M_.hounds - 0.45, dx=M_.dxt, z=s * (M_.thead + 0.12)), 'main_' + SD[s], M_),
    ('fore', 'royal'): lambda s: (M_.ax(M_.tg - 0.30, dx=M_.dxg, z=s * 0.20), 'main_' + SD[s], M_),
    ('main', 'course'): lambda s: (rail_out(-24.2, s) + np.array([0, 0.75, 0]), 'quarter_' + SD[s], None),
    ('main', 'lower_topsail'): lambda s: (stay_lead('mizzen_stay', 0.50, s), 'fife_main', None),
    ('main', 'upper_topsail'): lambda s: (Z.ax(Z.hounds - 0.32, dx=Z.dxt, z=s * (Z.thead + 0.12)), 'miz_' + SD[s], Z),
    ('main', 'topgallant'): lambda s: (Z.ax(Z.tg - 0.20, dx=Z.dxg, z=s * 0.17), 'miz_' + SD[s], Z),
    ('main', 'royal'): lambda s: (Z.ax(Z.roy + 0.30, dx=Z.dxg, z=s * 0.10), 'poop_' + SD[s], Z),
    ('mizzen', 'course'): lambda s: (rail_out(M_.xd - 6.3, s), 'main_' + SD[s], None),
    ('mizzen', 'lower_topsail'): lambda s: (mast_lead(M_, M_.top - 1.5, s, -0.40), 'fife_main', M_),
    ('mizzen', 'upper_topsail'): lambda s: (M_.ax(M_.cap - 0.45, dx=-M_.head - 0.12, z=s * (M_.head + 0.10)), 'main_' + SD[s], M_),
    ('mizzen', 'topgallant'): lambda s: (M_.ax(M_.hounds - 0.9, dx=M_.dxt - 0.32, z=s * 0.26), 'main_' + SD[s], M_),
    ('mizzen', 'royal'): lambda s: (M_.ax(M_.hounds + 0.3, dx=M_.dxt - M_.thead - 0.12, z=s * (M_.thead + 0.08)), 'main_' + SD[s], M_),
}
jc = 0
def lead_down(mm, p, rail, side):
    global jc; jc += 1
    pin = belay(rail)
    return down(mm, p, pin, side, jc) if mm is not None else sag(p, pin, 0.0)

for y in plan.ALL_YARDS:
    m = y.mast; mn = m.name; Y = YARDS[mn]
    kinds = ['course', 'lower_topsail', 'upper_topsail', 'topgallant', 'royal']
    below = Y[kinds[kinds.index(y.kind) - 1]] if y.kind != 'course' else None
    sid = y.id if not (m is MIZ and y.kind == 'course') else None
    rr = {'course': 0.020, 'lower_topsail': 0.018, 'upper_topsail': 0.017, 'topgallant': 0.014, 'royal': 0.012}[y.kind]
    for side in (1, -1):
        tag = '%s_%s' % (y.id, SD[side])
        arm = y.pt(side * 0.985)
        # brace: pendant block at the yardarm, lead block, fall to the pin
        lead, rail, mm = BR[(mn, y.kind)](side)
        pb = arm + unit(lead - arm) * (0.9 if y.kind in ('course', 'lower_topsail') else 0.5)
        rope(tag + '_brace_pendant', 'brace', [arm - y.f * float(y.r(0.985)), pb], rr + 0.004, 'tarred')
        block(pb, lead - arm, 1.1)
        rope(tag + '_brace', 'brace', chainp(sag(pb, lead, None, k=0.012), lead_down(mm, lead, rail, side)), rr)
        block(lead, (0, 1, 0), 1.0)
        # lift
        yl = {'course': m.cap - 0.12, 'lower_topsail': m.hounds - 1.0, 'upper_topsail': m.tcap - 0.25, 'topgallant': m.tg + 0.10, 'royal': m.roy + 0.08}[y.kind]
        lp = m.sax(yl, z=side * (float(m.spar_r(yl)) + 0.10)) if y.kind != 'course' else m.ax(yl, dx=0.1, z=side * (m.head + 0.14))
        la = y.pt(side * 0.975) + [0, float(y.r(0.975)) * 0.7, 0] - y.f * float(y.r(0.975)) * 0.75
        if y.kind == 'course':
            block(lp, (0, 1, 0), 1.0)
            rope(tag + '_lift', 'lift', chainp(sag(la, lp, None, k=0.004), lead_down(m, lp - [0, 0.15, 0], 'fife_' + mn, side)), 0.016)
        elif y.kind != 'lower_topsail':          # the lower topsail yard stands on its crane and needs none (they would cut through the upper topsail)
            rope(tag + '_lift', 'lift', sag(la, lp, None, k=0.004), 0.013 if y.kind != 'royal' else 0.012, 'tarred')
        if sid is None: continue
        S = SBY[sid]; ck = 'clew' + SD[side]
        clew = np.asarray(S['corners'][ck])
        # sheets (and tacks for the courses)
        if y.kind == 'course':
            xs_ = clew[0] - (7.5 if m is FORE else 9.0)
            sl = rail_out(xs_, side) - np.array([0, 0.45, side * 0.0])
            led(tag + '_sheet', 'sheet', [sag(belay(('fore_' if m is FORE else 'main_') + SD[side]), sl, 0.0)], sag(sl, clew, None, k=0.03 if side < 0 else 0.008), 0.022, dyn=(sid, ck))
            block(sl, (1, 0, 0), 1.2)
            if m is FORE:
                tl_ = np.array([26.75, float(hf.y_fo(26.6)) + 0.42, side * (float(hf.hb(26.4, float(hf.y_top(26.4)))) + 1.15)])       # cathead
                tp = belay('focsle_' + SD[side])
            else:
                tl_ = rail_out(clew[0] + 6.5, side) - np.array([0, 0.35, 0]); tp = belay('waist_' + SD[side])
            led(tag + '_tack', 'tack', [sag(tp, tl_, 0.0)], sag(tl_, clew, None, k=0.008 if side < 0 else 0.04), 0.022, dyn=(sid, ck))
            block(tl_, (1, 0, 0), 1.2)
        else:
            # sheet: fife rail -> block under the middle of the yard below -> sheave at its yardarm -> clew
            q = yard_under(below, side * 0.07, 0.10); e = yard_under(below, side * 0.955, 0.02)
            block(q, (0, 1, 0), 1.0)
            jc += 1
            pin = belay('fife_' + mn)
            pre = down(m, q, pin, side, jc) if below.y > m.top else sag(q, pin, 0.0)
            led(tag + '_sheet', 'sheet', [pre[::-1], sag(q, e, 0.03)], [e, clew], rr, 'wire' if y.kind in ('lower_topsail', 'upper_topsail') else 'manila', dyn=(sid, ck))
        # clewline (clew garnet on the courses): pin -> block near the mast under the yard -> block at the yardarm -> down
        # the after side of the leech to the clew, slack, in a shallow bight abaft the canvas
        qb = yard_under(y, side * 0.90, 0.07) - y.f * 0.12; cb = yard_under(y, side * 0.09, 0.14) - y.f * 0.06
        block(qb, (0, 1, 0), 0.9); block(cb, (0, 1, 0), 0.9)
        jc += 1
        pin = belay(mn[:4].replace('mizz', 'miz') + '_' + SD[side] if mn != 'mizzen' else 'miz_' + SD[side])
        pre = down(m, cb, pin, side, jc)
        tc = np.linspace(0, 1, 7)[:, None]
        led(tag + '_clewline', 'clewline', [pre[::-1], sag(cb, qb, 0.05)], qb + (clew - qb) * tc - (y.f + y.d * side * 0.5) * (2.2 * CLEW_BIGHT * float(np.linalg.norm(clew - qb)) * tc * (1 - tc ** 3)), RUN, dyn=(sid, ck))
        # buntlines: pin -> block under the top / at the mast above the yard -> block on the yard (the part down the
        # face of the sail belongs to the cloth)
        nb = 2 if y.kind == 'course' else 1
        for b_ in range(nb):
            tb = side * (0.20 + 0.25 * b_)
            yb = y.pt(tb) + np.array([0, float(y.r(tb)) + 0.05, 0]) + y.f * 0.10
            ub = m.sax(y.y + 0.55, dx=0.02, z=side * (float(m.spar_r(y.y + 0.55)) + 0.10 + 0.07 * b_)) if y.kind != 'course' else m.ax(m.top - 0.45, dx=0.75, z=side * (0.35 + 0.2 * b_))
            block(ub, (0, 1, 0), 0.8)
            jc += 1
            pin = belay(('fore_' if m is FORE else 'main_' if m is MAIN else 'miz_') + SD[side])
            rope('%s_buntline%d' % (tag, b_ + 1), 'buntline', chainp(down(m, ub, pin, side, jc)[::-1], [ub, yb]), 0.012)
    # halyards of the hoisting yards: tye from the sling band to the sheave in the mast, fall to the rail
    if y.kind in ('upper_topsail', 'topgallant', 'royal'):
        hs = {'upper_topsail': -1, 'topgallant': 1, 'royal': -1}[y.kind] * (1 if m is not MAIN else -1)
        ysv = {'upper_topsail': m.hounds - 0.55, 'topgallant': m.tg - 0.10, 'royal': m.roy - 0.10}[y.kind]
        a = y.pt(0) + [0, y.dia / 2 + 0.01, 0]
        sv_f = m.sax(ysv, dx=float(m.spar_r(ysv)) + 0.01); sv_a = m.sax(ysv, dx=-float(m.spar_r(ysv)) - 0.01)
        rope(y.id + '_tye', 'tye', [a, sv_f], 0.016, 'wire')
        xr = m.xd - (5.6 if m is not MIZ else 4.6) - {'upper_topsail': 0.0, 'topgallant': 0.3, 'royal': 0.6}[y.kind]
        fb = sv_a + (rail_out(xr, hs) - sv_a) * 0.55
        block(fb, rail_out(xr, hs) - sv_a, 1.2)
        rope(y.id + '_halyard_span', 'halyard', sag(sv_a, fb, 0.0), 0.016, 'wire')
        pin = belay(('fore_' if m is FORE else 'main_' if m is MAIN else 'poop_') + SD[hs])
        lo = rail_out(xr, hs) - np.array([0, 0.25, hs * 0.2])
        block(lo + [0, 0.25, 0], (0, 1, 0), 1.2)
        for o in (-0.05, 0.05):
            rope(y.id + '_halyard_fall', 'halyard', [fb + [o, -0.12, 0], lo + [o, 0.3, 0]], 0.013)
        rope(y.id + '_halyard', 'halyard', chainp([fb + [0, -0.12, 0], lo + [0.0, 0.3, 0.0]], sag(lo + [0, 0.3, 0], pin, 0.0)), 0.014)

# ---- fore-and-aft sails: halyards, downhauls, sheets
for s in SAILS:
    if s['type'] != 'stay': continue
    a, b = STAYS[s['stay']]
    head = np.asarray(s['corners']['head']); tack = np.asarray(s['corners']['tack']); clew = np.asarray(s['corners']['clew'])
    m = {'fore': F, 'main': M_, 'mizzen': Z}[s['mast']]
    hb_ = a + unit(b - a) * 0.6 + [0, -0.12, 0]
    block(hb_, (0, 1, 0), 0.9)
    side = 1 if len(ROPES) % 2 else -1
    jc += 1
    pin = belay(('fore_' if m is F else 'main_' if m is M_ else 'miz_') + SD[side])
    mp = m.sax(hb_[1] - 0.6, dx=-0.05, z=side * (float(m.spar_r(hb_[1] - 0.6)) + 0.08))
    rope(s['id'] + '_halyard', 'halyard', chainp(down(m, mp, pin, side, jc)[::-1], [mp, hb_], [hb_, head]), RUN, dyn=(s['id'], 'head'), lead=len(down(m, mp, pin, side, jc)))
    # downhaul: forecastle / mast pin -> block at the tack -> head
    if s['group'] == 'headsails':
        dp = belay('focsle_P'); via = plan.BS_STEM + bd * 0.4 + ju * (plan.BS_R + 0.12) + np.array([0, 0, -0.25])
        led(s['id'] + '_downhaul', 'downhaul', [sag(dp, via, 0.0), sag(via, tack + [0, 0.05, 0], None, k=0.01)], [tack + [0, 0.05, 0], head], 0.012, dyn=(s['id'], 'head'))
        block(tack + [0, 0.05, 0], (0, 1, 0), 0.7)
        sp_ = belay('focsle_S')
    else:
        lowm = F if m is M_ else M_
        dp = belay('fife_' + lowm.name)
        # down the after side of the mast through the lubber hole, not across the sails set on it
        jc += 1; ya = float(tack[1]) - 0.05
        ma_ = lowm.sax(ya, dx=-float(lowm.spar_r(ya)) - 0.14, z=side * 0.16); lh = lubber(lowm, side, jc)
        block(ma_, (0, 1, 0), 0.7)
        led(s['id'] + '_downhaul', 'downhaul', [sag(dp, lh, 0.0), [lh, ma_], [ma_, tack + [0, 0.05, 0]]], [tack + [0, 0.05, 0], head], 0.012, dyn=(s['id'], 'head'))
        block(tack + [0, 0.05, 0], (0, 1, 0), 0.7)
        sp_ = belay(('main_' if m is M_ else 'miz_') + 'S')
    lead = np.asarray(s['sheetLead'])
    block(lead + [0, 0.12, 0], (0, 1, 0), 1.0)
    led(s['id'] + '_sheet', 'sheet', [sag(sp_, lead + [0, 0.12, 0], 0.0)], sag(lead + [0, 0.12, 0], clew, None, k=0.01), 0.016, dyn=(s['id'], 'clew'))
    # tack lashing
    rope(s['id'] + '_tack', 'tack', [b + unit(a - b) * 0.15, tack], 0.014, 'tarred', dyn=(s['id'], 'tack'))

# ---- spanker gear
mz = Z
pk = gp; top_blk = Z.ax(Z.cap - 0.15, dx=-Z.head - 0.12)
block(top_blk, (0, 1, 0), 1.2)
for f in (0.55, 0.92):
    rope('spanker_peak_halyard_%d' % int(f * 100), 'halyard', sag(gt + gdir * 12.2 * f + [0, 0.1, 0], top_blk, 0.0), 0.016)
jc += 1
rope('spanker_peak_halyard_fall', 'halyard', down(Z, top_blk - [0, 0.2, 0], belay('fife_mizzen'), 1, jc), 0.014)
thb = Z.ax(Z.top - 0.5, dx=-float(Z.r_lower(Z.top - 0.5)) - 0.12)
block(thb, (0, 1, 0), 1.1)
rope('spanker_throat_halyard', 'halyard', chainp([gt + gdir * 0.3 + [0, 0.14, 0], thb], sag(thb, belay('fife_mizzen'), 0.0)), 0.016)
tl_top = Z.ax(Z.top + 0.6, dx=-Z.head - 0.1)
for side in (1, -1):
    rope('spanker_topping_lift_' + SD[side], 'topping_lift', sag(be - bdir * 1.2 + [0, 0.12, 0] + np.cross(bdir, [0, 1, 0]) * side * 0.14, tl_top + [0, 0, side * 0.2], None, k=0.012), 0.016)
    # vangs from the gaff peak to the quarters
    q = np.array([-28.6, float(hf.y_poop(-28.6)) + 1.02, side * float(np.interp(-28.6, plan._PR[:, 0], plan._PR[:, 2]))])
    rope('spanker_vang_' + SD[side], 'vang', chainp(sag(gp - gdir * 0.7, q, None, k=0.006 if side < 0 else 0.03), sag(q, belay('quarter_' + SD[side]), 0.0)), 0.014)
    block(q + [0, 0.1, 0], (0, 1, 0), 0.9)
    # boom sheet: two-fold purchase from the boom to the quarter
    bs = be - bdir * 2.2 - [0, 0.14, 0]
    qs = np.array([-29.9, float(hf.y_poop(-29.9)) + 0.35, side * 1.6])
    block(bs, (0, 1, 0), 1.3); block(qs, (0, 1, 0), 1.3)
    for o in (-0.05, 0.05):
        rope('spanker_sheet_%s' % SD[side], 'sheet', sag(bs + [o, -0.1, 0], qs + [o, 0.1, 0], None, k=0.004 if side < 0 else 0.03), 0.016)
    rope('spanker_sheet_fall_' + SD[side], 'sheet', sag(qs, belay('quarter_' + SD[side]), 0.0), 0.016)
rope('spanker_outhaul', 'sheet', [be - bdir * 0.15 + [0, 0.12, 0], sp_cl], 0.014, dyn=('spanker', 'clew'))
rope('spanker_tack', 'tack', [bg + bdir * 0.15 + [0, 0.12, 0], sp_tk], 0.014, 'tarred', dyn=('spanker', 'tack'))
rope('spanker_head_outhaul', 'halyard', [gp - gdir * 0.05 - [0, 0.07, 0], sp_pk], 0.012, dyn=('spanker', 'peak'))
# flag halyards
FLAGS = []
# the ensign halyard runs down to the boom end parallel to the leech, on the lee side of it, so the flag flies clear of the spanker
en_top = gp + gdir * 0.06 + np.array([-0.12, -0.09, 0.20]); en_bot = be + np.array([-0.25, 0.10, 0.45])
block(en_top, (0, 1, 0), 0.5)
ld_ = unit(sp_cl - sp_pk); e0 = en_top + ld_ * 0.2 + [-0.13, 0, 0.10]; e1 = e0 + ld_ * 1.9
rope('ensign_halyard', 'flag_halyard', chainp([en_top, e0], [e0, e1], sag(e1, en_bot, None, k=0.004)), 0.006)
FLAGS.append(dict(id='ensign', type='red_ensign', hoist=[e0, e1], fly=3.6, note='hoist[0] = upper corner; flies to leeward of the hoist line'))
tr = M_.ax(M_.truck + 0.02, dx=M_.dxg)
jc += 1
tr = tr + np.array([-0.09, 0.0, 0.10])                       # over the lee sheave of the truck, so the bunting does not blow through the pole
rope('house_flag_halyard', 'flag_halyard', chainp(sag(tr, lubber(M_, 1, jc), 0.0), sag(lubber(M_, 1, jc), belay('fife_main'), 0.0)), 0.006)
hd_ = unit(lubber(M_, 1, jc) - tr)
FLAGS.append(dict(id='house_flag', type='house', hoist=[tr + hd_ * 0.10, tr + hd_ * 1.35], fly=2.0, note='at the main truck'))

# ================================================================== mesh hardware
def block_tpl():
    t = Geo()
    a = np.linspace(-np.pi / 2, np.pi / 2, 7)
    prof = np.stack([np.cos(a) ** 0.8 * 0.085, np.sin(a) * 0.13], 1)
    t.lathe('wood_dark', prof, nseg=10, M=Sc(1.0, 1.0, 0.62), smooth=70)
    ang = np.linspace(0, 2 * np.pi, 13)[:-1]
    t.tube('iron', np.stack([0.089 * np.cos(ang), 0.134 * np.sin(ang), np.zeros(12)], 1), 0.012, nseg=4, closed=True, lm=False, sq=(1.0, 2.2))
    t.lathe('brass', [(0.0, -0.036), (0.045, -0.036), (0.045, 0.036), (0.0, 0.036)], nseg=8, M=Rx(math.pi / 2) @ Sc(1, 1.55, 1))
    return t
BT = block_tpl()
mats = []
for p, d, s in BLOCKS:
    yaw = rng.uniform(0, math.pi)
    mats.append(align_y(p, d if abs(d[1]) < 0.999 else (0, 1, 0)) @ Ry(yaw) @ Sc(s))
g.place(BT, mats)
# hanks of rope on the used pins
HK = parts.hank_tpl()
mats = []; seen = set()
for p, rail in HANKS:
    key = tuple(np.round(p, 3))
    if key in seen: continue
    seen.add(key)
    if rail.startswith('fife_'):
        m = {'fife_fore': F, 'fife_main': M_, 'fife_mizzen': Z}[rail]
        if abs(p[0] - (m.xd - 1.05)) < 1e-3: nrm = np.array([-1.0, 0, 0])
        else: nrm = np.array([0, 0, np.sign(p[2])])
    else:
        nrm = np.array([0, 0, -np.sign(p[2])])
    sc = rng.uniform(0.8, 1.08)
    Mh = frame(p + nrm * 0.105 + np.array([0, 0.03, 0]), ez=nrm, ey=(0, 1, 0)) @ Rz(rng.uniform(-0.07, 0.07)) @ Sc(sc, sc * rng.uniform(0.85, 1.1), 1.0)
    mats.append(Mh)
g.place(HK, mats)
print('blocks', len(BLOCKS), 'hanks', len(mats), 'pins used', {k: len(set(v)) for k, v in plan.PINS.used.items() if v})

# ================================================================== write
def J(o):
    if isinstance(o, dict): return {k: J(v) for k, v in o.items() if v is not None}
    if isinstance(o, (list, tuple)): return [J(v) for v in o]
    if isinstance(o, np.ndarray): return np.round(o.astype(float), 3).tolist()
    if isinstance(o, (float, np.floating)): return round(float(o), 3)
    if isinstance(o, (np.integer,)): return int(o)
    return o
def sail_area(s):
    c = {k: np.asarray(v, float) for k, v in s['corners'].items()}
    if s['type'] == 'square':
        w = 0.5 * (np.linalg.norm(c['headS'] - c['headP']) + np.linalg.norm(c['clewS'] - c['clewP']))
        h = np.linalg.norm(0.5 * (c['headP'] + c['headS']) - 0.5 * (c['clewP'] + c['clewS']))
        return float(w * h - 2 / 3 * s['roach'] * np.linalg.norm(c['clewS'] - c['clewP']))
    if s['type'] == 'stay': return float(0.5 * np.linalg.norm(np.cross(c['tack'] - c['head'], c['clew'] - c['head'])))
    return float(0.5 * np.linalg.norm(np.cross(c['peak'] - c['throat'], c['clew'] - c['throat'])) + 0.5 * np.linalg.norm(np.cross(c['tack'] - c['throat'], c['clew'] - c['throat'])))
for s in SAILS: s['area'] = round(sail_area(s), 2)
meta = dict(units='metres', frame='x forward (bow), y up from the design waterline, z starboard; P = port (-z), S = starboard (+z)',
            wind='from the port quarter: blows towards +x rotated %.0f deg towards +z; lee side = starboard' % plan.WIND_DEG)
# deck-level cordage authored with the fittings (boat gripes, davit falls, cask lashings, cat stoppers, bell lanyard)
_ff = os.path.join(HERE, 'build', 'ropes_fittings.json')
if os.path.exists(_ff):
    for r in json.load(open(_ff)):
        assert r['id'] not in IDS, r['id']; IDS.add(r['id']); ROPES.append(r)
json.dump(J(dict(meta=meta, ropes=ROPES)), open(os.path.join(ASSET, 'ropes.json'), 'w'), separators=(',', ':'))
sm = dict(meta, corners='square: headP headS clewP clewS | stay: head tack clew | gaff: throat peak tack clew',
          headLine='points the head (square, gaff) or luff (stay) is bent to, in order P->S / tack->head / throat->peak',
          roach='depth (m) of the upward arc of the foot at its middle', reefBands='fractions of the hoist measured from the head',
          furlTo='node = name of the furled mesh in ship.glb; a,b = line the sail is gathered to',
          grid='nu across the head, nv down the hoist (suggested cloth resolution)')
json.dump(J(dict(meta=sm, sails=SAILS, flags=FLAGS, braceAnglesDeg=plan.BRACE, yards={y.id: dict(centre=y.c, dir=y.d, fwd=y.f, length=y.L, dia=y.dia) for y in plan.ALL_YARDS})),
          open(os.path.join(ASSET, 'sails.json'), 'w'), separators=(',', ':'))
json.dump(J(dict(stays={k: [a, b] for k, (a, b) in STAYS.items()})), open(os.path.join(HERE, 'build', 'stays.json'), 'w'))
g.save(os.path.join(HERE, 'build', 'rigfit.npz'))
kinds = {}
for r in ROPES: kinds[r['kind']] = kinds.get(r['kind'], 0) + 1
print('ropes', len(ROPES), kinds)
print('sails', len(SAILS), 'total area %.0f m2' % sum(s['area'] for s in SAILS))
for s in SAILS: print('  %-28s %-6s area %6.1f roach %.2f cloths %d' % (s['id'], s['type'], s['area'], s['roach'], s['cloths']))

# ---- clearance report: where stays / shrouds / braces cross the rest surface of the square sails
bad = 0
for s in SAILS:
    if s['type'] != 'square': continue
    c = {k: np.asarray(v, float) for k, v in s['corners'].items()}
    n = np.asarray(s['normal'], float)
    hy = 0.5 * (c['headP'][1] + c['headS'][1]); cy = 0.5 * (c['clewP'][1] + c['clewS'][1])
    def sd(X):
        v = np.clip((hy - X[1]) / (hy - cy), 0, 1)
        a = c['headP'] + (c['clewP'] - c['headP']) * v; b = c['headS'] + (c['clewS'] - c['headS']) * v
        e = b - a; u = float((X - a) @ e / (e @ e))
        P = a + e * u
        foot = cy + s['roach'] * (1 - (2 * u - 1) ** 2)
        inside = (0.02 < u < 0.98) and (foot + 0.05 < X[1] < hy - 0.2)
        return float((X - P) @ n), inside, u
    for r in ROPES:
        if r['kind'] not in ('stay', 'brace', 'backstay', 'shroud', 'lift', 'halyard'): continue
        if r['id'].startswith(s['yard']): continue
        P = np.asarray(r['points'])
        for i in range(len(P) - 1):
            ts = np.linspace(0, 1, max(int(np.linalg.norm(P[i + 1] - P[i]) / 0.15), 2))
            prev = None
            for t in ts:
                X = P[i] + (P[i + 1] - P[i]) * t
                d, ins, u = sd(X)
                if prev is not None and ins and prev[1] and d * prev[0] < 0:
                    bad += 1; print('  CROSS %-24s by %-34s at u=%.2f y=%.2f' % (s['id'], r['id'], u, X[1]))
                prev = (d, ins)
print('crossings', bad)
