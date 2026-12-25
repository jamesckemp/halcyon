# Preview renders in Cycles of whatever stages exist in build/.  blender -b --factory-startup -P 10_render.py -- [opts]
#   --shots a,b,c     named shots (see SHOTS)      --cam x,y,z,tx,ty,tz,lens  custom (ship coords)
#   --res 1600x1000   --samples 64   --stages hull,deck   --ropes --sails --sea --out name
import bpy, sys, os, json, math, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, 'lib'))
from geo import load_stage
ROOT = os.path.abspath(os.path.join(HERE, '../..'))
OUT = os.path.join(ROOT, 'shots/ship'); ASSET = os.path.join(ROOT, 'public/assets/ship')
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
def opt(name, default=None):
    if name in argv:
        i = argv.index(name); return argv[i + 1] if i + 1 < len(argv) and not argv[i + 1].startswith('--') else True
    return default
SHOTS = {
    'profile':   ((2, 10, 170), (4, 15, 0), 58),
    'profile_p': ((2, 10, -170), (4, 15, 0), 58),
    'hullside':  ((0, 4, 80), (0, 1.0, 0), 50),
    'bow34':     ((75, 14, 60), (6, 13, 0), 50),
    'stern34':   ((-78, 12, 52), (2, 13, 0), 50),
    'bowlow':    ((52, 2.5, 26), (24, 3, 0), 50),
    'sternlow':  ((-50, 3, 20), (-24, 2.5, 0), 55),
    'bowclose':  ((41, 5, 9), (30.5, 3.6, 0), 60),
    'sternclose': ((-39, 3.6, 5.5), (-30, 2.9, 0), 55),
    'stern_dead': ((-45, 4, 0), (-30, 3, 0), 60),
    'deckmid':   ((-9, 16, 13), (-3, 2.5, 0), 35),
    'deckfwd':   ((6, 14, 9), (22, 3.5, 0), 35),
    'deckaft':   ((-6, 13, -9), (-24, 3.5, 0), 35),
    'top':       ((0, 120, 0.01), (0, 0, 0), 60),
    'bow_dead':  ((70, 4, 0.01), (28, 2, 0), 60),
    'under':     ((20, -30, 50), (0, -2, 0), 50),
    'foretop':   ((24, 21, 7), (16.3, 18.5, 0), 40),
    'maintop':   ((-9, 22, 8), (-1.7, 19, 0), 40),
    'aloft':     ((14, 44, 30), (-2, 26, 0), 35),
    'poop':      ((-17, 9, 7), (-26, 4.2, 0), 35),
    'focsle':    ((33, 10, 6), (25, 5.2, 0), 35),
    'bowsprit':  ((50, 9, 14), (38, 7, 0), 50),
    'full34':    ((95, 22, 110), (4, 17, 0), 50),
    'fullq':     ((-90, 26, 105), (2, 17, 0), 50),
    'fullbow':   ((120, 12, 30), (4, 18, 0), 60),
    'shrouds':   ((4, 6.5, 13), (-2.5, 6.0, 5.0), 40),
    'pinrail':   ((0.5, 5.6, 1.2), (-3.5, 4.0, 5.0), 35),
    'fife':      ((1.5, 5.5, 2.6), (-2.6, 3.6, 0), 35),
    'crosstrees': ((4, 31, 6), (-3.0, 29.5, 0), 40),
}
shots = (opt('--shots', 'profile') or 'profile').split(',')
res = [int(v) for v in opt('--res', '1600x1000').split('x')]
samples = int(opt('--samples', 48))
stages = opt('--stages', None)

FALLBACK = {'hull_topsides': (0.03, 0.03, 0.035, 0.35, 0), 'hull_copper': (0.55, 0.36, 0.2, 0.45, 1), 'deck': (0.42, 0.33, 0.22, 0.7, 0),
            'wood_teak': (0.25, 0.13, 0.06, 0.4, 0), 'spar_varnish': (0.5, 0.3, 0.12, 0.35, 0), 'paint_white': (0.8, 0.79, 0.74, 0.5, 0),
            'paint_black': (0.02, 0.02, 0.02, 0.4, 0), 'paint_color': (0.8, 0.8, 0.8, 0.5, 0), 'iron': (0.06, 0.055, 0.05, 0.6, 0.6),
            'brass': (0.8, 0.6, 0.25, 0.3, 1), 'gold_leaf': (0.95, 0.7, 0.25, 0.25, 1), 'canvas': (0.6, 0.57, 0.48, 0.9, 0),
            'canvas_furled': (0.72, 0.68, 0.58, 0.9, 0), 'rope_coil': (0.55, 0.43, 0.27, 0.9, 0), 'wood_dark': (0.08, 0.05, 0.035, 0.6, 0),
            'glow': (0.02, 0.02, 0.02, 0.1, 0), 'glow_port': (0.3, 0.02, 0.02, 0.1, 0), 'glow_starboard': (0.02, 0.3, 0.08, 0.1, 0), 'glass': (0.02, 0.02, 0.02, 0.05, 0)}

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
scn.render.engine = 'CYCLES'
pr = bpy.context.preferences.addons['cycles'].preferences
pr.compute_device_type = 'METAL'; pr.get_devices()
for d in pr.devices: d.use = (d.type == 'METAL')
scn.cycles.device = 'GPU'; scn.cycles.samples = samples; scn.cycles.use_denoising = True
scn.render.resolution_x, scn.render.resolution_y = res
scn.view_settings.view_transform = 'Filmic' if 'Filmic' in [e.identifier for e in type(scn.view_settings).bl_rna.properties['view_transform'].enum_items] else 'AgX'
scn.view_settings.look = 'None'

