# Stage 09: merge the stage files by material, pack every lightmap chart into two 4096 atlases (TEXCOORD_1), bake
# ambient occlusion of the ship alone (no sails) in Cycles, write build/final/*.npz + public/assets/ship/tex/ao_*.webp
#   blender -b --factory-startup -P 09_bake.py -- [--samples 192] [--size 4096] [--nobake]
import bpy, sys, os, json, math, subprocess, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, 'lib'))
from geo import load_stage, write_png
ROOT = os.path.abspath(os.path.join(HERE, '../..')); ASSET = os.path.join(ROOT, 'public/assets/ship')
BUILD = os.path.join(HERE, 'build'); FINAL = os.path.join(BUILD, 'final'); os.makedirs(FINAL, exist_ok=True)
os.makedirs(os.path.join(ASSET, 'tex'), exist_ok=True)
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def opt(name, default=None):
    if name in argv:
        i = argv.index(name); return argv[i + 1] if i + 1 < len(argv) and not argv[i + 1].startswith('--') else True
    return default
SIZE = int(opt('--size', 4096)); SAMPLES = int(opt('--samples', 192)); PAD = 2
STAGES = ['hull', 'hulldetail', 'deck', 'fittings', 'spars', 'rigfit']
ATLAS_A = {'hull_topsides', 'hull_copper', 'deck', 'paint_white'}           # atlas 0; everything else atlas 1
PAL_W, PAL_H = 256, 24                                                      # grey ramp for vertices without a chart

# ------------------------------------------------------------------ load + merge
def merge(files):
    bym = {}; choff = 0
    for f in files:
        st, nch = load_stage(f)
        for m, d in st.items():
            d = dict(d); d['CH'] = np.where(d['CH'] >= 0, d['CH'] + choff, -1)
            bym.setdefault(m, []).append(d)
        choff += nch
    out = {}
    for m, parts in bym.items():
        off = np.cumsum([0] + [len(p['V']) for p in parts[:-1]])
        out[m] = {k: np.concatenate([p[k] for p in parts]) for k in ('V', 'N', 'UV', 'C', 'LM', 'CH')}
        out[m]['T'] = np.concatenate([p['T'] + o for p, o in zip(parts, off)])
    return out, choff
ship, nch_ship = merge([os.path.join(BUILD, s + '.npz') for s in STAGES])
furl_ids = sorted(f[:-4] for f in os.listdir(os.path.join(BUILD, 'furled')) if f.endswith('.npz'))
furled = {}
choff = nch_ship
for sid in furl_ids:
    st, nch = load_stage(os.path.join(BUILD, 'furled', sid + '.npz'))
    d = dict(st['canvas_furled']); d['CH'] = np.where(d['CH'] >= 0, d['CH'] + choff, -1); choff += nch
    furled[sid] = d
NCH = choff
print('materials', len(ship), 'charts', NCH, 'tris ship', sum(len(d['T']) for d in ship.values()), 'furled', sum(len(d['T']) for d in furled.values()))

# ------------------------------------------------------------------ chart boxes
objs = [('ship:' + m, d, 0 if m in ATLAS_A else 1) for m, d in ship.items()] + [('furled:' + s, d, 1) for s, d in furled.items()]
lo = np.full((NCH, 2), 1e9); hi = np.full((NCH, 2), -1e9); atl = np.full(NCH, -1)
for name, d, a in objs:
    ok = d['CH'] >= 0
    np.minimum.at(lo, d['CH'][ok], d['LM'][ok]); np.maximum.at(hi, d['CH'][ok], d['LM'][ok]); atl[d['CH'][ok]] = a
used = atl >= 0
ext = np.where(used[:, None], hi - lo, 0.0)
rot = ext[:, 1] > ext[:, 0]                                   # lay every chart on its long side
wm = np.where(rot, ext[:, 1], ext[:, 0]); hm = np.where(rot, ext[:, 0], ext[:, 1])
print('chart area m2: atlas0 %.0f atlas1 %.0f' % ((wm * hm)[atl == 0].sum(), (wm * hm)[atl == 1].sum()), 'n', (atl == 0).sum(), (atl == 1).sum())

