"""Stage 3: the room round the desk -> cache/room.blend.  blender -b --factory-startup -P 10_room.py"""
import sys, os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from rcommon import *
S=reset(); pi=math.pi; rng=np.random.default_rng(12); FAR=bpy.data.collections.new('far'); S.collection.children.link(FAR)
X0,X1,Y0,Y1,Z0,Z1=-2.70,2.50,-3.30,1.42,-.80,2.60              # room box (inner faces), metres
A=DL+'art/'; TX=DL+'tex/'
M_pan=material('panel','panel'); M_floor=material('floor',paths=(TEX+'floor_color.png',TX+'wood_cabinet_worn_long/nor.jpg',TX+'wood_cabinet_worn_long/rough.jpg'))
M_dam=material('damask',paths=(TEX+'damask_color.png',TX+'floral_jacquard/nor.jpg',None),rough=.88,scale=(1/.62,1/.62)); M_paint=material('sash_paint',color=(.46,.405,.30),rough=.45); M_ceil=material('ceiling',paths=(TX+'worn_plaster_wall/diff.jpg',TX+'worn_plaster_wall/nor.jpg',None),rough=.9,scale=(.4,.4),tint=(.95,.88,.76),normal=.35)
M_ceil=material('ceil_paint',color=(.44,.39,.31),rough=.92); M_vel=material('curtain',paths=(TX+'velour_velvet/diff.jpg',TX+'velour_velvet/nor.jpg',None),rough=.8,scale=(1/.5,1/.5),tint=(.20,.10,.075)); b=principled(M_vel); b.inputs['Sheen Weight'].default_value=.55; b.inputs['Sheen Roughness'].default_value=.4; b.inputs['Sheen Tint'].default_value=(.6,.28,.2,1)
M_brass=material('brass','brass'); M_dark=material('dark_metal',color=(.03,.028,.026),rough=.5,metal=.6); M_marble=material('mantel_stone',color=(.115,.105,.095),rough=.30); M_soot=material('soot',color=(.012,.011,.010),rough=.95); M_sp=material('spines',paths=(TEX+'spines_color.png',None,None),rough=.5); M_page=material('pages',color=(.42,.34,.22),rough=.9); M_ext=material('brick_reveal',color=(.33,.27,.21),rough=.9); M_eb=material('ebony','ebony')
def link(o):
    for c in list(o.users_collection): c.objects.unlink(o)
    FAR.objects.link(o); return o
def L(o,name=None):
    if name: o.name=name
    return link(o)
# ---------------------------------------------------------------- joinery: a wall as frame + sunk/raised panels
def wall(name,org,ua,nrm,cells,rect,holes=(),mat=None,prof='raised'):
    """org: point at (u=0,z=0); ua: unit vector along the wall; nrm: unit normal into the room. rect=(u0,u1,z0,z1); cells = panels; holes = openings"""
    org,ua,nrm=Vector(org),Vector(ua),Vector(nrm); V=[];F=[];UV=[]
    def pt(u,z,d): return org+ua*u+Vector((0,0,z))+nrm*d
    def quad(p,uvs): n=len(V); V.extend(p); F.append((n,n+1,n+2,n+3)); UV.extend(uvs)
    flip=ua.cross(Vector((0,0,1))).dot(nrm)<0
    def q(u0,z0,u1,z1,d,off,rot=False):
        p=[pt(u0,z0,d),pt(u1,z0,d),pt(u1,z1,d),pt(u0,z1,d)]; t=[(u0,z0),(u1,z0),(u1,z1),(u0,z1)]; t=[((b if rot else a)/1.5+off[0],(a if rot else b)/1.5+off[1]) for a,b in t]; 
        if flip: p,t=p[::-1],t[::-1]
        quad(p,t)
    us=sorted({rect[0],rect[1]}|{c for r in list(cells)+list(holes) for c in r[:2]}); zs=sorted({rect[2],rect[3]}|{c for r in list(cells)+list(holes) for c in r[2:4]})
    for i in range(len(us)-1):
        for j in range(len(zs)-1):
            um,zm=(us[i]+us[i+1])/2,(zs[j]+zs[j+1])/2
            if any(r[0]<um<r[1] and r[2]<zm<r[3] for r in list(cells)+list(holes)): continue
            rail=any(r[0]<um<r[1] for r in cells); q(us[i],zs[j],us[i+1],zs[j+1],0,(.13*(zs[j]*7%1),.0),rail)
    P_=[(0,0),(.0015,-.0015),(.004,-.0025),(.010,-.0035),(.016,-.008),(.019,-.013),(.022,-.014),(.052,-.014),(.054,-.0125),(.088,-.0035),(.092,-.002),(.096,-.002)]
    for c in cells:
        off=(rng.random(),rng.random()); rr=lambda i,d:[(c[0]+i,c[2]+i),(c[1]-i,c[2]+i),(c[1]-i,c[3]-i),(c[0]+i,c[3]-i)]
        for (a,da),(b,db) in zip(P_[:-1],P_[1:]):
            ra,rb=rr(a,da),rr(b,db)
            for k in range(4):
                m=(k+1)%4; p=[pt(*ra[k],da),pt(*ra[m],da),pt(*rb[m],db),pt(*rb[k],db)]; hor=k in(0,2) and a<.05; t=[((z if hor else u)/1.5+off[0],(u if hor else z)/1.5+off[1]) for u,z in (ra[k],ra[m],rb[m],rb[k])]
                if flip: p,t=p[::-1],t[::-1]
                quad(p,t)
        i,d=P_[-1]; r=rr(i,d); q(r[0][0],r[0][1],r[2][0],r[2][1],d,off)
    o=mesh(name,V,F,UV,mat or M_pan,False); bm=bmesh.new(); bm.from_mesh(o.data); bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-5); bm.to_mesh(o.data); bm.free(); return L(o)
