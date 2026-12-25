# Reusable ship fittings built on geo.Geo
import numpy as np, math
from geo import *
import hullform as hf, plan

def deck_frame(x, z=0.0, yaw=0.0, sink=0.0, level=False):
    """frame sitting on the deck at (x,z): ex forward along the deck slope, ey up."""
    y = plan.deck_y(x, z) - sink
    e = 0.05
    sl = 0.0 if level else (plan.deck_y(x + e, z) - plan.deck_y(x - e, z)) / (2 * e)
    if abs(sl) > 0.2: sl = 0.0
    ex = unit(np.array([1.0, sl, 0.0])); ey = np.array([-ex[1], ex[0], 0.0])
    M = np.eye(4); M[:3, 0] = ex; M[:3, 1] = ey; M[:3, 2] = [0, 0, 1]; M[:3, 3] = [x, y, z]
    return M @ Ry(yaw)

def turned(g, mat, prof, M, nseg=10, **kw):
    g.lathe(mat, prof, nseg=nseg, M=M, **kw)

BALUSTER = [(0.035, 0.0), (0.035, 0.05), (0.022, 0.07), (0.022, 0.12), (0.034, 0.20), (0.040, 0.30), (0.034, 0.42), (0.020, 0.56),
            (0.020, 0.60), (0.032, 0.62), (0.032, 0.66), (0.020, 0.68), (0.026, 0.80), (0.030, 0.86)]
def baluster_tpl(h=0.86, mat='wood_teak'):
    t = Geo(); p = np.array(BALUSTER); p[:, 1] *= h / 0.86
    t.lathe(mat, p, nseg=8, smooth=40); return t
def iron_stanchion_tpl(h=0.95, balls=(0.48, 0.93)):
    t = Geo()
    prof = [(0.04, 0.0), (0.04, 0.015), (0.022, 0.03), (0.016, 0.08)]
    for b in balls: prof += [(0.015, b - 0.04), (0.032, b - 0.015), (0.032, b + 0.015), (0.015, b + 0.04)]
    prof += [(0.012, h), (0.0, h + 0.01)]
    t.lathe('iron', prof, nseg=8, smooth=50); return t

def pin_tpl():
    """belaying pin (teak), origin at the rail top surface, pin passes down through the rail"""
    t = Geo()
    prof = [(0.0, -0.22), (0.011, -0.215), (0.013, -0.02), (0.017, 0.0), (0.020, 0.012), (0.024, 0.07), (0.024, 0.10), (0.018, 0.14), (0.012, 0.16), (0.0, 0.165)]
    t.lathe('wood_teak', prof, nseg=7, smooth=60, C=(0.75, 0.7, 0.62)); return t

def hank_tpl(h=0.62, w=0.22, n_turn=5):
    """coil of rope hung on a belaying pin: flattened elongated torus with the rope_coil texture"""
    t = Geo()
    a = np.linspace(0, 2 * np.pi, 21)[:-1]
    path = np.stack([w / 2 * np.sin(a), -h / 2 + h / 2 * np.cos(a) * 1.0, 0.012 * np.sin(2 * a)], 1)
    path[:, 1] -= 0.02
    path[:, 0] *= 0.75 + 0.25 * (path[:, 1] < -h * 0.5)      # hangs narrower at the top
    r = 0.034
    t.tube('rope_coil', path, r, nseg=6, closed=True, sq=(0.9, 1.5), lm=False, uvs=1.0)
    # the frapping turns round the top of the hank
    t.tube('rope_coil', [[-0.03, -0.055, 0.03], [0.03, -0.055, 0.03], [0.03, -0.075, -0.03], [-0.03, -0.075, -0.03], [-0.03, -0.055, 0.03]], 0.011, nseg=4, lm=False)
    return t

