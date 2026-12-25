# Mesh accumulator + primitive builders for the Halcyon. Pure numpy.
# Coordinates everywhere: ship/glTF frame  x = forward (bow), y = up, z = starboard. Units metres.
# Every primitive ends in Geo.add(): per-vertex position, normal, uv0 (metres -> divided by the
# material tile size), colour multiplier, lightmap chart coordinate (metres) + chart id.
import numpy as np, math, os, zlib, struct
from collections import defaultdict

# metres covered by one repeat of each tileable texture (u, v)
TILE = {
    'hull_topsides': (9.6, 2.4), 'hull_copper': (9.76, 4.88), 'deck': (6.4, 1.6),
    'wood_teak': (2.0, 1.0), 'spar_varnish': (2.0, 1.0), 'paint_white': (2.0, 2.0), 'paint_black': (2.0, 2.0),
    'paint_color': (2.0, 2.0), 'iron': (1.0, 1.0), 'brass': (0.5, 0.5), 'gold_leaf': (0.5, 0.5),
    'canvas': (1.6, 1.6), 'canvas_furled': (2.0, 1.0), 'rope_coil': (0.4, 0.1), 'wood_dark': (1.0, 0.5),
    'glow': (1.0, 1.0), 'glass': (1.0, 1.0),
}

def unit(v, axis=-1):
    v = np.asarray(v, float)
    n = np.linalg.norm(v, axis=axis, keepdims=True)
    return v / np.maximum(n, 1e-20)

def T(x=0, y=0, z=0):
    m = np.eye(4); m[:3, 3] = (x, y, z); return m
def Sc(x=1, y=None, z=None):
    y = x if y is None else y; z = x if z is None else z
    return np.diag([x, y, z, 1.0])
def Rx(a):
    c, s = math.cos(a), math.sin(a); m = np.eye(4); m[1, 1] = c; m[1, 2] = -s; m[2, 1] = s; m[2, 2] = c; return m
def Ry(a):
    c, s = math.cos(a), math.sin(a); m = np.eye(4); m[0, 0] = c; m[0, 2] = s; m[2, 0] = -s; m[2, 2] = c; return m
def Rz(a):
    c, s = math.cos(a), math.sin(a); m = np.eye(4); m[0, 0] = c; m[0, 1] = -s; m[1, 0] = s; m[1, 1] = c; return m
def deg(a): return a * math.pi / 180.0
def frame(o, ex=None, ey=None, ez=None):
    """4x4 from origin and two of the three axes (third by cross product, re-orthogonalised)."""
    if ex is None: ey = unit(ey); ez = unit(ez); ex = np.cross(ey, ez)
    elif ey is None: ez = unit(ez); ex = unit(ex); ey = np.cross(ez, ex)
    else: ex = unit(ex); ey = unit(ey); ez = np.cross(ex, ey)
    ex = unit(ex); ey = unit(np.cross(ez, ex)) if ez is not None else ey
    ez = unit(np.cross(ex, ey))
    m = np.eye(4); m[:3, 0] = ex; m[:3, 1] = ey; m[:3, 2] = ez; m[:3, 3] = o; return m
def align_y(o, d, hint=(0, 0, 1)):
    """frame whose +Y axis points along d (for lathe / tube-like parts)."""
    d = unit(d); h = np.asarray(hint, float)
    if abs(np.dot(d, h)) > 0.98: h = np.array([1.0, 0, 0])
    ex = unit(np.cross(d, h)); ez = np.cross(ex, d)
    m = np.eye(4); m[:3, 0] = ex; m[:3, 1] = d; m[:3, 2] = ez; m[:3, 3] = o; return m
def xf(M, V):
    V = np.asarray(V, float)
    return V @ M[:3, :3].T + M[:3, 3]
def xfn(M, N):
    R = np.linalg.inv(M[:3, :3]).T
    return unit(np.asarray(N, float) @ R.T)

def q2t(Q):
    Q = np.asarray(Q, np.int64).reshape(-1, 4)
    return np.concatenate([Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]], 0)

def smooth_normals(V, Tri, angle):
    """corner normals with an angle threshold, on the position-welded topology. returns (m,3,3)"""
    key = np.round(V / 2e-5).astype(np.int64)
    _, inv = np.unique(key, axis=0, return_inverse=True)
    inv = inv.reshape(-1)
    Tw = inv[Tri]
    p0, p1, p2 = V[Tri[:, 0]], V[Tri[:, 1]], V[Tri[:, 2]]
    fn = np.cross(p1 - p0, p2 - p0)
    fl = np.linalg.norm(fn, axis=1)
    fnu = fn / np.maximum(fl, 1e-30)[:, None]
    m = len(Tri)
    out = np.zeros((m * 3, 3))
    if angle >= 179:
        acc = np.zeros((inv.max() + 1, 3))
        for k in range(3): np.add.at(acc, Tw[:, k], fn)
        out = acc[Tw.ravel()]
        bad = np.linalg.norm(out, axis=1) < 1e-20
        out[bad] = np.repeat(fnu, 3, 0)[bad]
        return unit(out).reshape(m, 3, 3)
    if angle <= 0.5:
        return np.repeat(fnu, 3, 0).reshape(m, 3, 3)
    cv = Tw.ravel(); cf = np.repeat(np.arange(m), 3)
    order = np.argsort(cv, kind='stable')
    cvs = cv[order]; cfs = cf[order]
    cnt = np.bincount(cvs); start = np.concatenate([[0], np.cumsum(cnt)[:-1]])
    ca = math.cos(math.radians(angle))
    for k in np.unique(cnt):
        if k == 0: continue
        vs = np.nonzero(cnt == k)[0]
        idx = start[vs][:, None] + np.arange(k)[None, :]
        f = cfs[idx]
        nu = fnu[f]; na = fn[f]
        mask = np.einsum('vic,vjc->vij', nu, nu) >= ca
        res = np.einsum('vij,vjc->vic', mask.astype(float), na)
        out[order[idx.ravel()]] = res.reshape(-1, 3)
    bad = np.linalg.norm(out, axis=1) < 1e-20
    out[bad] = np.repeat(fnu, 3, 0)[bad]
    return unit(out).reshape(m, 3, 3)