def moulding(name,p0,p1,nrm,prof,mat=None,up=Vector((0,0,1)),tile=1.5):
    """straight run; prof = [(out,up)...]"""
    p0,p1,nrm=Vector(p0),Vector(p1),Vector(nrm); le=(p1-p0).length; V=[];F=[];UV=[]; s=[0]
    for a,b in zip(prof[:-1],prof[1:]): s.append(s[-1]+math.hypot(b[0]-a[0],b[1]-a[1]))
    for e,p in ((0,p0),(1,p1)): V+=[p+nrm*o+up*u for o,u in prof]
    n=len(prof); f=(p1-p0).normalized().cross(up).dot(nrm)>0; r0=rng.random()
    for i in range(n-1):
        q=(i,n+i,n+i+1,i+1); t=[(s[i]/tile+r0,0),(s[i]/tile+r0,le/tile),(s[i+1]/tile+r0,le/tile),(s[i+1]/tile+r0,0)]
        if not f: q,t=q[::-1],t[::-1]
        F.append(q); UV+=t
    F+= [tuple(range(n)),tuple(range(2*n-1,n-1,-1))]; UV+=[(0,0)]*(2*n); o=mesh(name,V,F,UV,mat or M_pan,False); smooth_angle(o,32); return L(o)
arc=lambda cx,cz,r,a0,a1,n=6:[(cx+r*math.cos(math.radians(a)),cz+r*math.sin(math.radians(a))) for a in np.linspace(a0,a1,n)]
SKIRT=[(0,0),(.024,0),(.024,.150)]+arc(.012,.150,.012,0,80,5)+[(.010,.170),(.010,.178)]+arc(.0,.178,.010,0,90,5)
DADO=[(0,-.060),(.008,-.058)]+arc(.008,-.040,.018,-90,0,6)+[(.030,-.036),(.034,-.030),(.034,-.012)]+arc(.022,-.006,.018,0,90,5)+[(0,.012)]
CORN=[(0,-.24),(.010,-.24),(.010,-.252)]+arc(.050,-.252,.040,180,90,7)+[(.060,-.175),(.060,-.165)]+arc(.060,-.095,.070,-90,0,8)+[(.140,-.095),(.140,-.060)]+arc(.180,-.060,.040,180,90,6)+[(.190,-.020),(.190,0),(0,0)]
def dado_cells(u0,u1,n,z0=-.58,z1=.12,st=.115): 
    w=(u1-u0-(n+1)*st)/n; return [(u0+st+i*(w+st),u0+st+i*(w+st)+w,z0,z1) for i in range(n)]
