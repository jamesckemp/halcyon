"""Stage 2: near geometry (desk, chart, stand, cork, neckcord, props) -> cache/near.blend
blender -b --factory-startup -P 20_near.py"""
import sys, os; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from rlib import *
S=reset(); rng=np.random.default_rng(5); pi=math.pi
M_desk=material('desk_wood','desk'); M_chart=material('chart_paper','chart'); M_stand=material('stand_wood','stand'); M_brass=material('brass','brass',normal=.6); M_felt=material('felt','felt')
M_cork=material('cork','cork'); M_cord=material('cord','cord'); M_books=material('book_leather','books'); M_let=material('letter_paper','letters'); M_ebony=material('ebony','ebony')
M_wax=material('sealing_wax','wax'); M_back=material('chart_back',color=(.50,.40,.265),rough=.9); M_steel=material('steel',color=(.50,.49,.47),rough=.28,metal=1); M_black=material('engraving_wax',color=(.012,.011,.010),rough=.55)
M_flame=material('lamp_flame',color=(0,0,0),rough=1,emit=(1.,.62,.26,1.)); M_glass=material('lamp_glass',color=(.95,.95,.93),rough=.03,alpha=.12); M_wick=material('wick',color=(.05,.04,.035),rough=1); M_lens=material('lens_glass',color=(.96,.98,.97),rough=.02,alpha=.14); M_ink=material('ink',color=(.006,.006,.010),rough=.08)
# ------------------------------------------------------------------ desk
DX0,DX1,DY0,DY1=-.80,.80,-.42,.58; RC=.016
def rrect(x0,x1,y0,y1,r,n=8):
    p=[]
    for cx,cy,a0 in ((x1-r,y0+r,-pi/2),(x1-r,y1-r,0),(x0+r,y1-r,pi/2),(x0+r,y0+r,pi)):
        for k in range(n+1): a=a0+pi/2*k/n; p.append((cx+r*math.cos(a),cy+r*math.sin(a),math.cos(a),math.sin(a)))
    return p
def desk():
    # moulding profile: (outward offset, z below top): arris, ovolo, quirk, cavetto, bead, square
    pr=[(-.0060,0),(-.0044,-.0001),(-.0030,-.0005),(-.0018,-.0013),(-.0008,-.0026),(-.0002,-.0042),(0,-.0062),(-.0001,-.0082),(-.0006,-.0100),(-.0030,-.0104),(-.0040,-.0110),(-.0044,-.0126),(-.0054,-.0150),(-.0072,-.0172),(-.0096,-.0188),(-.0112,-.0194),(-.0104,-.0202),(-.0100,-.0216),(-.0106,-.0230),(-.0120,-.0238),(-.0122,-.0246),(-.0122,-.0330),(-.0300,-.0330)]
    path=rrect(DX0,DX1,DY0,DY1,RC); n=len(path); V=[];L=[];F=[]
    s=np.concatenate([[0],np.cumsum([math.hypot(path[(i+1)%n][0]-path[i][0],path[(i+1)%n][1]-path[i][1]) for i in range(n)])]); t=np.concatenate([[0],np.cumsum([math.hypot(pr[i+1][0]-pr[i][0],pr[i+1][1]-pr[i][1]) for i in range(len(pr)-1)])])
    for o,z in pr: V+=[(x+nx*o,y+ny*o,DT+z) for x,y,nx,ny in path]
    m=len(pr)
    for j in range(m-1):
        for i in range(n): i1=(i+1)%n; F.append((j*n+i,(j+1)*n+i,(j+1)*n+i1,j*n+i1)); L+=[(s[i]/.75+.13,.965-t[j]),(s[i]/.75+.13,.965-t[j+1]),(s[i+1]/.75+.13,.965-t[j+1]),(s[i+1]/.75+.13,.965-t[j])]
    mould=mesh('mould',V,F,L,M_desk); smooth_angle(mould,40)
    # top face, cut into rectangles so the lightmap can give the visible wood more texels; cut lines carry the outline points
    ring=[(x+nx*pr[0][0],y+ny*pr[0][0]) for x,y,nx,ny in path]; bm=bmesh.new(); f=bm.faces.new([bm.verts.new((x,y,DT)) for x,y in ring])
    for ax,vals in ((0,(-.52,-.2,.045,.40)),(1,(-.20,.05,.30))):
        for c in vals:
            co=[0,0,DT]; co[ax]=c; no=[0,0,0]; no[ax]=1; bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],plane_co=co,plane_no=no)
    me=bpy.data.meshes.new('top'); bm.to_mesh(me); bm.free(); ul=me.uv_layers.new(name='UVMap'); OFF=[.31,.83,.57]
    for p in me.polygons:
        if p.normal.z<0: p.flip()
    for p in me.polygons:
        for li in p.loop_indices: c=me.vertices[me.loops[li].vertex_index].co; ul.data[li].uv=((c.x-DX0)/.75+.22,(c.y-DY0)/1.0)
        p.use_smooth=True
    me.materials.append(M_desk); top=bpy.data.objects.new('top',me); S.collection.objects.link(top)
    # frieze + legs (seen only in reflections / from oblique angles)
    fr=[]
    for sx,sy,cx,cy in ((1.52,.02,0,DY0+.05),(1.52,.02,0,DY1-.05),(.02,.90,DX0+.05,.08),(.02,.90,DX1-.05,.08)): fr.append(box('fr',(sx,sy,.14),(cx,cy,DT-.033-.07),M_desk,0,grain='X' if sx>sy else 'Y',tile=(.75,1.)))
    d=join('desk',[top,mould]); a=join('desk_frieze',fr); return d,a
desk_o,frieze=desk()
# ------------------------------------------------------------------ chart
CC=np.array((-.20,.08)); CA=math.radians(9); cR=np.array(((math.cos(CA),-math.sin(CA)),(math.sin(CA),math.cos(CA))))
FLAT=[(0,0,.105,.070,.05),(-.165,.115,.05,.05,.03),(-.119,-.081,.090,.052,.03),(-.318,.200,.152,.064,.03),(-.37,.02,.05,.05,.03)]      # x,y,half x,half y,falloff: held down by things
def chart_z(X,Y):
    X=np.asarray(X,float); Y=np.asarray(Y,float); d=np.stack([X-CC[0],Y-CC[1]],-1)@cR; lx,ly=d[...,0],d[...,1]
    z=.0009+.0007*np.sin(lx*23+1.3+3*ly)*np.cos(ly*31+.7)+.0005*np.sin(lx*51-ly*37)
    z=np.clip(z,.0002,None)
    for x0,a in ((-.15,.0042),(0,-.0016),(.15,.0030)): z+=a*np.exp(-np.abs(lx-x0)/.022)*(1+.35*np.sin(ly*19+x0*40)) if a>0 else 0*lx
    z+=.0022*np.exp(-np.abs(ly)/.018)*(1+.4*np.sin(lx*17))
    m=np.ones_like(z)
    for x,y,hx,hy,f in FLAT: q=np.maximum(np.abs(X-x)-hx,np.abs(Y-y)-hy); s=np.clip(q/f,0,1); m=m*(s*s*(3-2*s))
    z=.00025+z*m
    def curl(s,R): s=np.clip(s,0,None); return R*(1-np.cos(np.clip(s/R,0,1.35)))
    # curls: front-right corner (seen), back-right, front-left; + long lazy roll of the left edge
    for sx,sy,s0,R in ((1,-1,.056,.085),(1,1,.012,.05),(-1,-1,.060,.07),(-1,1,.03,.05)):
        q=((sx*lx-.300)*.80+(sy*ly-.225)*.60)+s0; z+=curl(q,R)
    z+=curl(-lx-.272,.06)*.8; return z
