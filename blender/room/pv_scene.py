"""blender -b -P pv_scene.py -- name pos tgt fov w h spp [bottle]  -> cache/name_{window,sun,lamp}.exr"""
import sys, os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from scene import *
a=sys.argv[sys.argv.index('--')+1:]; v=lambda s:[float(q) for q in s.split(',')]
s=load(); cycles(int(a[6]),int(a[4]),int(a[5]))
if 'bottle' in a: bottle(); real_glass()
camera(v(a[1]),v(a[2]),float(a[3]))
for n in ([q for q in a[7:] if q in('window','sun','lamp')] or ('window','sun','lamp')): component(n); render(CACHE+f'{a[0]}_{n}.exr')