# ---------------------------------------------------------------- window
GY=1.70; GX0,GX1,PC=-1.935,-.175,.44; PR=.44; GZ0=.37; MR=.036; WX0,WX1=GX0-.052,GX1+.052; WZ0,WZ1=GZ0-.065,GZ0+4*PR+MR+.055
RX0,RX1,RZ0,RZ1=WX0-.10,WX1+.10,WZ0-.02,WZ1+.05        # room-side opening (splayed)
print('window glass z',GZ0,GZ0+4*PR+MR)
def window():
    ob=[]
    def bar(a,b,w,d,y,vert):                                   # glazing bar: ovolo both sides on the room side, putty bevel outside
        pr=[(-w/2,.0),(-w/2,-.004)]+[(-w/2+.0075*(1-math.cos(t)),-.004-.012*math.sin(t)) for t in np.linspace(0,pi/2,5)]+[(-.0035,-.020),(-.0035,-d),(.0035,-d),(.0035,-.020)]+[(w/2-.0075*(1-math.cos(t)),-.004-.012*math.sin(t)) for t in np.linspace(pi/2,0,5)]+[(w/2,-.004),(w/2,0),(.004,.012),(-.004,.012)]
        n=len(pr); V=[]; 
        for e in (a,b): V+=[((e[0]+u,y+v,e[1]) if vert else (e[0],y+v,e[1]+u)) for u,v in pr]
        F=[(i,(i+1)%n,(i+1)%n+n,i+n) for i in range(n)]+[tuple(range(n)),tuple(range(2*n-1,n-1,-1))]; o=mesh('bar',V,F,None,M_paint,False); bm=bmesh.new(); bm.from_mesh(o.data); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(o.data); bm.free(); smooth_angle(o,30); ob.append(o)
    xs=[GX0+PC*i for i in range(5)]
    for sash,(zb,y) in enumerate(((GZ0,GY-.022),(GZ0+2*PR+MR,GY+.022))):
        for x in xs[1:-1]: bar((x,zb),(x,zb+2*PR),.024,.030,y,True)
        bar((GX0,zb+PR),(GX1,zb+PR),.024,.030,y,False)
        for x,s in ((GX0,-1),(GX1,1)): ob.append(box('st',(.050,.044,2*PR+.05),(x+s*.025,y-.008,zb+PR),M_paint,.002))
        bt=.065 if sash==0 else MR; ob.append(box('br',(GX1-GX0+.1,.044,bt),((GX0+GX1)/2,y-.008,zb-bt/2),M_paint,.002)); tp=MR if sash==0 else .055; ob.append(box('tr',(GX1-GX0+.1,.044,tp),((GX0+GX1)/2,y-.008,zb+2*PR+tp/2),M_paint,.002))
    # sash box beads, sill, stool
    for x,s in ((WX0,-1),(WX1,1)): ob.append(box('bx',(.030,.110,WZ1-WZ0+.03),(x+s*.010,GY+.0,(WZ0+WZ1)/2),M_paint,.003))
    ob.append(box('hd',(WX1-WX0+.05,.110,.03),((WX0+WX1)/2,GY,WZ1+.012),M_paint,.003)); ob.append(box('sl',(WX1-WX0+.06,.26,.05),((WX0+WX1)/2,GY+.12,WZ0-.026),M_ext,.004))
    ob.append(box('stool',(RX1-RX0+.24,GY-.055-Y1+.06,.028),((RX0+RX1)/2,(GY-.055+Y1-.06)/2,RZ0-.004),M_pan,.008,3)); (lambda *a:0)((lambda:L(moulding('ap',(RX0-.06,Y1,RZ0-.018),(RX1+.06,Y1,RZ0-.018),(0,-1,0),[(0,-.05),(.012,-.05),(.012,-.030),(.024,-.018),(.024,0),(0,0)],M_paint))))
    # brass sash lifts + fastener
    for x in (GX0+PC*.5,GX0+PC*3.5): ob.append(tube('lift',[(x-.035,GY-.052,GZ0-.030),(x-.032,GY-.066,GZ0-.030),(x+.032,GY-.066,GZ0-.030),(x+.035,GY-.052,GZ0-.030)],.004,8,M_brass,ulen=.09))
    # outside masonry reveal
    for x,s,sp in ((WX0-.02,-1,.27),(WX1+.02,1,0.)):              # the up-sun side is splayed so that the sun reaches the whole bottle
        q=[(x,GY+.055),(x+s*sp,GY+.215),(x+s*.34,GY+.215),(x+s*.34,GY+.055)]; V=[(a_,b_,z) for z in(-.1,2.5) for a_,b_ in q]; F=[(0,1,2,3),(7,6,5,4)]+[(i,i+4,(i+1)%4+4,(i+1)%4) for i in range(4)]; F=F if s<0 else [f[::-1] for f in F]
        o=mesh('mr',V,F,None,M_ext,False); boxuv(o); ob.append(o)
    ob.append(box('ml',(2.8,.16,.4),((WX0+WX1)/2,GY+.055+.08,WZ1+.02+.2),M_ext,0))
    # splayed reveals: panelled shutters folded in their boxes
    yy=GY-.055; 
    for a,b in (((WX0,yy),(RX0,Y1)),((RX1,Y1),(WX1,yy))):
        d=Vector((b[0]-a[0],b[1]-a[1],0)); w=d.length; d/=w; n=Vector((0,0,1)).cross(d); c=Vector(((RX0+RX1)/2,1.5,0)); 
        if n.dot(c-Vector((*a,0)))<0: n=-n
        h=RZ1-RZ0; wall('shutter',(a[0],a[1],0),d,n,[(.045,w-.045,RZ0+.06,RZ0+h*.36),(.045,w-.045,RZ0+h*.36+.07,RZ1-.06)],(0,w,RZ0,RZ1),(),M_paint)
    V=[(WX0,yy,RZ1),(WX1,yy,RZ1),(RX1,Y1,RZ1),(RX0,Y1,RZ1)]; ob.append(mesh('soffit',V,[(0,1,2,3)],None,M_paint,False))
    V=[(WX0,yy,RZ0+.0),(WX1,yy,RZ0),(RX1,Y1,RZ0),(RX0,Y1,RZ0)]
    # architrave
    ar=[(0,0),(.012,.0),(.012,.030),(.020,.034),(.020,.075),(.030,.082),(.034,.095),(.028,.104),(0,.104)]
    for x,s in ((RX0,-1),(RX1,1)): L(moulding('ar',(x,Y1,RZ0),(x,Y1,RZ1+.0),(0,-1,0),ar,M_paint,Vector((s,0,0))))
    L(moulding('ar',(RX0-.104,Y1,RZ1),(RX1+.104,Y1,RZ1),(0,-1,0),ar,M_paint)); L(moulding('arc',(RX0-.13,Y1,RZ1+.104),(RX1+.13,Y1,RZ1+.104),(0,-1,0),[(0,0),(.02,0),(.05,.03),(.06,.03),(.06,.045),(0,.045)],M_paint))
    for o in ob: link(o)
    # old crown glass: almost clear, a little dust that glows when the sun strikes it
    g=bpy.data.materials.new('pane'); g.use_nodes=True; nt=g.node_tree; nt.nodes.clear(); out=nt.nodes.new('ShaderNodeOutputMaterial'); t=nt.nodes.new('ShaderNodeBsdfTransparent'); t.inputs[0].default_value=(.93,.955,.94,1); tl=nt.nodes.new('ShaderNodeBsdfTranslucent'); tl.inputs[0].default_value=(.8,.78,.72,1); mx=nt.nodes.new('ShaderNodeMixShader'); nz=nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value=9; nz.inputs['Detail'].default_value=6; cr=nt.nodes.new('ShaderNodeMapRange'); cr.inputs['From Min'].default_value=.35; cr.inputs['From Max'].default_value=.8; cr.inputs['To Min'].default_value=.006; cr.inputs['To Max'].default_value=.035; tc=nt.nodes.new('ShaderNodeTexCoord'); nt.links.new(tc.outputs['Object'],nz.inputs['Vector']); nt.links.new(nz.outputs[0],cr.inputs[0]); nt.links.new(cr.outputs[0],mx.inputs[0]); nt.links.new(t.outputs[0],mx.inputs[1]); nt.links.new(tl.outputs[0],mx.inputs[2]); nt.links.new(mx.outputs[0],out.inputs[0])
    for zb,y in ((GZ0,GY-.022),(GZ0+2*PR+MR,GY+.022)): L(mesh('panes',[(GX0,y,zb),(GX1,y,zb),(GX1,y,zb+2*PR),(GX0,y,zb+2*PR)],[(0,1,2,3)],None,g,False))
