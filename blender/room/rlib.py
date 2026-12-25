"""Shared helpers for the room scripts (Blender side). Metres, Blender Z-up. runtime(x,y,z)u = (X, Z, -Y)*900."""
import bpy, bmesh, os, math, numpy as np
from mathutils import Vector, Matrix, Euler
HERE=os.path.dirname(os.path.abspath(__file__)); TEX=HERE+'/tex/'; DL=HERE+'/downloads/'; CACHE=HERE+'/cache/'
U=1/900.; DT=-32*U            # desk-top height (m); origin = still-water centre
def P(x,y,z): return Vector((x*U,-z*U,y*U))     # runtime u -> Blender metres
_img={}
def img(path,srgb):
    k=(path,srgb)
    if k not in _img:
        i=bpy.data.images.load(path,check_existing=False); i.colorspace_settings.name='sRGB' if srgb else 'Non-Color'; i.name=os.path.splitext(os.path.basename(path))[0]; _img[k]=i
    return _img[k]
def principled(m): return next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
def material(name,tex=None,color=(1,1,1),rough=.5,metal=0.,normal=1.,paths=None,scale=None,emit=None,alpha=None,ior=1.5,tint=None):
    m=bpy.data.materials.get(name)
    if m: return m
    m=bpy.data.materials.new(name); 
    try: m.use_nodes=True
    except Exception: pass
    nt=m.node_tree; b=principled(m); b.inputs['IOR'].default_value=ior
    b.inputs['Base Color'].default_value=(*color,1); b.inputs['Roughness'].default_value=rough; b.inputs['Metallic'].default_value=metal
    if tex or paths:
        p=paths or (TEX+tex+'_color.png',TEX+tex+'_normal.png',TEX+tex+'_orm.png'); L=nt.links; uv=nt.nodes.new('ShaderNodeUVMap'); uv.uv_map='UVMap'; src=uv.outputs[0]
        if scale:
            mp=nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value=(scale[0],scale[1],1); L.new(src,mp.inputs[0]); src=mp.outputs[0]
        def ti(pa,s): n=nt.nodes.new('ShaderNodeTexImage'); n.image=img(pa,s); n.extension='MIRROR' if tex=='desk' else 'REPEAT'; L.new(src,n.inputs[0]); return n
        if p[0]:
            c=ti(p[0],True)
            if tint:
                mx=nt.nodes.new('ShaderNodeMix'); mx.data_type='RGBA'; mx.blend_type='MULTIPLY'; mx.inputs['Factor'].default_value=1; ca=[s for s in mx.inputs if s.type=='RGBA']; L.new(c.outputs[0],ca[0]); ca[1].default_value=(*tint,1); L.new([o for o in mx.outputs if o.type=='RGBA'][0],b.inputs['Base Color'])
            else: L.new(c.outputs[0],b.inputs['Base Color'])
        if p[1]:
            n=ti(p[1],False); nm=nt.nodes.new('ShaderNodeNormalMap'); nm.uv_map='UVMap'; nm.inputs['Strength'].default_value=normal; L.new(n.outputs[0],nm.inputs['Color']); L.new(nm.outputs[0],b.inputs['Normal'])
        if len(p)>2 and p[2]:
            o=ti(p[2],False)
            if p[2].endswith('orm.png') or 'arm' in p[2]:
                s=nt.nodes.new('ShaderNodeSeparateColor'); L.new(o.outputs[0],s.inputs[0]); L.new(s.outputs[1],b.inputs['Roughness']); L.new(s.outputs[2],b.inputs['Metallic'])
            else: L.new(o.outputs[0],b.inputs['Roughness'])
    if emit: b.inputs['Emission Color'].default_value=(*emit[:3],1); b.inputs['Emission Strength'].default_value=emit[3]
    if alpha is not None: b.inputs['Alpha'].default_value=alpha
    return m