class Geo:
    def __init__(self, stage='tmp', seed=1):
        self.stage = stage
        self.parts = defaultdict(list)
        self.nchart = 0
        self.rng = np.random.default_rng(seed)
        self.chart_scale = {}

    # ---- core -------------------------------------------------------------
    def add(self, mat, V, F, UV=None, N=None, C=None, LM=None, CH=None, smooth=35, M=None,
            lm_scale=1.0, uv_rand=True, uv_metres=True):
        V = np.asarray(V, float).reshape(-1, 3)
        F = np.asarray(F, np.int64)
        Tri = q2t(F) if (F.ndim == 2 and F.shape[1] == 4) else F.reshape(-1, 3)
        n = len(V)
        if UV is None: UV = np.zeros((n, 2))
        UV = np.asarray(UV, float).reshape(n, 2).copy()
        if M is not None:
            V = xf(M, V)
            if N is not None: N = xfn(M, N)
            if np.linalg.det(M[:3, :3]) < 0: Tri = Tri[:, ::-1]
        # drop degenerate triangles
        a = np.cross(V[Tri[:, 1]] - V[Tri[:, 0]], V[Tri[:, 2]] - V[Tri[:, 0]])
        keep = np.linalg.norm(a, axis=1) > 1e-12
        Tri = Tri[keep]
        if len(Tri) == 0: return
        if uv_metres:
            t = TILE.get(mat, (1.0, 1.0))
            UV = UV / np.array(t)
            if uv_rand: UV = UV + self.rng.random(2)
        if C is None: C = np.ones((n, 3))
        C = np.asarray(C, float)
        if C.ndim == 1: C = np.tile(C[:3], (n, 1))
        if LM is None:
            LM = np.zeros((n, 2)); CH = np.full(n, -1, np.int64)
        else:
            LM = np.asarray(LM, float).reshape(n, 2) * lm_scale
            CH = np.zeros(n, np.int64) if CH is None else np.asarray(CH, np.int64)
            nc = int(CH.max()) + 1
            CH = np.where(CH >= 0, CH + self.nchart, -1); self.nchart += nc
        if N is None:
            CN = smooth_normals(V, Tri, smooth)              # (m,3,3)
            vi = Tri.ravel()
            key = np.concatenate([vi[:, None], np.round(CN.reshape(-1, 3) * 2000).astype(np.int64)], 1)
            uq, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
            src = vi[first]
            V, UV, C, LM, CH = V[src], UV[src], C[src], LM[src], CH[src]
            N = CN.reshape(-1, 3)[first]
            Tri = inv.reshape(-1, 3)
        else:
            N = unit(np.asarray(N, float).reshape(n, 3))
        self.parts[mat].append(dict(V=V.astype(np.float32), N=N.astype(np.float32), UV=UV.astype(np.float32),
                                    C=C.astype(np.float32), LM=LM.astype(np.float32), CH=CH, T=Tri.astype(np.int64)))

    def flat(self, mat):
        """concatenate all parts of a material -> dict of arrays"""
        ps = self.parts[mat]
        off = 0; out = defaultdict(list)
        for p in ps:
            for k in ('V', 'N', 'UV', 'C', 'LM', 'CH'): out[k].append(p[k])
            out['T'].append(p['T'] + off); off += len(p['V'])
        return {k: np.concatenate(v, 0) for k, v in out.items()}

    def place(self, tpl, mats, C=None):
        """instance a template Geo with a list of 4x4 matrices (fast path for repeated small parts)."""
        mats = np.asarray(mats, float).reshape(-1, 4, 4)
        if len(mats) == 0: return
        for mat in tpl.parts:
            f = tpl.flat(mat)
            nv = len(f['V']); k = len(mats)
            V = np.einsum('kij,nj->kni', mats[:, :3, :3], f['V']) + mats[:, None, :3, 3]
            Rn = np.linalg.inv(mats[:, :3, :3]).transpose(0, 2, 1)
            N = unit(np.einsum('kij,nj->kni', Rn, f['N']))
            Tr = f['T'][None] + (np.arange(k) * nv)[:, None, None]
            det = np.linalg.det(mats[:, :3, :3])
            Tr = np.where((det < 0)[:, None, None], Tr[:, :, ::-1], Tr)
            CH = f['CH']
            if (CH >= 0).any():
                nc = int(CH.max()) + 1 - int(CH[CH >= 0].min())
                base = int(CH[CH >= 0].min())
                CHs = np.where(CH[None] >= 0, CH[None] - base + self.nchart + (np.arange(k) * nc)[:, None], -1)
                self.nchart += nc * k
            else:
                CHs = np.tile(CH, (k, 1))
            col = np.tile(f['C'], (k, 1)) if C is None else np.tile(f['C'], (k, 1)) * np.repeat(np.asarray(C, float).reshape(-1, 3), nv, 0) if np.ndim(C) > 1 else np.tile(f['C'], (k, 1)) * np.asarray(C, float)[None, :3]
            uv = np.tile(f['UV'], (k, 1)) + np.repeat(self.rng.random((k, 2)), nv, 0)
            self.parts[mat].append(dict(V=V.reshape(-1, 3).astype(np.float32), N=N.reshape(-1, 3).astype(np.float32),
                                        UV=uv.astype(np.float32), C=col.astype(np.float32),
                                        LM=np.tile(f['LM'], (k, 1)), CH=CHs.reshape(-1), T=Tr.reshape(-1, 3)))

    def merge(self, other, M=None):
        if M is None: M = np.eye(4)
        self.place(other, [M])

    def ntris(self):
        return sum(len(p['T']) for ps in self.parts.values() for p in ps)

    def save(self, path):
        d = {}
        for mat in self.parts:
            f = self.flat(mat)
            for k, v in f.items(): d[mat + '|' + k] = v
        d['__nchart'] = np.array([self.nchart])
        np.savez_compressed(path, **d)
        print('saved', path, 'tris', self.ntris(), {m: sum(len(p['T']) for p in ps) for m, ps in self.parts.items()})

    # ---- primitives ---------------------------------------------------------
    def grid(self, mat, P, UV=None, flip=False, lm=True, lm_split=1, **kw):
        """P (nu,nv,3) vertex grid. UV (nu,nv,2) in metres. lightmap: one rectangular chart (or lm_split along u)."""
        P = np.asarray(P, float); nu, nv = P.shape[:2]
        if UV is None: UV = grid_arc(P)
        idx = np.arange(nu * nv).reshape(nu, nv)
        a, b, c, d = idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]
        Q = np.stack([a, d, c, b] if flip else [a, b, c, d], -1).reshape(-1, 4)
        if not lm:
            return self.add(mat, P.reshape(-1, 3), Q, UV.reshape(-1, 2), **kw)
        L = grid_arc(P)
        if lm_split <= 1:
            return self.add(mat, P.reshape(-1, 3), Q, UV.reshape(-1, 2), LM=L.reshape(-1, 2), **kw)
        # split along u into several charts: duplicate boundary rows
        cuts = np.linspace(0, nu - 1, lm_split + 1).round().astype(int)
        for k in range(lm_split):
            s = slice(cuts[k], cuts[k + 1] + 1)
            kw2 = dict(kw)
            if 'C' in kw2 and np.ndim(kw2['C']) > 1: kw2['C'] = np.asarray(kw2['C']).reshape(nu, nv, -1)[s].reshape(-1, kw2['C'].shape[-1])
            if 'N' in kw2 and kw2['N'] is not None: kw2['N'] = np.asarray(kw2['N']).reshape(nu, nv, 3)[s].reshape(-1, 3)
            self.grid(mat, P[s], UV[s], flip=flip, lm=True, lm_split=1, **kw2)

    def tube(self, mat, path, r, nseg=10, caps=(True, True), up=None, uvs=1.0, closed=False, sq=(1.0, 1.0),
             lm=True, twist=0.0, **kw):
        """tube along a polyline. r scalar or (n,). sq = (a,b) ellipse factors along the frame axes."""
        path = np.asarray(path, float); n = len(path)
        r = np.broadcast_to(np.asarray(r, float), (n,))
        n1, n2, tg = path_frames(path, up, closed)
        th = np.linspace(0, 2 * np.pi, nseg + 1) + twist
        ring = (np.cos(th)[None, :, None] * n1[:, None, :] * sq[0] + np.sin(th)[None, :, None] * n2[:, None, :] * sq[1])
        P = path[:, None, :] + ring * r[:, None, None]
        if closed:
            P = np.concatenate([P, P[:1]], 0); path2 = np.concatenate([path, path[:1]], 0)
        else: path2 = path
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path2, axis=0), axis=1))])
        rm = float(r.mean()) * 0.5 * (sq[0] + sq[1])
        UV = np.stack(np.broadcast_arrays(s[:, None] * uvs, (th - twist)[None, :] * rm * uvs), -1)
        kw.setdefault('smooth', 60)
        self.grid(mat, P, UV, flip=True, lm=lm, **kw)
        if not closed:
            for end, on in ((0, caps[0]), (n - 1, caps[1])):
                if not on or r[end] < 1e-6: continue
                c = path[end]; nrm = -tg[end] if end == 0 else tg[end]
                V = np.concatenate([P[end, :-1], c[None]], 0)
                k = nseg
                tri = np.stack([np.arange(k), (np.arange(k) + 1) % k, np.full(k, k)], 1)
                if end == 0: tri = tri[:, ::-1]
                uvc = np.concatenate([ring[end, :-1, :2] * r[end], [[0, 0]]], 0)
                kw2 = {k_: v for k_, v in kw.items() if k_ not in ('N', 'smooth')}
                if 'C' in kw2 and np.ndim(kw2['C']) > 1: kw2['C'] = np.asarray(kw2['C'])[0]
                self.add(mat, V, tri, uvc, N=np.tile(nrm, (k + 1, 1)), **kw2)

    def lathe(self, mat, prof, nseg=16, M=None, lm=False, arc=2 * np.pi, uvs=1.0, **kw):
        """revolve profile [(r, y), ...] about local +Y. Profile ordered so that outward is to the right
        when walking from first to last point with +Y up (i.e. bottom -> top for an outer surface)."""
        prof = np.asarray(prof, float)
        th = np.linspace(0, arc, nseg + 1)
        P = np.stack([prof[:, 0][:, None] * np.cos(th)[None], np.broadcast_to(prof[:, 1][:, None], (len(prof), nseg + 1)),
                      -prof[:, 0][:, None] * np.sin(th)[None]], -1)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(prof, axis=0), axis=1))])
        rm = max(prof[:, 0].max(), 1e-3)
        UV = np.stack(np.broadcast_arrays(th[None] * rm * uvs, s[:, None] * uvs), -1)
        kw.setdefault('smooth', 50)
        self.grid(mat, P, UV, flip=True, lm=lm, M=M, **kw)

    def box(self, mat, size, M=None, bevel=0.0, base=False, skip=(), grain=None, taper=(1.0, 1.0), lm=True, **kw):
        """box centred at origin (or sitting on y=0 if base). bevel = chamfer with 'weighted' normals.
        skip: faces to omit from ('+x','-x','+y','-y','+z','-z'). taper scales the +y face in (x,z)."""
        sx, sy, sz = [float(s) for s in size]
        h = np.array([sx, sy, sz]) / 2
        b = min(bevel, 0.45 * min(sx, sy, sz))
        axes = np.eye(3)
        fv = {}; V = []; N = []; UV = []; LM = []; CH = []; Q = []
        names = ['+x', '-x', '+y', '-y', '+z', '-z']
        if grain is None: grain = int(np.argmax(h))
        else: grain = 'xyz'.index(grain)
        ci = 0
        corner = {}
        for fi, nm in enumerate(names):
            ax = fi // 2; sg = 1 if fi % 2 == 0 else -1
            u_ax = (ax + 1) % 3; v_ax = (ax + 2) % 3
            base_i = len(V)
            for (su, sv) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                p = np.zeros(3); p[ax] = sg * h[ax]; p[u_ax] = su * (h[u_ax] - b); p[v_ax] = sv * (h[v_ax] - b)
                V.append(p); nn = np.zeros(3); nn[ax] = sg; N.append(nn)
                # texture: grain axis along U
                if u_ax == grain: uv = (p[u_ax], p[v_ax])
                elif v_ax == grain: uv = (p[v_ax], p[u_ax])
                else: uv = (p[u_ax], p[v_ax])
                UV.append(uv); LM.append((p[u_ax] + h[u_ax], p[v_ax] + h[v_ax])); CH.append(ci if nm not in skip else -1)
                corner[(fi, su, sv)] = base_i + len(corner) % 4 if False else len(V) - 1
            if nm not in skip:
                q = [base_i, base_i + 1, base_i + 2, base_i + 3]
                Q.append(q if sg > 0 else q[::-1]); ci += 1
        V = np.array(V); N = np.array(N); UV = np.array(UV); LM = np.array(LM); CH = np.array(CH)
        tris = list(q2t(np.array(Q))) if Q else []
        if b > 0:
            def vid(ax, sg, coords):  # vertex on face (ax,sg) at signs coords {axis:sign}
                fi = ax * 2 + (0 if sg > 0 else 1)
                u_ax = (ax + 1) % 3; v_ax = (ax + 2) % 3
                return corner[(fi, coords[u_ax], coords[v_ax])]
            extraV = []; extraN = []; extraUV = []; extraLM = []; extraCH = []
            def dup(i, owner):   # copy of vertex i (normal kept) carrying owner's lightmap coord
                extraV.append(V[i]); extraN.append(N[i]); extraUV.append(UV[owner]); extraLM.append(LM[owner]); extraCH.append(CH[owner])
                return len(V) + len(extraV) - 1
            cen = lambda ids: np.mean([V[i] if i < len(V) else extraV[i - len(V)] for i in ids], 0)
            def emit(ids, outward):
                ids = list(ids)
                p = [V[i] if i < len(V) else extraV[i - len(V)] for i in ids]
                nn = np.cross(p[1] - p[0], p[2] - p[0])
                if np.dot(nn, outward) < 0: ids = ids[::-1]
                if len(ids) == 4: tris.extend([[ids[0], ids[1], ids[2]], [ids[0], ids[2], ids[3]]])
                else: tris.append(ids)
            # 12 edges
            for a1 in range(3):
                for a2 in range(a1 + 1, 3):
                    a3 = 3 - a1 - a2
                    for s1 in (1, -1):
                        for s2 in (1, -1):
                            n1 = ('+' if s1 > 0 else '-') + 'xyz'[a1]; n2 = ('+' if s2 > 0 else '-') + 'xyz'[a2]
                            if n1 in skip and n2 in skip: continue
                            A = [vid(a1, s1, {a2: s2, a3: -1}), vid(a1, s1, {a2: s2, a3: 1})]
                            Bv = [vid(a2, s2, {a1: s1, a3: 1}), vid(a2, s2, {a1: s1, a3: -1})]
                            if n1 in skip: Bo = Bv; Ao = [dup(A[0], Bv[1]), dup(A[1], Bv[0])]
                            else: Ao = A; Bo = [dup(Bv[0], A[1]), dup(Bv[1], A[0])]
                            out = np.zeros(3); out[a1] = s1; out[a2] = s2
                            emit([Ao[0], Ao[1], Bo[0], Bo[1]], out)
            for s1 in (1, -1):
                for s2 in (1, -1):
                    for s3 in (1, -1):
                        ids = [vid(0, s1, {1: s2, 2: s3}), vid(1, s2, {0: s1, 2: s3}), vid(2, s3, {0: s1, 1: s2})]
                        nms = [('+' if s1 > 0 else '-') + 'x', ('+' if s2 > 0 else '-') + 'y', ('+' if s3 > 0 else '-') + 'z']
                        own = [i for i, nm in zip(ids, nms) if nm not in skip]
                        if not own: continue
                        o = own[0]
                        ids2 = [i if i == o else dup(i, o) for i in ids]
                        emit(ids2, np.array([s1, s2, s3], float))
            if extraV:
                V = np.concatenate([V, extraV]); N = np.concatenate([N, extraN]); UV = np.concatenate([UV, extraUV])
                LM = np.concatenate([LM, extraLM]); CH = np.concatenate([CH, extraCH])
        if taper != (1.0, 1.0):
            t = (V[:, 1] + h[1]) / (2 * h[1])
            V = V.copy(); V[:, 0] *= 1 + (taper[0] - 1) * t; V[:, 2] *= 1 + (taper[1] - 1) * t
        if base: V = V + np.array([0, h[1], 0])
        if not lm: LM = None; CH = None
        self.add(mat, V, np.array(tris), UV, N=N, LM=LM, CH=CH, M=M, **kw)

    def prism(self, mat, outline, depth, M=None, bevel=0.0, caps=(True, True), lm=False, smooth=30, tri=None, **kw):
        """extrude a 2D outline (CCW seen from +Z, in local XY) along local Z, centred. bevel = cap inset."""
        o = np.asarray(outline, float); n = len(o)
        if poly_area(o) < 0: o = o[::-1]
        if tri is None: tri = triangulate(o)
        d = depth / 2
        oi = offset_poly(o, -bevel) if bevel > 0 else o
        if bevel > 0:
            # the cap is drawn on the inset outline: a triangulation that is valid on `o` can fold over on `oi`
            def _neg(tt): return -np.minimum(tri_area2(oi, tt), 0).sum()
            if _neg(tri) > 1e-9:
                t2 = triangulate(oi)
                if _neg(t2) < _neg(tri): tri = t2
                tri = tri[tri_area2(oi, tri) > 0]           # folded triangles are covered by their neighbours: drop
        zc = d; zs = d - bevel if bevel > 0 else d
        per = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.concatenate([o, o[:1]]), axis=0), axis=1))])
        for sgn, on in ((1, caps[0]), (-1, caps[1])):
            if not on: continue
            V = np.concatenate([oi, np.full((n, 1), sgn * zc)], 1)
            t = tri if sgn > 0 else tri[:, ::-1]
            self.add(mat, V, t, oi, N=np.tile([0, 0, sgn], (n, 1)), M=M, **kw)
            if bevel > 0:  # bevel ring: smooth blend between cap normal and side normal
                o2 = np.concatenate([o, o[:1]]); oi2 = np.concatenate([oi, oi[:1]])
                P = np.stack([np.concatenate([oi2, np.full((n + 1, 1), sgn * zc)], 1),
                              np.concatenate([o2, np.full((n + 1, 1), sgn * zs)], 1)], 1)
                UV = np.stack([np.stack([per, np.zeros(n + 1)], 1), np.stack([per, np.full(n + 1, bevel)], 1)], 1)
                self.grid(mat, P, UV, flip=(sgn > 0), lm=False, smooth=80, M=M, **kw)
        o2 = np.concatenate([o, o[:1]])
        P = np.stack([np.concatenate([o2, np.full((n + 1, 1), zs)], 1), np.concatenate([o2, np.full((n + 1, 1), -zs)], 1)], 1)
        UV = np.stack([np.stack([per, np.zeros(n + 1)], 1), np.stack([per, np.full(n + 1, 2 * zs)], 1)], 1)
        self.grid(mat, P, UV, flip=True, lm=lm, smooth=smooth, M=M, **kw)

    def sweep(self, mat, sec, path, up=(0, 1, 0), side=None, scale=None, closed_sec=True, caps=(True, True),
              smooth=35, lm=True, lm_split=1, uvs=1.0, **kw):
        """sweep a 2D section (a,b) along a path: point = path + a*side + b*up_perp. side given per point or
        derived from tangent x up. Section CCW in (a,b) -> outward normals."""
        path = np.asarray(path, float); n = len(path)
        sec = np.asarray(sec, float)
        tg = path_tangents(path)
        up = np.broadcast_to(np.asarray(up, float), (n, 3))
        if side is None: side = unit(np.cross(tg, up))
        else: side = unit(np.broadcast_to(np.asarray(side, float), (n, 3)))
        upp = unit(np.cross(side, tg))
        sc = np.ones(n) if scale is None else np.broadcast_to(np.asarray(scale, float), (n,))
        s2 = np.concatenate([sec, sec[:1]]) if closed_sec else sec
        P = path[:, None, :] + sc[:, None, None] * (s2[None, :, 0, None] * side[:, None, :] + s2[None, :, 1, None] * upp[:, None, :])
        per = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(s2, axis=0), axis=1))])
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
        UV = np.stack(np.broadcast_arrays(s[:, None] * uvs, per[None, :] * uvs), -1)
        self.grid(mat, P, UV, flip=False, lm=lm, lm_split=lm_split, smooth=smooth, **kw)
        if closed_sec:
            tri = triangulate(sec)
            for end, on in ((0, caps[0]), (n - 1, caps[1])):
                if not on: continue
                V = P[end, :-1]; nrm = -tg[end] if end == 0 else tg[end]
                t = tri if end == 0 else tri[:, ::-1]
                kw2 = {k_: v for k_, v in kw.items() if k_ not in ('N',)}
                if 'C' in kw2 and np.ndim(kw2['C']) > 1: kw2['C'] = np.asarray(kw2['C'])[0]
                self.add(mat, V, t, sec, N=np.tile(nrm, (len(V), 1)), **kw2)

    def ball(self, mat, r, M=None, n=10, **kw):
        a = np.linspace(-np.pi / 2, np.pi / 2, n // 2 + 2)
        self.lathe(mat, np.stack([np.cos(a) * r, np.sin(a) * r], 1), nseg=n, M=M, smooth=179, **kw)

    def poly(self, mat, P3, normal=None, uv=None, lm=False, **kw):
        """flat polygon in 3D (convex or simple) given by its outline."""
        P3 = np.asarray(P3, float)
        c = P3.mean(0)
        if normal is None:
            normal = np.zeros(3)
            for i in range(len(P3)): normal += np.cross(P3[i] - c, P3[(i + 1) % len(P3)] - c)
        normal = unit(normal)
        ex = unit(P3[1] - P3[0]); ex = unit(ex - normal * np.dot(ex, normal)); ey = np.cross(normal, ex)
        o2 = np.stack([(P3 - c) @ ex, (P3 - c) @ ey], 1)
        flip = poly_area(o2) < 0
        tri = triangulate(o2[::-1] if flip else o2)
        if flip: tri = (len(P3) - 1 - tri)
        # ensure winding matches normal
        t0 = tri[0]; nn = np.cross(P3[t0[1]] - P3[t0[0]], P3[t0[2]] - P3[t0[0]])
        if np.dot(nn, normal) < 0: tri = tri[:, ::-1]
        self.add(mat, P3, tri, o2 if uv is None else uv, N=np.tile(normal, (len(P3), 1)),
                 LM=(o2 - o2.min(0)) if lm else None, **kw)


# ---- helpers ------------------------------------------------------------------
def grid_arc(P):
    """(nu,nv,2) chart coordinates from mean arc lengths (rectangular chart)."""
    du = np.linalg.norm(np.diff(P, axis=0), axis=2).mean(1)
    dv = np.linalg.norm(np.diff(P, axis=1), axis=2).mean(0)
    u = np.concatenate([[0], np.cumsum(du)]); v = np.concatenate([[0], np.cumsum(dv)])
    return np.stack(np.broadcast_arrays(u[:, None], v[None, :]), -1).astype(float)

def path_tangents(path, closed=False):
    path = np.asarray(path, float)
    if closed:
        d = np.roll(path, -1, 0) - np.roll(path, 1, 0)
    else:
        d = np.gradient(path, axis=0) if len(path) > 2 else np.tile(path[-1] - path[0], (len(path), 1))
        if len(path) > 2:
            d[0] = path[1] - path[0]; d[-1] = path[-1] - path[-2]
    return unit(d)

def path_frames(path, up=None, closed=False):
    """parallel-transport frames. returns n1, n2, tangent with n1 x n2 = t."""
    tg = path_tangents(path, closed)
    n = len(path)
    if up is None:
        up = np.array([0, 1.0, 0]) if abs(tg[0][1]) < 0.9 else np.array([1.0, 0, 0])
    up = np.asarray(up, float)
    n1 = np.zeros((n, 3))
    v = up - tg[0] * np.dot(up, tg[0]); n1[0] = unit(v)
    for i in range(1, n):
        v = n1[i - 1] - tg[i] * np.dot(n1[i - 1], tg[i])
        n1[i] = unit(v)
    n2 = np.cross(tg, n1)
    return n1, n2, tg

def poly_area(o):
    o = np.asarray(o, float)
    x, y = o[:, 0], o[:, 1]
    return 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y)