_b=set(bpy.data.objects); window(); WINOBJ=[o for o in bpy.data.objects if o not in _b]
XC=(GX0+GX1)/2; K2=.72; YC2=-1.45; W2=lambda x:(x-XC)*K2+YC2      # window-1 x -> left-wall y
# ---------------------------------------------------------------- shell
sk=lambda a,b,n:(L(moulding('skirt',(*a,Z0),(*b,Z0),n,SKIRT)),L(moulding('dado',(*a,.252),(*b,.252),n,DADO)),L(moulding('cornice',(*a,Z1),(*b,Z1),n,CORN,M_ceil)))
# back wall: dado panels, one centred behind the bottle
bc=[(-2.62,-2.33,-.58,.12),(-2.21,-1.45,-.58,.12),(-1.33,-.61,-.58,.12),(-.49,.41,-.58,.12),(.53,1.43,-.58,.12),(1.55,2.42,-.58,.12)]
wall('back',(0,Y1,0),(1,0,0),(0,-1,0),bc,(X0,X1,Z0,.252),(),None); 
def cloth(name,quad): V=quad; return L(mesh(name,V,[(0,1,2,3)],[(0,0),((Vector(V[1])-Vector(V[0])).length,0),((Vector(V[1])-Vector(V[0])).length,(Vector(V[3])-Vector(V[0])).length),(0,(Vector(V[3])-Vector(V[0])).length)],M_dam,False))
for x0,x1,z0,z1 in ((X0,RX0,.252,Z1),(RX1,X1,.252,Z1),(RX0,RX1,RZ1,Z1),(RX0,RX1,.252,RZ0)): cloth('paper',[(x0,Y1,z0),(x1,Y1,z0),(x1,Y1,z1),(x0,Y1,z1)])
sk((X0,Y1),(X1,Y1),(0,-1,0))
wall('right',(X1,0,0),(0,1,0),(-1,0,0),dado_cells(Y0,Y1,5),(Y0,Y1,Z0,.252)); cloth('paperR',[(X1,Y1,.252),(X1,Y0,.252),(X1,Y0,Z1),(X1,Y1,Z1)]); sk((X1,Y1),(X1,Y0),(-1,0,0))
wall('left',(X0,0,0),(0,1,0),(1,0,0),dado_cells(Y0,Y1,5),(Y0,Y1,Z0,.252)); [cloth('paperL',[(X0,a,c),(X0,b,c),(X0,b,d),(X0,a,d)]) for a,b,c,d in ((Y0,W2(RX0),.252,Z1),(W2(RX1),Y1,.252,Z1),(W2(RX0),W2(RX1),RZ1,Z1),(W2(RX0),W2(RX1),.252,RZ0))]; sk((X0,Y0),(X0,Y1),(1,0,0))
wall('front',(0,Y0,0),(1,0,0),(0,1,0),dado_cells(X0,1.25,4)+[],(X0,X1,Z0,.252),((1.30,2.26,Z0,.252),)); 
for x0,x1,z0,z1 in ((X0,1.30,.252,Z1),(2.26,X1,.252,Z1),(1.30,2.26,1.32,Z1)): cloth('paperF',[(x1,Y0,z0),(x0,Y0,z0),(x0,Y0,z1),(x1,Y0,z1)])
sk((1.20,Y0),(X0,Y0),(0,1,0)); L(moulding('cor',(X1,Y0,Z1),(1.2,Y0,Z1),(0,1,0),CORN,M_ceil))
for sz,lc in (((.05,.20,2.2),(1.276,Y0-.10,.27)),((.05,.20,2.2),(2.284,Y0-.10,.27)),((1.1,.20,.05),(1.78,Y0-.10,1.344)),((1.2,.02,2.4),(1.78,Y0-.19,.3))): L(box('jamb',sz,lc,M_pan,0,tile=(1.5,1.5)))
# six-panel door
wall('door',(1.30,Y0-.03,0),(1,0,0),(0,1,0),[(a,b,c,d) for a,b in ((.11,.42),(.54,.85)) for c,d in ((-.58,.02),(.18,.86),(.98,1.22))],(0,.96,Z0,1.32)); ar=[(0,0),(.012,.0),(.012,.030),(.020,.034),(.020,.075),(.030,.082),(.034,.095),(.028,.104),(0,.104)]
for x,s in ((1.30,-1),(2.26,1)): L(moulding('dar',(x,Y0,Z0),(x,Y0,1.32),(0,1,0),ar,None,Vector((s,0,0))))
L(moulding('dar',(1.196,Y0,1.32),(2.364,Y0,1.32),(0,1,0),ar)); L(lathe('knob',[(0,.062),(.016,.060),(.026,.050),(.028,.040),(.022,.030),(.010,.024),(.009,.008),(.028,.006),(.030,0)][::-1],32,M_brass,.09,axis='Y',loc=(1.37,Y0-.03,.10)))
o=mesh('floor',[(X0,Y0-.2,Z0),(X1,Y0-.2,Z0),(X1,Y1,Z0),(X0,Y1,Z0)],[(0,1,2,3)],[(0,0),(0,(X1-X0)/1.),((Y1-Y0+.2)/1.*.5*2,(X1-X0)/1.),((Y1-Y0+.2)*1.,0)],M_floor,False); L(o)
for li,(a,b) in enumerate([(X0,Y0-.2),(X1,Y0-.2),(X1,Y1),(X0,Y1)]): o.data.uv_layers[0].data[li].uv=(a/1.6,b/.8)
L(mesh('ceil',[(X0,Y0,Z1),(X0,Y1,Z1),(X1,Y1,Z1),(X1,Y0,Z1)],[(0,1,2,3)],None,M_ceil,False))
def rug():
    m=material('rug',paths=(A+'carpet.jpg',TX+'dirty_carpet/nor.jpg',None),rough=.95,tint=(.55,.50,.46)); nx,ny=40,60; w,h=2.0,3.1; X,Y=np.meshgrid(np.linspace(0,1,nx+1),np.linspace(0,1,ny+1)); Z=.010+.0015*np.sin(X*17+Y*9)+.002*np.sin(Y*23); V=np.stack([X*w-w/2,Y*h-h/2,Z],-1).reshape(-1,3); F,l=grid_faces(nx+1,ny+1); o=mesh('rug',V,F,l/[nx,ny],m); place(o,(-.05,-1.35,Z0),(0,0,.05)); L(o)