def pack(ids, s):
    """shelf packing; returns (ok, x0, y0, wpx, hpx) for the given chart ids at density s texels/m"""
    w = np.minimum(np.maximum(np.ceil(wm[ids] * s), 1), SIZE - 2 * PAD - 2).astype(int)
    h = np.maximum(np.ceil(hm[ids] * s), 1).astype(int)
    order = np.lexsort((-w, -h))
    x0 = np.zeros(len(ids), int); y0 = np.zeros(len(ids), int)
    x = 0; y = PAL_H + 4; rowh = 0
    W2 = w + 2 * PAD; H2 = h + 2 * PAD
    for i in order:
        if x + W2[i] > SIZE:
            x = 0; y += rowh; rowh = 0
        if rowh == 0:
            rowh = H2[i]
            if y + rowh > SIZE: return False, None
        x0[i] = x + PAD; y0[i] = y + PAD; x += W2[i]
    return True, (x0, y0, w, h)
PX = np.zeros((NCH, 4), int); DENS = []
for a in (0, 1):
    ids = np.nonzero(atl == a)[0]
    lo_s, hi_s = 2.0, 400.0
    for _ in range(26):
        mid = 0.5 * (lo_s + hi_s)
        ok, r = pack(ids, mid)
        if ok: lo_s = mid
        else: hi_s = mid
    ok, r = pack(ids, lo_s)
    PX[ids] = np.stack(r, 1); DENS.append(lo_s)
    print('atlas %d: %d charts, %.1f texels/m (%.1f mm/texel), fill %.2f' % (a, len(ids), lo_s, 1000 / lo_s, (r[2] * r[3]).sum() / SIZE ** 2))

def uv2(d):
    """atlas uv (u right, v down, 0..1) for vertices with a chart; palette vertices are filled in after the vertex bake"""
    ch = d['CH']; ok = ch >= 0; c = np.where(ok, ch, 0)
    l = d['LM'] - lo[c]
    a = np.where(rot[c], l[:, 1], l[:, 0]); b = np.where(rot[c], l[:, 0], l[:, 1])
    fa = a / np.maximum(wm[c], 1e-9); fb = b / np.maximum(hm[c], 1e-9)
    # keep half a texel inside the chart box so bilinear taps stay on baked texels
    px = PX[c, 0] + 0.5 + fa * (PX[c, 2] - 1); py = PX[c, 1] + 0.5 + fb * (PX[c, 3] - 1)
    uv = np.stack([px / SIZE, py / SIZE], 1)
    uv[~ok] = [(0.5 + 255) / SIZE, (PAL_H / 2) / SIZE]
    return uv.astype(np.float64), ok
for name, d, a in objs:
    d['UV2'], d['HASCH'] = uv2(d)

if opt('--nobake'):
    print('packing only'); sys.exit(0)

# ------------------------------------------------------------------ Blender scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
scn.render.engine = 'CYCLES'
pr = bpy.context.preferences.addons['cycles'].preferences
pr.compute_device_type = 'METAL'; pr.get_devices()
for dv in pr.devices: dv.use = (dv.type == 'METAL')
scn.cycles.device = 'GPU'; scn.cycles.samples = SAMPLES
scn.cycles.use_denoising = True
try: scn.cycles.denoiser = 'OPENIMAGEDENOISE'
except Exception as e: print('denoiser', e)
w = bpy.data.worlds.new('w'); scn.world = w
w.light_settings.distance = 9.0
try: scn.cycles.ao_bounces = 0
except Exception: pass
def to_b(P): P = np.asarray(P, float); return np.stack([P[..., 0], -P[..., 2], P[..., 1]], -1)
IMG = []
for a in (0, 1):
    im = bpy.data.images.new('ao%d' % a, SIZE, SIZE, alpha=True, float_buffer=True)
    im.pixels.foreach_set(np.zeros(SIZE * SIZE * 4, np.float32)); im.colorspace_settings.name = 'Non-Color'
    IMG.append(im)