def offset_poly(o, d):
    """offset a CCW polygon outward by d (negative = inset), mitred."""
    o = np.asarray(o, float)
    e1 = unit(o - np.roll(o, 1, 0)); e2 = unit(np.roll(o, -1, 0) - o)
    n1 = np.stack([e1[:, 1], -e1[:, 0]], 1); n2 = np.stack([e2[:, 1], -e2[:, 0]], 1)
    b = n1 + n2
    bl = np.maximum((b * b).sum(1), 1e-9)
    k = 2.0 / bl
    k = np.minimum(k, 3.0)
    return o + b * (k * d)[:, None]

def triangulate(o):
    """ear clipping for a simple CCW polygon -> (m,3) indices."""
    o = np.asarray(o, float); n = len(o)
    if n == 3: return np.array([[0, 1, 2]])
    idx = list(range(n)); tris = []
    def cr(a, b, c): return (b[..., 0] - a[..., 0]) * (c[..., 1] - a[..., 1]) - (b[..., 1] - a[..., 1]) * (c[..., 0] - a[..., 0])
    guard = 0; k = 0
    while len(idx) > 3 and guard < 200000:
        guard += 1; m = len(idx); done = False
        for kk in range(m):
            k2 = (k + kk) % m
            i0, i1, i2 = idx[(k2 - 1) % m], idx[k2], idx[(k2 + 1) % m]
            a, b, c = o[i0], o[i1], o[i2]
            ar = cr(a, b, c)
            if abs(ar) <= 1e-13:
                idx.pop(k2); done = True; break            # collinear vertex: drop
            if ar < 0: continue
            rest = np.array([j for j in idx if j not in (i0, i1, i2)])
            p = o[rest]
            inside = (cr(a, b, p) > 1e-12) & (cr(b, c, p) > 1e-12) & (cr(c, a, p) > 1e-12)
            if not inside.any():
                tris.append([i0, i1, i2]); idx.pop(k2); done = True; k = k2; break
        if not done:
            idx.pop(0)
    if len(idx) == 3: tris.append(idx)
    tris = np.array(tris, np.int64).reshape(-1, 3)
    p = o[tris]                                             # never return a folded / zero-area triangle
    a2 = (p[:, 1, 0] - p[:, 0, 0]) * (p[:, 2, 1] - p[:, 0, 1]) - (p[:, 1, 1] - p[:, 0, 1]) * (p[:, 2, 0] - p[:, 0, 0])
    return tris[a2 > 1e-14]

