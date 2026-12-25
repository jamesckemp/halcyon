"""Stage 5: panoramas from the bottle centre.  blender -b -P 40_pano.py -- far|env W SPP [components...]  -> cache/pano_<set>_<comp>.exr
Image centre (u=.5) looks to +X (glTF), u grows towards +Z, v up: identical to three.js equirectUv()."""
import sys, os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from scene import *
a=sys.argv[sys.argv.index('--')+1:]; kind=a[0]; W=int(a[1]); spp=int(a[2]); comps=a[3:] or ('window','sun','lamp')
s=load(); cycles(spp,W,W//2,clampi=6.)
NEAR=bpy.data.collections['near']
for n in NEAR_ONLY_STAND: bpy.data.objects[n].hide_render=(kind=='env')
if kind=='env': real_glass()                                  # clear chimney: the flame, not a milky glow, is what the bottle reflects
if kind=='far':
    for o in NEAR.objects: o.visible_camera=False            # still blocks and bounces light, just not seen
c=bpy.data.cameras.new('pano'); c.type='PANO'; 
try: c.panorama_type='EQUIRECTANGULAR'
except Exception: c.cycles.panorama_type='EQUIRECTANGULAR'
c.clip_start=.002; c.clip_end=100; o=bpy.data.objects.new('pano',c); o.location=(0,0,0); o.rotation_euler=(math.radians(90),0,math.radians(-90)); s.collection.objects.link(o); s.camera=o
for n in comps: component(n); render(CACHE+f'pano_{kind}_{n}.exr')
