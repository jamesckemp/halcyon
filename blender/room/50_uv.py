"""Stage 6: second UV set ("Lightmap" -> TEXCOORD_1), one 4096 atlas for all near meshes -> cache/near_uv.blend + cache/uv_layout.png data"""
import sys, os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from rlib import *
bpy.ops.wm.open_mainfile(filepath=CACHE+'near.blend'); N=4096.; O=bpy.data.objects
CC=(-.20,.08); CA=math.radians(9)
for o in O:
    if o.type!='MESH': continue
    me=o.data
    while len(me.uv_layers)>1: me.uv_layers.remove(me.uv_layers[-1])
    me.uv_layers[0].name='UVMap'; l=me.uv_layers.new(name='Lightmap',do_init=True); me.uv_layers.active=l
def setuv(o,fi,uv): o.data.uv_layers['Lightmap'].data[fi].uv=(uv[0]/N,uv[1]/N)
def edit(objs,fn):
    for x in bpy.context.selected_objects: x.select_set(False)
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active=objs[0]; bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); fn(); bpy.ops.object.mode_set(mode='OBJECT')
def arr(o): d=o.data.uv_layers['Lightmap'].data; a=np.empty(len(d)*2,np.float32); d.foreach_get('uv',a); return a.reshape(-1,2)
def put(o,a): o.data.uv_layers['Lightmap'].data.foreach_set('uv',np.asarray(a,np.float32).ravel())
# --- chart: printed side planar at .26 mm/texel; back + rim go with the props as a separate object part
ch=O['chart']; me=ch.data; S=.26e-3; ox,oy=10,N-10-.45/S
c,s=math.cos(-CA),math.sin(-CA); small=[]
for p in me.polygons:
    top=p.material_index==0
    for li in p.loop_indices:
        v=me.vertices[me.loops[li].vertex_index].co; x,y=v.x-CC[0],v.y-CC[1]; lx,ly=x*c-y*s,x*s+y*c
        if top: setuv(ch,li,(ox+(lx+.3)/S,oy+(ly+.225)/S))
        elif abs(p.normal.z)>.2 and p.normal.z<0: setuv(ch,li,(10+(lx+.3)/2.2e-3,1500+(ly+.225)/2.2e-3))                 # underside, coarse
        else: small.append((p.index,li,lx,ly))
# rim: thin strips, give them the same texels as the adjacent border (pushed 1.2 px outwards: no overlap with the print)
for pi_,li,lx,ly in small:
    v=me.vertices[me.loops[li].vertex_index].co; e=np.array((abs(lx)-.3,abs(ly)-.225)); k=0 if e[0]>e[1] else 1
    # outer vertex = lower vertex of the rim face
    zz=[me.vertices[i].co.z for i in me.polygons[pi_].vertices]; low=v.z<(max(zz)+min(zz))/2; px=ox+(lx+.3)/S; py=oy+(ly+.225)/S; d=3.0 if low else .6
    if k==0: px+=d*(1 if lx>0 else -1)
    else: py+=d*(1 if ly>0 else -1)
    setuv(ch,li,(px,py))
# --- desk
dk=O['desk']; me=dk.data; HX0,HX1,HY0,HY1=.045,.40,-.20,.30; Sh=.28e-3; hx,hy=2336,N-10-(HY1-HY0)/Sh; Sd=.85e-3; dx,dy=12,240
for p in me.polygons:
    ce=p.center
    if p.normal.z>.999 and ce.z>-32*U-1e-5:
        hot=HX0<ce.x<HX1 and HY0<ce.y<HY1
        for li in p.loop_indices:
            v=me.vertices[me.loops[li].vertex_index].co; setuv(dk,li,(hx+(v.x-HX0)/Sh,hy+(v.y-HY0)/Sh) if hot else (dx+(v.x+.8)/Sd,dy+(v.y+.42)/Sd))
# moulding: 4 straight strips, corners shared to the preceding side.   profile length -> 46 px
prof=[]; zmin=min(v.co.z for v in me.vertices)
strip={}
for p in me.polygons:
    if p.normal.z>.999 and p.center.z>-32*U-1e-5: continue
    x,y=p.center.x,p.center.y; dists=[(y+.42),(.8-x),(.58-y),(x+.8)]; k=int(np.argmin(dists))
    for li in p.loop_indices:
        v=me.vertices[me.loops[li].vertex_index].co; t=v.x+.83 if k in(0,2) else v.y+.45; a0=me.uv_layers['UVMap'].data[li].uv[1]; q=(.965-a0)/.078; setuv(dk,li,(12+t/Sd*.96,8+k*57+2+q*48))