def tri_area2(o, tri):
    """signed (doubled) areas of triangles `tri` on the 2D points `o`."""
    p = np.asarray(o, float)[np.asarray(tri)]
    return (p[:, 1, 0] - p[:, 0, 0]) * (p[:, 2, 1] - p[:, 0, 1]) - (p[:, 1, 1] - p[:, 0, 1]) * (p[:, 2, 0] - p[:, 0, 0])

def arc_pts(c, r, a0, a1, n):
    a = np.linspace(a0, a1, n)
    return np.stack([c[0] + r * np.cos(a), c[1] + r * np.sin(a)], 1)

def resample(path, n=None, step=None):
    path = np.asarray(path, float)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))])
    if n is None: n = max(2, int(math.ceil(s[-1] / step)) + 1)
    t = np.linspace(0, s[-1], n)
    return np.stack([np.interp(t, s, path[:, k]) for k in range(path.shape[1])], 1)

def catmull(pts, n=12, closed=False):
    """centripetal-ish Catmull-Rom through pts, n samples per span."""
    p = np.asarray(pts, float)
    if closed: p = np.concatenate([p[-1:], p, p[:2]])
    else: p = np.concatenate([2 * p[:1] - p[1:2], p, 2 * p[-1:] - p[-2:-1]])
    out = []
    t = np.linspace(0, 1, n, endpoint=False)[:, None]
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    if not closed: out.append(p[-2][None])
    return np.concatenate(out, 0)

