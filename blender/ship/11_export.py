# Stage 11: write the GLB (numpy -> glTF 2.0 binary) from build/final/*.npz and compress it with meshopt.
#   blender -b --factory-startup -P 11_export.py     (only numpy/json are used; Blender is just the python host)
import sys, os, json, struct, subprocess, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, 'lib'))
ROOT = os.path.abspath(os.path.join(HERE, '../..')); ASSET = os.path.join(ROOT, 'public/assets/ship')
FINAL = os.path.join(HERE, 'build', 'final'); TEX = os.path.join(ASSET, 'tex')
RAW = os.path.join(HERE, 'build', 'ship_raw.glb'); OUT = os.path.join(ASSET, 'ship.glb')

ORDER = ['hull_topsides', 'hull_copper', 'deck', 'paint_white', 'paint_black', 'paint_color', 'wood_teak', 'wood_dark', 'spar_varnish',
         'iron', 'brass', 'gold_leaf', 'canvas', 'rope_coil', 'glow', 'glow_port', 'glow_starboard', 'glass', 'canvas_furled']
SPECIAL = {
    'glow': dict(pbrMetallicRoughness=dict(baseColorFactor=[0.10, 0.075, 0.045, 1], metallicFactor=0.0, roughnessFactor=0.12), emissiveFactor=[1.0, 0.72, 0.40]),
    'glow_port': dict(pbrMetallicRoughness=dict(baseColorFactor=[0.30, 0.012, 0.010, 1], metallicFactor=0.0, roughnessFactor=0.12), emissiveFactor=[1.0, 0.04, 0.02]),
    'glow_starboard': dict(pbrMetallicRoughness=dict(baseColorFactor=[0.010, 0.22, 0.075, 1], metallicFactor=0.0, roughnessFactor=0.12), emissiveFactor=[0.03, 1.0, 0.32]),
    'glass': dict(pbrMetallicRoughness=dict(baseColorFactor=[0.03, 0.035, 0.04, 1], metallicFactor=0.0, roughnessFactor=0.06)),
}
NOCOLOR_VERT = {'glow', 'glow_port', 'glow_starboard'}       # vertex colour would only tint the (dark) diffuse of the panes

files = sorted(f for f in os.listdir(FINAL) if f.endswith('.npz'))
ship = {f[6:-4]: np.load(os.path.join(FINAL, f)) for f in files if f.startswith('ship__')}
furled = {f[8:-4]: np.load(os.path.join(FINAL, f)) for f in files if f.startswith('furled__')}
mats_used = [m for m in ORDER if m in ship or (m == 'canvas_furled' and furled)]
missing = [m for m in ship if m not in ORDER]
assert not missing, missing

blob = bytearray(); views = []; accessors = []
def view(data, target=None):
    while len(blob) % 4: blob.append(0)
    v = dict(buffer=0, byteOffset=len(blob), byteLength=len(data))
    if target: v['target'] = target
    blob.extend(data); views.append(v); return len(views) - 1
def acc(a, ctype, typ, normalized=False, minmax=False, target=34962):
    a = np.ascontiguousarray(a)
    d = dict(bufferView=view(a.tobytes(), target), componentType=ctype, count=len(a), type=typ)
    if normalized: d['normalized'] = True
    if minmax: d['min'] = a.min(0).tolist(); d['max'] = a.max(0).tolist()
    accessors.append(d); return len(accessors) - 1

images = []; textures = []; samplers = [dict(magFilter=9729, minFilter=9987, wrapS=10497, wrapT=10497), dict(magFilter=9729, minFilter=9987, wrapS=33071, wrapT=33071)]
def tex(path, sampler=0):
    with open(path, 'rb') as f: data = f.read()
    images.append(dict(bufferView=view(data), mimeType='image/webp', name=os.path.basename(path)[:-5]))
    textures.append(dict(sampler=sampler, extensions=dict(EXT_texture_webp=dict(source=len(images) - 1)), name=os.path.basename(path)[:-5]))
    return len(textures) - 1
AO = [tex(os.path.join(TEX, 'ao_%d.webp' % a), 1) for a in (0, 1)]
materials = []; mat_index = {}
def material(name, atlas):
    if name in mat_index: return mat_index[name]
    m = dict(name=name, doubleSided=False)
    if name in SPECIAL: m.update(json.loads(json.dumps(SPECIAL[name])))
    else:
        b = tex(os.path.join(TEX, name + '_base.webp')); o = tex(os.path.join(TEX, name + '_orm.webp')); n = tex(os.path.join(TEX, name + '_normal.webp'))
        m['pbrMetallicRoughness'] = dict(baseColorTexture=dict(index=b), metallicRoughnessTexture=dict(index=o), metallicFactor=1.0, roughnessFactor=1.0)
        m['normalTexture'] = dict(index=n, scale=1.0)
    m['occlusionTexture'] = dict(index=AO[atlas], texCoord=1, strength=1.0)
    materials.append(m); mat_index[name] = len(materials) - 1
    return mat_index[name]

