import sys, os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from rcommon import *
a=sys.argv[sys.argv.index('--')+1:]; pos=[float(v) for v in a[1].split(',')]; tgt=[float(v) for v in a[2].split(',')]; fov=float(a[3]); bot='b' in a[4:]
bpy.ops.wm.open_mainfile(filepath=CACHE+'near.blend'); cycles(96,1440,900 if 'b' in a else 1000); s=bpy.context.scene
w=bpy.data.worlds.new('w'); s.world=w; w.use_nodes=True; bg=next(n for n in w.node_tree.nodes if n.type=='BACKGROUND'); bg.inputs[0].default_value=(.5,.55,.65,1); bg.inputs[1].default_value=.35
l=bpy.data.lights.new('sun','SUN'); l.energy=4; l.angle=.0093; o=bpy.data.objects.new('sun',l); o.rotation_euler=SUN_DIR.to_track_quat('Z','Y').to_euler(); s.collection.objects.link(o)
if bot: bottle()
camera(pos,tgt,fov); render(CACHE+a[0]+'.exr')