class Spline:
    """natural cubic spline y(x), linear extrapolation."""
    def __init__(self, x, y):
        x = np.asarray(x, float); y = np.asarray(y, float); n = len(x)
        h = np.diff(x)
        A = np.zeros((n, n)); r = np.zeros(n)
        A[0, 0] = 1; A[-1, -1] = 1
        for i in range(1, n - 1):
            A[i, i - 1] = h[i - 1]; A[i, i] = 2 * (h[i - 1] + h[i]); A[i, i + 1] = h[i]
            r[i] = 3 * ((y[i + 1] - y[i]) / h[i] - (y[i] - y[i - 1]) / h[i - 1])
        c = np.linalg.solve(A, r)
        self.x, self.y, self.c, self.h = x, y, c, h
        self.b = (y[1:] - y[:-1]) / h - h * (2 * c[:-1] + c[1:]) / 3
        self.d = (c[1:] - c[:-1]) / (3 * h)
        self.s0 = self.b[0]; self.s1 = self.b[-1] + 2 * c[-2] * h[-1] + 3 * self.d[-1] * h[-1] ** 2
    def __call__(self, q):
        q = np.asarray(q, float)
        i = np.clip(np.searchsorted(self.x, q) - 1, 0, len(self.x) - 2)
        t = q - self.x[i]
        v = self.y[i] + self.b[i] * t + self.c[i] * t * t + self.d[i] * t ** 3
        v = np.where(q < self.x[0], self.y[0] + self.s0 * (q - self.x[0]), v)
        v = np.where(q > self.x[-1], self.y[-1] + self.s1 * (q - self.x[-1]), v)
        return v