def panel_wall(g, mat, o, ex, ey, w, h, t=0.05, stile=0.09, nx=None, ny=1, bevel=0.008, base=0.14, top=0.10, panel_c=None, skip_spans=(), lm=True, frame_mat=None):
    """framed-and-panelled wall. o = lower-left corner (origin), ex along, ey up, outward = ex x ey.
    skip_spans: list of (u0,u1) intervals left without stiles (doors / openings handled by the caller)."""
    ex = unit(ex); ey = unit(ey); ez = np.cross(ex, ey)
    M = np.eye(4); M[:3, 0] = ex; M[:3, 1] = ey; M[:3, 2] = ez; M[:3, 3] = o
    fm = frame_mat or mat
    kw = {} if panel_c is None else dict(C=panel_c)
    g.box(mat, (w, h, t), M=M @ T(w / 2, h / 2, -t / 2), bevel=0.0, skip=('-z', '-y'), lm=lm, **kw)
    rt = 0.022
    g.box(fm, (w + 2 * rt, base, rt), M=M @ T(w / 2, base / 2, rt / 2), bevel=bevel, skip=('-z', '-y'), lm=lm)
    g.box(fm, (w + 2 * rt, top, rt), M=M @ T(w / 2, h - top / 2, rt / 2), bevel=bevel, skip=('-z',), lm=lm)
    if nx is None: nx = max(1, int(round(w / 0.62)))
    us = np.linspace(0, w, nx + 1)
    for u in us:
        if any(a - 1e-6 < u < b + 1e-6 for a, b in skip_spans): continue
        uu = min(max(u, stile / 2), w - stile / 2)
        g.box(fm, (stile, h - base - top, rt), M=M @ T(uu, base + (h - base - top) / 2, rt / 2), bevel=bevel, skip=('-z', '-y', '+y'), lm=False)
    for k in range(1, ny):
        yy = base + (h - base - top) * k / ny
        g.box(fm, (w, stile * 0.8, rt - 0.003), M=M @ T(w / 2, yy, (rt - 0.003) / 2), bevel=bevel, skip=('-z',), lm=False)    # 3 mm back from the stiles: no coplanar faces
    return M

def door(g, M, w=0.68, h=1.7, mat='wood_teak', knob=True, t=0.035, hinge=-1):
    """panelled door on a wall frame M (origin = bottom centre of the door, +z outward)."""
    C = (0.86, 0.80, 0.74)
    g.box(mat, (w + 0.10, h + 0.05, 0.03), M=M @ T(0, (h + 0.05) / 2, 0.015), bevel=0.008, skip=('-z', '-y'), lm=False)      # architrave
    g.box(mat, (w, h, t), M=M @ T(0, h / 2 + 0.01, 0.03 + t / 2), bevel=0.006, skip=('-z',), C=C)
    st = 0.085; z1 = 0.03 + t
    # stiles run full height; the three rails are tenoned between them and sit 1.5 mm back (no coplanar overlap at the joints)
    for (cx, cy, sx, sy, th) in ((-w / 2 + st / 2, h / 2, st, h, 0.014), (w / 2 - st / 2, h / 2, st, h, 0.014),
                                 (0, st / 2, w - 2 * st + 0.012, st, 0.0125), (0, h - st / 2, w - 2 * st + 0.012, st, 0.0125), (0, h * 0.45, w - 2 * st + 0.012, st, 0.0125)):
        g.box(mat, (sx, sy, th), M=M @ T(cx, cy + 0.01, z1 + th / 2), bevel=0.005, skip=('-z',), lm=False)
    for cy, ph in ((st + (h * 0.45 - st * 1.5) / 2, h * 0.45 - st * 1.5 - 0.06), (h * 0.45 + st / 2 + (h * 0.55 - st * 1.5) / 2, h * 0.55 - st * 1.5 - 0.06)):
        g.box(mat, (w - 2 * st - 0.06, ph, 0.012), M=M @ T(0, cy + 0.01, z1 + 0.006), bevel=0.01, skip=('-z',), lm=False, C=C)
    if knob:
        g.lathe('brass', [(0.0, 0.0), (0.012, 0.0), (0.012, 0.03), (0.026, 0.04), (0.03, 0.055), (0.022, 0.07), (0.0, 0.075)], nseg=8, M=M @ T(-hinge * (w / 2 - 0.06), h * 0.47, z1) @ Rx(math.pi / 2))
    for hy in (0.18 * h, 0.82 * h):
        g.box('brass', (0.026, 0.12, t + 0.016), M=M @ T(hinge * (w / 2 + 0.013), hy, 0.03 + (t + 0.016) / 2), bevel=0.004, skip=('-z',), lm=False)   # butt hinge standing on the architrave beside the door edge