OB = {}
for name, d, a in objs:
    V, Tr = d['V'], d['T']
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(V)); me.vertices.foreach_set('co', to_b(V).astype(np.float32).ravel())
    me.loops.add(len(Tr) * 3); me.loops.foreach_set('vertex_index', Tr.ravel().astype(np.int32))
    me.polygons.add(len(Tr)); me.polygons.foreach_set('loop_start', np.arange(0, len(Tr) * 3, 3, dtype=np.int32))
    me.polygons.foreach_set('loop_total', np.full(len(Tr), 3, np.int32))
    me.update()
    uvl = me.uv_layers.new(name='lm')
    u = d['UV2'][Tr.ravel()].copy(); u[:, 1] = 1 - u[:, 1]
    uvl.data.foreach_set('uv', u.astype(np.float32).ravel()); me.uv_layers.active = uvl
    me.polygons.foreach_set('use_smooth', np.ones(len(Tr), bool))
    me.normals_split_custom_set_from_vertices(to_b(d['N']).tolist())
    ca = me.color_attributes.new('ao', 'FLOAT_COLOR', 'POINT'); me.color_attributes.active_color = ca
    try: me.color_attributes.render_color_index = 0
    except Exception: pass
    ob = bpy.data.objects.new(name, me); scn.collection.objects.link(ob)
    mt = bpy.data.materials.new(name); mt.use_nodes = True
    tn = mt.node_tree.nodes.new('ShaderNodeTexImage'); tn.image = IMG[a]; mt.node_tree.nodes.active = tn; tn.select = True
    me.materials.append(mt)
    OB[name] = ob
    assert len(me.vertices) == len(V) and len(me.polygons) == len(Tr), name

COV = []
for a in (0, 1):
    im = bpy.data.images.new('cov%d' % a, SIZE, SIZE, alpha=True, float_buffer=False)
    im.pixels.foreach_set(np.zeros(SIZE * SIZE * 4, np.float32)); im.colorspace_settings.name = 'Non-Color'
    COV.append(im)
def set_images(imgs, emit):
    for n, ob in OB.items():
        mt = ob.data.materials[0]; nt = mt.node_tree
        tn = next(x for x in nt.nodes if x.type == 'TEX_IMAGE')
        a = 0 if tn.image.name.endswith('0') else 1
        tn.image = imgs[a]
        b = next(x for x in nt.nodes if x.type == 'BSDF_PRINCIPLED')
        b.inputs['Emission Color'].default_value = (1, 1, 1, 1); b.inputs['Emission Strength'].default_value = 1.0 if emit else 0.0
def bake(names, target, hide=(), kind='AO'):
    for n, ob in OB.items():
        ob.hide_render = n in hide; ob.select_set(n in names)
    bpy.context.view_layer.objects.active = OB[names[0]]
    scn.render.bake.margin = 0; scn.render.bake.use_clear = False; scn.render.bake.target = target
    t = time.time()
    bpy.ops.object.bake(type=kind, margin=0, use_clear=False, target=target, uv_layer='lm')
    print('baked %-14s %d objects in %.0fs' % (target, len(names), time.time() - t)); sys.stdout.flush()
shipn = [n for n in OB if n.startswith('ship:')]; furln = [n for n in OB if n.startswith('furled:')]
set_images(COV, True); scn.cycles.samples = 1
bake(shipn + furln, 'IMAGE_TEXTURES', kind='EMIT')
set_images(IMG, False); scn.cycles.samples = SAMPLES
bake(shipn, 'IMAGE_TEXTURES', hide=furln)
bake(furln, 'IMAGE_TEXTURES')
bake(shipn, 'VERTEX_COLORS', hide=furln)
bake(furln, 'VERTEX_COLORS')