def chart():
    nx,ny=116,88; lx=np.linspace(-.3,.3,nx+1); ly=np.linspace(-.225,.225,ny+1); r=np.random.default_rng(2)
    LX,LY=np.meshgrid(lx,ly); ex=np.interp(ly,np.linspace(-.225,.225,60),r.normal(0,.00022,60)); ey=np.interp(lx,np.linspace(-.3,.3,80),r.normal(0,.00022,80))
    LX2=LX.copy(); LY2=LY.copy(); LX2[:,-1]+=ex; LX2[:,0]-=ex[::-1]; LY2[0]+=ey; LY2[-1]-=ey[::-1]
    W=np.stack([LX2,LY2],-1)@cR.T+CC; Z=chart_z(W[...,0],W[...,1])
    # the paper is inextensible: where it curls, pull the edge in
    V=np.concatenate([W,(DT+Z)[...,None]],-1).reshape(-1,3); F,L=grid_faces(nx+1,ny+1); uv=np.stack([L[:,0]/nx,L[:,1]/ny],-1); n0=len(V)
    back=V.copy(); 
    o0=mesh('t',V,F); nn=np.empty(n0*3); o0.data.vertices.foreach_get('normal',nn); nn=nn.reshape(-1,3); bpy.data.objects.remove(o0); back-=nn*.00022
    F2=[tuple(i+n0 for i in f[::-1]) for f in F]; b=[]; w=nx+1; b=[i for i in range(w)]+[i*w+w-1 for i in range(1,ny+1)]+[ny*w+i for i in range(w-2,-1,-1)]+[i*w for i in range(ny-1,0,-1)]
    F3=[(b[i],b[i]+n0,b[(i+1)%len(b)]+n0,b[(i+1)%len(b)]) for i in range(len(b))]; vu=np.stack([np.tile(np.arange(w)/nx,ny+1),np.repeat(np.arange(ny+1)/ny,w)],-1)
    UV=uv.tolist()+[(.5,.5)]*(4*len(F2))+[tuple(vu[i%n0]) for f in F3 for i in f]
    o=mesh('chart',np.vstack([V,back]),F+F2+F3,UV,mats=[M_chart,M_back],midx=[0]*len(F)+[1]*(len(F2)+len(F3))); 
    for e in o.data.edges: pass
    smooth_angle(o,60); return o
