# Stage 03: decks (nibbed planking, margin planks, waterways), break bulkheads, rails, hatches, deckhouses,
# cabin trunk, skylight, companionway.
import sys, os, json, numpy as np, math
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, 'lib'))
import geo, hullform as hf, plan, parts
from geo import *
from hullform import *
from parts import *

g = Geo('deck', seed=31)
LIGHTS = []
PW = 1.6 / 12        # plank width = one of the 12 plank rows of the deck texture
MW = 0.24            # margin plank
WW = 0.26            # waterway
GAP = 0.005          # caulked seam between plank ends and the margin plank
rng = np.random.default_rng(7)
UVT = np.array(TILE['deck'])

def up_normal(yfun, x, z):
    e = 0.02
    dx = (yfun(x + e, z) - yfun(x - e, z)) / (2 * e); dz = (yfun(x, z + e) - yfun(x, z - e)) / (2 * e)
    return unit(np.stack([-dx, np.ones_like(dx), -dz], -1))

def plank_region(xa, xb, zin, yfun, step=0.9, dark_under=True, mw=None):
    """nibbed deck planking + margin plank for a deck region. zin(x) = inner edge of the margin plank (>=0).
    mw = margin plank width (default MW); wider where its outer edge has to tuck under a covering board."""
    mw = MW if mw is None else mw
    xs = np.linspace(xa, xb, 6000); zz = np.maximum(zin(xs), 0.0)
    K = int(np.ceil(zz.max() / PW)) + 1
    V = []; N = []; UV = []; Tr = []; nv = 0
    special = [xa, xb]; teeth = []
    zmax = zz.max() + mw + 0.3
    for k in range(0, K + 1):
        zi_ = max((k - 0.5) * PW, 0.0); zo_ = (k + 0.5) * PW
        nibz = zi_ + PW / 3 if k > 0 else PW / 5
        ok = zz >= nibz
        if not ok.any(): continue
        i0 = int(np.argmax(ok)); i1 = len(ok) - 1 - int(np.argmax(ok[::-1]))
        xL, xR = xs[i0], xs[i1]
        full = zz >= zo_
        if full.any(): xfL = xs[int(np.argmax(full))]; xfR = xs[len(full) - 1 - int(np.argmax(full[::-1]))]
        else: xfL = xfR = 0.5 * (xL + xR)
        nibL = xL > xa + 1e-3; nibR = xR < xb - 1e-3
        xl = xL + (0.006 if nibL else 0); xr = xR - (0.006 if nibR else 0)
        xv = np.unique(np.concatenate([np.linspace(xl, xr, max(2, int((xr - xl) / step) + 1)), np.linspace(xl, max(xfL, xl), 5), np.linspace(min(xfR, xr), xr, 5)]))
        zout = np.maximum(np.minimum(zo_, zin(xv) - GAP), zi_ + 0.012)
        for side in ((1,) if k == 0 else (1, -1)):
            row = int(rng.integers(0, 12)); uoff = rng.random() * 6.4
            if k == 0:
                za = -np.minimum(zo_, zin(xv) - GAP); zb = -za
            else:
                za = np.full_like(xv, zi_) * side; zb = zout * side
            A = np.stack([xv, yfun(xv, za), za], 1); B = np.stack([xv, yfun(xv, zb), zb], 1)
            n = len(xv)
            V += [A, B]; N += [up_normal(yfun, xv, za), up_normal(yfun, xv, zb)]
            va = row * PW + (0.0 if k > 0 else 0.0) + np.zeros(n); vb = row * PW + np.abs(zb - za)
            UV += [np.stack([xv + uoff, va], 1), np.stack([xv + uoff, vb], 1)]
            ia = nv + np.arange(n - 1); ib = nv + n + np.arange(n - 1)
            q = np.stack([ia, ib, ib + 1, ia + 1], 1) if (side > 0) else np.stack([ia, ia + 1, ib + 1, ib], 1)
            Tr.append(q2t(q)); nv += 2 * n
        # teeth of the margin plank at the nibbed ends
        if k > 0:
            if nibL:
                below = zz[:i0] >= zi_
                xe = xs[int(np.argmax(below))] if below.any() else xa
                teeth.append((xL, xe, zi_))
            if nibR:
                below = zz[i1:] >= zi_
                xe = xs[i1 + len(below) - 1 - int(np.argmax(below[::-1]))] if below.any() else xb
                teeth.append((xR, xe, zi_))
            special += [xL, xR]
    for (xn, xe, zi_) in teeth: special += list(np.linspace(xn, xe, 4))
    mx = np.unique(np.concatenate([np.linspace(xa, xb, int((xb - xa) / 0.3) + 2), np.clip(special, xa, xb)]))
    zi = np.maximum(zin(mx), 0.0); zo = np.maximum(zin(mx) + mw, 0.0)
    keep = zo > 1e-4
    mxk, zik, zok = mx[keep], zi[keep], zo[keep]
    mrow = 5
    def mv(z, zref): return (mrow + 0.08 + 0.84 * np.clip((z - zref + PW) / (mw + PW), 0, 1)) * PW
    for side in (1, -1):
        A = np.stack([mxk, yfun(mxk, side * zik), side * zik], 1); B = np.stack([mxk, yfun(mxk, side * zok), side * zok], 1)
        n = len(mxk); uoff = rng.random() * 6.4
        V += [A, B]; N += [up_normal(yfun, mxk, side * zik), up_normal(yfun, mxk, side * zok)]
        UV += [np.stack([mxk + uoff, mv(zik, zik)], 1), np.stack([mxk + uoff, mv(zok, zik)], 1)]
        ia = nv + np.arange(n - 1); ib = nv + n + np.arange(n - 1)
        q = np.stack([ia, ib, ib + 1, ia + 1], 1) if side > 0 else np.stack([ia, ia + 1, ib + 1, ib], 1)
        Tr.append(q2t(q)); nv += 2 * n
        for (xn, xe, zi_) in teeth:
            lo, hi = min(xn, xe), max(xn, xe)
            sel = np.nonzero((mxk >= lo - 1e-9) & (mxk <= hi + 1e-9))[0]
            if len(sel) < 2: continue
            cx = mxk[sel]; cz = np.maximum(zin(cx), zi_)
            apex = np.array([xn, float(yfun(xn, side * zi_)), side * zi_])
            pts = np.stack([cx, yfun(cx, side * cz), side * cz], 1)
            V += [apex[None], pts]; N += [up_normal(yfun, np.array([xn]), np.array([side * zi_])), up_normal(yfun, cx, side * cz)]
            UV += [np.array([[xn + uoff, mv(zi_, float(zin(xn)))]]), np.stack([cx + uoff, mv(cz, zin(cx))], 1)]
            m = len(sel); i = nv + 1 + np.arange(m - 1)
            tri = np.stack([np.full(m - 1, nv), i, i + 1], 1)
            p = np.concatenate([apex[None], pts]); t0 = tri[len(tri) // 2] - nv
            if np.cross(p[t0[1]] - p[t0[0]], p[t0[2]] - p[t0[0]])[1] < 0: tri = tri[:, ::-1]
            Tr.append(tri); nv += m + 1
    V = np.concatenate(V); N = np.concatenate(N); UV = np.concatenate(UV) / UVT; Tr = np.concatenate(Tr)
    LM = np.stack([V[:, 0] - xa, V[:, 2] + zmax], 1)
    half = V[:, 0] > 0.5 * (xa + xb)
    g.add('deck', V, Tr, UV, N=N, LM=LM, CH=np.zeros(len(V), np.int64), uv_metres=False)
    if dark_under:   # tarred underlay showing through the open seams at the nibs
        ux = np.linspace(xa, xb, int((xb - xa) / 0.5) + 2)
        ze = np.maximum(zin(ux) + mw - 0.03, 0.0)
        P = np.stack([np.stack([ux, yfun(ux, s * ze) - 0.012, s * ze], 1) for s in (-1, 0, 1)], 1)
        g.grid('paint_black', P, flip=True, smooth=180, C=(0.25, 0.22, 0.18), lm=False)

# ------------------------------------------------------------------ main deck
zb_main = lambda x: bulwark_in(x)
zin_main = lambda x: bulwark_in(x) - WW - MW
plank_region(X_PB - 0.35, X_FO + 0.35, zin_main, lambda x, z: y_deck(x, z))
# waterway along the bulwark foot
xw = np.linspace(X_PB - 0.3, X_FO + 0.3, 130)
ww_sec = np.array([[-WW, -0.03], [0.01, -0.03], [0.01, 0.085], [-0.045, 0.085], [-WW + 0.035, 0.04], [-WW, 0.025]])
for side in (1, -1):
    zbw = zb_main(xw)
    path = np.stack([xw, y_deck(xw, zbw), side * zbw], 1)
    if side < 0: path = path[::-1]
    g.sweep('wood_teak', ww_sec, path, up=(0, 1, 0), side=(0, 0, side), caps=(False, False), smooth=40, lm_split=2, C=(0.82, 0.78, 0.7))

# ------------------------------------------------------------------ forecastle deck
RAIL_FO = rail_inset(0.19)
_ef = edge_fn(RAIL_FO)
X_FO_TIP = float(RAIL_FO[np.argmax(RAIL_FO[:, 0]), 0])
zin_fo = lambda x: _ef(np.asarray(x, float)) - MW
# the margin plank runs 45 mm in under the rounded inner edge of the rail cap / covering board (no open seam there)
plank_region(X_FO - 0.12, X_FO_TIP - 0.02, zin_fo, lambda x, z: y_fo(x, z), mw=MW + 0.045)
# ------------------------------------------------------------------ poop deck
RAIL_PO = rail_inset(BULW_T + 0.17)
_ep = edge_fn(RAIL_PO)
X_PO_END = float(RAIL_PO[:, 0].min())
zin_poop = lambda x: _ep(np.asarray(x, float)) - MW
plank_region(X_PO_END + 0.01, X_PB + 0.12, zin_poop, lambda x, z: y_poop(x, z))
# poop waterway (covering board inside the toe bulwark)
pw_path = rail_inset(BULW_T - 0.005)
ok = pw_path[:, 0] <= X_PB + 0.1
pp = pw_path[ok]; pp = pp.copy(); pp[:, 1] = y_poop(pp[:, 0], pp[:, 2])
nrm = hf.hullgrid().top_normals()[:, -1][ok].copy(); nrm[:, 1] = 0; nrm = unit(nrm)
sec_pw = np.array([[-0.185, -0.03], [0.01, -0.03], [0.01, 0.05], [-0.03, 0.05], [-0.16, 0.03], [-0.185, 0.02]])
sbw = Geo('w'); sbw.sweep('wood_teak', sec_pw, pp, up=(0, 1, 0), side=nrm, caps=(False, True), smooth=40, C=(0.82, 0.78, 0.7))
g.place(sbw, [I4, MIRZ])

# ------------------------------------------------------------------ break bulkheads
def bulkhead(x, ylo, yhi, zb, facing, mat, frame_mat, doors, lights_at=(), tag=''):
    """transverse bulkhead across the ship at x; facing = +1 looks forward, -1 looks aft."""
    zs = np.linspace(-zb, zb, 25)
    P = np.stack([np.stack([np.full_like(zs, x), ylo(zs) - 0.03, zs], 1), np.stack([np.full_like(zs, x), yhi(zs), zs], 1)], 1)
    g.grid(mat, P, flip=(facing > 0), smooth=180)
    ex = np.array([0, 0, -1.0 * facing])
    rt = 0.024
    # stiles
    zst = np.linspace(-zb + 0.06, zb - 0.06, int(2 * zb / 0.66) + 1)
    for z in zst:
        if any(abs(z - dz) < dw / 2 + 0.07 for dz, dw, dh in doors): continue
        h = float(yhi(z) - ylo(z))
        M = frame(np.array([x, float(ylo(z)), z]), ex=ex, ey=(0, 1, 0))
        # stiles are tenoned between the rails and sit 3 mm back from them (no coplanar faces)
        y0s = 0.14 - 0.012; y1s = h - 0.12 + 0.012; st = rt - 0.003
        g.box(frame_mat, (0.09, y1s - y0s, st), M=M @ T(0, 0.5 * (y0s + y1s), st / 2), bevel=0.006, skip=('-z', '-y', '+y'), lm=False)
    # top and bottom rails following the camber in short lengths
    zr = np.linspace(-zb, zb, 9)
    for a, b in zip(zr[:-1], zr[1:]):
        for yy, hh in ((lambda z: ylo(z) + 0.07, 0.14), (lambda z: yhi(z) - 0.06, 0.12)):
            p0 = np.array([x, float(yy(a)), a]); p1 = np.array([x, float(yy(b)), b])
            M = frame((p0 + p1) / 2, ex=(p1 - p0) * (-facing), ez=(facing, 0, 0))
            g.box(frame_mat, (np.linalg.norm(p1 - p0) + 0.004, hh, rt), M=M @ T(0, 0, rt / 2), bevel=0.008, skip=('-z',), lm=False)
    for dz, dw, dh in doors:
        M = frame(np.array([x, float(ylo(dz)) + 0.10, dz]), ex=ex, ey=(0, 1, 0))
        door(g, M, w=dw, h=dh)
    for k, lz in enumerate(lights_at):
        M = frame(np.array([x, float(0.5 * (ylo(lz) + yhi(lz))) + 0.08, lz]), ex=ex, ey=(0, 1, 0)) @ T(0, 0, 0.004)
        port_light(g, M, R=0.11, lights=LIGHTS, lid='%s_%d' % (tag, k))

zb = float(bulwark_in(X_FO)) + 0.02
bulkhead(X_FO, lambda z: y_deck(X_FO, z), lambda z: y_fo(X_FO, z) - 0.05, zb, -1, 'paint_white', 'paint_white',
         doors=[(-1.55, 0.62, 1.12), (1.55, 0.62, 1.12)], lights_at=(), tag='focsle_bh')
zb = float(bulwark_in(X_PB)) + 0.02
bulkhead(X_PB, lambda z: y_deck(X_PB, z), lambda z: y_poop(X_PB, z) - 0.05, zb, +1, 'wood_teak', 'wood_teak',
         doors=[(-1.45, 0.60, 0.82), (1.45, 0.60, 0.82)], lights_at=(-0.45, 0.45), tag='poop_bh')
# nosings (deck edge beams) at the breaks
for x, yfun, zbb in ((X_FO - 0.10, y_fo, float(_ef(X_FO)) + 0.02), (X_PB + 0.10, y_poop, float(_ep(X_PB)) + MW)):
    zs = np.linspace(-zbb, zbb, 21)
    path = np.stack([np.full_like(zs, x), yfun(x, zs) - 0.055, zs], 1)
    g.sweep('wood_teak', rrect(0.14, 0.13, 0.02, 2), path, up=(0, 1, 0), smooth=50)

# ------------------------------------------------------------------ rails: forecastle (iron stanchions, two rods) and poop (teak balusters)
ST = iron_stanchion_tpl(0.95)
def resample_x(poly, xs):
    o = np.argsort(poly[:, 0]); return np.stack([np.interp(xs, poly[o, 0], poly[o, k]) for k in range(3)], 1)
def arc_resample(poly, step):
    return resample(poly, step=step)
fo_edge = rail_inset(0.075)
fo_edge = fo_edge[fo_edge[:, 0] >= X_FO - 0.05]
fo_edge = fo_edge[fo_edge[:, 0] <= X_FO_TIP - 0.55]
fo_edge[:, 1] = y_top(fo_edge[:, 0]) + 0.075
fo_pts = arc_resample(fo_edge, 1.28)
mats = []
for p in fo_pts:
    for s in (1, -1): mats.append(T(p[0], p[1], s * p[2]))
# along the break, leaving the ladder ways open
LAD_FO = 2.65; LAD_PO = 3.05
zbr = float(_ef(X_FO)) + 0.1
brk = [z for z in np.linspace(-zbr + 0.35, zbr - 0.35, 9) if not (LAD_FO - 0.42 < abs(z) < LAD_FO + 0.42)]
brk = sorted(set([round(z, 3) for z in brk] + [s * (LAD_FO - 0.45) for s in (1, -1)] + [s * (LAD_FO + 0.45) for s in (1, -1)]))
for z in brk: mats.append(T(X_FO - 0.04, float(y_fo(X_FO, z)), z))
g.place(ST, mats)
for hgt in (0.48, 0.93):
    fine = arc_resample(fo_edge, 0.4)
    for s in (1, -1):
        g.tube('iron', fine * [1, 1, s] + [0, hgt, 0], 0.011, nseg=5, lm=False)
    segs = [[z for z in brk if z < -LAD_FO], [z for z in brk if -LAD_FO < z < LAD_FO], [z for z in brk if z > LAD_FO]]
    for sg in segs:
        if len(sg) >= 2:
            pts = [[X_FO - 0.04, float(y_fo(X_FO, z)) + hgt, z] for z in sg]
            if sg[0] < -LAD_FO or sg[-1] > LAD_FO:   # join to the side rail
                e = fo_edge[np.argmin(fo_edge[:, 0])]
                pts = ([[e[0], e[1] + hgt, -e[2]]] + pts) if sg[0] < 0 else (pts + [[e[0], e[1] + hgt, e[2]]])
            g.tube('iron', pts, 0.011, nseg=5, lm=False)
# forecastle pin rails (teak plank between the stanchions, headsail gear belays here)
for s in (1, -1):
    xs = np.linspace(21.75, 25.45, 12)
    pth = np.stack([xs, y_fo(xs) + 0.815, s * (hb(xs, y_top(xs)) - 0.12)], 1)
    if s < 0: pth = pth[::-1]
    g.sweep('wood_teak', rrect(0.15, 0.05, 0.012, 2), pth, up=(0, 1, 0), side=(0, 0, s), smooth=50, lm=False)

# poop rail: turned teak balusters on the toe-bulwark capping, teak cap rail
po_edge = rail_inset(0.062)
po_edge = po_edge[po_edge[:, 0] <= X_PB + 0.02]
base_y = y_top(np.maximum(po_edge[:, 0], XTAFF)) + 0.06
po_edge[:, 1] = base_y
rail_y = lambda x, z: y_poop(x, z) + 0.93
po_pts = arc_resample(po_edge, 0.40)
BAL = {}
mats = []
for p in po_pts[1:]:
    hgt = float(rail_y(p[0], p[2])) - 0.06 - p[1]
    key = round(hgt, 2)
    for s in (1, -1): BAL.setdefault(key, []).append(T(p[0], p[1], s * p[2]))
BAL.setdefault(round(float(rail_y(po_pts[0][0], 0)) - 0.06 - po_pts[0][1], 2), []).append(T(*po_pts[0]))
for key, ms in BAL.items(): g.place(baluster_tpl(key), ms)
cap = arc_resample(po_edge, 0.22); cap[:, 1] = rail_y(cap[:, 0], cap[:, 2]) - 0.035
sbw = Geo('w'); sbw.sweep('wood_teak', rrect(0.15, 0.07, 0.022, 3), cap, up=(0, 1, 0), caps=(False, True), smooth=50, lm_split=1)
g.place(sbw, [I4, MIRZ])
# rail across the poop break
zbr = float(po_edge[np.argmax(po_edge[:, 0]), 2])
zsb = [z for z in np.arange(-zbr + 0.2, zbr - 0.1, 0.40) if not (LAD_PO - 0.40 < abs(z) < LAD_PO + 0.40)]
bt = baluster_tpl(0.86)
g.place(bt, [T(X_PB + 0.06, float(y_poop(X_PB, z)), z) for z in zsb])
for a, b in ((-zbr, -LAD_PO - 0.42), (-LAD_PO + 0.42, LAD_PO - 0.42), (LAD_PO + 0.42, zbr)):
    zs = np.linspace(a, b, 8)
    g.sweep('wood_teak', rrect(0.15, 0.07, 0.022, 3), np.stack([np.full_like(zs, X_PB + 0.06), y_poop(X_PB, zs) + 0.895, zs], 1), up=(0, 1, 0), smooth=50, lm=False)
# newel posts at the ladder heads
for s in (1, -1):
    for dz in (-0.42, 0.42):
        g.box('wood_teak', (0.09, 0.98, 0.09), M=T(X_PB + 0.06, float(y_poop(X_PB, s * (LAD_PO + dz))), s * (LAD_PO + dz)), base=True, bevel=0.012, lm=False)
        g.ball('brass', 0.045, M=T(X_PB + 0.06, float(y_poop(X_PB, s * (LAD_PO + dz))) + 1.01, s * (LAD_PO + dz)), n=8)
# ladders at the breaks
for s in (1, -1):
    ladder(g, [X_FO - 0.14, float(y_fo(X_FO, s * LAD_FO)) - 0.02, s * LAD_FO], [X_FO - 1.05, float(y_deck(X_FO - 1.05, s * LAD_FO)), s * LAD_FO])
    ladder(g, [X_PB + 0.14, float(y_poop(X_PB, s * LAD_PO)) - 0.02, s * LAD_PO], [X_PB + 0.85, float(y_deck(X_PB + 0.85, s * LAD_PO)), s * LAD_PO])

# ------------------------------------------------------------------ hatches
def hatch(d, tag):
    L = d['x1'] - d['x0']; w = d['w']; h = d['h']; xc = 0.5 * (d['x0'] + d['x1'])
    M = deck_frame(xc, 0, sink=0.03)
    ct = 0.11
    for (cx, cz, sx, sz) in ((0, w / 2 - ct / 2, L, ct), (0, -w / 2 + ct / 2, L, ct), (L / 2 - ct / 2, 0, ct, w - 2 * ct), (-L / 2 + ct / 2, 0, ct, w - 2 * ct)):
        g.box('wood_teak', (sx, h + 0.03, sz), M=M @ T(cx, 0, cz), base=True, bevel=0.012, skip=('-y',), C=(0.7, 0.66, 0.6))
    # tarpaulin: crowned top with a soft edge roll, skirts down the coaming
    nu, nv = 25, 21
    u = np.linspace(-1, 1, nu); v = np.linspace(-1, 1, nv); U, Vv = np.meshgrid(u, v, indexing='ij')
    ext = 0.018
    def edge(t, half):          # flat top then rolls over the edge and hangs down
        a = np.abs(t); flat = 0.86
        s = np.clip((a - flat) / (1 - flat), 0, 1)
        pos = np.sign(t) * (np.minimum(a, flat) / flat * (half - 0.03) + (0.03 + ext) * np.sin(s * np.pi / 2))
        drop = 0.03 * (1 - np.cos(s * np.pi / 2)) + 0.20 * np.clip((s - 0.55) / 0.45, 0, 1) ** 1.0 * 0
        return pos, s
    px, sx_ = edge(U, L / 2); pz, sz_ = edge(Vv, w / 2)
    crown = 0.05 * (1 - (px / (L / 2)) ** 2) * (1 - (pz / (w / 2)) ** 2)
    wr = 0.006 * (vnoise(px * 3.1 + 7 * xc, pz * 3.3, 4, 3) - 0.5) * 2
    roll = np.maximum(sx_, sz_)
    # three layers of canvas lie 12 mm proud of the hatch boards / coaming; no wrinkles where it is pulled over the edge
    py = h + 0.03 + 0.012 + crown + wr * (1 - roll) - 0.03 * (1 - np.cos(roll * np.pi / 2))
    P = np.stack([px, py, pz], -1)
    TARP = (0.30, 0.29, 0.26)
    g.grid('canvas', xf(M, P.reshape(-1, 3)).reshape(nu, nv, 3), np.stack([px, pz], -1), flip=True, smooth=180, C=TARP)
    sk = 0.26
    for (cx, cz, sx, sz, nx_, nz_) in ((0, w / 2 + ext, L + 2 * ext, 0.014, 0, 1), (0, -w / 2 - ext, L + 2 * ext, 0.014, 0, -1), (L / 2 + ext, 0, 0.014, w + 2 * ext, 1, 0), (-L / 2 - ext, 0, 0.014, w + 2 * ext, -1, 0)):
        g.box('canvas', (sx, sk, sz), M=M @ T(cx, h + 0.016 - sk, cz), base=True, bevel=0.004, C=TARP, lm=True)      # the rolled edge (ends at h + 0.012) dives into the top of the skirt
        # batten bar, cleats and wedges
        blen = (sx if nx_ == 0 else sz) - 0.06
        Mb = M @ T(cx + nx_ * 0.016, h - 0.10, cz + nz_ * 0.016)
        g.box('iron', ((blen, 0.055, 0.012) if nx_ == 0 else (0.012, 0.055, blen)), M=Mb, bevel=0.003, lm=False)
        nc = max(2, int(blen / 0.55))
        for t in np.linspace(-blen / 2 + 0.18, blen / 2 - 0.18, nc):
            ox, oz = (t, 0) if nx_ == 0 else (0, t)
            Mc = M @ T(cx + nx_ * 0.04 + ox, h - 0.10, cz + nz_ * 0.04 + oz)
            g.box('iron', ((0.05, 0.11, 0.045) if nx_ == 0 else (0.045, 0.11, 0.05)), M=Mc, bevel=0.004, lm=False)
            Mw = M @ T(cx + nx_ * 0.032 + ox + (0.03 if nx_ == 0 else 0), h - 0.10, cz + nz_ * 0.032 + oz + (0.03 if nz_ == 0 else 0))
            g.box('wood_teak', ((0.17, 0.04, 0.022) if nx_ == 0 else (0.022, 0.04, 0.17)), M=Mw, bevel=0.003, lm=False, C=(0.9, 0.85, 0.75), taper=(1.0, 1.0))
    # ring bolts at the corners
    for sx in (-1, 1):
        for sz in (-1, 1):
            a = np.linspace(0, 2 * np.pi, 9)[:-1]
            c = xf(M, np.array([[sx * (L / 2 + 0.16), 0.05, sz * (w / 2 + 0.16)]]))[0]
            g.tube('iron', c + np.stack([0.035 * np.cos(a), 0.035 * np.sin(a) * 0.3, 0.035 * np.sin(a)], 1), 0.008, nseg=4, closed=True, lm=False)
hatch(plan.HATCH_F, 'fore'); hatch(plan.HATCH_M, 'main'); hatch(plan.HATCH_A, 'after')

# ------------------------------------------------------------------ deckhouses
def roof(M, L, w, y, rise=0.07, ov=0.09, th=0.06, mat='paint_white'):
    n = 11
    a = np.linspace(-w / 2 - ov, w / 2 + ov, n)
    topc = y + th + rise * (1 - (a / (w / 2 + ov)) ** 2)
    sec = np.concatenate([np.stack([a, topc], 1)[::-1], [[-w / 2 - ov, y], [w / 2 + ov, y]]])   # CCW in (side, up)
    sec[0, 1] -= 0.0
    path = xf(M, np.array([[-L / 2 - ov, 0, 0], [L / 2 + ov, 0, 0]]))
    up_ = M[:3, 1]
    g.sweep(mat, sec, path, up=up_, side=M[:3, 2], smooth=30)
    # teak moulding under the roof edge
    for s in (1, -1):
        p = xf(M, np.array([[-L / 2 - ov + 0.02, y - 0.03, s * (w / 2 + 0.012)], [L / 2 + ov - 0.02, y - 0.03, s * (w / 2 + 0.012)]]))
        g.sweep('wood_teak', rrect(0.05, 0.07, 0.015, 2), p, up=up_, smooth=50, lm=False)
    for s in (1, -1):
        p = xf(M, np.array([[s * (L / 2 + 0.012), y - 0.03, -w / 2 - 0.02], [s * (L / 2 + 0.012), y - 0.03, w / 2 + 0.02]]))
        g.sweep('wood_teak', rrect(0.05, 0.07, 0.015, 2), p, up=up_, smooth=50, lm=False)

def deckhouse(d, tag, doors_side, lights_side, doors_end=(), lights_end=(), rail=True):
    L = d['x1'] - d['x0']; w = d['w']; h = d['h']; xc = 0.5 * (d['x0'] + d['x1'])
    M0 = deck_frame(xc, 0, sink=0.05)
    R = M0[:3, :3]
    def wall(o_local, ex_local, wlen, doors, lights, wtag):
        o = xf(M0, np.array([o_local]))[0]; ex = R @ np.array(ex_local, float); ey = R[:, 1]
        spans = [(u - dw / 2 - 0.1, u + dw / 2 + 0.1) for u, dw, dh in doors]
        Mw = panel_wall(g, 'wood_teak', o, ex, ey, wlen, h + 0.05, skip_spans=spans, ny=2, base=0.16, top=0.12, panel_c=(0.88, 0.84, 0.78))
        for u, dw, dh in doors: door(g, Mw @ T(u, 0.16, 0), w=dw, h=dh)
        for k, (u, v) in enumerate(lights): port_light(g, Mw @ T(u, v, 0.024), R=0.115, lights=LIGHTS, lid='%s_%s_%d' % (tag, wtag, k))
        return Mw
    wall((-L / 2, 0, w / 2), (1, 0, 0), L, doors_side, lights_side, 'S')
    wall((L / 2, 0, -w / 2), (-1, 0, 0), L, [(L - u, dw, dh) for u, dw, dh in doors_side], [(L - u, v) for u, v in lights_side], 'P')
    wall((L / 2, 0, w / 2), (0, 0, -1), w, [], lights_end, 'F')
    wall((-L / 2, 0, -w / 2), (0, 0, 1), w, doors_end, [], 'A')
    # corner posts
    for sx in (-1, 1):
        for sz in (-1, 1):
            g.box('wood_teak', (0.11, h + 0.05, 0.11), M=M0 @ T(sx * (L / 2 + 0.005), 0, sz * (w / 2 + 0.005)), base=True, bevel=0.015, skip=('-y', '+y'))
    roof(M0, L, w, h + 0.05)
    if rail:   # grab rail along the roof edge on little brass stanchions
        for s in (1, -1):
            xsr = np.linspace(-L / 2 + 0.3, L / 2 - 0.3, max(3, int(L / 1.2)))
            pts = xf(M0, np.stack([xsr, np.full_like(xsr, h + 0.05 + 0.06 + 0.18), np.full_like(xsr, s * (w / 2 - 0.06))], 1))
            g.tube('brass', pts, 0.013, nseg=6, lm=False)
            for p in pts: g.tube('brass', [p - M0[:3, 1] * 0.19, p], 0.010, nseg=5, lm=False)
    return M0, L, w, h + 0.05
M_HF, L_HF, W_HF, H_HF = deckhouse(plan.HOUSE_F, 'house_f', doors_side=[(1.25, 0.66, 1.62), (5.65, 0.66, 1.62)],
                                   lights_side=[(2.65, 1.25), (3.9, 1.25), (6.75, 1.25)], lights_end=[(1.2, 1.25), (3.1, 1.25)], doors_end=[(2.15, 0.66, 1.62)])
M_HA, L_HA, W_HA, H_HA = deckhouse(plan.HOUSE_A, 'house_a', doors_side=[(1.0, 0.66, 1.62)], lights_side=[(2.3, 1.25), (3.5, 1.25)],
                                   lights_end=[(1.2, 1.25), (2.8, 1.25)], doors_end=[(2.0, 0.66, 1.62)])
# galley funnel (Charlie Noble) on the forward house, aft end
cf = xf(M_HF, np.array([[-L_HF / 2 + 1.15, H_HF + 0.10, 0.95]]))[0]
g.lathe('iron', [(0.17, 0.0), (0.17, 0.03), (0.105, 0.06), (0.10, 1.25), (0.125, 1.27), (0.125, 1.31), (0.10, 1.33)], nseg=22, M=T(*cf), lm=True)
g.lathe('iron', [(0.10, 1.33), (0.09, 1.33), (0.09, 0.9)], nseg=22, M=T(*cf), C=(0.2, 0.2, 0.2))
g.tube('iron', [cf + [-0.26, 1.44, 0], cf + [0.26, 1.44, 0]], 0.115, nseg=12, lm=False)        # H-cap cross pipe
g.tube('iron', [cf + [0, 1.30, 0], cf + [0, 1.44, 0]], 0.10, nseg=12, lm=False, caps=(False, False))
for sx in (-0.26, 0.26):
    g.tube('iron', [cf + [sx, 1.28, 0], cf + [sx, 1.62, 0]], 0.085, nseg=10, lm=False)

# ------------------------------------------------------------------ poop: cabin trunk with skylight, companionway
def skylight(M, L, w, hc=0.22, pitch=0.24, tag='sky', mat='wood_teak'):
    ct = 0.07
    for (cx, cz, sx, sz) in ((0, w / 2 - ct / 2, L, ct), (0, -w / 2 + ct / 2, L, ct), (L / 2 - ct / 2, 0, ct, w - 2 * ct), (-L / 2 + ct / 2, 0, ct, w - 2 * ct)):
        g.box(mat, (sx, hc, sz), M=M @ T(cx, 0, cz), base=True, bevel=0.01, skip=('-y',))
    # gable ends
    for s in (1, -1):
        g.prism(mat, [[-w / 2, hc - 0.005], [w / 2, hc - 0.005], [0, hc + pitch]], ct, M=M @ T(s * (L / 2 - ct / 2), 0, 0) @ Ry(math.pi / 2), bevel=0.006)
    # ridge
    g.box(mat, (L + 0.04, 0.05, 0.07), M=M @ T(0, hc + pitch + 0.005, 0), bevel=0.01, lm=False)
    slope = math.atan2(pitch, w / 2); sl = math.hypot(pitch, w / 2)
    nleaf = max(2, int(round(L / 0.62)))
    for s in (1, -1):
        Ml = M @ T(0, hc + pitch / 2 + 0.012, s * w / 4) @ Rx(s * slope)
        fl = (L - 0.02) / nleaf
        for k in range(nleaf):
            cx = -L / 2 + 0.01 + fl * (k + 0.5)
            fr = 0.05
            for (ox, oz, sx, sz) in ((0, sl / 2 - fr / 2, fl - 0.01, fr), (0, -sl / 2 + fr / 2, fl - 0.01, fr), (fl / 2 - fr / 2 - 0.005, 0, fr, sl - 2 * fr), (-fl / 2 + fr / 2 + 0.005, 0, fr, sl - 2 * fr)):
                g.box(mat, (sx, 0.04, sz), M=Ml @ T(cx + ox, 0, oz), bevel=0.006, lm=False)
            g.box('glow', (fl - 2 * fr - 0.005, 0.008, sl - 2 * fr), M=Ml @ T(cx, 0.0, 0), skip=('-y',), lm=False)
            pc = xf(Ml, np.array([[cx, 0.01, 0]]))[0]
            LIGHTS.append(dict(id='%s_%s%d' % (tag, 'S' if s > 0 else 'P', k), type='skylight', pos=np.round(pc, 3).tolist(), dir=np.round(Ml[:3, 1], 3).tolist(), size=[round(fl - 2 * fr, 3), round(sl - 2 * fr, 3)], color='warm'))
            # brass guard rods
            for oz in np.linspace(-sl / 2 + fr + 0.04, sl / 2 - fr - 0.04, 4):
                g.tube('brass', xf(Ml, np.array([[cx - fl / 2 + 0.03, 0.035, oz], [cx + fl / 2 - 0.03, 0.035, oz]])), 0.006, nseg=5, lm=False)
        for k in range(nleaf + 1):       # rod bearers
            cx = -L / 2 + 0.01 + fl * k
            g.box('brass', (0.012, 0.03, sl - 0.06), M=Ml @ T(min(max(cx, -L / 2 + 0.02), L / 2 - 0.02), 0.03, 0), lm=False)

d = plan.TRUNK; Lt = d['x1'] - d['x0']; xc = 0.5 * (d['x0'] + d['x1'])
M_TR = deck_frame(xc, 0, sink=0.04)
Rm = M_TR[:3, :3]
def trunk_wall(o_local, ex_local, wlen, lights, wtag):
    o = xf(M_TR, np.array([o_local]))[0]
    Mw = panel_wall(g, 'wood_teak', o, Rm @ np.array(ex_local, float), Rm[:, 1], wlen, d['h'] + 0.04, ny=1, base=0.10, top=0.09, nx=max(2, int(round(wlen / 0.72))), panel_c=(0.88, 0.84, 0.78))
    for k, u in enumerate(lights): port_light(g, Mw @ T(u, 0.36, 0.024), R=0.095, lights=LIGHTS, lid='trunk_%s_%d' % (wtag, k))
lt = [0.36 + 0.72 * k for k in range(int(Lt / 0.72))]
trunk_wall((-Lt / 2, 0, d['w'] / 2), (1, 0, 0), Lt, lt, 'S'); trunk_wall((Lt / 2, 0, -d['w'] / 2), (-1, 0, 0), Lt, lt, 'P')
trunk_wall((Lt / 2, 0, d['w'] / 2), (0, 0, -1), d['w'], [], 'F'); trunk_wall((-Lt / 2, 0, -d['w'] / 2), (0, 0, 1), d['w'], [], 'A')
roof(M_TR, Lt, d['w'], d['h'] + 0.04, rise=0.05, ov=0.07, th=0.05)
skylight(M_TR @ T(0.35, d['h'] + 0.04 + 0.05 + 0.045, 0), 2.1, 1.15, tag='saloon')
# companionway abaft the trunk
def companion(xc, w=0.95, L=1.25, h=1.0):
    M = deck_frame(xc, 0, sink=0.03)
    Rm_ = M[:3, :3]
    for (o_l, ex_l, wl, dr) in (((-L / 2, 0, w / 2), (1, 0, 0), L, False), ((L / 2, 0, -w / 2), (-1, 0, 0), L, False), ((L / 2, 0, w / 2), (0, 0, -1), w, False), ((-L / 2, 0, -w / 2), (0, 0, 1), w, True)):
        o = xf(M, np.array([o_l]))[0]
        Mw = panel_wall(g, 'wood_teak', o, Rm_ @ np.array(ex_l, float), Rm_[:, 1], wl, h, ny=1, base=0.10, top=0.08, nx=2 if not dr else 1, skip_spans=[(0.1, wl - 0.1)] if dr else (), panel_c=(0.88, 0.84, 0.78))
        if dr:
            for u in (wl / 2 - 0.19, wl / 2 + 0.19): door(g, Mw @ T(u, 0.10, 0), w=0.36, h=h - 0.24, knob=(u > wl / 2), hinge=(1 if u > wl / 2 else -1))
    # sliding hood with a curved top
    n = 9; a = np.linspace(-1, 1, n)
    topc = h + 0.03 + 0.07 * (1 - a * a)
    sec = np.concatenate([np.stack([a * (w / 2 + 0.04), topc], 1)[::-1], [[-w / 2 - 0.04, h - 0.01], [w / 2 + 0.04, h - 0.01]]])
    path = xf(M, np.array([[-L / 2 - 0.05, 0, 0], [L / 2 + 0.05, 0, 0]]))
    g.sweep('wood_teak', sec, path, up=M[:3, 1], side=M[:3, 2], smooth=30, C=(0.9, 0.86, 0.8))
    for s in (1, -1):
        g.tube('brass', xf(M, np.array([[-L / 2 - 0.5, h - 0.005, s * (w / 2 - 0.02)], [L / 2, h - 0.005, s * (w / 2 - 0.02)]])), 0.012, nseg=5, lm=False)
    g.tube('brass', xf(M, np.array([[-L / 2 - 0.07, h + 0.05, -0.12], [-L / 2 - 0.07, h + 0.05, 0.12]])), 0.012, nseg=5, lm=False)
companion(-23.6)

g.save(os.path.join(HERE, 'build', 'deck.npz'))
json.dump(LIGHTS, open(os.path.join(HERE, 'build', 'lights_deck.json'), 'w'))