def mesh(name,verts,faces,uvs=None,mat=None,smooth=True,mats=None,midx=None,coll=None):
    """uvs: per-loop (sum of len(face)) array or per-vertex array"""
    me=bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts],[],[tuple(f) for f in faces]); ul=me.uv_layers.new(name='UVMap')
    if uvs is not None:
        uvs=np.asarray(uvs,np.float32)
        if len(uvs)==len(verts) and len(uvs)!=len(me.loops):
            vi=np.empty(len(me.loops),np.int32); me.loops.foreach_get('vertex_index',vi); uvs=uvs[vi]
        ul.data.foreach_set('uv',uvs.ravel())
    for m in (mats or ([mat] if mat else [])): me.materials.append(m)
    if midx is not None: me.polygons.foreach_set('material_index',np.asarray(midx,np.int32))
    me.polygons.foreach_set('use_smooth',[smooth]*len(me.polygons)); me.update()
    o=bpy.data.objects.new(name,me); (coll or bpy.context.scene.collection).objects.link(o); return o
def activate(o):
    for x in bpy.context.selected_objects: x.select_set(False)
    o.select_set(True); bpy.context.view_layer.objects.active=o
def apply_mods(o):
    dg=bpy.context.evaluated_depsgraph_get(); dg.update(); me=bpy.data.meshes.new_from_object(o.evaluated_get(dg),preserve_all_data_layers=True,depsgraph=dg); o.modifiers.clear(); o.data=me; return o
def smooth_angle(o,deg=35):
    activate(o); bpy.ops.object.shade_smooth_by_angle(angle=math.radians(deg)) if hasattr(bpy.ops.object,'shade_smooth_by_angle') else None
def bevel(o,w,seg=2,angle=35,weighted=True):
    """rounded arrises; everything is shaded smooth and area-weighted, so flats stay flat, bevels and gentle outline curves read as curves"""
    o.data.polygons.foreach_set('use_smooth',[True]*len(o.data.polygons))
    b=o.modifiers.new('b','BEVEL'); b.width=w; b.segments=seg; b.limit_method='ANGLE'; b.angle_limit=math.radians(angle); b.harden_normals=False
    if weighted: o.modifiers.new('w','WEIGHTED_NORMAL').keep_sharp=False
    apply_mods(o); return o
def grid_faces(nu,nv,wrap_u=False):
    """verts laid out [v*nu+u]; if wrap_u the last column joins the first. returns faces and per-loop (iu,iv) with unwrapped seam index"""
    f=[]; l=[]
    for v in range(nv-1):
        for u in range(nu if wrap_u else nu-1):
            u1=(u+1)%nu if wrap_u else u+1; f.append((v*nu+u,v*nu+u1,(v+1)*nu+u1,(v+1)*nu+u)); l+=[(u,v),(u+1,v),(u+1,v+1),(u,v+1)]
    return f,np.array(l,np.float32)
def turned(prof,it=2,cap=.0005,sharp=35.):
    """profile as a turner leaves it: gentle bends become curves, hard corners get a small fillet; long flats get a support ring next to the fillet"""
    p=[np.array(q,float) for q in prof]; hard=[]                  # hard: where a real corner was; only there may shading be held flat
    for _ in range(it):
        q=[p[0]]
        for i in range(1,len(p)-1):
            a,b=p[i-1]-p[i],p[i+1]-p[i]; la,lb=np.linalg.norm(a),np.linalg.norm(b)
            if la<1e-9 or lb<1e-9: continue
            t=math.degrees(math.acos(max(-1,min(1,-a.dot(b)/la/lb))))
            if t<(6 if _==0 else 13): q.append(p[i]); continue
            if t>=sharp: hard.append(p[i])
            m=1. if t<sharp else cap; q+=[p[i]+a/la*min(.25*la,m),p[i]+b/lb*min(.25*lb,m)]
        p=q+[p[-1]]
    q=[p[0]]
    for a,b in zip(p[:-1],p[1:]):
        l=np.linalg.norm(b-a)
        near=lambda c:any(np.linalg.norm(c-k)<1.5*cap for k in hard)
        if l>.0030 and near(a): q.append(a+(b-a)*.0003/l)
        if l>.0030 and near(b): q.append(b-(b-a)*.0003/l)
        q.append(b)
    return np.array(q)