chart_o=chart()
CZ=lambda x,y: DT+float(chart_z(np.array([x]),np.array([y]))[0])
def onchart(x,y): d=(np.array((x,y))-CC)@cR; return abs(d[0])<.3 and abs(d[1])<.225
# ------------------------------------------------------------------ stand
SZ=DT+.00026
def stand():
    ob=[]; AY=14*U; RF=(37.8+.95)*U; th=7*U; y0=-29.3*U; ytop=-10.6*U
    a1=math.acos(-(ytop-AY)/RF)                                      # half opening angle measured from straight down
    arc=[(RF*math.sin(a),AY-RF*math.cos(a)) for a in np.linspace(-a1,a1,49)]
    zo=RF*math.sin(a1)
    # right outer profile going down from the horn tip: rounded tip, ogee, square foot; then shaped apron underneath
    right=[(zo+.0006,ytop+.0007),(zo+.0017,ytop+.0010),(zo+.0029,ytop+.0006),(zo+.0036,ytop-.0004),(zo+.0037,ytop-.0020)]
    B=lambda p0,p1,p2,p3,n:[tuple((1-t)**3*np.array(p0)+3*(1-t)**2*t*np.array(p1)+3*(1-t)*t*t*np.array(p2)+t**3*np.array(p3)) for t in np.linspace(0,1,n)[1:]]
    q=right[-1]; right+=B(q,(q[0]-.0004,q[1]-.0060),(q[0]+.0052,q[1]-.0060),(.0398,y0+.0062),18)+[(.0412,y0+.0048),(.0412,y0)]      # nothing on the stand may be thinner than about .4 u: at the default distance 1 u is 5 px and thin glossy steps break into dashes
    under=[(.0265,y0)]+B((.0265,y0),(.0235,y0+.0002),(.0225,y0+.0024),(.0165,y0+.0024),8)+[(-.0165,y0+.0024)]+B((-.0165,y0+.0024),(-.0225,y0+.0024),(-.0235,y0+.0002),(-.0265,y0),8)
    left=[(-a,b) for a,b in right[::-1]]
    outline=arc+right+under+left; 
    for k,x in enumerate((-45,42)):
        o=extrude_poly('sup',outline,th,M_stand,'YZ',.0009,4); boxuv(o,(.12,.06),'Y',(.13+.31*k,.2+.23*k),1.7); o.location=(x*U,0,0); ob.append(o)
        for s in (1,-1):                                               # turned bun feet
            h=y0-SZ+.0002; prof=[(0,0),(.0030,0),(.0042,.0004),(.0047,.0012),(.0044,.0020),(.0034,h-.0004),(.0032,h)]; f=lathe('foot',prof,40,M_stand,.06,loc=(x*U,s*.0345,SZ)); ob.append(f)
    felt=[]
    for x in (-45,42):
        n=40; V=[];F=[];UV=[]; w=5.3*U; a2=a1-.02; R0=37.83*U
        cs=[(-w/2,RF+.00005),(-w/2,R0+.0002),(-w/2+.0002,R0),(w/2-.0002,R0),(w/2,R0+.0002),(w/2,RF+.00005)]
        for i in range(n+1):
            a=-a2+2*a2*i/n; V+=[(x*U+cx,r*math.sin(a),AY-r*math.cos(a)) for cx,r in cs]
        for i in range(n):
            for j in range(5): F.append((i*6+j,i*6+j+1,(i+1)*6+j+1,(i+1)*6+j)); UV+=[(j*.08,i*.08),(j*.08+.08,i*.08),(j*.08+.08,i*.08+.08),(j*.08,i*.08+.08)]
        for i in (0,n): F.append(tuple(i*6+j for j in (range(6) if i==0 else range(5,-1,-1)))); UV+=[(0,0)]*6
        felt.append(mesh('felt',V,F,UV,M_felt))
    # rails, through-tenoned into the supports. The top is a flat falling outwards by 9.6 deg from a sharp inner edge: in the default view it mirrors one row of window panes as an even
    # band (a rounded top squeezes the glazing bars into dashes). The back rail sits higher, so no sliver of it shows under the bottle
    for s in (1,-1):
        z0,z1=(-30.6 if s<0 else -29.5)*U,-20.8*U; yi=s*25.85*U; w=4.3*U; r=.7*U; rb=.0008; th=math.radians(9.6); d=(w-r*(1-math.sin(th)))*math.tan(th); zc=z1-d-r*math.cos(th)
        prof=[(yi,z1)]+[(yi+s*(w-r+r*math.sin(t)),zc+r*math.cos(t)) for t in np.linspace(th,pi/2,9)]+[(yi+s*(w-rb+rb*math.cos(t)),z0+rb-rb*math.sin(t)) for t in np.linspace(0,pi/2,6)]+[(yi,z0)]
        o=extrude_poly('rail',prof,(42+45+7.0)*U+.0014,M_stand,'YZ'); o.data.polygons.foreach_set('use_smooth',[True]*len(o.data.polygons)); smooth_angle(o,35); m=o.modifiers.new('w','WEIGHTED_NORMAL'); m.keep_sharp=True; apply_mods(o)
        boxuv(o,(.12,.06),'X',(.05+s*.21,.47+.3*s),1.7); o.location=(-1.5*U,0,0); ob.append(o)
    # engraved brass plate: scooped corners, .5 u bevel all round, black wax rubbed flush into the cuts (cut walls and rims under a pixel wide glint as dashes)
    pw,ph,pt=50*U,8.2*U,.00085; c=.0011; hx,hz=pw/2,ph/2; bv=.00056; nc=7
    def rim(b,y):
        g=math.asin(b/(c+b)); return [(sx*(hx-(c+b)*math.cos(t)),y,sz*(hz-(c+b)*math.sin(t))) for sx,sz in ((1,1),(-1,1),(-1,-1),(1,-1)) for t in np.linspace(g,pi/2-g,nc)[::-1 if sx*sz>0 else 1]]
    R=[rim(0,pt/2),rim(0,-pt/2+bv),rim(bv,-pt/2)]; m_=len(R[0])
    fc=bpy.data.curves.new('txt','FONT'); fc.font=bpy.data.fonts.load('/System/Library/Fonts/Supplemental/BigCaslon.ttf'); fc.body='HALCYON'; fc.align_x='CENTER'; fc.align_y='CENTER'; fc.size=.0098; fc.space_character=1.30; fc.resolution_u=6
    t=bpy.data.objects.new('txt',fc); S.collection.objects.link(t); bpy.context.view_layer.update(); tm=bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(t)
    bm=bmesh.new(); bm.from_mesh(tm); bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-6); nx={}                                  # outline loops of the letters
    for e in bm.edges:
        if len(e.link_faces)==1: a_,b_=e.verts; nx.setdefault(a_,[]).append(b_); nx.setdefault(b_,[]).append(a_)
    loops=[]; seen=set()
    for v in nx:
        if v in seen: continue
        l=[v]; seen.add(v)
        while True:
            n=[q for q in nx[l[-1]] if q not in seen]
            if not n: break
            l.append(n[0]); seen.add(n[0])
        loops.append([(q.co.x,q.co.y) for q in l])
    bm.free(); A_=np.array([p for l in loops for p in l]); mid=(A_.min(0)+A_.max(0))/2; loops=[[tuple(np.array(p)-mid) for p in l] for l in loops]; print('letters: loops',len(loops),'size mm',(A_.max(0)-A_.min(0))*1000)
    def thin(l,h):                                               # drop points that lie on the line of their neighbours: they only make slivers, whose stretched UVs spark
        l=list(l)
        while len(l)>4:
            d=[abs((p[0]-o[0])*(n[1]-o[1])-(p[1]-o[1])*(n[0]-o[0]))/max(math.hypot(n[0]-o[0],n[1]-o[1]),1e-9) for o,p,n in ((l[i-1],l[i],l[(i+1)%len(l)]) for i in range(len(l)))]; k=int(np.argmin(d))
            if d[k]>h: break
            l.pop(k)
        return l
    loops=[thin(l,.006*U) for l in loops]
    loops+=[[(x,z) for x,_,z in rim(bv+q,0)] for q in (.0005,.00092)]                                                    # border line, parallel to the rim
    def inside(p,l): return sum((a[1]>p[1])!=(b[1]>p[1]) and p[0]<(b[0]-a[0])*(p[1]-a[1])/(b[1]-a[1])+a[0] for a,b in zip(l,l[1:]+l[:1]))%2
    P2=[(x,z) for x,_,z in R[2]]; E2=[(i,(i+1)%m_) for i in range(m_)]
    for l in loops: k=len(P2); P2+=l; E2+=[(k+i,k+(i+1)%len(l)) for i in range(len(l))]
    Q=np.array(P2); P2+=[(x,z) for x in np.arange(-hx+.0021,hx-.002,.0014) for z in np.arange(-hz+.0021,hz-.002,.0010) if np.hypot(Q[:,0]-x,Q[:,1]-z).min()>.0005]
    from mathutils.geometry import delaunay_2d_cdt
    vo,_,fo,ov,_,_=delaunay_2d_cdt([Vector(p) for p in P2],E2,[],0,1e-8); assert len(vo)==len(P2) and all(ov[i]==[i] for i in range(len(vo))),(len(vo),len(P2))
    tri=[f for f in fo if inside(sum((vo[i] for i in f),Vector((0,0)))/3,P2[:m_])]; wax=[sum(inside(sum((vo[i] for i in f),Vector((0,0)))/3,l) for l in loops)%2 for f in tri]
    side=[(k*m_+i,k*m_+(i+1)%m_,(k+1)*m_+(i+1)%m_,(k+1)*m_+i) for k in (0,1) for i in range(m_)]
    plate=mesh('plate',R[0]+R[1]+[(v.x,-pt/2,v.y) for v in vo],[tuple(range(m_))]+side+[tuple(i+2*m_ for i in f) for f in tri],None,mats=[M_brass,M_black],midx=[0]*(1+len(side))+wax,smooth=False)
    bm=bmesh.new(); bm.from_mesh(plate.data); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); q=sorted(2*f.calc_area()/max(e.calc_length() for e in f.edges)/U for f in bm.faces if len(f.verts)==3); print('plate: open edges',sum(len(e.link_faces)!=2 for e in bm.edges),'wax mm2 %.1f'%(sum(f.calc_area() for f in bm.faces if f.material_index==1)*1e6),'face triangles',len(q),'thinnest u',[round(x,4) for x in q[:5]]); bm.to_mesh(plate.data); bm.free()
    boxuv(plate,(.09,.09),'X',(.1,.3)); plate.location=(-1.5*U,-(28.0+2.15)*U-pt/2,-26.1*U)
    scr=[]
    for sx in (1,-1):
        o=lathe('screw',[(0,.00042),(.0004,.0004),(.0008,.00027),(.00098,.0),(.00098,-.0003)][::-1],20,M_brass,.09,axis='Y'); o.data.transform(Matrix.Rotation(pi,4,'Z')); o.location=(-1.5*U+sx*(hx-.0034),-(28.0+2.15)*U-pt-.00001,-26.1*U); scr.append(o)
    return join('stand',ob+felt+[plate]+scr)
stand_o=stand()
# ------------------------------------------------------------------ cork + wax, neck cord
def lathe_x(name,prof,seg,mat,uvs=None):                                 # prof (x,r) in u; axis = bottle axis
    n=len(prof); V=[]; 
    for x,r in prof: V+=[(x*U,r*U*math.sin(a),14*U+r*U*math.cos(a)) for a in np.arange(seg)/seg*2*pi]
    F,L=grid_faces(seg,n,True); F=[f[::-1] for f in F]; L=L.reshape(-1,4,2)[:,::-1].reshape(-1,2); s=np.concatenate([[0],np.cumsum([math.hypot(prof[i+1][0]-prof[i][0],prof[i+1][1]-prof[i][1]) for i in range(n-1)])]); uv=np.stack([L[:,0]/seg*1.5,s[L[:,1].astype(int)]/40],-1); return mesh(name,V,F,uv,mat)