rug()
# ---------------------------------------------------------------- curtains: sill length, held back, on a brass pole
def curtain(name,xa,xb,ta,tb,ztie,zbot,folds,seed,side):
    """top spans xa..xb; at the tie gathered to ta..tb"""
    r=np.random.default_rng(seed); nu,nv=260,120; u=np.linspace(0,1,nu+1); z=np.linspace(2.36,zbot,nv+1); ph=np.cumsum(r.uniform(.6,1.4,nu+1)); ph=ph/ph[-1]*folds*2*pi; am=.6+.4*np.interp(u,np.linspace(0,1,9),r.uniform(0,1,9)); V=[]
    for zz in z:
        g=math.exp(-((zz-ztie)/(.62 if zz>ztie else .30))**2); g=g if zz>ztie else max(g,.55); a=xa+(ta-xa)*g; b=xb+(tb-xb)*g; tight=(b-a)/(xb-xa); amp=(.042+.020*(1-g))*am*(1-.45*g); x=a+(b-a)*u+.012*np.sin(ph*.5+zz*3)*(1-g); sag=.05*g*np.sin(pi*u)
        y=Y1-.115-amp*np.sin(ph+.35*math.sin(zz*2.1+seed))-.010*np.sin(ph*2.3+zz*5)-sag; V+=list(zip(x,y,np.full(nu+1,zz)-.10*g*(1-u if side>0 else u)*(1 if zz>ztie else .4)))
    F,l=grid_faces(nu+1,nv+1); o=mesh(name,V,F,np.stack([l[:,0]/nu*(xb-xa)*2.4,l[:,1]/nv*2.0],-1),M_vel); s=o.modifiers.new('s','SOLIDIFY'); s.thickness=.004; apply_mods(o); L(o)
    c=(ta+tb)/2; w=(tb-ta)/2+.012; t=np.linspace(0,2*pi,40,endpoint=False); L(tube('tie',np.stack([c+w*np.cos(t),Y1-.13+.085*np.sin(t),ztie-.02+.03*np.cos(t)*side],-1),.011,10,material('tieback','cord',tint=(1.6,1.0,.4)),True,.05))
_b2=set(bpy.data.objects)
curtain('curt_L',RX0-.42,RX0+.13,RX0-.36,RX0-.10,.95,.262,9,1,-1); curtain('curt_R',RX1-.11,RX1+.42,RX1+.12,RX1+.36,.95,.262,9,2,1)
L(tube('pole',[(RX0-.50,Y1-.115,2.41),(RX1+.50,Y1-.115,2.41)],.017,20,M_brass,ulen=.09))
for x,s in ((RX0-.50,-1),(RX1+.50,1)): o=lathe('fin',[(0,0),(.018,0),(.022,.010),(.016,.018),(.030,.040),(.034,.060),(.026,.082),(.010,.098),(0,.104)],28,M_brass,.09,axis='X'); o.data.transform(Matrix.Scale(s,4,(1,0,0))); (o.data.flip_normals() if s<0 else None); o.location=(x,Y1-.115,2.41); L(o)
for i in range(26):
    x=np.interp(i%13,[0,12],[RX0-.41,RX0+.12] if i<13 else [RX1-.10,RX1+.41]); t=np.linspace(0,2*pi,20,endpoint=False); L(tube('ring',np.stack([np.full(20,x),Y1-.115+.026*np.cos(t),2.404+.026*np.sin(t)],-1),.0028,6,M_brass,True,.09))
WINOBJ+=[o for o in bpy.data.objects if o not in _b2]; bpy.context.view_layer.update()
M2=Matrix.Translation((X0+Y1,YC2,0))@Matrix.Rotation(pi/2,4,'Z')@Matrix.Diagonal((K2,1,1,1))@Matrix.Translation((-XC,0,0))
for o in WINOBJ:
    d=o.copy(); d.data=o.data.copy(); d.data.transform(M2@o.matrix_world); d.matrix_world=Matrix.Identity(4); d.name=o.name+'_w2'; FAR.objects.link(d)