def lathe(name,prof,seg=48,mat=None,tile=.09,axis='Z',loc=(0,0,0),sharp=35,uvmode='tile',cap=False,fine=True,knurl=None):
    """prof: [(r,h)...] ordered so that outward normals result when going up with the solid on the axis side"""
    prof=turned(prof) if fine else np.array(prof,float); n=len(prof); a=np.arange(seg)/seg*2*math.pi; V=[]
    for r,h in prof:
        r=max(r,1e-5); kn=(1-knurl[1]*(np.arange(seg)%2)) if knurl and r>knurl[0] else np.ones(seg); V+= [(r*k_*math.cos(t),r*k_*math.sin(t),h) for t,k_ in zip(a,kn)]
    F,L=grid_faces(seg,n,True); s=np.concatenate([[0],np.cumsum(np.hypot(np.diff(prof[:,0]),np.diff(prof[:,1])))]); R=prof[:,0].max(); k=max(1,round(2*math.pi*R/tile)) if uvmode=='tile' else 1
    uv=np.stack([L[:,0]/seg*k,s[L[:,1].astype(int)]/tile],-1); o=mesh(name,V,F,uv,mat)
    bm=bmesh.new(); bm.from_mesh(o.data); bmesh.ops.dissolve_degenerate(bm,dist=2e-5,edges=bm.edges); bmesh.ops.remove_doubles(bm,verts=[v for v in bm.verts if math.hypot(v.co.x,v.co.y)<3e-5],dist=6e-5); bm.to_mesh(o.data); bm.free()
    if uvmode=='tile':                                          # faces square to the axis: planar map, no pinched swirl at the pole
        ul=o.data.uv_layers['UVMap'].data
        for p in o.data.polygons:
            if abs(p.normal.z)>.9:
                for li in p.loop_indices: c=o.data.vertices[o.data.loops[li].vertex_index].co; ul[li].uv=(c.x/tile+.31,c.y/tile+.17)
    if axis=='X': o.data.transform(Matrix.Rotation(math.pi/2,4,'Y'))
    elif axis=='Y': o.data.transform(Matrix.Rotation(-math.pi/2,4,'X'))
    o.location=loc; smooth_angle(o,sharp); return o
def tube(name,pts,rad,seg=10,mat=None,closed=False,ulen=.012,up=(0,0,1),flat=1.,vrep=1):
    """sweep a circle (optionally flattened) along pts with parallel transport. rad scalar or per-point."""
    P_=np.array(pts,float); n=len(P_); rad=np.broadcast_to(np.array(rad,float),(n,)) if np.ndim(rad)<1 else np.array(rad,float)
    T=np.roll(P_,-1,0)-np.roll(P_,1,0) if closed else np.gradient(P_,axis=0); T/=np.linalg.norm(T,axis=1)[:,None]+1e-12
    N=np.zeros_like(P_); u=np.array(up,float); N[0]=u-T[0]*u.dot(T[0]); 
    if np.linalg.norm(N[0])<1e-6: u=np.array((1,0,0.)); N[0]=u-T[0]*u.dot(T[0])
    N[0]/=np.linalg.norm(N[0])
    for i in range(1,n):
        v=N[i-1]-T[i]*N[i-1].dot(T[i]); N[i]=v/np.linalg.norm(v)
    if closed:                                                   # distribute twist
        v=N[-1]-T[0]*N[-1].dot(T[0]); v/=np.linalg.norm(v); B0=np.cross(T[0],N[0]); tw=math.atan2(v.dot(B0),v.dot(N[0]))
        for i in range(n):
            a=-tw*i/n; B=np.cross(T[i],N[i]); N[i]=N[i]*math.cos(a)+B*math.sin(a)
    B=np.cross(T,N); s=np.concatenate([[0],np.cumsum(np.linalg.norm(np.diff(P_,axis=0),axis=1))]); V=[]
    for i in range(n):
        for k in range(seg): a=-k/seg*2*math.pi; V.append(P_[i]+rad[i]*(N[i]*math.cos(a)*flat+B[i]*math.sin(a)))
    F,L=grid_faces(seg,n,True); 
    if closed:
        s=np.append(s,s[-1]+np.linalg.norm(P_[0]-P_[-1])); rep=max(1,round(s[-1]/ulen)); s=s/s[-1]*rep*ulen
        for u in range(seg):
            u1=(u+1)%seg; F.append(((n-1)*seg+u,(n-1)*seg+u1,u1,u)); L=np.vstack([L,[(u,n-1),(u+1,n-1),(u+1,n),(u,n)]])
    uv=np.stack([s[L[:,1].astype(int)]/ulen,L[:,0]/seg*vrep],-1).tolist()
    if not closed:
        F.append(tuple(range(seg-1,-1,-1))); uv+=[(.5,.5)]*seg; F.append(tuple((n-1)*seg+k for k in range(seg))); uv+=[(.5,.5)]*seg
    return mesh(name,V,F,uv,mat)
