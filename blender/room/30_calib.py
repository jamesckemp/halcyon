"""Stage 4: scale the three lights so a white horizontal card at the bottle position has outgoing radiance 1.0 / .35 / .35"""
import sys, os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import scene; scene.STR.update(window=1.,sun=1.,lamp=1.); from scene import *
load(); cycles(1024,32,32,False,0.); s=bpy.context.scene
for n in ('stand','cork','neckcord'): bpy.data.objects[n].hide_render=True
m=bpy.data.materials.new('white'); m.use_nodes=True; nt=m.node_tree; nt.nodes.clear(); d=nt.nodes.new('ShaderNodeBsdfDiffuse'); d.inputs[0].default_value=(1,1,1,1); o=nt.nodes.new('ShaderNodeOutputMaterial'); nt.links.new(d.outputs[0],o.inputs[0]); c=mesh('card',[(-.012,-.012,0),(.012,-.012,0),(.012,.012,0),(-.012,.012,0)],[(0,1,2,3)],None,m,False)
cam=bpy.data.cameras.new('c'); cam.type='ORTHO'; cam.ortho_scale=.02; co=bpy.data.objects.new('c',cam); co.location=(0,0,.05); s.collection.objects.link(co); s.camera=co; cam.clip_start=.001; res={}
co.visible_camera=True
for n,t in (('window',.35),('sun',1.),('lamp',.35)):
    component(n); render(CACHE+f'cal_{n}.exr'); im=bpy.data.images.load(CACHE+f'cal_{n}.exr'); a=np.empty(32*32*4,np.float32); im.pixels.foreach_get(a); v=a.reshape(-1,4)[:,:3].mean(0); res[n]=float(t/v.mean()); print('CAL',n,v,res[n])
json.dump(res,open(CAL,'w'))