def to_b(P):
    P = np.asarray(P, float); return np.stack([P[..., 0], -P[..., 2], P[..., 1]], -1)

def make_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    fb = FALLBACK.get(name, (0.5, 0.5, 0.5, 0.5, 0))
    col = nt.nodes.new('ShaderNodeVertexColor'); col.layer_name = 'Col'
    mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'; mix.inputs[0].default_value = 1.0
    tb = os.path.join(ASSET, 'tex', name + '_base.webp')
    if os.path.exists(tb) and not opt('--flat'):
        def tex(suffix, cs):
            t = nt.nodes.new('ShaderNodeTexImage'); t.image = bpy.data.images.load(os.path.join(ASSET, 'tex', name + suffix)); t.image.colorspace_settings.name = cs; return t
        t = tex('_base.webp', 'sRGB'); nt.links.new(t.outputs['Color'], mix.inputs[6])
        o = tex('_orm.webp', 'Non-Color'); sep = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(o.outputs['Color'], sep.inputs[0])
        nt.links.new(sep.outputs[1], bsdf.inputs['Roughness']); nt.links.new(sep.outputs[2], bsdf.inputs['Metallic'])
        nn = tex('_normal.webp', 'Non-Color'); nm = nt.nodes.new('ShaderNodeNormalMap'); nt.links.new(nn.outputs['Color'], nm.inputs['Color'])
        nt.links.new(nm.outputs['Normal'], bsdf.inputs['Normal'])
    else:
        mix.inputs[6].default_value = (*fb[:3], 1)
        bsdf.inputs['Roughness'].default_value = fb[3]; bsdf.inputs['Metallic'].default_value = fb[4]
    nt.links.new(col.outputs['Color'], mix.inputs[7]); nt.links.new(mix.outputs[2], bsdf.inputs['Base Color'])
    if opt('--backface'):
        gi = nt.nodes.new('ShaderNodeNewGeometry'); em = nt.nodes.new('ShaderNodeEmission'); em.inputs[0].default_value = (1, 0, 1, 1); em.inputs[1].default_value = 1
        ms = nt.nodes.new('ShaderNodeMixShader'); outn = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
        nt.links.new(gi.outputs['Backfacing'], ms.inputs[0]); nt.links.new(bsdf.outputs[0], ms.inputs[1]); nt.links.new(em.outputs[0], ms.inputs[2]); nt.links.new(ms.outputs[0], outn.inputs[0])
    if name == 'glow':
        bsdf.inputs['Emission Color'].default_value = (1.0, 0.6, 0.25, 1); bsdf.inputs['Emission Strength'].default_value = float(opt('--glow', 0.0))
    return m

total = 0
bdir = os.path.join(HERE, 'build')
files = sorted(f for f in os.listdir(bdir) if f.endswith('.npz') and not f.startswith('_'))
if stages: files = [f for f in files if f[:-4] in stages.split(',')]
if opt('--sails'): files = [f for f in files if f != 'furled.npz']
bym = {}
for f in files:
    st, _ = load_stage(os.path.join(bdir, f))
    for m, d in st.items(): bym.setdefault(m, []).append(d)
for m, parts in bym.items():
    V = np.concatenate([p['V'] for p in parts]); N = np.concatenate([p['N'] for p in parts])
    UV = np.concatenate([p['UV'] for p in parts]); C = np.concatenate([p['C'] for p in parts])
    off = np.cumsum([0] + [len(p['V']) for p in parts[:-1]])
    Tr = np.concatenate([p['T'] + o for p, o in zip(parts, off)])
    total += len(Tr)
    me = bpy.data.meshes.new(m)
    me.vertices.add(len(V)); me.vertices.foreach_set('co', to_b(V).ravel())
    me.loops.add(len(Tr) * 3); me.loops.foreach_set('vertex_index', Tr.ravel().astype(np.int32))
    me.polygons.add(len(Tr)); me.polygons.foreach_set('loop_start', np.arange(0, len(Tr) * 3, 3, dtype=np.int32))
    me.polygons.foreach_set('loop_total', np.full(len(Tr), 3, np.int32))
    me.update(); me.validate()
    uv = me.uv_layers.new(name='UVMap')
    uvl = UV[Tr.ravel()].copy(); uvl[:, 1] = 1 - uvl[:, 1]
    uv.data.foreach_set('uv', uvl.ravel())
    ca = me.color_attributes.new('Col', 'FLOAT_COLOR', 'POINT')
    ca.data.foreach_set('color', np.concatenate([C, np.ones((len(C), 1))], 1).ravel())
    me.polygons.foreach_set('use_smooth', np.ones(len(Tr), bool))
    me.normals_split_custom_set_from_vertices(to_b(N).tolist())
    ob = bpy.data.objects.new(m, me); scn.collection.objects.link(ob)
    me.materials.append(make_mat(m))