def cork():
    pr=[(112.0,.02),(112.0,3),(112.0,6),(112.05,8.2),(112.3,8.9),(112.9,9.22),(114,9.36),(120,9.38),(130,9.38),(140,9.38),(142.2,9.40),(143.0,9.66),(144.2,9.86),(146,9.95),(148.4,9.9),(149.3,9.65),(149.9,9.1),(150.25,8.0),(150.6,5.5),(150.8,3),(150.9,.02)]
    c=lathe_x('cork',pr,64,M_cork); 
    for p in c.data.polygons:                                              # end grain: planar uv
        if abs(p.normal.x)>.75:
            for li in p.loop_indices: co=c.data.vertices[c.data.loops[li].vertex_index].co; c.data.uv_layers[0].data[li].uv=(co.y/.045+.37,(co.z)/.045+.21)
    v=c.data.vertices; r=np.random.default_rng(1)
    # sealing wax: cap over the cork's end that ran down over the lip in a few places
    path=[(150.93,0),(150.9,2),(150.75,4),(150.55,6),(150.3,7.9),(149.9,9.2),(149.2,9.85),(148,10.0),(146,10.02),(144.4,9.96),(143.2,9.8),(142.5,10.2),(142.35,11.4),(142.1,12.55),(141.1,13.4),(139.6,14.1),(138.0,14.7),(136.5,15.05),(134.5,15.25),(132,15.28),(130,15.28)]
    path=np.array(path); s=np.concatenate([[0],np.cumsum(np.hypot(*np.diff(path,axis=0).T))]); fine=np.linspace(0,s[-1],70); px=np.interp(fine,s,path[:,0]); pr_=np.interp(fine,s,path[:,1]); ker=np.ones(5)/5
    px=np.concatenate([px[:2],np.convolve(px,ker,'valid'),px[-2:]]); pr_=np.concatenate([pr_[:2],np.convolve(pr_,ker,'valid'),pr_[-2:]]); tx,tr=np.gradient(px),np.gradient(pr_); nx,nr=tr,-tx; l=np.hypot(nx,nr); nx,nr=nx/l,nr/l
    seg=192; nv=56; A=np.arange(seg)/seg*2*pi; ph=r.uniform(0,6.28,8); send=13.4+.75*np.sin(2*A+ph[0])+.45*np.sin(3*A+ph[1])+.25*np.sin(5*A+ph[2]); wmax=np.zeros(seg)
    for a0,Ld,wd in ((-.62,14.6,.36),(.62,8.6,.30),(-1.75,11.4,.27),(2.35,13.2,.33),(3.75,8.0,.36)):          # drips: angle from top, run length, half-width
        d=np.angle(np.exp(1j*(A+a0))); g=1/(1+np.exp((np.abs(d)-wd*.62)/(wd*.13))); g=g/g.max(); send=np.maximum(send,10.4+Ld*g**.55*(1-.25*(d/wd)**2*(g>.5)))
    send=np.convolve(np.concatenate([send[-3:],send,send[:3]]),np.array([1,3,5,6,5,3,1])/24.,'valid'); vv=1-(1-np.linspace(0,1,nv))**1.25
    q_=np.linspace(0,1,nv)[:,None]; Sg=np.where(q_<.5,10*q_/.5,10+(send[None,:]-10)*(1-(1-np.clip((q_-.5)/.5,0,1))**1.35)); Rg=np.interp(Sg,fine,pr_); Xg=np.interp(Sg,fine,px); NX,NR=np.interp(Sg,fine,nx),np.interp(Sg,fine,nr); l=np.hypot(NX,NR); NX/=l; NR/=l
    Re=np.interp(send,fine,pr_); Dm=np.full_like(Sg,1e9)                                     # true distance to the wax edge, along the surface
    for j in range(seg): da=np.angle(np.exp(1j*(A-A[j])))[None,:]; Dm=np.minimum(Dm,np.hypot(da*np.maximum(Rg,Re[j]*.6)*1.0,Sg-send[j])) if True else Dm
    Dm=np.where(Sg<9.2,np.maximum(Dm,1.5),Dm); e_=np.clip(Dm/.95,0,1); tk=.68*np.sqrt(np.clip(1-(1-e_)**2,0,1)); tip=np.clip(1-(send[None,:]-Sg)/3.4,0,1)*np.clip((send[None,:]-15)/4,0,1); tk*=1+.75*np.sin(pi*np.clip(tip,0,1)*.62)*(tip>0)
    tk[-1]=-.06; V=[]
    for i in range(nv):
        R_=Rg[i]+NR[i]*tk[i]; X_=Xg[i]+NX[i]*tk[i]; ro=np.sqrt(np.clip(R_,0,None)**2)
        if i<nv: X_=X_-np.where(Sg[i]<9.4,.40/(1+np.exp((ro-6.0)/.16))-.32*np.exp(-((ro-6.95)/.6)**2)-.13*np.exp(-((ro-4.9)/.13)**2),0)   # the captain's seal pressed in the end
        for k in range(seg): V.append((X_[k]*U,-R_[k]*U*math.sin(A[k]),14*U+R_[k]*U*math.cos(A[k])))
    F,L=grid_faces(seg,nv,True); w=mesh('wax',V,F,np.stack([L[:,0]/seg,L[:,1]/nv],-1),M_wax); bm=bmesh.new(); bm.from_mesh(w.data); bmesh.ops.remove_doubles(bm,verts=[v for v in bm.verts if math.hypot(v.co.y,v.co.z-14*U)<.05*U],dist=.2*U); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(w.data); bm.free()
    # device on the seal: a small raised six-pointed star, set just proud of the field
    st=[]; 
    for k in range(12): q=2*pi*k/12; rr=(2.9 if k%2==0 else 1.15); st.append((150.95,rr*math.sin(q),14+rr*math.cos(q)))
    st=[(150.5,a_,b_) for _,a_,b_ in st]+[(151.24,a_*.93,14+(b_-14)*.93) for _,a_,b_ in st]; n12=12; stm=mesh('st',[(a_*U,b_*U,c_*U) for a_,b_,c_ in st]+[(151.55*U,0,14*U)],[(k,(k+1)%12,(k+1)%12+12,k+12) for k in range(12)]+[(k+12,(k+1)%12+12,24) for k in range(12)],None,M_wax,False); bm=bmesh.new(); bm.from_mesh(stm.data); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(stm.data); bm.free()
    e=max(w.data.polygons,key=lambda p:p.center.x)
    if e.normal.x<0: w.data.flip_normals()
    w=join('wax',[w,stm]); ul=w.data.uv_layers[0].data             # real-size mapping: 20 mm per repeat
    for p in w.data.polygons:
        cs=[w.data.vertices[w.data.loops[li].vertex_index].co for li in p.loop_indices]
        if abs(p.normal.x)>.7: q=[(c_.y/.02,c_.z/.02) for c_ in cs]
        else: aa=[math.atan2(c_.y,c_.z-14*U)/(2*pi)*4 for c_ in cs]; q=[((a_+4 if a_<max(aa)-2 else a_),c_.x/.02) for a_,c_ in zip(aa,cs)]
        for li,u_ in zip(p.loop_indices,q): ul[li].uv=u_
    return join('cork',[c,w])
cork_o=cork()
def neckcord():
    RN=12.4; rc=1.02; ob=[]; B=8; n=690; f=np.linspace(0,2*pi*3,n,endpoint=False); q=B/3*f
    base=lambda off,ph=0:(lambda x,dx:(x+off*np.sign(1)*np.ones_like(x)))(None,None)
    x0=115.4; Aw=4.0
    for off in (-1.03,1.03):
        x=x0+Aw*np.sin(q); dx=Aw*np.cos(q)*B/3; dt=RN+1.5; l=np.hypot(dx,dt); ox=off*dt/l; ot=-off*dx/l/(RN+1.5)      # parallel offset inside the surface -> doubled lead
        th=f+ot; r=RN+rc*1.02+rc*.98+rc*.95*np.sin(2*q+pi*.0)
        pts=np.stack([(x+ox)*U,-r*U*np.sin(th),14*U+r*U*np.cos(th)],-1); up=(0,0,1); o=tube('tk',pts,rc*U,8,M_cord,True,.0085,up); ob.append(o)
    # whipping between the knot and the shoulder: 6 tight turns with a tucked end
    t=np.linspace(0,2*pi*6.2,460); x=101.6+t/(2*pi)*1.62; r=RN+.80+.03*np.sin(t*3.1); r=np.where(t<.7,RN+.25+.55*t/.7,r); pts=np.stack([x*U,-r*U*np.sin(t+2),14*U+r*U*np.cos(t+2)],-1); ob.append(tube('wh',pts,.80*U,8,M_cord,False,.0066))
    parts=[(len(o_.data.polygons)) for o_ in ob]; j=join('neckcord',ob); j['parts']=parts; return j