# ------------------------------------------------------------------ read back
def fill(img, cov):
    """push-pull: fill uncovered texels from the coarser levels so gutters and mips carry sensible values"""
    lv = [(img * cov, cov.astype(np.float64))]
    while lv[-1][0].shape[0] > 1:
        c, wt = lv[-1]
        c2 = c.reshape(c.shape[0] // 2, 2, c.shape[1] // 2, 2).sum((1, 3)); w2 = wt.reshape(wt.shape[0] // 2, 2, wt.shape[1] // 2, 2).sum((1, 3))
        lv.append((c2, w2))
    out = lv[-1][0] / np.maximum(lv[-1][1], 1e-9)
    for c, wt in lv[-2::-1]:
        up = np.repeat(np.repeat(out, 2, 0), 2, 1)
        out = np.where(wt > 0, c / np.maximum(wt, 1e-9), up)
    return out
def mblur(img, cov, n=1):
    """3x3 binomial blur restricted to covered texels (removes residual grain without crossing gutters)"""
    k = np.array([1, 2, 1], float) / 4
    a = img * cov; b = cov.astype(float)
    for _ in range(n):
        for ax in (0, 1):
            a = sum(k[i] * np.roll(a, i - 1, ax) for i in range(3)); b = sum(k[i] * np.roll(b, i - 1, ax) for i in range(3))
    return np.where(cov, a / np.maximum(b, 1e-9), img)
stats = {}
for a in (0, 1):
    px = np.empty(SIZE * SIZE * 4, np.float32); IMG[a].pixels.foreach_get(px)
    px = px.reshape(SIZE, SIZE, 4)[::-1]
    cp = np.empty(SIZE * SIZE * 4, np.float32); COV[a].pixels.foreach_get(cp)
    cov = cp.reshape(SIZE, SIZE, 4)[::-1][..., 0] > 0.5; ao = np.clip(px[..., 0].astype(np.float64), 0, 1)
    ao = mblur(ao, cov, 2)
    full = fill(ao, cov)
    # palette ramp
    full[0:PAL_H, 0:PAL_W] = (np.arange(PAL_W) / (PAL_W - 1))[None, :]
    full[0:PAL_H, PAL_W:PAL_W + 8] = 1.0
    stats['ao%d' % a] = dict(coverage=float(cov.mean()), mean=float(ao[cov].mean()), p05=float(np.quantile(ao[cov], 0.05)))
    png = os.path.join(BUILD, 'ao_%d.png' % a); write_png(png, (np.clip(full, 0, 1) * 255 + 0.5).astype(np.uint8))
    subprocess.run(['cwebp', '-quiet', '-q', '92', '-m', '6', png, '-o', os.path.join(ASSET, 'tex', 'ao_%d.webp' % a)], check=True)
print('ao stats', stats)

for name, d, a in objs:
    me = OB[name].data
    col = np.empty(len(me.vertices) * 4, np.float32); me.color_attributes['ao'].data.foreach_get('color', col)
    vao = np.clip(col.reshape(-1, 4)[:, 0], 0, 1)
    uv = d['UV2']; nc = ~d['HASCH']
    uv[nc, 0] = (0.5 + vao[nc] * (PAL_W - 1)) / SIZE; uv[nc, 1] = (PAL_H / 2) / SIZE
    np.savez_compressed(os.path.join(FINAL, name.replace(':', '__') + '.npz'), V=d['V'], N=d['N'], UV=d['UV'], UV2=uv.astype(np.float32),
                        C=d['C'], T=d['T'].astype(np.uint32), atlas=np.array([a]))
    if nc.any(): stats[name] = dict(palette_verts=int(nc.sum()), vao_mean=float(vao[nc].mean()))
json.dump(dict(size=SIZE, density_texels_per_m=DENS, palette=[PAL_W, PAL_H], stats=stats), open(os.path.join(FINAL, 'atlas.json'), 'w'), indent=1)
print('done', {k: v for k, v in stats.items() if k.startswith('ao')})