print('triangles', total)

def curve_from(polys, radius, name, color, rough=0.8):
    cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = 1.0; cu.bevel_resolution = 1
    for pts, r in polys:
        sp = cu.splines.new('POLY'); sp.points.add(len(pts) - 1)
        b = to_b(pts)
        sp.points.foreach_set('co', np.concatenate([b, np.ones((len(b), 1))], 1).ravel())
        sp.points.foreach_set('radius', np.full(len(b), r))
    ob = bpy.data.objects.new(name, cu); scn.collection.objects.link(ob)
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); b.inputs['Base Color'].default_value = (*color, 1); b.inputs['Roughness'].default_value = rough
    cu.materials.append(m)

if opt('--ropes') and os.path.exists(os.path.join(ASSET, 'ropes.json')):
    R = json.load(open(os.path.join(ASSET, 'ropes.json')))['ropes']
    cols = {'tarred': (0.012, 0.011, 0.01), 'manila': (0.42, 0.33, 0.2), 'wire': (0.05, 0.05, 0.055)}
    for c in cols:
        polys = [(np.array(r['points']), r['radius']) for r in R if r['color'] == c]
        if polys: curve_from(polys, 1, 'ropes_' + c, cols[c])
    print('ropes', len(R))

if opt('--sails') and os.path.exists(os.path.join(ASSET, 'sails.json')):
    sys.path.insert(0, HERE)
    import sailpreview
    sailpreview.build(json.load(open(os.path.join(ASSET, 'sails.json'))), scn, to_b, hide_furled=True)
elif opt('--nofurl'):
    pass

# world / light
w = bpy.data.worlds.new('w'); scn.world = w; w.use_nodes = True
nt = w.node_tree; bg = next(n for n in nt.nodes if n.type == 'BACKGROUND')
sky = nt.nodes.new('ShaderNodeTexSky')
try: sky.sky_type = 'HOSEK_WILKIE'
except Exception:
    pass
sun_dir = np.array([float(v) for v in (opt('--sun', '-0.45,0.6,0.66')).split(',')]); sun_dir /= np.linalg.norm(sun_dir)
try:
    sky.sun_direction = to_b(sun_dir).tolist(); sky.turbidity = 3.0
except Exception as e: print('sky', e)
nt.links.new(sky.outputs[0], bg.inputs[0]); bg.inputs[1].default_value = float(opt('--sky', 1.0))
sd = bpy.data.lights.new('sun', 'SUN'); sd.energy = float(opt('--sunE', 5.0)); sd.angle = math.radians(1.2); sd.color = (1.0, 0.95, 0.88)
so = bpy.data.objects.new('sun', sd); scn.collection.objects.link(so)
from mathutils import Vector
so.rotation_euler = Vector(to_b(sun_dir).tolist()).to_track_quat('Z', 'Y').to_euler()
if opt('--sea'):
    bpy.ops.mesh.primitive_plane_add(size=3000, location=(0, 0, 0))
    sea = bpy.context.object; m = bpy.data.materials.new('sea'); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (0.01, 0.035, 0.05, 1); b.inputs['Roughness'].default_value = 0.12
    nz = m.node_tree.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 0.6; nz.inputs['Detail'].default_value = 6
    bp = m.node_tree.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = 0.25; bp.inputs['Distance'].default_value = 0.4
    m.node_tree.links.new(nz.outputs[0], bp.inputs['Height']); m.node_tree.links.new(bp.outputs[0], b.inputs['Normal'])
    sea.data.materials.append(m)

cam = bpy.data.cameras.new('cam'); co = bpy.data.objects.new('cam', cam); scn.collection.objects.link(co); scn.camera = co
cam.clip_start = 0.1; cam.clip_end = 5000
def setcam(pos, tgt, lens):
    co.location = to_b(pos).tolist(); cam.lens = lens
    d = Vector(to_b(tgt).tolist()) - co.location
    co.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()
todo = [(s, SHOTS[s]) for s in shots if s in SHOTS]
if opt('--backface'): scn.view_settings.view_transform = 'Standard'; scn.view_settings.look = 'None'      # exact magenta for check/backface_count.py
if opt('--cam'):
    v = [float(x) for x in opt('--cam').split(',')]
    todo = [(opt('--out', 'custom'), (v[0:3], v[3:6], v[6]))]
for name, (pos, tgt, lens) in todo:
    setcam(pos, tgt, lens)
    scn.render.filepath = os.path.join(OUT, (opt('--prefix', '') or '') + name + '.png')
    scn.render.image_settings.file_format = 'PNG'
    bpy.ops.render.render(write_still=True)
    print('rendered', scn.render.filepath)
