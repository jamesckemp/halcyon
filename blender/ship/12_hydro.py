# Stage 12: hydrostatics (hydro.json), hull signed distance field (hullsdf.bin/json) and lights.json.
# Everything is measured on the hull MESH of build/hull.npz (outer shell, keel, stem, sternpost, rudder) by ray casting.
import sys, os, json, math, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, 'lib'))
import hullform as hf, plan
from geo import load_stage
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
from mathutils import Vector
ROOT = os.path.abspath(os.path.join(HERE, '../..')); ASSET = os.path.join(ROOT, 'public/assets/ship')
st, _ = load_stage(os.path.join(HERE, 'build', 'hull.npz'))
V = []; Tn = []; off = 0
for m in ('hull_copper', 'hull_topsides'):
    V.append(st[m]['V'].astype(float)); Tn.append(st[m]['T'] + off); off += len(st[m]['V'])
V = np.concatenate(V); Tn = np.concatenate(Tn)
bvh = BVHTree.FromPolygons([tuple(v) for v in V], [tuple(int(i) for i in t) for t in Tn], all_triangles=True)
print('hull mesh for hydrostatics: %d verts %d tris, bbox x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f' % (len(V), len(Tn), V[:, 0].min(), V[:, 0].max(), V[:, 1].min(), V[:, 1].max(), V[:, 2].min(), V[:, 2].max()))

def half(x, y):
    """starboard half-breadth of the mesh at (x, y): first hit of a ray shot from outboard towards the centreline"""
    h = bvh.ray_cast(Vector((x, y, 30.0)), Vector((0, 0, -1.0)))
    return max(h[0].z, 0.0) if h[0] is not None else 0.0

# ------------------------------------------------------------------ half-breadth raster
DX, DY = 0.05, 0.025
xs = np.arange(-33.0, 32.5 + 1e-9, DX); ys = np.arange(hf.YK - 0.05, 6.2 + 1e-9, DY)
Z = np.zeros((len(xs), len(ys)))
for i, x in enumerate(xs):
    for j, y in enumerate(ys):
        Z[i, j] = half(float(x), float(y))
ytop = np.array([float(hf.y_top(np.clip(x, hf.XQ - 3.4, 30.6))) for x in xs])
print('raster', Z.shape, 'max half breadth %.3f' % Z.max())
def Zi(x, y):
    """bilinear lookup of the raster"""
    fx = np.clip((np.asarray(x, float) - xs[0]) / DX, 0, len(xs) - 1.001); fy = np.clip((np.asarray(y, float) - ys[0]) / DY, 0, len(ys) - 1.001)
    i = fx.astype(int); j = fy.astype(int); a = fx - i; b = fy - j
    return Z[i, j] * (1 - a) * (1 - b) + Z[i + 1, j] * a * (1 - b) + Z[i, j + 1] * (1 - a) * b + Z[i + 1, j + 1] * a * b

# ------------------------------------------------------------------ hydrostatics at the design waterline y = 0
def hydro_at(T_wl=0.0):
    sub = ys <= T_wl
    Zs = Z[:, sub]
    vol = 2 * Zs.sum() * DX * DY
    mx = 2 * (Zs * xs[:, None]).sum() * DX * DY; my = 2 * (Zs * ys[sub][None, :]).sum() * DX * DY
    wl = np.array([half(float(x), T_wl - 1e-4) for x in xs])
    awp = 2 * wl.sum() * DX
    lcf = 2 * (wl * xs).sum() * DX / awp
    it = 2 / 3 * (wl ** 3).sum() * DX
    il = 2 * (wl * (xs - lcf) ** 2).sum() * DX
    on = np.nonzero(wl > 1e-4)[0]
    sect = 2 * Zs.sum(1) * DY
    return dict(volume=vol, LCB=mx / vol, VCB=my / vol, KB=my / vol - hf.YK, Awp=awp, LCF=lcf, IT=it, IL=il, BM=it / vol, BML=il / vol,
                LWL=float(xs[on[-1]] - xs[on[0]] + DX), xAft=float(xs[on[0]]), xFwd=float(xs[on[-1]]), B=2 * float(wl.max()), Bmax=2 * float(Z.max()),
                Amid=float(sect.max()), wl=wl, sect=sect)
H = hydro_at(0.0)
Tdr = -hf.YK
Cb = H['volume'] / (H['LWL'] * H['B'] * Tdr); Cm = H['Amid'] / (H['B'] * Tdr); Cp = H['volume'] / (H['Amid'] * H['LWL']); Cwp = H['Awp'] / (H['LWL'] * H['B'])
print('LWL %.2f B %.2f T %.2f vol %.1f m3 (%.0f t SW) KB %.2f BM %.2f Awp %.1f LCB %.2f LCF %.2f Cb %.3f Cp %.3f Cm %.3f Cwp %.3f' % (
    H['LWL'], H['B'], Tdr, H['volume'], H['volume'] * 1.025, H['KB'], H['BM'], H['Awp'], H['LCB'], H['LCF'], Cb, Cp, Cm, Cwp))