def boxuv(o,tile=(.3,.15),grain='X',off=(0,0),endgrain=1.):
    """box projection (metres/tile) with the texture's u along `grain`"""
    me=o.data; uv=me.uv_layers['UVMap'].data; g='XYZ'.index(grain)
    for p in me.polygons:
        n=p.normal; k=max(range(3),key=lambda i:abs(n[i])); ax=[i for i in range(3) if i!=k]
        if g in ax: a=g; b=[i for i in ax if i!=g][0]
        else: a,b=ax                                             # end grain: the plane, with the pores cut across
        for li in p.loop_indices:
            c=me.vertices[me.loops[li].vertex_index].co; uv[li].uv=(c[a]/tile[0]*(1 if g in ax else endgrain)+off[0],c[b]/tile[1]+off[1]+k*.37)
def box(name,size,loc=(0,0,0),mat=None,bev=.0008,seg=2,grain='X',tile=(.3,.15),off=(0,0),rot=0):
    sx,sy,sz=[s/2 for s in size]; V=[(x,y,z) for z in(-sz,sz) for y in(-sy,sy) for x in(-sx,sx)]; F=[(0,2,3,1),(4,5,7,6),(0,1,5,4),(2,6,7,3),(0,4,6,2),(1,3,7,5)]
    o=mesh(name,V,F,None,mat,False)
    if bev: bevel(o,bev,seg)
    boxuv(o,tile,grain,off); o.location=loc; o.rotation_euler=(0,0,rot); return o
def extrude_poly(name,pts2d,thick,mat=None,plane='YZ',bev=0,seg=2,holes=()):
    """closed outline (a,b) extruded symmetrically along the third axis"""
    n=len(pts2d); V=[(-thick/2,a,b) for a,b in pts2d]+[(thick/2,a,b) for a,b in pts2d]; ar=sum(pts2d[i][0]*pts2d[(i+1)%n][1]-pts2d[(i+1)%n][0]*pts2d[i][1] for i in range(n))
    idx=list(range(n)); F=[tuple(idx[::-1]),tuple(i+n for i in idx)]+[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]
    if ar<0: F=[f[::-1] for f in F]
    o=mesh(name,V,F,None,mat,False)
    if plane=='XY': o.data.transform(Matrix(((0,1,0,0),(0,0,1,0),(1,0,0,0),(0,0,0,1))))
    if plane=='XZ': o.data.transform(Matrix(((0,1,0,0),(-1,0,0,0),(0,0,1,0),(0,0,0,1))))
    if bev: bevel(o,bev,seg)
    return o
def join(name,objs):
    for o in objs:                                              # bake transforms first
        o.data=o.data.copy() if o.data.users>1 else o.data
    bpy.context.view_layer.update()
    for o in objs: o.data.transform(o.matrix_world); o.matrix_world=Matrix.Identity(4)
    activate(objs[0])
    for o in objs: o.select_set(True)
    if len(objs)>1: bpy.ops.object.join()
    o=objs[0]; o.name=name; o.data.name=name; return o
def place(o,loc=(0,0,0),rot=(0,0,0),scale=1.):
    o.data.transform(Matrix.LocRotScale(Vector(loc),Euler(rot),Vector((scale,)*3) if not hasattr(scale,'__len__') else Vector(scale))); return o
def bounds(o):
    a=np.empty(len(o.data.vertices)*3); o.data.vertices.foreach_get('co',a); a=a.reshape(-1,3); M=np.array(o.matrix_world); a=a@M[:3,:3].T+M[:3,3]; return a.min(0),a.max(0)
def import_ph(mid,name=None,keep=None):
    before=set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=f'{DL}models/{mid}/{mid}.gltf'); new=[o for o in bpy.data.objects if o not in before]; ms=[o for o in new if o.type=='MESH' and (keep is None or keep(o))]
    bpy.context.view_layer.update()
    for o in ms: M=o.matrix_world.copy(); o.parent=None; o.matrix_world=M
    for o in new:
        if o not in ms: bpy.data.objects.remove(o)
    o=join(name or mid,ms)
    for u in o.data.uv_layers: u.name='UVMap'; break
    return o
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True); s=bpy.context.scene; s.unit_settings.system='METRIC'; return s
