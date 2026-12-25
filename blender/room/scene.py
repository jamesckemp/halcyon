"""Assemble room + near + the three light components."""
from rcommon import *
import json
GY=1.70; WIN=(-1.935,-.175,.37,2.166)                     # glass rectangle x0,x1,z0,z1 at Blender y=GY
CAL=CACHE+'calib.json'
STR=json.load(open(CAL)) if os.path.exists(CAL) else dict(window=1.,sun=1.,lamp=1.)
NEAR_ONLY_STAND=('stand','cork','neckcord')
def load(near=True):
    bpy.ops.wm.open_mainfile(filepath=CACHE+'room.blend'); s=bpy.context.scene; NEAR=bpy.data.collections.new('near'); s.collection.children.link(NEAR)
    if near:
        with bpy.data.libraries.load(CACHE+'near.blend',link=False) as (a,b): b.objects=[n for n in a.objects]
        for o in b.objects: NEAR.objects.link(o)
    # merge duplicate brass/ebony materials is unnecessary; add lights
    w=bpy.data.worlds.new('sky'); s.world=w; w.use_nodes=True; nt=w.node_tree; bg=next(n for n in nt.nodes if n.type=='BACKGROUND'); t=nt.nodes.new('ShaderNodeTexEnvironment'); t.image=img(TEX+'sky.exr',False); t.interpolation='Cubic'; tc=nt.nodes.new('ShaderNodeTexCoord'); mp=nt.nodes.new('ShaderNodeMapping'); mp.inputs['Rotation'].default_value=(0,0,math.radians(-90)); nt.links.new(tc.outputs['Generated'],mp.inputs[0]); nt.links.new(mp.outputs[0],t.inputs[0]); nt.links.new(t.outputs[0],bg.inputs[0]); s['bg']=bg.name
    try: w.cycles.sampling_method='MANUAL'; w.cycles.sample_map_resolution=2048
    except Exception: pass
    l=bpy.data.lights.new('portal','AREA'); l.shape='RECTANGLE'; l.size=WIN[1]-WIN[0]+.02; l.size_y=WIN[3]-WIN[2]+.02; l.cycles.is_portal=True; p=bpy.data.objects.new('portal',l); p.location=((WIN[0]+WIN[1])/2,GY+.05,(WIN[2]+WIN[3])/2); p.rotation_euler=(math.radians(-90),0,0); s.collection.objects.link(p)
    q=bpy.data.objects.new('portal2',l.copy()); q.data.size=(WIN[1]-WIN[0])*.72+.02; q.location=(-2.70+1.42-GY-.05,-1.45,(WIN[2]+WIN[3])/2); q.rotation_euler=(math.radians(90),0,math.radians(90)); q.rotation_euler=Vector((-1,0,0)).to_track_quat('Z','Y').to_euler(); s.collection.objects.link(q); l=bpy.data.lights.new('sun','SUN'); l.angle=math.radians(.533); o=bpy.data.objects.new('sun',l); o.rotation_euler=SUN_DIR.to_track_quat('Z','Y').to_euler(); s.collection.objects.link(o)
    return s
def component(name,k=1.):
    assert name in ("window","sun","lamp"),name
    s=bpy.context.scene; bg=s.world.node_tree.nodes[s['bg']]; bg.inputs[1].default_value=STR['window']*k if name=='window' else 0; o=bpy.data.objects['sun']; o.data.energy=STR['sun']*k if name=='sun' else 0; o.hide_render=name!='sun'; bpy.data.objects['portal'].hide_render=bpy.data.objects['portal2'].hide_render=name!='window'
    for f in bpy.data.materials:                             # every copy (lamp_flame.001 ...) after library re-loads
        if f.name.startswith('lamp_flame'): principled(f).inputs['Emission Strength'].default_value=STR['lamp']*k if name=='lamp' else 0
def real_glass():
    """swap the alpha-blended lamp chimney for refractive glass (reference renders only)"""
    for n in ('lamp_glass','lens_glass'):  # by original name
        m=bpy.data.materials.get(n)
        if not m: continue
        nt=m.node_tree; nt.nodes.clear(); out=nt.nodes.new('ShaderNodeOutputMaterial'); gb=nt.nodes.new('ShaderNodeBsdfGlass'); gb.inputs['Roughness'].default_value=.0; gb.inputs['IOR'].default_value=1.5; tr=nt.nodes.new('ShaderNodeBsdfTransparent'); tr.inputs[0].default_value=(.94,.94,.93,1); lp=nt.nodes.new('ShaderNodeLightPath'); mt=nt.nodes.new('ShaderNodeMath'); mt.operation='MAXIMUM'; nt.links.new(lp.outputs['Is Shadow Ray'],mt.inputs[0]); nt.links.new(lp.outputs['Is Diffuse Ray'],mt.inputs[1]); mx=nt.nodes.new('ShaderNodeMixShader'); nt.links.new(mt.outputs[0],mx.inputs[0]); nt.links.new(gb.outputs[0],mx.inputs[1]); nt.links.new(tr.outputs[0],mx.inputs[2]); nt.links.new(mx.outputs[0],out.inputs[0])