def smoothstep(t):
    t = np.clip(t, 0, 1); return t * t * (3 - 2 * t)

# ---- tiny image IO ---------------------------------------------------------------
def write_png(path, a):
    a = np.asarray(a)
    if a.dtype != np.uint8: a = (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)
    h, w = a.shape[:2]; c = 1 if a.ndim == 2 else a.shape[2]
    ct = {1: 0, 2: 4, 3: 2, 4: 6}[c]
    raw = np.zeros((h, 1 + w * c), np.uint8); raw[:, 1:] = a.reshape(h, -1)
    def chunk(t, d): return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, ct, 0, 0, 0)) +
                chunk(b'IDAT', zlib.compress(raw.tobytes(), 3)) + chunk(b'IEND', b''))

def load_stage(path):
    z = np.load(path)
    out = defaultdict(dict)
    for k in z.files:
        if k.startswith('__'): continue
        m, a = k.split('|'); out[m][a] = z[k]
    return out, int(z['__nchart'][0])

# ---- noise ------------------------------------------------------------------------
def _hash2(ix, iy, seed):
    h = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + int(seed) * 362437) & 0xFFFFFFFF
    h = (h ^ (h >> 13)) * 1274126177 & 0xFFFFFFFF
    h = h ^ (h >> 16)
    return (h & 0xFFFFFF) / float(0xFFFFFF)