print('second window glass y',W2(GX0),W2(GX1),'x',X0+Y1-GY)
# ---------------------------------------------------------------- books & shelves
def book_row(org,ua,na,length,hmax,seed,depth=.17,skip=.06):
    r=np.random.default_rng(seed); V=[];F=[];UV=[];MI=[]; org,ua,na=Vector(org),Vector(ua),Vector(na); u=0; bh=None; run=0
    while u<length-.02:
        if run<=0: run=r.integers(2,14); k=r.integers(40); bh=r.uniform(.68,.93)*hmax; bt=r.uniform(.022,.052); bd=depth*r.uniform(.8,1.05); setv=r.random()<.55
        if not setv: k=r.integers(40); bh=r.uniform(.60,.95)*hmax; bt=r.uniform(.016,.056); bd=depth*r.uniform(.75,1.05)
        run-=1; t=bt*r.uniform(.96,1.04)
        if u+t>length: break
        if r.random()<skip: u+=r.uniform(.02,.12); run=0; continue
        lean=0 if r.random()>.05 else r.uniform(.03,.10); h=bh*r.uniform(.995,1.0); d=bd+r.uniform(-.006,.006); n0=len(V); arcn=7
        out=[(.0,-.16)]; prof=[(0,0)]+[(t/2-t/2*math.cos(a),d+.006*math.sin(a)) for a in np.linspace(.15,pi-.15,arcn)]+[(t,0)]
        for z in (0,h):
            for (a,b) in prof: V.append(org+ua*(u+a+lean*z)+na*b+Vector((0,0,z*(1-lean*lean))))
        m=len(prof)
        for i in range(m):
            j=(i+1)%m; F.append((n0+i,n0+j,n0+j+m,n0+i+m)); 
            if 1<=i<m-2: a,b=(i-1)/(arcn-1),i/(arcn-1); UV+=[((k+a*.96+.02)/40.16,0.02),((k+b*.96+.02)/40.16,.02),((k+b*.96+.02)/40.16,.98),((k+a*.96+.02)/40.16,.98)]
            else: UV+=[((k+.3)/40.16,.1),((k+.6)/40.16,.1),((k+.6)/40.16,.12),((k+.3)/40.16,.12)]
            MI.append(0)
        F.append(tuple(n0+m+i for i in range(m))); UV+=[(.5,.5)]*m; MI.append(1); u+=t+lean*h*.9+r.uniform(0,.0012)
    o=mesh('books',V,F,UV,mats=[M_sp,M_page],midx=MI); bm=bmesh.new(); bm.from_mesh(o.data); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(o.data); bm.free(); smooth_angle(o,50); return L(o)
def bookcase(org,ua,na,width,bays,zs,seed,depth=.27,top=2.12):
    """built-in case; org = left foot on the wall line; zs = shelf heights (top surfaces)"""
    org,ua,na=Vector(org),Vector(ua),Vector(na); rot=math.atan2(ua.y,ua.x); bw=width/bays
    def bx(u,d,z,su,sd,sz,b=.002): 
        c=org+ua*u+na*d; o=box('case',(su,sd,sz),(0,0,0),M_pan,b,2,grain='X' if su>sz else 'Z',tile=(1.5,1.5),off=(rng.random(),rng.random())); o.location=(c.x,c.y,z); o.rotation_euler=(0,0,rot if abs(ua.cross(na).z-1)<.1 else rot); L(o)
    sgn=1
    bx(width/2,.008,(Z0+top)/2,width,.016,top-Z0)
    for i in range(bays+1): bx(i*bw,depth/2,(Z0+top)/2,.034,depth,top-Z0); bx(i*bw,depth+.008,(Z0+top)/2+.05,.060,.020,top-Z0-.1,.006)
    for z in zs: bx(width/2,depth/2,z-.011,width,depth-.004,.022)
    bx(width/2,depth/2+.01,top-.03,width+.05,depth+.02,.07); bx(width/2,depth/2+.035,top+.02,width+.12,depth+.08,.03,.010); bx(width/2,depth/2+.02,top+.045,width+.10,depth+.05,.025,.008); bx(width/2,depth/2+.006,Z0+.07,width+.03,depth+.012,.14)
    lv=[Z0+.14]+list(zs)
    for i in range(bays):
        for k,z in enumerate(lv):
            hi=(lv[k+1]-.022 if k+1<len(lv) else top-.065)-z; book_row(org+ua*(i*bw+.022)+na*.02+Vector((0,0,z)),ua,na,bw-.044-(.0 if rng.random()<.6 else rng.uniform(.04,.22)),min(hi-.02,.36),seed*100+i*10+k,depth=min(.19,depth-.05))