def port_light(g, M, R=0.12, lights=None, lid=None, glow=True):
    """brass port light on a wall frame (origin centre, +z outward)."""
    My = M @ Rx(math.pi / 2)
    g.lathe('brass', [(R - 0.028, 0.002), (R - 0.028, 0.02), (R - 0.012, 0.028), (R + 0.012, 0.024), (R + 0.02, 0.012), (R + 0.02, -0.03)][::-1], nseg=16, M=My, smooth=50)
    g.lathe('glow' if glow else 'glass', [(R - 0.026, 0.008), (0.0, 0.008)], nseg=16, M=My)
    if lights is not None:
        lights.append(dict(id=lid, type='porthole', pos=np.round(M[:3, 3], 3).tolist(), dir=np.round(M[:3, 2], 3).tolist(), radius=R - 0.03, color='warm'))

def ladder(g, top, bot, w=0.62, mat='wood_teak', nstep=None, rail=True):
    """ship's ladder (stringers + treads) from bot to top (points on the centreline of the ladder)."""
    top = np.asarray(top, float); bot = np.asarray(bot, float)
    d = top - bot; L = np.linalg.norm(d); u = d / L
    side = unit(np.cross(u, [0, 1, 0])); nrm = np.cross(side, u)
    if nstep is None: nstep = max(2, int(round(d[1] / 0.24)))
    for sg in (-1, 1):
        M = frame(bot + side * sg * w / 2, ey=u, ez=nrm)
        g.box(mat, (0.045, L, 0.16), M=M, base=True, bevel=0.008, lm=False)
    fw = unit(np.array([d[0], 0, d[2]]))
    for k in range(1, nstep + 1):
        c = bot + d * (k / (nstep + 1.0))
        M = frame(c, ex=fw, ey=(0, 1, 0))
        g.box(mat, (0.19, 0.032, w - 0.04), M=M, bevel=0.006, lm=False, C=(0.9, 0.86, 0.8))
    if rail:
        for sg in (-1, 1):
            p0 = bot + side * sg * (w / 2 + 0.02); p1 = top + side * sg * (w / 2 + 0.02)
            # brass handrail on two turned stanchions (separate straight members: a single bent tube pinches at the mitres)
            up_ = np.array([0, 0.85, 0.0])
            g.tube('brass', [p0 + up_ - u * 0.09, p1 + up_ + u * 0.09], 0.015, nseg=10, lm=False)
            for e_ in (p0 + up_ - u * 0.09, p1 + up_ + u * 0.09): g.ball('brass', 0.022, M=T(*e_), n=8)
            for q_ in (p0, p1):
                g.tube('brass', [q_ + [0, 0.005, 0], q_ + [0, 0.05, 0], q_ + [0, 0.07, 0], q_ + [0, 0.80, 0], q_ + [0, 0.862, 0]], [0.022, 0.022, 0.011, 0.011, 0.011], nseg=10, lm=False)
                g.ball('brass', 0.019, M=T(*(q_ + up_)), n=8)

