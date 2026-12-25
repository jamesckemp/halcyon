"""Render set-up shared by previews, panoramas and bakes."""
from rlib import *
SUN_DIR=Vector((-.62,.60,.50)).normalized()        # towards the sun, Blender axes  (glTF -0.62, 0.50, -0.60)
def cycles(spp=128,w=1280,h=720,denoise=True,clampi=8.,bounces=8,persistent=False):
    s=bpy.context.scene; s.render.engine='CYCLES'; pr=bpy.context.preferences.addons['cycles'].preferences; pr.compute_device_type='METAL'; pr.get_devices()
    for d in pr.devices: d.use=(d.type=='METAL')
    c=s.cycles; c.device='GPU'; c.samples=spp; c.use_adaptive_sampling=False; c.use_denoising=denoise; c.denoiser='OPENIMAGEDENOISE'; c.denoising_input_passes='RGB_ALBEDO_NORMAL'; c.denoising_prefilter='ACCURATE'; 
    try: c.denoising_use_gpu=True
    except Exception: pass
    c.max_bounces=bounces; c.diffuse_bounces=min(6,bounces); c.glossy_bounces=6; c.transmission_bounces=max(12,bounces); c.transparent_max_bounces=24; c.sample_clamp_indirect=clampi; c.sample_clamp_direct=0; c.blur_glossy=.6; c.caustics_reflective=False; c.caustics_refractive=False; c.use_light_tree=True; c.seed=3
    s.render.resolution_x=w; s.render.resolution_y=h; s.render.resolution_percentage=100; s.view_settings.view_transform='Raw'; s.render.film_transparent=False; s.render.use_persistent_data=persistent
    s.render.image_settings.file_format='OPEN_EXR'; s.render.image_settings.color_depth='32'; s.render.image_settings.color_mode='RGB'; s.render.image_settings.exr_codec='ZIP'
def camera(pos=(30,55,330),tgt=(0,8,0),fov=28.,name='cam'):
    c=bpy.data.cameras.new(name); o=bpy.data.objects.new(name,c); bpy.context.scene.collection.objects.link(o); p,t=P(*pos),P(*tgt); o.location=p; o.rotation_euler=(t-p).to_track_quat('-Z','Y').to_euler(); s=bpy.context.scene; c.sensor_fit='VERTICAL'; c.sensor_height=24; c.lens=12/math.tan(math.radians(fov)/2); c.clip_start=.01; c.clip_end=200; s.camera=o; return o
def rin(x):
    sm=lambda t:(lambda t:t*t*t*(t*(t*6-15)+10))(min(1,max(0,t)))
    if x<-59: a=(-59-x)/9; return 0 if a>=1 else 27+9*math.sqrt(1-a*a)
    return 36+(9.5-36)*sm((x-58)/40)
def rout(x):
    sm=lambda t:(lambda t:t*t*t*(t*(t*6-15)+10))(min(1,max(0,t)))
    if x<-73+10.8: a=(-73+10.8-x)/10.8; return 0 if a>=1 else 27+10.8*math.sqrt(1-a*a)
    r=37.8+(12.4-37.8)*sm((x-58)/40); w=sm((x-126)/2.5)*(1-.18*sm((x-139)/3)); return r+(15.2-12.4)*w