# frieze
bpy.context.view_layer.update()
# --- stand / cork / cord block
def smart(objs,ang=66,margin=.0): edit(objs,lambda:bpy.ops.uv.smart_project(angle_limit=math.radians(ang),island_margin=0,area_weight=0,correct_aspect=False,scale_to_bounds=False))
def pack(objs,rect,texel=None,margin_px=3):
    """pack all islands of objs into the pixel rect (x0,y0,x1,y1)"""
    edit(objs,lambda:(bpy.ops.uv.select_all(action='SELECT'),bpy.ops.uv.average_islands_scale()))
    x0,y0,x1,y1=rect; w,h=x1-x0,y1-y0; asp=w/h
    for o in objs: a=arr(o); a[:,0]/=asp; put(o,a)               # square space <- rect space
    edit(objs,lambda:(bpy.ops.uv.select_all(action='SELECT'),bpy.ops.uv.pack_islands(rotate=False,scale=True,margin_method='FRACTION',margin=margin_px/min(w,h),shape_method='CONCAVE')))
    for o in objs: a=arr(o); a[:,0]=(x0+a[:,0]*w)/N; a[:,1]=(y0+a[:,1]*h)/N; put(o,a)
g1=[O[n] for n in ('stand','cork')]; smart(g1); pack(g1,(3616,int(N-10-1786)+300,4088,4088))
# neck cord: tubes unrolled into rows of 118 mm at .28 mm/texel (length s and angle k come straight from UV0)
nc=O['neckcord']; me=nc.data; u0=me.uv_layers['UVMap'].data; starts=np.cumsum([0]+list(nc['parts'])); ul=(.0085,.0085,.0066); seg=(8,8,8); row0=0; yb=N-10-1786+6
for j in range(3):
    mx=0
    for f in range(starts[j],starts[j+1]):
        p=me.polygons[f]
        if len(p.vertices)>4:
            for k,li in enumerate(p.loop_indices): a=k/len(p.vertices)*2*math.pi; setuv(nc,li,(4070+5*math.cos(a),yb+256+(7 if f%2 else 20)+5*math.sin(a)))
            continue
        ss=[u0[li].uv[0]*ul[j] for li in p.loop_indices]; r_=int((min(ss)+1e-6)//.118); mx=max(mx,r_)
        for li,s_ in zip(p.loop_indices,ss): setuv(nc,li,(3618+(s_-r_*.118)/.262e-3,yb+(row0+r_)*21+u0[li].uv[1]*18))
    row0+=mx+1
print('UV1 cord rows',row0,'top',yb+row0*21,'limit',N-10-1786+300)
g2=[o for o in O if o.type=='MESH' and o.name not in ('chart','desk','desk_frieze','stand','cork','neckcord','lamp_flame')]; print([o.name for o in g2]); smart(g2); pack(g2,(1926,10,4088,int(N-10-1786)-14))
g3=[O['desk_frieze']]; smart(g3); pack(g3,(300,1500,1890,int(N-10-1731)-30))
o=O['lamp_flame']; put(o,np.full((len(o.data.loops),2),6/N))
# report density
for o in O:
    if o.type!='MESH': continue
    me=o.data; me.calc_loop_triangles(); t=np.empty(len(me.loop_triangles)*3,np.int32); me.loop_triangles.foreach_get('loops',t); t=t.reshape(-1,3); vi=np.empty(len(me.loops),np.int32); me.loops.foreach_get('vertex_index',vi); co=np.empty(len(me.vertices)*3); me.vertices.foreach_get('co',co); co=co.reshape(-1,3)[vi]; a=arr(o)*N
    A3=np.linalg.norm(np.cross(co[t[:,1]]-co[t[:,0]],co[t[:,2]]-co[t[:,0]]),axis=1).sum()/2; e1,e2=a[t[:,1]]-a[t[:,0]],a[t[:,2]]-a[t[:,0]]; A2=np.abs(e1[:,0]*e2[:,1]-e1[:,1]*e2[:,0]).sum()/2; print('UV1 %-14s %.3f mm/texel  min %s max %s'%(o.name,1000*math.sqrt(A3/max(A2,1e-9)),a.min(0).round(),a.max(0).round()))
# dump triangles for an overlap raster
T=[];I=[]
for k,o in enumerate([o for o in O if o.type=='MESH' and o.name!='lamp_flame']):
    me=o.data; t=np.empty(len(me.loop_triangles)*3,np.int32); me.loop_triangles.foreach_get('loops',t); T.append(arr(o)[t].reshape(-1,3,2)*N); I+= [k]*len(T[-1])
np.savez(CACHE+'uvtris.npz',t=np.concatenate(T),i=np.array(I),n=np.array([o.name for o in O if o.type=='MESH' and o.name!='lamp_flame']))
bpy.ops.wm.save_as_mainfile(filepath=CACHE+'near_uv.blend',compress=False)