def vnoise(x, y, seed=0, octaves=1, lac=2.0, gain=0.5):
    """smooth value noise in [0,1] at arbitrary points (numpy arrays)."""
    x = np.asarray(x, float); y = np.asarray(y, float)
    out = np.zeros(np.broadcast(x, y).shape); amp = 1.0; tot = 0.0
    for o in range(octaves):
        xi = np.floor(x); yi = np.floor(y); fx = x - xi; fy = y - yi
        fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy)
        s = seed + o * 101
        a = _hash2(xi, yi, s); b = _hash2(xi + 1, yi, s); c = _hash2(xi, yi + 1, s); d = _hash2(xi + 1, yi + 1, s)
        out = out + amp * (a + (b - a) * fx + (c - a) * fy + (a - b - c + d) * fx * fy)
        tot += amp; amp *= gain; x = x * lac; y = y * lac
    return out / tot

MIRZ = np.diag([1.0, 1.0, -1.0, 1.0])
I4 = np.eye(4)

def deform(geo, fn):
    """apply fn(V)->V to all vertices of a (temporary) Geo in place."""
    for ps in geo.parts.values():
        for p in ps: p['V'] = np.asarray(fn(p['V'].astype(float)), np.float32)

def rrect(w, h, r, n=4):
    """rounded rectangle outline CCW centred on origin."""
    r = min(r, w / 2 - 1e-4, h / 2 - 1e-4)
    pts = []
    for cx, cy, a0 in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        a = np.radians(np.linspace(a0, a0 + 90, n + 1))
        pts.append(np.stack([cx + r * np.cos(a), cy + r * np.sin(a)], 1))
    return np.concatenate(pts, 0)