def cowl_vent(g, M, h=1.2, r=0.16, yaw=0.0, mat='paint_white', inside=(0.75, 0.12, 0.08)):
    """cowl ventilator: trunk pipe + 90 deg bell mouth facing along local +x (rotated by yaw)."""
    Mv = M @ Ry(yaw)
    g.lathe(mat, [(r * 1.25, 0.0), (r * 1.25, 0.04), (r * 0.82, 0.06), (r * 0.8, h * 0.72)], nseg=24, M=Mv, lm=True)
    n = 13; path = []; rad = []
    for i in range(n):
        a = math.pi / 2 * i / (n - 1)
        # bend radius 1.45 r > tube radius everywhere in the elbow, so the throat does not fold over itself
        path.append([r * 1.45 * (1 - math.cos(a)), h * 0.72 + r * 1.45 * math.sin(a), 0]); rad.append(r * (0.8 + 0.50 * (i / (n - 1)) ** 2.2))
    path.append([path[-1][0] + 0.05, path[-1][1], 0]); rad.append(r * 1.42)
    P = xf(Mv, np.array(path)); rad = np.array(rad)
    g.tube(mat, P, rad, nseg=24, caps=(False, False), lm=True, smooth=80)
    # the bell has a (red-painted) inside: the same skin 4 mm in, wound the other way, with a rolled lip and a dark throat
    n1, n2, tg = path_frames(P)
    th = np.linspace(0, 2 * np.pi, 25)
    ring = np.cos(th)[None, :, None] * n1[:, None, :] + np.sin(th)[None, :, None] * n2[:, None, :]
    Pin = P[:, None, :] + ring * (rad - 0.004)[:, None, None]
    Pout = P[:, None, :] + ring * rad[:, None, None]
    def inward(G):      # does grid(flip=False) face the axis?
        nrm = np.cross(G[1, 0] - G[0, 0], G[0, 1] - G[0, 0]); return float(np.dot(nrm, P[0] - G[0, 0])) > 0
    g.grid('paint_color', Pin, flip=not inward(Pin), smooth=80, lm=False, C=inside)
    lip = np.stack([Pout[-1], Pin[-1]], 0)                # annulus at the mouth, facing out of the mouth
    nl = np.cross(lip[1, 0] - lip[0, 0], lip[0, 1] - lip[0, 0])
    g.grid(mat, lip, flip=bool(np.dot(nl, tg[-1]) < 0), smooth=180, lm=False)
    g.poly('paint_black', Pin[0, :-1], normal=tg[0], C=(0.25, 0.25, 0.25))       # looking down the trunk: dark

def bollard_pair(g, M, r=0.11, h=0.48, sep=0.62):
    g.box('iron', (sep + 4 * r, 0.06, 3.2 * r), M=M @ T(0, 0.03, 0), bevel=0.012, skip=('-y',))
    for sx in (-sep / 2, sep / 2):
        g.lathe('iron', [(r * 1.15, 0.05), (r, 0.09), (r * 0.93, h * 0.8), (r * 1.25, h * 0.86), (r * 1.28, h * 0.95), (r * 0.9, h), (0.0, h + 0.012)], nseg=12, M=M @ T(sx, 0, 0), lm=True)

def cask(g, M, L=1.1, r=0.36, mat='wood_teak'):
    """water cask lying along local x"""
    n = 9; prof = []
    for i in range(n):
        t = -1 + 2 * i / (n - 1)
        prof.append((r * (1 - 0.16 * t * t), t * L / 2))
    prof = [(0.0, -L / 2 + 0.03), (r * 0.80, -L / 2 + 0.03), (r * 0.84, -L / 2)] + prof[1:-1] + [(r * 0.84, L / 2), (r * 0.80, L / 2 - 0.03), (0.0, L / 2 - 0.03)]
    Mc = M @ Rz(-math.pi / 2)
    g.lathe(mat, prof, nseg=32, M=Mc, lm=True, C=(0.8, 0.72, 0.6))
    for t in (-0.86, -0.62, -0.25, 0.25, 0.62, 0.86):
        rr = r * (1 - 0.16 * t * t) + 0.004
        g.lathe('iron', [(rr - 0.014, t * L / 2 - 0.023), (rr + 0.004, t * L / 2 - 0.02), (rr + 0.004, t * L / 2 + 0.02), (rr - 0.014, t * L / 2 + 0.023)], nseg=32, M=Mc)      # hoops closed onto the staves
