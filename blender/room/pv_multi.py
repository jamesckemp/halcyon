"""several closeups in one Blender session: name:pos:tgt:fov ..."""
import sys, os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from scene import *
a=sys.argv[sys.argv.index('--')+1:]; v=lambda s:[float(q) for q in s.split(',')]; s=load(); cycles(96,1200,750); 
if a[0]=='b': bottle(); a=a[1:]
real_glass()
for q in a:
    n,p,t,f=q.split(':'); camera(v(p),v(t),float(f))
    for k in ('window','sun','lamp'): component(k); render(CACHE+f'{n}_{k}.exr')