def bottle(water=True,simple=False):
    """real glass bottle of the contract's profile (closed solid shell), optional still water with overlap-free interface"""
    ob=[]; seg=160
    def lx(name,prof,mat):
        V=[]; 
        for x,r in prof: V+=[(x*U,max(r,1e-3)*U*math.sin(a),14*U+max(r,1e-3)*U*math.cos(a)) for a in np.arange(seg)/seg*2*pi]
        F,_=grid_faces(seg,len(prof),True); o=mesh(name,V,F,None,mat); bm=bmesh.new(); bm.from_mesh(o.data); bmesh.ops.remove_doubles(bm,verts=bm.verts,dist=3e-6); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(o.data); bm.free(); smooth_angle(o,60); return o
    pi=math.pi; xo=list(-73+10.8*(1-np.cos(np.linspace(0,pi/2,24))))+list(np.linspace(-61,58,12))+list(np.linspace(59,98,40))+[110,125]+list(np.linspace(126,142,24)); xi=list(-68+9*(1-np.cos(np.linspace(0,pi/2,24))))+list(np.linspace(-58,58,12))+list(np.linspace(59,98,40))+[110,130,142]
    punt=lambda x0,H:[(x0+H*(1-(r/23)**2)**1.0,r) for r in np.linspace(0,23,14)]
    outer=punt(-73,9)+[(x,rout(x)) for x in xo]; inner=punt(-68,9)+[(x,rin(x)) for x in xi]
    g=bpy.data.materials.new('ref_glass'); g.use_nodes=True; nt=g.node_tree; out=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL')
    if simple:
        nt.nodes.clear(); out=nt.nodes.new('ShaderNodeOutputMaterial'); t=nt.nodes.new('ShaderNodeBsdfTransparent'); t.inputs[0].default_value=(.86,.87,.86,1); nt.links.new(t.outputs[0],out.inputs[0])     # two walls -> ~75 %
        return [lx('ref_bottle',outer,g)]
    gb=nt.nodes.new('ShaderNodeBsdfGlass'); gb.inputs['IOR'].default_value=1.52; gb.inputs['Roughness'].default_value=0; gb.inputs[0].default_value=(.985,.995,.985,1); tr=nt.nodes.new('ShaderNodeBsdfTransparent'); tr.inputs[0].default_value=(.93,.94,.93,1); lp=nt.nodes.new('ShaderNodeLightPath'); mx=nt.nodes.new('ShaderNodeMixShader'); mxm=nt.nodes.new('ShaderNodeMath'); mxm.operation='MAXIMUM'; nt.links.new(lp.outputs['Is Shadow Ray'],mxm.inputs[0]); nt.links.new(lp.outputs['Is Diffuse Ray'],mxm.inputs[1]); nt.links.new(mxm.outputs[0],mx.inputs[0]); nt.links.new(gb.outputs[0],mx.inputs[1]); nt.links.new(tr.outputs[0],mx.inputs[2]); nt.links.new(mx.outputs[0],out.inputs[0])
    ob.append(lx('ref_bottle',outer+inner[::-1],g))
    if water:
        w=bpy.data.materials.new('ref_water'); w.use_nodes=True; nt=w.node_tree; out=next(n for n in nt.nodes if n.type=='OUTPUT_MATERIAL'); gb=nt.nodes.new('ShaderNodeBsdfGlass'); gb.inputs['IOR'].default_value=1.333; gb.inputs['Roughness'].default_value=0; gb.inputs[0].default_value=(.55,.82,.84,1); tr=nt.nodes.new('ShaderNodeBsdfTransparent'); tr.inputs[0].default_value=(.75,.9,.9,1); lp=nt.nodes.new('ShaderNodeLightPath'); mx=nt.nodes.new('ShaderNodeMixShader'); nt.links.new(lp.outputs['Is Shadow Ray'],mx.inputs[0]); nt.links.new(gb.outputs[0],mx.inputs[1]); nt.links.new(tr.outputs[0],mx.inputs[2]); nt.links.new(mx.outputs[0],out.inputs[0])
        o=lx('ref_water',[(a,b-.05 if b>.05 else 0) for a,b in inner],w); bm=bmesh.new(); bm.from_mesh(o.data); r=bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],plane_co=(0,0,0),plane_no=(0,0,1),clear_outer=True); e=[x for x in r['geom_cut'] if isinstance(x,bmesh.types.BMEdge)]; bmesh.ops.holes_fill(bm,edges=e,sides=0); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); bm.to_mesh(o.data); bm.free(); smooth_angle(o,40); ob.append(o)
    return ob
def render(path): s=bpy.context.scene; s.render.filepath=path; bpy.ops.render.render(write_still=True)
