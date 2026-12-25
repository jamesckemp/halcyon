# Text outlines through Blender's font curves (needs bpy).  Returns flat triangulated glyph meshes.
import bpy, numpy as np
_fonts = {}
def text2d(s, font, size=1.0, spacing=1.0, res=3):
    cu = bpy.data.curves.new('t', 'FONT'); cu.body = s; cu.size = size; cu.align_x = 'CENTER'
    cu.fill_mode = 'FRONT'; cu.resolution_u = res; cu.space_character = spacing
    if font not in _fonts: _fonts[font] = bpy.data.fonts.load(font)
    cu.font = _fonts[font]
    ob = bpy.data.objects.new('t', cu); bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    n = len(me.vertices); V = np.zeros(n * 3); me.vertices.foreach_get('co', V); V = V.reshape(-1, 3)[:, :2]
    me.calc_loop_triangles()
    T = np.zeros(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get('vertices', T); T = T.reshape(-1, 3)
    a = V[T[:, 1]] - V[T[:, 0]]; b = V[T[:, 2]] - V[T[:, 0]]
    cw = (a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]) < 0
    T = np.where(cw[:, None], T[:, ::-1], T)
    bpy.data.objects.remove(ob); bpy.data.curves.remove(cu); bpy.data.meshes.remove(me)
    return V, T.astype(np.int64)

def relief(V2, T, depth):
    """extrude a flat triangulated shape: returns V3 (x,y,h) and tris, front at h=depth, walls down to h=0."""
    n = len(V2)
    e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]], 0)
    key = np.sort(e, 1); uq, inv, cnt = np.unique(key, axis=0, return_inverse=True, return_counts=True)
    b = e[cnt[inv.reshape(-1)] == 1]                       # boundary edges, oriented with the triangle (CCW)
    Vf = np.concatenate([V2, np.full((n, 1), depth)], 1); Vb = np.concatenate([V2, np.zeros((n, 1))], 1)
    # separate wall vertices (hard edge between face and wall)
    wa = np.concatenate([Vf[b[:, 0]], Vf[b[:, 1]], Vb[b[:, 1]], Vb[b[:, 0]]], 0)
    m = len(b); k = np.arange(m)
    wt = np.concatenate([np.stack([k, k + 3 * m, k + 2 * m], 1), np.stack([k, k + 2 * m, k + m], 1)], 0) + n
    return np.concatenate([Vf, wa], 0), np.concatenate([T, wt], 0)