# curves of form: displacement etc. at other draughts (useful for the buoyancy solver)
curves = []
for dT in (-2.0, -1.5, -1.0, -0.5, 0.0, 0.5, 1.0, 1.5, 2.0):
    h = hydro_at(dT); curves.append(dict(waterlineY=dT, draught=round(Tdr + dT, 3), volume=round(h['volume'], 2), waterplaneArea=round(h['Awp'], 2),
                                         KB=round(h['KB'], 3), BM=round(h['BM'], 3), LCB=round(h['LCB'], 3), LCF=round(h['LCF'], 3)))
# stations: half sections keel -> rail
NST, NPT = 49, 32
sx = np.linspace(H['xAft'] - 2.7, 30.4, NST)
stations = []
for x in sx:
    yt = float(hf.y_top(np.clip(x, hf.XQ - 3.3, 30.6)))
    col = np.array([half(float(x), float(y)) for y in ys])
    on = np.nonzero(col > 1e-4)[0]
    if len(on) < 2: continue
    y0 = float(ys[on[0]]); y1 = min(float(ys[on[-1]]), yt)
    t = np.linspace(0, 1, NPT - 1); yy = y0 + (y1 - y0) * (0.5 * t + 0.5 * t ** 2 * (3 - 2 * t))          # finer near the keel and bilge
    pts = [[round(y0, 3), 0.0]] + [[round(float(y), 3), round(half(float(x), float(y)), 3)] for y in yy]
    stations.append(dict(x=round(float(x), 3), half=pts))
print('stations', len(stations), 'points', len(stations[0]['half']))
# windage
above = ys > 0
lat = 0.0; mxl = 0.0; myl = 0.0
for i, x in enumerate(xs):
    msk = (Z[i] > 1e-4) & above & (ys <= ytop[i] + 0.02)
    a = msk.sum() * DX * DY; lat += a; mxl += a * x; myl += (ys[msk]).sum() * DX * DY
front = 2 * np.max(np.where((above & True)[None, :], Z, 0), axis=0).sum() * DY
R = json.load(open(os.path.join(ASSET, 'ropes.json')))['ropes']
rig_lat = 0.0; rig_my = 0.0; rig_front = 0.0
for r in R:
    P = np.array(r['points']); d = np.diff(P, axis=0); c = 0.5 * (P[1:] + P[:-1])
    ll = np.hypot(d[:, 0], d[:, 1]); lf = np.hypot(d[:, 2], d[:, 1])
    rig_lat += (ll * 2 * r['radius']).sum(); rig_my += (ll * 2 * r['radius'] * c[:, 1]).sum(); rig_front += (lf * 2 * r['radius']).sum()
sp_lat = 0.0; sp_my = 0.0; sp_front = 0.0
for m in plan.MASTS:
    for (y0, y1, d) in ((m.yd, m.top, 0.72 * m.k), (m.top, m.hounds, 0.42 * m.k), (m.hounds, m.truck, 0.20 * m.k)):
        a = (y1 - y0) * d; sp_lat += a; sp_my += a * 0.5 * (y0 + y1); sp_front += a
    a = m.topw * 1.4 * 0.35; sp_lat += a; sp_my += a * m.top; sp_front += 2 * m.topw * 0.35
for y in plan.ALL_YARDS:
    b = math.radians(plan.BRACE[y.kind]); a = y.L * y.dia * 0.8
    sp_lat += a * math.sin(b); sp_my += a * math.sin(b) * y.y; sp_front += a * math.cos(b)
