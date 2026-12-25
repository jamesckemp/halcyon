"""Stage 10a: Cycles ground truth for the exported assets (diffuse light only on the near objects, full light on the far room).
blender -b -P 90_verify.py -> cache/ver_<view>_<comp>.exr (multilayer)"""
import sys, os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from scene import *
V=json.load(open(os.path.dirname(os.path.abspath(__file__))+'/verify/views.json')); s=load(); occ=bottle(simple=True)
for o in occ: o.visible_camera=False
vl=s.view_layers[0]; vl.use_pass_diffuse_direct=vl.use_pass_diffuse_indirect=vl.use_pass_diffuse_color=True; vl.use_pass_object_index=True
NEAR=bpy.data.collections['near']
for o in NEAR.objects: o.pass_index=1
for v in V:
    camera(v['pos'],v['tgt'],v['fov'])
    try: s.render.image_settings.media_type='IMAGE'
    except Exception: pass
    cycles(256,v['w'],v['h'],False); s.view_settings.view_transform='Raw'
    for n in v['hide']: bpy.data.objects[n].visible_camera=False
    for n in ('lamp_flame','lamp_chimney'): bpy.data.objects[n].visible_camera=v['name']=='env'
    if v['name']=='env':                                # full light: what pano_env must show
        real_glass()
        for n in v['hide']: bpy.data.objects[n].hide_render=True
    for c in ('window','sun','lamp'):
        component(c)
        for q in occ: q.hide_render=(c=='sun' or v['name']=='env')
        try: s.render.image_settings.media_type='MULTI_LAYER_IMAGE'
        except Exception: pass
        s.render.image_settings.file_format='OPEN_EXR_MULTILAYER'; s.render.filepath=CACHE+f"ver_{v['name']}_{c}.exr"; bpy.ops.render.render(write_still=True)
    for n in v['hide']: bpy.data.objects[n].visible_camera=True