cord_o=neckcord()
# ------------------------------------------------------------------ lamp
def sweep_rect(name,pts,wid,thk,mat,z=0):
    P_=np.array(pts,float); T=np.gradient(P_,axis=0); T/=np.linalg.norm(T,axis=1)[:,None]; N=np.stack([-T[:,1],T[:,0]],-1); n=len(P_); wid=np.broadcast_to(wid,(n,)); thk=np.broadcast_to(thk,(n,)); cs=[(1,-.6),(1,.6),(.72,1),(-.72,1),(-1,.6),(-1,-.6),(-.72,-1),(.72,-1)]; V=[]
    for i in range(n): V+=[(P_[i,0]+N[i,0]*wid[i]/2*a,P_[i,1]+N[i,1]*wid[i]/2*a,z+thk[i]/2*b) for a,b in cs]
    F,L=grid_faces(8,n,True); s=np.concatenate([[0],np.cumsum(np.linalg.norm(np.diff(P_,axis=0),axis=1))]); uv=np.stack([s[L[:,1].astype(int)]/.09,L[:,0]*.021],-1).tolist(); F=[f[::-1] for f in F]; uv=np.array(uv).reshape(-1,4,2)[:,::-1].reshape(-1,2).tolist(); F+=[tuple(range(8)),tuple((n-1)*8+k for k in range(7,-1,-1))]; uv+=[(.5,.5)]*16
    o=mesh(name,V,F,uv,mat); bm=bmesh.new(); bm.from_mesh(o.data); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(o.data); bm.free(); smooth_angle(o,30); return o
LX,LY=330*U,190*U; LZ=130*U
def lamp():
    ob=[]; z0=DT; pr=[(0,0),(.0560,0),(.0575,.0012),(.0578,.0032),(.0566,.0046),(.0552,.0050),(.0548,.0062),(.0520,.0082),(.0465,.0100),(.0400,.0124),(.0330,.0160),(.0268,.0204),(.0225,.0250),(.0210,.0272),(.0222,.0282),(.0236,.0298),(.0236,.0316),(.0220,.0332),(.0168,.0342),(.0140,.0366),(.0132,.0400),(.0140,.0432),(.0172,.0452),(.0190,.0462),(.0190,.0476),(.0176,.0484),(.0230,.0498),(.0330,.0530),(.0420,.0584),(.0478,.0654),(.0500,.0730),(.0500,.0780),(.0506,.0786),(.0506,.0800),(.0498,.0808),(.0480,.0870),(.0432,.0940),(.0360,.0990),(.0280,.1020),(.0220,.1034),(.0205,.1044),(.0212,.1056),(.0226,.1062),(.0226,.1100),(.0216,.1112),(.0184,.1120),(.0176,.1140),(.0176,.1230),(.0186,.1244),(.0210,.1256),(.0246,.1290),(.0256,.1330),(.0252,.1370),(.0268,.1380),(.0276,.1392),(.0276,.1404),(.0262,.1412),(.0200,.1418),(.0150,.1440),(.0110,.1500),(.0092,.1560),(.0080,.1590),(.0050,.1592),(0,.1592)]
    ob.append(lathe('b',pr,64,M_brass,.09))
    # gallery: pierced ring of spring prongs holding the chimney
    for k in range(18):
        a=k/18*2*pi; o=sweep_rect('pr',[(.0266,.1396),(.0259,.1416),(.0253,.1438),(.0250,.1462),(.0252,.1484),(.0258,.1505),(.0268,.1522),(.0274,.1528)],.0007,[.0046,.0045,.0043,.0041,.0040,.0038,.0033,.0022],M_brass); o.data.transform(Matrix.Rotation(pi/2,4,'X')); o.data.transform(Matrix.Rotation(a,4,'Z')); ob.append(o)
    ob.append(lathe('kn',[(0,.004),(.0058,.0038),(.0068,.0030),(.0070,0),(.0068,-.003),(.0058,-.0038),(0,-.004)][::-1],104,M_brass,.05,axis='Y',loc=(0,-.0390,.1310),knurl=(.0060,.022))); ob.append(tube('sh',[(0,-.020,.1310),(0,-.037,.1310)],.0011,10,M_brass))
    ob.append(lathe('fill',[(0,.0),(.0076,0),(.0082,.0008),(.0082,.0052),(.0070,.0064),(.0030,.0070),(.0024,.0088),(.0030,.0102),(.0022,.0116),(0,.0120)],36,M_brass,.05,loc=(.0290,.0060,.0985)))
    t=np.linspace(-1.9,1.9,40); hp=np.stack([-.0500-.0165*np.cos(t)-.006,0*t,.0760+.0190*np.sin(t)],-1); hp[0]=(-.0480,0,.0585); hp[-1]=(-.0475,0,.0925); ob.append(tube('h',hp,.0027+.0010*np.cos(t/1.9*pi/2),12,M_brass,ulen=.09))
    ob.append(box('wick',(.0125,.0022,.0040),(0,0,.1603),M_wick,.0004,2))
    b=join('lamp_body',ob); place(b,(LX,LY,z0),(0,0,math.radians(-28)))
    g=[(.0240,.1425),(.0242,.1500),(.0262,.1580),(.0312,.1700),(.0338,.1810),(.0336,.1920),(.0300,.2060),(.0252,.2200),(.0222,.2360),(.0208,.2560),(.0202,.2900),(.0202,.3200),(.0206,.3320),(.0214,.3370)]
    gi=[(r-.0013,z) for r,z in g][::-1]; gl=lathe('lamp_chimney',g+[(.0210,.3376)]+gi,56,M_glass,.1); place(gl,(LX,LY,z0))
    fz=LZ-z0; fl=[(0,-.0165),(.0030,-.0160),(.0056,-.0130),(.0066,-.0085),(.0062,-.0030),(.0048,.0040),(.0030,.0110),(.0014,.0170),(.0004,.0208),(0,.0215)]; f=lathe('lamp_flame',fl,20,M_flame,.1,fine=False); place(f,(LX,LY,LZ),(0,0,0),(1.15,.62,1)); return b,gl,f
