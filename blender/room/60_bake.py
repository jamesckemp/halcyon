"""Stage 7: lightmaps. blender -b -P 60_bake.py -- SPP SIZE SEED comp...   -> cache/lm_<comp>_<seed>.exr (linear E/pi)"""
import sys, os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from scene import *
a=sys.argv[sys.argv.index('--')+1:]; spp,size,seed=int(a[0]),int(a[1]),int(a[2]); comps=a[3:]
s=load(); bpy.data.collections['near']
for o in list(bpy.data.collections['near'].objects): bpy.data.objects.remove(o)
with bpy.data.libraries.load(CACHE+'near_uv.blend',link=False) as (x,y): y.objects=list(x.objects)
for o in y.objects: bpy.data.collections['near'].objects.link(o)
cycles(spp,64,64,False,8.); s.cycles.seed=seed; s.cycles.use_denoising=False
rec=[o for o in y.objects if o.type=='MESH' and o.name not in ('lamp_flame',)]
# receivers: white Lambert for the baked (camera) ray, the true material for every other ray
im=bpy.data.images.new('LM',size,size,alpha=False,float_buffer=True); im.colorspace_settings.name='Non-Color'; done=set()
for o in rec:
    for m in o.data.materials:
        if m.name in done: continue
        done.add(m.name); nt=m.node_tree; out=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output); src=out.inputs[0].links[0].from_socket
        lp=nt.nodes.new('ShaderNodeLightPath'); d=nt.nodes.new('ShaderNodeBsdfDiffuse'); d.inputs[0].default_value=(1,1,1,1); mx=nt.nodes.new('ShaderNodeMixShader'); nt.links.new(lp.outputs['Is Camera Ray'],mx.inputs[0]); nt.links.new(src,mx.inputs[1]); nt.links.new(d.outputs[0],mx.inputs[2]); nt.links.new(mx.outputs[0],out.inputs[0])
        t=nt.nodes.new('ShaderNodeTexImage'); t.image=im; nt.nodes.active=t; t.select=True
j=None
for o in rec: o.data.uv_layers.active=o.data.uv_layers['Lightmap']; o.data.uv_layers['Lightmap'].active_render=False; o.data.uv_layers['UVMap'].active_render=True
j=join('all_near',rec); j.data.uv_layers.active=j.data.uv_layers['Lightmap']; print('join',[u.name for u in j.data.uv_layers],len(j.data.materials))
occ=bottle(simple=True); b=s.render.bake; b.use_pass_direct=True; b.use_pass_indirect=True; b.use_pass_color=False; b.margin=0; b.use_clear=True; b.target='IMAGE_TEXTURES'
for n in comps:                       # 'sunind' = sun, indirect (bounce) light only
    component('sun' if n=='sunind' else n)
    for q in occ: q.hide_render=n.startswith('sun')
    b.use_pass_direct=n!='sunind'; activate(j); bpy.ops.object.bake(type='DIFFUSE',pass_filter={'INDIRECT'} if n=='sunind' else {'DIRECT','INDIRECT'},use_clear=True,margin=0,uv_layer='Lightmap')
    px=np.empty(size*size*4,np.float32); im.pixels.foreach_get(px); np.save(CACHE+f'lm_{n}_{seed}.npy',px.reshape(size,size,4)[...,:3].astype(np.float32)); print('BAKED',n,px.reshape(-1,4)[:,:3].max(0),flush=True)