a = 11.0 * 0.66 + 14.2 * 0.26; sp_lat += a; sp_my += a * 7.0
a = 19.2 * 0.28 + 12.2 * 0.17; sp_lat += a; sp_my += a * 9.0
deck_lat = 7.3 * 2.1 + 4.6 * 2.05 + 6.7 * 0.9 * 2 + 4.3 * 0.62          # houses, boats, trunk
S = json.load(open(os.path.join(ASSET, 'sails.json')))
sail_area = sum(s['area'] for s in S['sails'])
hydro = dict(
    meta=dict(units='metres, m2, m3', frame='x forward, y up from the design waterline (y=0), z starboard; origin amidships on the centreline',
              source='ray-cast measurement of the exported hull mesh (shell + keel + stem + sternpost + rudder), raster %.3f x %.3f m' % (DX, DY),
              stations='half = [[y, z], ...] from the keel (first point on the centreline) up the starboard side to the rail; mirror for port'),
    LOA_hull=round(float(V[:, 0].max() - V[:, 0].min()), 3), LWL=round(H['LWL'], 3), xAftWL=round(H['xAft'], 3), xFwdWL=round(H['xFwd'], 3),
    B=round(H['Bmax'], 3), Bwl=round(H['B'], 3), T=round(Tdr, 3), keelY=hf.YK, depthToRailAmidships=round(float(hf.y_top(0.0)) - hf.YK, 3),
    freeboardToDeckAmidships=round(float(hf.y_dc(0.0)), 3),
    displacementVolume=round(H['volume'], 2), displacementMassSW=round(H['volume'] * 1025.0, 0), KB=round(H['KB'], 3), VCB=round(H['VCB'], 3),
    BM=round(H['BM'], 3), BML=round(H['BML'], 2), waterplaneArea=round(H['Awp'], 2), IT=round(H['IT'], 1), IL=round(H['IL'], 0),
    LCB=round(H['LCB'], 3), LCF=round(H['LCF'], 3), midshipArea=round(H['Amid'], 2),
    coefficients=dict(Cb=round(Cb, 3), Cp=round(Cp, 3), Cm=round(Cm, 3), Cwp=round(Cwp, 3)),
    suggested=dict(note='not measured: loading assumption for the rigid body', KG=round(H['KB'] + H['BM'] - 1.05, 3), GM=1.05,
                   radiusOfGyration=dict(roll=round(0.38 * H['Bmax'], 2), pitch=round(0.25 * H['LWL'], 2), yaw=round(0.25 * H['LWL'], 2))),
    curvesOfForm=curves,
    windage=dict(lateralAreaHull=round(lat, 2), lateralCentroidHull=[round(mxl / lat, 2), round(myl / lat, 2)], frontalAreaHull=round(float(front), 2),
                 topHamper=dict(lateralAreaSpars=round(sp_lat, 2), lateralAreaRigging=round(rig_lat, 2), lateralAreaDeckStructures=round(deck_lat, 2),
                                lateralArea=round(sp_lat + rig_lat + deck_lat, 2), centroidY=round((sp_my + rig_my + deck_lat * 4.6) / (sp_lat + rig_lat + deck_lat), 2),
                                frontalArea=round(sp_front + rig_front + 30.0, 2)),
                 sailAreaTotal=round(sail_area, 1)),
    mastTops=dict(fore=np.round(plan.FORE.ax(plan.FORE.truck, dx=plan.FORE.dxg), 3).tolist(), main=np.round(plan.MAIN.ax(plan.MAIN.truck, dx=plan.MAIN.dxg), 3).tolist(),
                  mizzen=np.round(plan.MIZ.ax(plan.MIZ.truck, dx=plan.MIZ.dxg), 3).tolist(), jibboomTip=np.round(plan.JB_TIP, 3).tolist(),
                  spankerBoomEnd=np.round(plan.BOOM_END, 3).tolist(), gaffPeak=np.round(plan.GAFF_PEAK, 3).tolist()),
    mastSteps=dict(fore=[plan.FORE.xd, round(plan.FORE.yd, 3), 0], main=[plan.MAIN.xd, round(plan.MAIN.yd, 3), 0], mizzen=[plan.MIZ.xd, round(plan.MIZ.yd, 3), 0]),
    stations=stations)
json.dump(hydro, open(os.path.join(ASSET, 'hydro.json'), 'w'), separators=(',', ':'))

# ------------------------------------------------------------------ signed distance field
NX, NY, NZ = 144, 48, 48
gx = np.linspace(-36, 36, NX); gy = np.linspace(-8, 8, NY); gz = np.linspace(-8, 8, NZ)
def lid(x, z):
    return np.vectorize(lambda a, b: plan.deck_y(float(np.clip(a, hf.XQ - 3.3, 30.5)), float(b)))(x, z)
# surface samples of the closed envelope: sides below the deck edge, the deck lid, and the thin ends
pts = []
lid_edge = np.array([[plan.deck_y(float(np.clip(x, hf.XQ - 3.3, 30.5)), float(Z[i, j])) for j in range(len(ys))] for i, x in enumerate(xs[::2])])
Zc = Z[::2]; xc = xs[::2]
inside_prof = (Zc > 1e-4) & (ys[None, :] <= lid_edge + 1e-6)
ii, jj = np.nonzero(inside_prof)
for sgn in (1, -1): pts.append(np.stack([xc[ii], ys[jj], sgn * Zc[ii, jj]], 1))
# boundary of the profile: fill across the thickness
pad = np.pad(inside_prof, 1)
edge = inside_prof & ~(pad[:-2, 1:-1] & pad[2:, 1:-1] & pad[1:-1, :-2] & pad[1:-1, 2:])
ei, ej = np.nonzero(edge)
for i, j in zip(ei, ej):
    zz = np.arange(-Zc[i, j], Zc[i, j] + 1e-9, 0.05)
    pts.append(np.stack([np.full(len(zz), xc[i]), np.full(len(zz), ys[j]), zz], 1))