# ---- implicit surfaces ---------------------------------------------------------------
def surface_nets(f, lo, hi, res):
    """polygonise sdf f(P(n,3))->(n,) (negative inside) with naive surface nets. returns V (n,3), quads (m,4)"""
    lo = np.asarray(lo, float); hi = np.asarray(hi, float)
    n = np.ceil((hi - lo) / res).astype(int) + 1
    ax = [lo[d] + res * np.arange(n[d]) for d in range(3)]
    X, Y, Z = np.meshgrid(*ax, indexing='ij')
    Pn = np.stack([X, Y, Z], -1)
    G = f(Pn.reshape(-1, 3)).reshape(n)
    cs = np.zeros(tuple(n - 1) + (3,)); cc = np.zeros(tuple(n - 1))
    cross = []
    for d in range(3):
        sl0 = [slice(None)] * 3; sl1 = [slice(None)] * 3
        sl0[d] = slice(0, -1); sl1[d] = slice(1, None)
        g0 = G[tuple(sl0)]; g1 = G[tuple(sl1)]
        cr = (g0 < 0) != (g1 < 0)
        t = np.where(cr, g0 / np.where(cr, g0 - g1, 1.0), 0.0)
        pt = Pn[tuple(sl0)] + (Pn[tuple(sl1)] - Pn[tuple(sl0)]) * t[..., None]
        cross.append((cr, g0 < 0))
        o = [e for e in range(3) if e != d]
        for a in (0, 1):
            for b in (0, 1):
                s = [slice(None)] * 3
                s[o[0]] = slice(a, n[o[0]] - 1 + a); s[o[1]] = slice(b, n[o[1]] - 1 + b)
                cs += np.where(cr[tuple(s)][..., None], pt[tuple(s)], 0.0)
                cc += cr[tuple(s)]
    has = cc > 0
    vid = np.full(tuple(n - 1), -1, np.int64); vid[has] = np.arange(has.sum())
    V = cs[has] / cc[has][:, None]
    quads = []
    for d in range(3):
        cr, ins = cross[d]
        o = [e for e in range(3) if e != d]
        idx = np.argwhere(cr)
        ok = (idx[:, o[0]] >= 1) & (idx[:, o[0]] < n[o[0]] - 1) & (idx[:, o[1]] >= 1) & (idx[:, o[1]] < n[o[1]] - 1)
        idx = idx[ok]
        def cell(da, db):
            c = idx.copy(); c[:, o[0]] += da; c[:, o[1]] += db
            return vid[c[:, 0], c[:, 1], c[:, 2]]
        q = np.stack([cell(-1, -1), cell(0, -1), cell(0, 0), cell(-1, 0)], 1)
        flip = ins[idx[:, 0], idx[:, 1], idx[:, 2]]
        if d == 1: flip = ~flip
        q = np.where(flip[:, None], q[:, ::-1], q)
        quads.append(q)
    Q = np.concatenate(quads, 0)
    Q = Q[(Q >= 0).all(1)][:, ::-1]
    return V, Q

def sd_ellipsoid(P, c, r, R=None):
    q = P - np.asarray(c, float)
    if R is not None: q = q @ R          # world -> local (R columns = local axes)
    r = np.asarray(r, float)
    k0 = np.linalg.norm(q / r, axis=1); k1 = np.linalg.norm(q / (r * r), axis=1)
    return k0 * (k0 - 1.0) / np.maximum(k1, 1e-9)
def sd_capsule(P, a, b, ra, rb=None):
    a = np.asarray(a, float); b = np.asarray(b, float); rb = ra if rb is None else rb
    pa = P - a; ba = b - a
    h = np.clip((pa @ ba) / (ba @ ba), 0, 1)
    return np.linalg.norm(pa - ba * h[:, None], axis=1) - (ra + (rb - ra) * h)
def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)
def smax(a, b, k): return -smin(-a, -b, k)
def rotm(ax, ang):
    ax = unit(ax); c, s = math.cos(ang), math.sin(ang); x, y, z = ax
    return np.array([[c + x * x * (1 - c), x * y * (1 - c) - z * s, x * z * (1 - c) + y * s],
                     [y * x * (1 - c) + z * s, c + y * y * (1 - c), y * z * (1 - c) - x * s],
                     [z * x * (1 - c) - y * s, z * y * (1 - c) + x * s, c + z * z * (1 - c)]])