def primitive(d, name):
    V = d['V'].astype(np.float32); N = d['N'].astype(np.float32)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    at = dict(POSITION=acc(V, 5126, 'VEC3', minmax=True), NORMAL=acc(N, 5126, 'VEC3'),
              TEXCOORD_0=acc(d['UV'].astype(np.float32), 5126, 'VEC2'), TEXCOORD_1=acc(d['UV2'].astype(np.float32), 5126, 'VEC2'))
    C = d['C']
    if name not in NOCOLOR_VERT and (np.abs(C - 1.0).max() > 0.004):
        c8 = np.concatenate([np.clip(C, 0, 1), np.ones((len(C), 1))], 1)
        at['COLOR_0'] = acc((c8 * 255 + 0.5).astype(np.uint8), 5121, 'VEC4', normalized=True)
    idx = acc(d['T'].astype(np.uint32).ravel(), 5125, 'SCALAR', target=34963)
    return dict(attributes=at, indices=idx, material=material(name, int(d['atlas'][0])), mode=4)

meshes = []; nodes = []
prims = [primitive(ship[m], m) for m in ORDER if m in ship]
meshes.append(dict(name='ship', primitives=prims)); nodes.append(dict(name='ship', mesh=0))
for sid in sorted(furled):
    meshes.append(dict(name='furled_' + sid, primitives=[primitive(furled[sid], 'canvas_furled')]))
    nodes.append(dict(name='furled_' + sid, mesh=len(meshes) - 1))
root = dict(name='Halcyon', children=list(range(len(nodes))),
            extras=dict(units='metres', frame='+X bow, +Y up, +Z starboard; origin amidships on the centreline at the design waterline',
                        nodes='ship = everything but sails and rope; furled_<sailId> = furled version of each sail of sails.json'))
nodes.append(root)
tris = sum(len(ship[m]['T']) for m in ship) + sum(len(furled[s]['T']) for s in furled)
verts = sum(len(ship[m]['V']) for m in ship) + sum(len(furled[s]['V']) for s in furled)
while len(blob) % 4: blob.append(0)
gltf = dict(asset=dict(version='2.0', generator='halcyon blender/ship/11_export.py'), scene=0, scenes=[dict(name='Halcyon', nodes=[len(nodes) - 1])],
            nodes=nodes, meshes=meshes, materials=materials, textures=textures, images=images, samplers=samplers,
            accessors=accessors, bufferViews=views, buffers=[dict(byteLength=len(blob))],
            extensionsUsed=['EXT_texture_webp'], extensionsRequired=['EXT_texture_webp'])
js = json.dumps(gltf, separators=(',', ':')).encode()
while len(js) % 4: js += b' '
with open(RAW, 'wb') as f:
    f.write(struct.pack('<4sII', b'glTF', 2, 12 + 8 + len(js) + 8 + len(blob)))
    f.write(struct.pack('<I4s', len(js), b'JSON')); f.write(js)
    f.write(struct.pack('<I4s', len(blob), b'BIN\0')); f.write(blob)
print('raw glb %.1f MB, %d tris, %d verts, %d materials, %d primitives in ship + %d furled nodes' % (os.path.getsize(RAW) / 1e6, tris, verts, len(materials), len(prims), len(furled)))
r = subprocess.run(['npx', '--no-install', 'gltf-transform', 'meshopt', RAW, OUT, '--level', 'medium', '--quantize-position', '16', '--quantize-normal', '12',
                    '--quantize-texcoord', '16', '--quantize-color', '8', '--quantization-volume', 'scene'], cwd=ROOT, capture_output=True, text=True)
print(r.stdout[-1500:], r.stderr[-1500:])
print('ship.glb %.2f MB' % (os.path.getsize(OUT) / 1e6))
json.dump(dict(triangles=int(tris), vertices=int(verts), materials=[m['name'] for m in materials], furled=sorted(furled),
               per_material={m: int(len(ship[m]['T'])) for m in ship}), open(os.path.join(HERE, 'build', 'export_stats.json'), 'w'), indent=1)