lx = np.arange(-32.5, 31.5, 0.08); lz = np.arange(-5.6, 5.6 + 1e-9, 0.08)
LX, LZ = np.meshgrid(lx, lz, indexing='ij'); LY = lid(LX, LZ)
ok = np.abs(LZ) <= Zi(LX, LY)
pts.append(np.stack([LX[ok], LY[ok], LZ[ok]], 1))
P = np.concatenate(pts)
kd = KDTree(len(P))
for i, p in enumerate(P): kd.insert(p, i)
kd.balance()
print('sdf surface samples', len(P))
GX, GY, GZ = np.meshgrid(gx, gy, gz, indexing='ij')
ins = (np.abs(GZ) < Zi(GX, GY)) & (GY < lid(GX, GZ)) & (GX > xs[0]) & (GX < xs[-1]) & (GY > ys[0])
D = np.empty(GX.shape)
flat = np.stack([GX.ravel(), GY.ravel(), GZ.ravel()], 1)
dd = np.array([kd.find(p)[2] for p in flat])
D = dd.reshape(GX.shape) * np.where(ins, -1.0, 1.0)
out = np.transpose(D, (2, 1, 0)).astype('<f2')              # [z][y][x] -> x fastest, then y, then z
out.tofile(os.path.join(ASSET, 'hullsdf.bin'))
json.dump(dict(file='hullsdf.bin', dtype='float16', endian='little', dims=[NX, NY, NZ], order='index = ix + nx*(iy + ny*iz) (x fastest, then y, then z)',
               min=[-36, -8, -8], max=[36, 8, 8], spacing=[72 / (NX - 1), 16 / (NY - 1), 16 / (NZ - 1)],
               samples='node centred: x_i = min.x + i*spacing.x (first and last samples lie on the box faces)',
               units='metres', sign='negative inside the hull envelope', frame='ship frame: x forward, y up from design waterline, z starboard',
               envelope='outer shell + keel + stem + sternpost + rudder, closed at the weather decks (main deck, forecastle, poop); bulwarks, rails and everything above the decks are NOT part of the envelope',
               accuracy='distance to a %.0f mm surface sampling of the hull mesh; error < 0.04 m' % 50.0,
               range=[round(float(D.min()), 3), round(float(D.max()), 3)], insideFraction=round(float(ins.mean()), 5),
               insideVolumeFromField=round(float(ins.sum() * (72 / (NX - 1)) * (16 / (NY - 1)) * (16 / (NZ - 1))), 1)),
          open(os.path.join(ASSET, 'hullsdf.json'), 'w'), indent=1)
print('sdf range %.2f..%.2f, inside volume (coarse) %.0f m3, bytes %d' % (D.min(), D.max(), ins.sum() * (72 / (NX - 1)) * (16 / (NY - 1)) * (16 / (NZ - 1)), out.nbytes))

# ------------------------------------------------------------------ lights
L = []
for f in ('lights_hull.json', 'lights_deck.json', 'lights_fittings.json'):
    L += json.load(open(os.path.join(HERE, 'build', f)))
WARM = [1.0, 0.74, 0.42]
for l in L:
    if l.get('color') == 'warm' or 'color' not in l: l['color'] = WARM
    l['pos'] = [round(float(v), 3) for v in l['pos']]
    l['material'] = {'sidelight_S': 'glow_starboard', 'sidelight_P': 'glow_port'}.get(l['id'], 'glow')
    l.setdefault('intensity', {'stern': 1.0, 'sidelight': 1.0, 'deck': 0.7, 'lamp': 0.3, 'porthole': 0.5, 'skylight': 0.8, 'window': 0.5}.get(l['type'], 0.5))
kinds = {}
for l in L: kinds[l['type']] = kinds.get(l['type'], 0) + 1
json.dump(dict(meta=dict(units='metres', frame='ship frame: x forward, y up, z starboard', note='pos = centre of the pane / flame; dir (where given) = outward normal of the pane; '
                         'emissive panes use the glTF materials glow (warm lamps, portholes, skylights), glow_port (red sidelight lens) and glow_starboard (green sidelight lens); '
                         'scale their emissive with weather.lanterns', sidelightArcs='port and starboard lights show from right ahead to 22.5 deg abaft the beam, stern light 135 deg astern'),
               lights=L), open(os.path.join(ASSET, 'lights.json'), 'w'), separators=(',', ':'))
print('lights', len(L), kinds)
