# Rough set sails for preview renders only (the real sails are simulated at run time from sails.json).
import bpy, numpy as np, math

def _mesh(name, P, scn, to_b, mat):
    nu, nv = P.shape[:2]
    V = to_b(P.reshape(-1, 3))
    idx = np.arange(nu * nv).reshape(nu, nv)
    a, b, c, d = idx[:-1, :-1], idx[1:, :-1], idx[1:, 1:], idx[:-1, 1:]
    Q = np.stack([a, b, c, d], -1).reshape(-1, 4)
    me = bpy.data.meshes.new(name)
    me.from_pydata(V.tolist(), [], Q.tolist()); me.update()
    for p in me.polygons: p.use_smooth = True
    ob = bpy.data.objects.new(name, me); scn.collection.objects.link(ob); me.materials.append(mat)

def build(data, scn, to_b, hide_furled=True, belly=1.0):
    m = bpy.data.materials.new('sail_preview'); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (0.74, 0.70, 0.60, 1); b.inputs['Roughness'].default_value = 0.9
    try: b.inputs['Transmission Weight'].default_value = 0.0; b.inputs['Subsurface Weight'].default_value = 0.0
    except Exception: pass
    for s in data['sails']:
        c = {k: np.array(v, float) for k, v in s['corners'].items()}
        nu, nv = 25, 17
        u = np.linspace(0, 1, nu)[:, None, None]; v = np.linspace(0, 1, nv)[None, :, None]
        if s['type'] == 'square':
            hl = np.array(s['headLine'], float)
            tt = np.linspace(0, 1, len(hl)); uu = np.linspace(0, 1, nu)
            head = np.stack([np.interp(uu, tt, hl[:, k]) for k in range(3)], 1)[:, None, :]
            foot = c['clewP'] + (c['clewS'] - c['clewP']) * u
            foot = foot + np.array([0, 1.0, 0]) * s['roach'] * (1 - (2 * u - 1) ** 2)
            P = head + (foot - head) * v
            n = np.array(s['normal'], float)
            depth = float(np.linalg.norm(c['headP'] - c['clewP']))
            P = P + n * belly * 0.11 * depth * (np.sin(np.pi * u) ** 0.7) * (np.sin(np.pi * np.clip(v * 0.92 + 0.02, 0, 1)) ** 0.8)
        elif s['type'] == 'stay':
            # degenerate grid: u along the luff (tack -> head), v from the luff to the clew
            luff = c['tack'] + (c['head'] - c['tack']) * u
            P = luff + (c['clew'] - luff) * v
            foot = float(np.linalg.norm(c['clew'] - c['tack']))
            P = P + np.array([0.15, 0, 1.0]) * belly * 0.09 * foot * np.sin(np.pi * v) * (np.sin(np.pi * np.clip(u * 0.9 + 0.05, 0, 1)) ** 0.6)
        else:
            top = c['throat'] + (c['peak'] - c['throat']) * u; bot = c['tack'] + (c['clew'] - c['tack']) * u
            P = top + (bot - top) * v
            n = np.cross(c['peak'] - c['throat'], c['tack'] - c['throat']); n = n / np.linalg.norm(n)
            if n[2] < 0: n = -n
            P = P + n * belly * 0.9 * np.sin(np.pi * np.clip(u * 0.9, 0, 1)) * np.sin(np.pi * v)
        _mesh('sail_' + s['id'], P, scn, to_b, m)