bookcase((X0,1.02,0),(0,-1,0),(1,0,0),1.06,1,[-.31,.02,.33,.64,.95,1.25,1.54,1.82],3)
bookcase((.95,Y0,0),(-1,0,0),(0,1,0),2.55,3,[-.28,.06,.38,.70,1.00,1.29,1.56,1.83],4)
# ---------------------------------------------------------------- fireplace on the right wall
def fireplace(cy):
    b=lambda s,l,m=M_marble,bv=.004:L(box('fp',s,l,m,bv,2,tile=(1,1))); w=1.02; h=.98; x=X1
    b((.16,.20,h),(x-.08,cy-w/2-.02,Z0+h/2)); b((.16,.20,h),(x-.08,cy+w/2+.02,Z0+h/2)); b((.16,w+.24,.20),(x-.08,cy,Z0+h+.0)); b((.012,.13,h-.24),(x-.166,cy-w/2-.02,Z0+h/2-.02),bv=.005); b((.012,.13,h-.24),(x-.166,cy+w/2+.02,Z0+h/2-.02),bv=.005); b((.012,w-.02,.12),(x-.166,cy,Z0+h),bv=.005)
    b((.30,w+.62,.045),(x-.15,cy,Z0+h+.135),bv=.014); b((.24,w+.46,.03),(x-.12,cy,Z0+h+.10),bv=.010); b((.34,1.36,.03),(x-.17,cy,Z0+.015),bv=.006)
    L(box('sb',(.004,w-.16,.86),(x-.02,cy,Z0+.43),M_soot,0)); 
    for i in range(7): L(box('gr',(.012,.012,.20),(x-.12,cy-.27+i*.09,Z0+.22),M_dark,.002))
    for z in (.12,.32): L(box('gr',(.012,.62,.014),(x-.12,cy,Z0+z),M_dark,.002))
    for i in range(5): o=lathe('log',[(0,0),(.035,0),(.038,.01),(.036,.40),(0,.40)],14,M_soot,.2,axis='Y',loc=(x-.09+.02*(i%2),cy-.22+.01*i,Z0+.17+.05*(i//2))); L(o)
fireplace(-.75)
# ---------------------------------------------------------------- Poly Haven furniture
def tintmat(o,c):
    for m in o.data.materials:
        nt=m.node_tree; b=principled(m); l=b.inputs['Base Color'].links[0]; src=l.from_socket; mx=nt.nodes.new('ShaderNodeMix'); mx.data_type='RGBA'; mx.blend_type='MULTIPLY'; mx.inputs['Factor'].default_value=1; ca=[q for q in mx.inputs if q.type=='RGBA']; nt.links.new(src,ca[0]); ca[1].default_value=(*c,1); nt.links.new([q for q in mx.outputs if q.type=='RGBA'][0],b.inputs['Base Color'])
def ph(mid,loc,rz=0,sc=1.,keep=None): o=import_ph(mid,None,keep); place(o,loc,(0,0,rz),sc); return L(o)
ph('gallinera_chair',(.10,-1.02,Z0),pi+.22); dk=ph('ArmChair_01',(1.45,-1.85,Z0+.0),pi*.5+.95); tintmat(dk,(.30,.17,.12)); ph('GreenChair_01',(-1.75,.35,Z0),pi*.5+.25)
ph('vintage_grandfather_clock_01',(1.70,Y1-.19,Z0),0); ph('vintage_cabinet_01',(X1-.29,-2.35,Z0),-pi/2,.80); ph('treasure_chest',(-2.28,-2.72,Z0),pi/2+.1,.72); ph('mantel_clock_01',(X1-.14,-.75,.345),-pi/2); ph('marble_bust_01',(X0+.16,.49,2.165),pi/2,.75)
ph('brass_candleholders',(X1-.14,-1.10,.345),0,1.,lambda o:o.name.startswith('brass_candleholder_01')) ; o=ph('brass_candleholders',(X1-.14,-.55,.345),0,1.,lambda o:o.name.startswith('brass_candleholder_01')); 
for ob_ in [q for q in FAR.objects if q.name.startswith('brass_candleholders')]:
    a,b_=bounds(ob_); cx,cy=(a+b_)[:2]/2; tgt=(-1.16,-.36)[[q for q in FAR.objects if q.name.startswith('brass_candleholders')].index(ob_)]; ob_.data.transform(Matrix.Translation((X1-.14-cx,tgt-cy,0)))
    for m in ob_.data.materials:                                    # candles are out
        if m and 'flame' in m.name: principled(m).inputs['Emission Strength'].default_value=0; principled(m).inputs['Alpha'].default_value=0
ph('ornate_mirror_01',(X1-.012,-.75,1.15),-pi/2,1.75); ph('lambis_shell',(X1-.13,-.98,.345),1.,1.3); ph('chinese_console_table',(.62,Y0+.60,Z0),0,.0001)
bpy.data.objects.remove(next(o for o in FAR.objects if o.name.startswith('chinese_console')))
def tintmat_():pass
def picture(mid,art,cx,cz,wallid,scale,crop=None):
    """swap the canvas of a Poly Haven frame for a museum painting; wallid: back/right/left/front"""
    o=import_ph(mid,'frame',lambda q:not q.name.endswith('_canvas')); before=set(bpy.data.objects); c=import_ph(mid,'canvas',lambda q:q.name.endswith('_canvas')); m=material('art_'+art,paths=(A+art+'.jpg' if '/' not in art else art,None,None),rough=.32); c.data.materials.clear(); c.data.materials.append(m); a,b=bounds(c); im=img(A+art+'.jpg' if '/' not in art else art,True); ar=im.size[0]/im.size[1]; sx=(b[0]-a[0]); sz=(b[2]-a[2]); k=ar/(sx/sz)
    for li in c.data.loops: v=c.data.vertices[li.vertex_index].co; c.data.uv_layers[0].data[li.index].uv=((v.x-a[0])/sx,(v.z-a[2])/sz)
    j=join('pic',[o,c]); j.data.transform(Matrix.Diagonal((k**.5*scale,scale,scale/k**.5,1))); rz={'back':0,'right':-pi/2,'left':pi/2,'front':pi}[wallid]; loc={'back':(cx,Y1-.004,cz),'right':(X1-.004,cx,cz),'left':(X0+.004,cx,cz),'front':(cx,Y0+.004,cz)}[wallid]; place(j,loc,(math.radians(-1.5)*0,0,rz)); L(j)
picture('fancy_picture_frame_02','warship',.78,1.18,'back',1.35); picture('fancy_picture_frame_01','heade',X1*0+.62,1.02,'right',1.35); picture('fancy_picture_frame_01','boston',.62,1.72,'right',1.0); picture('fancy_picture_frame_02','wight',-2.45,1.95,'right',.62); 
picture('fancy_picture_frame_01',TEX+'chart_color.png',-.62-.0,1.30,'right',.001)
# globe on a turned mahogany stand
def globe(x,y,R=.252):
    m=material('globe',paths=(TEX+'globe_color.png',None,None),rough=.30); nu,nv=96,48; V=[(R*math.sin(pi*j/nv)*math.cos(2*pi*i/nu),R*math.sin(pi*j/nv)*math.sin(2*pi*i/nu),R*math.cos(pi*j/nv)) for j in range(nv+1) for i in range(nu)]; F,l=grid_faces(nu,nv+1,True); F=[f[::-1] for f in F]; l=l.reshape(-1,4,2)[:,::-1].reshape(-1,2); o=mesh('globe',V,F,np.stack([l[:,0]/nu,1-l[:,1]/nv],-1),m); zc=Z0+.86; place(o,(x,y,zc),(math.radians(23.5),0,2.0)); L(o)
    t=np.linspace(0,2*pi,80,endpoint=False); L(tube('mer',np.stack([x+(R+.016)*np.cos(t)*math.cos(.5),y+(R+.016)*np.cos(t)*math.sin(.5),zc+(R+.016)*np.sin(t)],-1),.006,8,M_brass,True,.09)); L(lathe('hor',[(R+.022,0),(R+.085,0),(R+.090,.006),(R+.090,.016),(R+.085,.022),(R+.022,.022),(R+.022,0)],80,M_pan,1.5,loc=(x,y,zc-.011)))
    leg=[(0,0),(.018,0),(.024,.02),(.016,.05),(.014,.12),(.026,.18),(.030,.24),(.020,.30),(.014,.34),(.022,.46),(.026,.56),(.016,.62),(.022,.66),(.022,.84),(0,.84)]
    for k in range(4): a=k*pi/2+.4; L(lathe('leg',leg,20,M_pan,1.5,loc=(x+.265*math.cos(a),y+.265*math.sin(a),Z0)))
    for a in (.4,.4+pi/2): L(box('str',(.53,.020,.026),(x,y,Z0+.15),M_pan,.004,rot=a,tile=(1.5,1.5)))
globe(-1.05,-2.35)
# telescope on a tripod by the window
def telescope(x,y):
    h=.62; c=Vector((x,y,h)); 
    for k in range(3):
        a=k*2*pi/3+.5; f=Vector((x+.42*math.cos(a),y+.42*math.sin(a),Z0+.01)); o=box('tl',(.026,.018,(c-f).length),(0,0,0),M_pan,.004,tile=(1.5,1.5),grain='Z'); o.rotation_euler=(c-f).to_track_quat('Z','Y').to_euler(); o.location=(c+f)/2-Vector((0,0,.03)); L(o)
    L(lathe('hd',[(0,-.05),(.035,-.05),(.040,-.03),(.030,-.01),(.022,.02),(.028,.04),(.020,.06),(0,.06)],28,M_brass,.09,loc=c)); pr=[(0,0),(.012,0),(.026,.004),(.028,.020),(.018,.030),(.018,.12),(.022,.125),(.024,.20),(.028,.205),(.030,.36),(.034,.365),(.036,.98),(.042,.985),(.044,1.06),(.040,1.065),(.036,1.06),(0,1.05)]; o=lathe('tube',pr,40,M_brass,.09); o.data.transform(Matrix.Translation((0,0,-.50))); q=Vector((-.80,.42,.20)).to_track_quat('Z','Y'); o.data.transform(q.to_matrix().to_4x4()); o.location=c+Vector((0,0,.09)); L(o)
telescope(-2.10,-1.15)
# rolled charts leaning in the corner by the clock, side table with decanter-less calm
def rolls(x,y):
    m=material('roll_paper',color=(.27,.205,.125),rough=.9); r=np.random.default_rng(3); L(lathe('bk',[(0,.01),(.12,.01),(.15,.44),(.158,.45),(.158,.46),(.145,.46),(.115,.03),(0,.03)],36,material('basket',color=(.10,.06,.032),rough=.8),.2,loc=(x,y,Z0)))
    for k in range(9): a=r.uniform(0,6.28); q=Vector((.10*math.cos(a),.10*math.sin(a),1)).to_track_quat('Z','Y'); o=lathe('rl',[(.006,0),(.024,0),(.024,.9*r.uniform(.8,1.1)),(.020,.92*1.0),(.006,.8)],20,m,.2); o.data.transform(q.to_matrix().to_4x4()); o.location=(x+.06*math.cos(a),y+.06*math.sin(a),Z0+.03); L(o)
rolls(1.12,Y1-.22)
n=sum(len(o.data.polygons) for o in FAR.objects if o.type=='MESH'); print('far objects',len(FAR.objects),'polys',n)
bpy.ops.wm.save_as_mainfile(filepath=CACHE+'room.blend',compress=False)
