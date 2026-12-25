"""Stage 8a: geometry. blender -b -P 70_export.py -> cache/room_raw.glb (runtime units u, Y up, identity nodes, material names only)
and cache/mats.json, cache/ph/*.png (textures of the Poly Haven props), cache/meta.json (bounds, sun visibility)."""
import sys, os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from scene import *
from mathutils.bvhtree import BVHTree
import numpy as np
bpy.ops.wm.open_mainfile(filepath=CACHE+'near_uv.blend'); os.makedirs(CACHE+'ph',exist_ok=True); info={}; meta=dict(bounds={})
def fac(sock):                                                 # constant multiplier in front of the base colour texture
    if not sock.links: return list(sock.default_value)[:3],None
    n=sock.links[0].from_node
    if n.type=='TEX_IMAGE': return [1,1,1],n.image
    if n.type=='MIX':
        ca=[s for s in n.inputs if s.type=='RGBA']; t=[1,1,1]; im=None
        for s in ca:
            if s.links: im=s.links[0].from_node.image if s.links[0].from_node.type=='TEX_IMAGE' else im
            else: t=list(s.default_value)[:3]
        return t,im
    raise Exception(n.type)
for m in [m for m in bpy.data.materials if m.users]:
    b=principled(m); c,ci=fac(b.inputs['Base Color']); d=dict(color=c,tex=ci.name if ci else None,rough=b.inputs['Roughness'].default_value,metal=b.inputs['Metallic'].default_value,alpha=b.inputs['Alpha'].default_value if not b.inputs['Alpha'].links else .14)
    nm=[n for n in m.node_tree.nodes if n.type=='NORMAL_MAP']; d['nscale']=nm[0].inputs['Strength'].default_value if nm else 1
    for n in m.node_tree.nodes:
        if n.type=='TEX_IMAGE' and ('vintage' in m.name or 'compass' in m.name or 'spectacles' in m.name):
            p=CACHE+'ph/'+n.image.name.replace('.','_')+'.png'; d.setdefault('ph',[]).append(p)
            if not os.path.exists(p): im=n.image; im.filepath_raw=p; im.file_format='PNG'; im.save()
    info[m.name]=d
json.dump(info,open(CACHE+'mats.json','w'),indent=1); tris=0
for m in bpy.data.materials:
    if m.name in info: nt=m.node_tree; nt.nodes.clear(); o=nt.nodes.new('ShaderNodeOutputMaterial'); b=nt.nodes.new('ShaderNodeBsdfPrincipled'); nt.links.new(b.outputs[0],o.inputs[0])
allv=[]; 
for o in list(bpy.data.objects):
    me=o.data; co=np.empty(len(me.vertices)*3,np.float32); me.vertices.foreach_get('co',co); co=co.reshape(-1,3)*900; g=np.c_[co[:,0],co[:,2],-co[:,1]]; meta['bounds'][o.name]=[[round(float(v),2) for v in g.min(0)],[round(float(v),2) for v in g.max(0)]]
    me.transform(Matrix.Scale(900,4)); me.calc_loop_triangles(); tris+=len(me.loop_triangles)
    for i,m in enumerate(me.materials):
        if m.name=='spyglass_leather':                          # its texture scale lives in the UVs at runtime
            uv=me.uv_layers['UVMap'].data
            for p in me.polygons:
                if p.material_index==i:
                    for l in p.loop_indices: uv[l].uv*=.5
print('tris',tris); meta['tris']=tris
bpy.ops.export_scene.gltf(filepath=CACHE+'room_raw.glb',export_format='GLB',export_yup=True,export_texcoords=True,export_normals=True,export_tangents=False,export_materials='EXPORT',export_image_format='NONE',export_animations=False,export_cameras=False,export_lights=False,export_extras=False,export_apply=False)
# ---- how much of the bottle volume sees the sun and the flame
load(); s=bpy.context.scene; dg=bpy.context.evaluated_depsgraph_get(); skip=('stand','cork','neckcord','lamp_chimney','lamp_flame'); vv=[]; ff=[]; k=0
for o in s.objects:
    if o.type!='MESH' or o.name in skip or any(('glass' in m.name.lower() or m.name=='pane') for m in o.data.materials if m): continue
    e=o.evaluated_get(dg); me=e.to_mesh(); me.calc_loop_triangles(); M=o.matrix_world; vv+=[M@v.co for v in me.vertices]; ff+=[tuple(i+k for i in t.vertices) for t in me.loop_triangles]; k=len(vv); e.to_mesh_clear()
T=BVHTree.FromPolygons(vv,ff); fl=Vector((330/900,190/900,130/900)); r=[]
for x in np.linspace(-70,146,28):
    for y in np.linspace(-20,48,10):
        for z in np.linspace(-34,34,8):
            p=Vector((x,-z,y))/900; d=(fl-p); r.append((x,y,z,T.ray_cast(p,SUN_DIR.normalized(),20)[0] is None,T.ray_cast(p,d.normalized(),d.length-.012)[0] is None))
r=np.array(r,float); meta['sun_visible_fraction']=float(r[:,3].mean()); meta['lamp_visible_fraction']=float(r[:,4].mean()); print('sun visible',r[:,3].mean(),'lamp visible',r[:,4].mean()); h=r[r[:,3]==0]
if len(h): print('sun blocked at',h[:,:3].min(0),h[:,:3].max(0),len(h)); [print(int(x),r[r[:,0]==x][:,3].mean().round(2),end='; ') for x in np.unique(r[:,0])]
json.dump(meta,open(CACHE+'meta.json','w'),indent=1)