lamp_b,lamp_g,lamp_f=lamp()
# ------------------------------------------------------------------ books
def book(k,w,h,t,name):
    x0,y0=(k%2)*1024,(k//2)*700; T=lambda px,py:((x0+px)/2048,1-(y0+py)/2048); bt=.0026; ov=.0032; ob=[]; 
    def board(z,front):
        n=5; o=box('bd',(w,h,bt),(0,0,0),M_books,.0009,3); o.data.transform(Matrix.Translation((w/2+.0045,h/2,z+bt/2))); d=o.data.uv_layers[0].data
        for p in o.data.polygons:
            for li in p.loop_indices: c=o.data.vertices[o.data.loops[li].vertex_index].co; f=min(1,max(0,(c.x-.0045)/w)); px=572+4+f*444 if front else 452-4-f*444; d[li].uv=T(572+4+f*444,4+(1-min(1,max(0,c.y/h)))*692)      # both covers share one print
        return o
    ob+=[board(0,False),board(t-bt,True)]
    # text block with hollow fore-edge and rounded back
    zz=np.linspace(0,1,15); th=t-2*bt; fore=[(w+.0045-ov-.0040*math.sin(q*pi),bt+q*th) for q in zz]; backp=[(.0045-.0052*math.sin(q*pi),bt+q*th) for q in zz[::-1]]; pts=fore+backp; o=extrude_poly('pg',pts,h-2*ov,M_books,'XZ'); o.data.transform(Matrix.Translation((0,h/2,0))); d=o.data.uv_layers[0].data
    rnd=rng.uniform(0,.25)
    for p in o.data.polygons:
        for li in p.loop_indices: c=o.data.vertices[o.data.loops[li].vertex_index].co; uu=(c.y if abs(p.normal.y)<.5 else c.x); d[li].uv=(rnd+uu/.34*.6,.02+(c.z-bt)/.045*.285*min(1,.045/th))
    ob.append(o)
    # spine: rounded, with five raised bands and a joint groove
    na=15; V=[]; bands=[1-v/700 for v in (60,185,330,475,615)]; ys=sorted(set([0,.004,.008,.015,.5,.985,.992,.996,1]+[round(b+k*.0021*1.5/h/5,6) for b in bands for k in range(-6,7)]+list(np.linspace(.03,.97,24).round(4)))); ny=len(ys)-1
    for j in range(ny+1):
        y=ys[j]; bump=sum(math.exp(-((y-b)*h/.0021)**4) for b in bands)*.0017; cap=.0012*(math.exp(-(y*h/.0022)**2)+math.exp(-((1-y)*h/.0022)**2))
        for i in range(na): a=i/(na-1); ang=a*pi; e=math.sin(ang); V.append((.0052-.0110*e**.8-bump*min(1,e*2.2)-cap*e,y*h,.0003+a*(t-.0006)))
    F,L=grid_faces(na,ny+1); F=[f[::-1] for f in F]; n0=len(V); UV=[]
    for f in F:                                                   # the spine is printed at twice the covers' density, cut in half: head at x 0-240, tail at x 252-492
        ty=sum(V[i][1] for i in f)/4/h>.5
        for i in f: r=(4+(1-ys[i//na])*692)*1.96; UV.append(T((0 if ty else 252)+(6+(i%na)/(na-1)*108)*2,r if ty else r-672))
    V2=[(v[0]+.0016,v[1],v[2]) for v in V]; F2=[tuple(i+n0 for i in f[::-1]) for f in F]
    rim=[i for i in range(na)]+[j*na+na-1 for j in range(1,ny+1)]+[ny*na+i for i in range(na-2,-1,-1)]+[j*na for j in range(ny-1,0,-1)]; F3=[(rim[i],rim[(i+1)%len(rim)],rim[(i+1)%len(rim)]+n0,rim[i]+n0) for i in range(len(rim))]
    UV2=[u for f in range(len(F)) for u in UV[f*4:f*4+4][::-1]]; UV3=[T(20,200)]*(4*len(F3)); s=mesh('sp',V+V2,F+F2+F3,np.array(UV+UV2+UV3),M_books); bm=bmesh.new(); bm.from_mesh(s.data); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(s.data); bm.free(); smooth_angle(s,50); ob.append(s)
    o=join(name,ob); return o
def stack(specs,cx,cy,z,name):
    ob=[]
    for k,w,h,t,dx,dy,rot in specs:
        b=book(k,w,h,t,'bk'); b.data.transform(Matrix.Translation((-w/2,-h/2,0))); place(b,(cx+dx,cy+dy,z),(0,0,pi/2+rot)); ob.append(b); z+=t+.0002
    return join(name,ob),z
books_o,_=stack([(2,.165,.248,.046,0,0,.10),(0,.150,.232,.038,.004,-.004,-.05),(1,.128,.205,.031,-.010,.000,.20)],-.365,.425,DT,'books')
book2,bz=stack([(3,.140,.215,.027,0,0,-.62)],.545,-.12,DT+.00042,'logbook')          # lies on the edge of the letter
# ------------------------------------------------------------------ inkwell + pen, letters
def inkwell(x,y):
    pr=[(0,0),(.0360,0),(.0375,.0010),(.0378,.0030),(.0366,.0046),(.0345,.0052),(.0320,.0070),(.0290,.0110),(.0268,.0170),(.0258,.0240),(.0260,.0275),(.0272,.0290),(.0274,.0308),(.0262,.0318),(.0225,.0322),(.0150,.0324),(.0146,.0318),(.0144,.0200),(0,.0198)]
    b=lathe('iw',pr,56,M_brass,.09); i=lathe('ik',[(0,.0245),(.0143,.0245),(.0145,.0249)][::-1],40,M_ink,.09); lid=lathe('ld',[(0,.0),(.0165,0),(.0172,.0008),(.0170,.0022),(.0140,.0040),(.0080,.0058),(.0040,.0064),(.0030,.0080),(.0040,.0096),(.0030,.0110),(0,.0114)],40,M_brass,.09); lid.data.transform(Matrix.Rotation(math.radians(108),4,'Y')); lid.data.transform(Matrix.Translation((.0215,0,.0525))); hg=tube('hg',[(.0175,-.0042,.0335),(.0175,.0042,.0335)],.0021,12,M_brass)
    o=join('inkwell',[b,i,lid,hg]); place(o,(x,y,DT),(0,0,.5)); return o
ink_o=inkwell(-.186,.365)
def pen(p0,p1):
    n=30; t=np.linspace(0,1,n); p0,p1=np.array(p0,float),np.array(p1,float); L=np.linalg.norm(p1-p0); pts=p0+(p1-p0)*t[:,None]; rad=np.interp(t,[0,.05,.35,.8,1],[.0032,.0036,.0034,.0020,.0008]); a=tube('ph',pts,rad,12,M_ebony,ulen=.1); d=(p0-p1)/L
    fe=tube('fe',[p0-d*.002,p0+d*.012],[.0037,.0036],14,M_brass,ulen=.09); q=np.array([p0+d*s for s in (.010,.018,.026,.034,.040)]); nb=tube('nb',q,[.0032,.0031,.0026,.0013,.0002],10,M_steel,flat=.55); return join('pen',[a,fe,nb])
def sheet(name,w,h,uvr,fn,mat,nx=48,ny=60,thick=.00016):
    X,Y=np.meshgrid(np.linspace(-w/2,w/2,nx+1),np.linspace(-h/2,h/2,ny+1)); Z=fn(X,Y); V=np.stack([X,Y,Z],-1).reshape(-1,3); F,L=grid_faces(nx+1,ny+1); u0,v0,u1,v1=uvr; uv=np.stack([u0+(u1-u0)*L[:,0]/nx,v0+(v1-v0)*L[:,1]/ny],-1); o=mesh(name,V,F,uv,mat); s=o.modifiers.new('s','SOLIDIFY'); s.thickness=thick; s.offset=-1; apply_mods(o); return o
def letters():
    fz=lambda X,Y:.0004+.0060*np.exp(-np.abs(Y-.035)/.014)*(1+.3*np.sin(X*40))+.0045*np.exp(-np.abs(Y+.035)/.016)+.012*np.clip((np.abs(Y)-.055)/.05,0,1)**2+.0015*np.sin(X*30+Y*20)**2
    a=sheet('l1',.185,.215,(0,.327,1,1),fz,M_let,32,44); place(a,(.408,-.078,DT),(0,0,-.30))
    for v in a.data.vertices:                                          # pressed flat where the logbook lies on it
        dx,dy=v.co.x-.545,v.co.y+.12; t_=pi/2-.62; lx,ly=dx*math.cos(t_)+dy*math.sin(t_),-dx*math.sin(t_)+dy*math.cos(t_); q=min(1,max(0,max(abs(lx)-.0765,abs(ly)-.1095)/.030)); q=q*q*(3-2*q); v.co.z=v.co.z*q+(1-q)*(DT+(.00034 if v.index<33*45 else .00014))
    fz2=lambda X,Y:.0030+.0010*np.sin(X*31+1)*np.cos(Y*37)
    b=sheet('l2',.150,.092,(0,0,1,.31),lambda X,Y:.0026+.0012*np.exp(-np.abs(np.abs(Y)-.030)/.01)-.0012*np.clip((np.abs(X)-.06)/.015,0,1)+.0004*np.sin(X*31+1),M_let,28,22,.00022); place(b,(.268,.066,DT),(0,0,.33)); lv=[]
    for q_ in (1,2,3): c_=sheet('l3',.150-.0011*q_,.092-.0009*q_,(.02,.02,.98,.30),lambda X,Y,q_=q_:(.0026+.0012*np.exp(-np.abs(np.abs(Y)-.030)/.01)-.0012*np.clip((np.abs(X)-.06)/.015,0,1)+.0004*np.sin(X*31+1))*(1-q_*.235)+.00012*np.sin(X*(40+9*q_)+Y*35+q_),M_let,14,10,.00022); place(c_,(.268+.0004*q_*(-1)**q_,.066+.0003*q_,DT),(0,0,.33+.004*(-1)**q_)); lv.append(c_)
    wr=[(0,.0008),(.0062,.0008),(.0070,.0011),(.0078,.0020),(.0092,.0021),(.0104,.0014),(.0110,.0)]; s=lathe('seal',wr[::-1],64,M_wax,.02); 
    for v in s.data.vertices: a_=math.atan2(v.co.y,v.co.x); k=1+.07*math.sin(3*a_+1)+.05*math.sin(5*a_); v.co.x*=k; v.co.y*=k
    place(s,(.268+.040,.066+.004,DT+.0040),(0,0,0)); boxuv(s,(.02,.02)); return join('letters',[a,b,s]+lv)
let_o=letters()
def laid(p0,p1,r0,r1,o):
    """height of both ends of a straight stick laid on object o (and the desk): it rests on the two points either side of its middle"""
    from mathutils.bvhtree import BVHTree
    T=BVHTree.FromPolygons([v.co for v in o.data.vertices],[p.vertices for p in o.data.polygons]); s=np.linspace(0,1,120); h=[]
    for t in s:
        c=np.array(p0)+(np.array(p1)-np.array(p0))*t; q=T.ray_cast(Vector((c[0],c[1],DT+.05)),Vector((0,0,-1)),.06); h.append(max(DT,q[0].z if q[0] else DT)+r0+(r1-r0)*t)
    h=np.array(h); best=max(((h[i]*(s[j]-.5)+h[j]*(.5-s[i]))/(s[j]-s[i]),i,j) for i in range(0,60) for j in range(60,120)); _,i,j=best; k=(h[j]-h[i])/(s[j]-s[i]); return h[i]-k*s[i]+.00004,h[i]+k*(1-s[i])+.00004
pz=laid((.330,-.005),(.375,-.165),.0037,.0024,let_o); print('pen ends above desk mm',[(z-DT)*1e3 for z in pz]); pen_o=pen((.330,-.005,pz[0]),(.375,-.165,pz[1]))
# ------------------------------------------------------------------ dividers, parallel rule, spyglass, magnifier
def dividers(x,y,rot,z):
    """one-handed navigator's dividers: bowed, crossing brass arms with steel points"""
    ob=[]
    for s in (1,-1):
        t=np.linspace(0,1,90); ctrl=np.array([(0,.074),(s*.006,.0745),(s*.0215,.069),(s*.0265,.048),(s*.0190,.026),(0,.0095),(-s*.0060,-.004),(-s*.0125,-.030),(-s*.0165,-.052)]); from_=np.linspace(0,1,len(ctrl)); 
        def cr(tt):
            k=np.clip((tt*(len(ctrl)-1)).astype(int),0,len(ctrl)-2); f=(tt*(len(ctrl)-1)-k)[:,None]; g=lambda i:ctrl[np.clip(i,0,len(ctrl)-1)]; p0,p1,p2,p3=g(k-1),g(k),g(k+1),g(k+2); return .5*((2*p1)+(-p0+p2)*f+(2*p0-5*p1+4*p2-p3)*f*f+(-p0+3*p1-3*p2+p3)*f**3)
        p=cr(t); zz=s*.00135; wid=np.interp(t,[0,.06,.2,.6,1],[.0080,.0044,.0045,.0043,.0048]); ob.append(sweep_rect('arm',p,wid,.0023,M_brass,zz)); d=(ctrl[-1]-ctrl[-2]); d/=np.linalg.norm(d); e=ctrl[-1]
        ob.append(sweep_rect('col',[e-d*.004,e-d*.001,e+d*.002,e+d*.004],[.0062,.0072,.0072,.0058],.0036,M_brass,zz)); q=np.array([e+d*u for u in np.linspace(.002,.040,10)]); pts=np.concatenate([q,np.linspace(zz,-.0033,10)[:,None]],-1); ob.append(tube('pt',pts,np.linspace(.0019,.00018,10),10,M_steel))
    for h in (1,): ob.append(lathe('hinge',[(0,-.0034),(.0058,-.0034),(.0064,-.0028),(.0064,.0028),(.0058,.0034),(.0030,.0036),(.0026,.0044),(0,.0046)],32,M_brass,.05,loc=(0,.074,0)))
    o=join('dividers',ob); place(o,(x,y,z),(0,0,rot)); return o
div_o=dividers(-.128,-.078,math.radians(72),CZ(-.10,-.085)+.0034)
def rule(x,y,rot,z):
    ob=[]; L=.300; w=.0225; gap=.0062; sh=.030
    for s in (1,-1):
        b=box('bar',(L,w,.0036),(s*sh/2*-1*0+s*.007,s*(w+gap)/2,.0018),M_ebony,.0005,2,tile=(.1,.1)); ob.append(b)
        for q in (-1,1): ob.append(lathe('kn',[(0,.0),(.0026,0),(.0026,.0010),(.0020,.0016),(.0018,.0034),(.0034,.0046),(.0036,.0058),(.0026,.0068),(0,.0071)],40,M_brass,.05,loc=(s*.007+q*.125*0+ (.0 if q<0 else 1e6),s*(w+gap)/2,.0036))) if q<0 else None
    for cx in (-.098,.098):
        a=np.array((cx+.0135,(w+gap)/2+.001)); b=np.array((cx-.0135,-(w+gap)/2-.001)); d=(b-a)/np.linalg.norm(b-a); ob.append(sweep_rect('lk',[a-d*.005,a-d*.003,a,a+d*.006,b-d*.006,b,b+d*.003,b+d*.005],[.0030,.0068,.0088,.0056,.0056,.0088,.0068,.0030],.0011,M_brass,.0042))
        for c in (a,b): ob.append(lathe('rv',[(.0024,.0),(.0024,.0004),(.0017,.0010),(0,.0012)],18,M_brass,.05,loc=(c[0],c[1],.0047)))
    o=join('parallel_rule',ob); place(o,(x,y,z),(0,0,rot)); return o
rule_o=rule(-.318,.200,math.radians(-14),CZ(-.318,.200)+.00005)
def spyglass(x,y,rot):
    leather=material('spyglass_leather','spyleather'); ob=[]
    A=[(0,0),(.0215,0),(.0230,.0010),(.0236,.0030),(.0232,.0060),(.0222,.0070),(.0222,.0160),(.0228,.0166),(.0228,.0180),(.0216,.0186)]; Bp=[(.0212,.0186),(.0212,.1500)]; Cc=[(.0214,.1500),(.0224,.1506),(.0224,.1540),(.0206,.1556),(.0178,.1562),(.0178,.2320),(.0190,.2326),(.0190,.2360),(.0172,.2374),(.0146,.2380),(.0146,.3020),(.0158,.3026),(.0160,.3080),(.0176,.3110),(.0188,.3180),(.0184,.3200),(.0060,.3206),(.0050,.3190),(0,.3190)]
    ob=[lathe('a',A,64,M_brass,.09),lathe('b',Bp,64,leather,.045),lathe('c',Cc,64,M_brass,.09)]; o=join('spyglass',ob); o.data.transform(Matrix.Rotation(pi/2,4,'X')); place(o,(x,y,DT+.0236),(math.radians(-.6),0,rot)); o.data.transform(Matrix.Translation((0,0,DT+.00003-bounds(o)[0][2]))); return o
spy_o=spyglass(-.60,-.20,math.radians(158))
def magnifier(x,y,rot):
    ring=[(.0385,.0),(.0385,-.0040),(.0400,-.0046),(.0428,-.0046),(.0440,-.0036),(.0440,.0036),(.0428,.0046),(.0400,.0046),(.0385,.0040),(.0385,.0)]; r=lathe('r',ring,72,M_brass,.09); ln=lathe('l',[(0,-.0030),(.020,-.0024),(.0386,-.0006),(.0386,.0006),(.020,.0024),(0,.0030)],64,M_lens,.1,fine=False)
    h=lathe('h',[(0,0),(.0040,0),(.0040,.0080),(.0062,.0090),(.0066,.0110),(.0062,.0130),(.0046,.0140)],28,M_brass,.09,axis='X',loc=(.0430,0,0)); g=lathe('g',[(.0048,.0),(.0060,.0030),(.0066,.0120),(.0072,.0280),(.0086,.0460),(.0092,.0620),(.0084,.0760),(.0060,.0840),(.0066,.0860),(.0060,.0900),(0,.0915)],28,M_ebony,.1,axis='X',loc=(.0565,0,0)); o=join('magnifier',[r,ln,h,g]); place(o,(x,y,DT),(0,math.radians(1.7),rot)); return o
mag_o=magnifier(.470,.165,math.radians(38)); 
bpy.context.view_layer.update(); a,b=bounds(mag_o); mag_o.data.transform(Matrix.Translation((0,0,DT-a[2]+.00003)))
# ------------------------------------------------------------------ Poly Haven props
cmp_o=import_ph('seadogs_compass','compass'); place(cmp_o,(.220,.185,DT+.00002),(0,0,math.radians(-24)))
wat=import_ph('vintage_pocket_watch','pocket_watch',lambda o:True); place(wat,(0,0,0),(-pi/2,0,0)); a,b=bounds(wat); place(wat,(0,0,-a[2]),(0,0,math.radians(-52))); place(wat,(-.168,.108,CZ(-.168,.108)+.00004))
def chain(pts,z):
    n=len(pts); P_=np.array(pts); d=np.concatenate([[0],np.cumsum(np.linalg.norm(np.diff(P_,axis=0),axis=1))]); st=.0043; ob=[]; V=[];F=[]; k=0
    for s in np.arange(0,d[-1],st):
        c=np.array([np.interp(s,d,P_[:,0]),np.interp(s,d,P_[:,1])]); e=np.array([np.interp(s+.001,d,P_[:,0]),np.interp(s+.001,d,P_[:,1])]); a=math.atan2(*(e-c)[::-1]); tilt=.62 if k%2 else -.62; m=Matrix.LocRotScale(Vector((c[0],c[1],CZ(*c)+.0021 if onchart(*c) else DT+.0021)),Euler((tilt,0,a)),None); nn=16; off=len(V)
        for i in range(nn):
            t=i/nn*2*pi; ce=Vector((.0030*math.cos(t),.0019*math.sin(t),0)); no=Vector((math.cos(t)*.0019,math.sin(t)*.0030,0)).normalized()
            for j in range(6): b=j/6*2*pi; V.append(m@(ce+no*.00062*math.cos(b)+Vector((0,0,.00062*math.sin(b)))))
        for i in range(nn):
            for j in range(6): F.append((off+i*6+j,off+((i+1)%nn)*6+j,off+((i+1)%nn)*6+(j+1)%6,off+i*6+(j+1)%6))
        k+=1
    return mesh('watch_chain',V,F,np.random.default_rng(1).uniform(.3,.5,(len(V),2)),M_brass)
ca=math.radians(-52); tip=np.array((-.168,.108))+.049*np.array((-math.sin(ca),math.cos(ca))); t=np.linspace(0,1,60)[:,None]; bz4=lambda a,b,c,d:(1-t)**3*a+3*(1-t)**2*t*b+3*(1-t)*t*t*c+t**3*d
ch_o=chain(bz4(tip,tip+np.array((.036,.030)),tip+np.array((.092,.034)),tip+np.array((.070,-.034))),0); wat=join('pocket_watch',[wat,ch_o])
sp=import_ph('round_spectacles','spectacles'); a,b=bounds(sp); place(sp,(0,0,-a[2]+bz-.00015),(0,0,0)); place(sp,(.545,-.19,0),(0,0,math.radians(-24)))
for m in bpy.data.materials: print('MAT',m.name,m.users)
tot=0
for o in S.objects:
    if o.type=='MESH': n=sum(len(p.vertices)-2 for p in o.data.polygons); tot+=n; a,b=bounds(o); print('OBJ',o.name,n,np.round(a*900,1),np.round(b*900,1))
# ------------------------------------------------------------------ closed parts must face outwards (bakes black / culled at run time otherwise)
def orient(o,extra=lambda c,opn:False):
    bm=bmesh.new(); bm.from_mesh(o.data); fi=bm.faces.layers.int.new('fi')
    for f in bm.faces: f[fi]=f.index
    bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=1e-7); seen=set(); flip=[]
    for v in bm.verts:
        if v in seen: continue
        st=[v]; seen.add(v); fs=set()
        while st:
            a=st.pop(); fs.update(a.link_faces)
            for e in a.link_edges:
                b=e.other_vert(a)
                if b not in seen: seen.add(b); st.append(b)
        if not fs: continue
        c=sum((f.calc_center_median() for f in fs),start=Vector())/len(fs); vol=sum((f.calc_center_median()-c).dot(f.normal)*f.calc_area() for f in fs); opn=sum(len(e.link_faces)==1 for f in fs for e in f.edges)
        if vol<0 and (opn==0 or extra(c,opn)): flip+=[f[fi] for f in fs]
    bm.free()
    if flip:
        bm=bmesh.new(); bm.from_mesh(o.data); bm.faces.ensure_lookup_table(); bmesh.ops.reverse_faces(bm,faces=[bm.faces[k] for k in flip]); bm.to_mesh(o.data); bm.free(); o.data.update(); print('flipped',o.name,len(flip))
for o in list(bpy.data.objects):
    if o.type=='MESH': orient(o,lambda c,opn,o=o:o.name=='inkwell')
for o in S.objects:                                             # brass map is 45 mm wide, the builders lay out 90 mm
    if o.type!='MESH': continue
    ix=[i for i,m in enumerate(o.data.materials) if m==M_brass]; ul=o.data.uv_layers[0].data
    for p in o.data.polygons:
        if p.material_index in ix:
            for li in p.loop_indices: ul[li].uv=(ul[li].uv[0]*2,ul[li].uv[1]*2)
print('tris',tot); bpy.ops.wm.save_as_mainfile(filepath=CACHE+'near.blend',compress=False)
