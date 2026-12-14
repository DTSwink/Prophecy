"""Render one Prophecy weapon as a transparent HUD icon.
usage: python3 render_icon.py -- <sword|spear|bomb|oil> <tex|clay> <out.png> [spp]
"""
import bpy, bmesh, sys, math, json, importlib.util
import numpy as np
from mathutils import Vector, Matrix

args = sys.argv[sys.argv.index('--') + 1:]
WEAPON, MODE, OUT = args[0], args[1], args[2]
SPP = int(args[3]) if len(args) > 3 else 96
UP = '/mnt/user-data/uploads/Prophecy'
SRC = '/home/claude/icons/src'

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = 'CYCLES'
sc.cycles.device = 'CPU'
sc.cycles.samples = SPP
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 16
sc.cycles.transmission_bounces = 16
sc.cycles.transparent_max_bounces = 16
sc.cycles.glossy_bounces = 8
sc.cycles.caustics_reflective = False
sc.cycles.caustics_refractive = False
sc.cycles.blur_glossy = 1.0
sc.render.film_transparent = True
try: sc.cycles.film_transparent_glass = True
except Exception: pass
sc.view_settings.view_transform = 'AgX'
for look in ('AgX - Medium High Contrast', 'Medium High Contrast'):
    try: sc.view_settings.look = look; break
    except Exception: pass
sc.render.image_settings.file_format = 'PNG'
sc.render.image_settings.color_mode = 'RGBA'
sc.render.image_settings.color_depth = '16'

# ---------------------------------------------------------------- helpers
def node_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    return m, nt, out

def principled(name, base, metal=0.0, rough=0.5, coat=0.0, coat_rough=0.05, bump=None, rough_tex=None, base_var=None):
    m, nt, out = node_mat(name)
    b = nt.nodes.new('ShaderNodeBsdfPrincipled')
    b.inputs['Base Color'].default_value = (*base, 1)
    b.inputs['Metallic'].default_value = metal
    b.inputs['Roughness'].default_value = rough
    if coat:
        b.inputs['Coat Weight'].default_value = coat
        b.inputs['Coat Roughness'].default_value = coat_rough
    nt.links.new(b.outputs[0], out.inputs[0])
    tc = nt.nodes.new('ShaderNodeTexCoord')
    def noise(scale_vec, detail=6, sc_=1.0):
        mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = scale_vec
        nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
        nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = sc_
        nz.inputs['Detail'].default_value = detail
        nt.links.new(mp.outputs[0], nz.inputs['Vector'])
        return nz
    if rough_tex:  # (scale_vec, lo, hi)
        nz = noise(rough_tex[0])
        mr = nt.nodes.new('ShaderNodeMapRange')
        mr.inputs['To Min'].default_value = rough_tex[1]; mr.inputs['To Max'].default_value = rough_tex[2]
        mr.inputs['From Min'].default_value = 0.3; mr.inputs['From Max'].default_value = 0.7
        nt.links.new(nz.outputs['Fac'], mr.inputs['Value']); nt.links.new(mr.outputs[0], b.inputs['Roughness'])
    if base_var:  # (scale_vec, darken)
        nz = noise(base_var[0], 4)
        mx = nt.nodes.new('ShaderNodeMix'); mx.data_type = 'RGBA'; mx.blend_type = 'MULTIPLY'
        mx.inputs['Factor'].default_value = 1.0
        rmp = nt.nodes.new('ShaderNodeMapRange'); rmp.inputs['To Min'].default_value = base_var[1]
        rmp.inputs['From Min'].default_value = 0.35; rmp.inputs['From Max'].default_value = 0.65
        nt.links.new(nz.outputs['Fac'], rmp.inputs['Value'])
        mx.inputs[6].default_value = (*base, 1)
        nt.links.new(rmp.outputs[0], mx.inputs[7])
        nt.links.new(mx.outputs[2], b.inputs['Base Color'])
    if bump:  # (scale_vec, strength, distance)
        nz = noise(bump[0], 8)
        bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump[1]
        bp.inputs['Distance'].default_value = bump[2]
        nt.links.new(nz.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs[0], b.inputs['Normal'])
    return m

def clay_mat():
    return principled('Clay', (0.55, 0.55, 0.55), 0, 0.55)

def from_arrays(name, V, F, N=None, UV=None):
    F = np.asarray(F).copy()
    if N is not None:
        Vn = np.asarray(V, float); Nn = np.asarray(N, float)
        g = np.cross(Vn[F[:, 1]] - Vn[F[:, 0]], Vn[F[:, 2]] - Vn[F[:, 0]])
        flip = (g * Nn[F].sum(1)).sum(1) < 0
        F[flip] = F[flip][:, ::-1]
        print(name, 'flipped tris', int(flip.sum()), 'of', len(F))
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in V], [], [tuple(f) for f in F])
    me.update()
    if UV is not None:
        uvl = me.uv_layers.new(name='UVMap')
        loops = np.array([l.vertex_index for l in me.loops])
        uvl.data.foreach_set('uv', np.asarray(UV, float)[loops].ravel())
    for p in me.polygons: p.use_smooth = True
    if N is not None:
        try: me.normals_split_custom_set_from_vertices([tuple(n) for n in N])
        except Exception as e: print('custom normals failed', e)
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob)
    return ob

def lathe(bm, prof, seg=56, axis='X', ecc=(1.0, 1.0)):
    """prof: list of (x, r). Revolve around X. ecc scales (y, z) radii."""
    rings = []
    for x, r in prof:
        if r <= 1e-7:
            rings.append([bm.verts.new((x, 0, 0))])
        else:
            rings.append([bm.verts.new((x, r * ecc[0] * math.cos(2 * math.pi * i / seg), r * ecc[1] * math.sin(2 * math.pi * i / seg))) for i in range(seg)])
    for a, b in zip(rings[:-1], rings[1:]):
        if len(a) == 1 and len(b) == 1: continue
        if len(a) == 1:
            for i in range(seg): bm.faces.new((a[0], b[(i + 1) % seg], b[i]))
        elif len(b) == 1:
            for i in range(seg): bm.faces.new((a[i], a[(i + 1) % seg], b[0]))
        else:
            for i in range(seg): bm.faces.new((a[i], a[(i + 1) % seg], b[(i + 1) % seg], b[i]))
    return rings

def bm_object(name, bm, mat, smooth=True, sharp_angle=None):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for p in me.polygons: p.use_smooth = smooth
    if sharp_angle is not None:
        try: me.set_sharp_from_angle(angle=math.radians(sharp_angle))
        except Exception as e: print('sharp', e)
    ob = bpy.data.objects.new(name, me); sc.collection.objects.link(ob)
    me.materials.append(mat)
    return ob

# ---------------------------------------------------------------- weapons
def build_sword():
    """Gladius stand-in (real FBX lives outside the connected folder)."""
    clay = MODE == 'clay'
    steel = clay_mat() if clay else principled('Steel', (0.6, 0.605, 0.615), 1.0, 0.14,
        rough_tex=((1.5, 90, 90), 0.07, 0.2), bump=((2, 160, 160), 0.06, 0.0004), base_var=((6, 30, 30), 0.82))
    navy = clay_mat() if clay else principled('Lacquer', (0.016, 0.032, 0.085), 0.0, 0.32, coat=0.6, coat_rough=0.07,
        bump=((60, 8, 8), 0.04, 0.0005))
    grip = clay_mat() if clay else principled('Grip', (0.02, 0.04, 0.085), 0.0, 0.55, bump=((240, 240, 240), 0.25, 0.0004))
    teal = clay_mat() if clay else principled('Pommel', (0.03, 0.24, 0.33), 0.0, 0.22, coat=0.7, coat_rough=0.05,
        base_var=((30, 30, 30), 0.85))
    brass = clay_mat() if clay else principled('Brass', (0.80, 0.56, 0.28), 1.0, 0.3, rough_tex=((40, 40, 40), 0.22, 0.4))
    objs = []
    # blade: lens / diamond section, sharp ridge + edges
    x0, x1 = 0.152, 0.70
    xs = list(np.linspace(x0, 0.60, 40)) + list(np.linspace(0.605, x1, 26))
    def half_w(x):
        base = 0.0275 - 0.0032 * math.sin(math.pi * min(1, (x - x0) / (0.60 - x0)))  # subtle waist
        if x > 0.60:
            s = (x - 0.60) / (x1 - 0.60)
            base *= max(0.0, 1 - s) ** 0.85
        return max(base, 0.0004)
    def half_t(x):
        t = 0.0046 - 0.0016 * (x - x0) / (x1 - x0)
        return max(t * (half_w(x) / 0.0255) ** 0.5, 0.00025)
    Q = 5
    bm = bmesh.new(); rings = []
    for x in xs:
        w, t = half_w(x), half_t(x)
        pts = []
        for k in range(Q):  # top edge -> front ridge
            s = k / Q; pts.append((x, -t * (1 - (1 - s) ** 1.25), w * (1 - s)))
        for k in range(Q):  # ridge -> bottom edge
            s = k / Q; pts.append((x, -t * (1 - s ** 1.25), -w * s))
        for k in range(Q):  # bottom edge -> back ridge
            s = k / Q; pts.append((x, t * (1 - (1 - s) ** 1.25), -w * (1 - s)))
        for k in range(Q):  # back ridge -> top edge
            s = k / Q; pts.append((x, t * (1 - s ** 1.25), w * s))
        rings.append([bm.verts.new(p) for p in pts])
    n = len(rings[0])
    for a, b in zip(rings[:-1], rings[1:]):
        for i in range(n): bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
    objs.append(bm_object('Blade', bm, steel, True, 28))
    # guard: rounded oval block
    bm = bmesh.new()
    prof = [(0.112 + 0.04 * u, 0.04 * (1 - abs(2 * u - 1) ** 6) ** 0.25 + 0.001) for u in np.linspace(0, 1, 28)]
    lathe(bm, prof, 64, ecc=(0.52, 1.0))
    objs.append(bm_object('Guard', bm, navy))
    # brass plates either side of the guard
    for x, r, e in ((0.1105, 0.0215, (0.85, 1.0)), (0.1525, 0.034, (0.36, 1.0))):
        bm = bmesh.new()
        lathe(bm, [(x - 0.002, 0.0), (x - 0.002, r * 0.96), (x - 0.0012, r), (x + 0.0012, r), (x + 0.002, r * 0.96), (x + 0.002, 0.0)], 64, ecc=e)
        objs.append(bm_object('Plate', bm, brass))
    # grip with four finger ribs
    bm = bmesh.new()
    gx = np.linspace(0.024, 0.111, 60)
    prof = [(x, 0.0142 + 0.0021 * math.cos(2 * math.pi * 4 * (x - 0.024) / 0.087) ** 2 + 0.0012 * math.sin(math.pi * (x - 0.024) / 0.087)) for x in gx]
    lathe(bm, [(0.024, 0.0)] + prof + [(0.111, 0.0)], 56, ecc=(0.86, 1.0))
    objs.append(bm_object('Grip', bm, grip))
    # brass collar + pommel ball + end nut
    bm = bmesh.new(); lathe(bm, [(0.016, 0.0), (0.016, 0.0168), (0.0185, 0.0178), (0.0235, 0.0178), (0.026, 0.0165), (0.026, 0.0)], 56)
    objs.append(bm_object('Collar', bm, brass))
    bm = bmesh.new()
    prof = [(-0.016 + 0.031 * math.cos(a), 0.031 * math.sin(a)) for a in np.linspace(math.pi, 0, 40)]
    lathe(bm, prof, 64, ecc=(0.9, 1.0))
    objs.append(bm_object('Pommel', bm, teal))
    bm = bmesh.new(); prof = [(-0.054 + 0.009 * (1 - math.cos(a)), 0.0085 * math.sin(a)) for a in np.linspace(0, math.pi / 2, 14)] + [(-0.044, 0.0)]
    lathe(bm, prof, 40)
    objs.append(bm_object('Nut', bm, brass))
    return objs, dict(roll=-38, elev=0)

def build_spear():
    bpy.ops.import_scene.gltf(filepath=f'{UP}/Exports/ImperialSpear/SM_ImperialSpear.glb')
    obs = [o for o in sc.objects if o.type == 'MESH']
    ob = obs[0]
    V = np.array([ob.matrix_world @ v.co for v in ob.data.vertices])
    z = V[:, 2]; L = z.max() - z.min()
    top = V[z > z.max() - 0.2 * L]; bot = V[z < z.min() + 0.2 * L]
    head_up = np.ptp(top[:, 0]) > np.ptp(bot[:, 0])
    rot = Matrix.Rotation(math.radians(90 if head_up else -90), 4, 'Y')
    ob.matrix_world = rot @ ob.matrix_world
    if MODE == 'clay':
        ob.data.materials.clear(); ob.data.materials.append(clay_mat())
    print('spear head up:', head_up)
    return obs, dict(roll=-14, elev=0)

def build_bomb():
    d = json.load(open(f'{UP}/Tools/BombFuse/Geometry.json'))
    m = d['meshes'][0]
    A = np.array(m['vertices'])
    P = A[:, 0:3] * 0.01; N = A[:, 3:6].copy(); UV = A[:, 6:8].copy()
    P[:, 1] *= -1; N[:, 1] *= -1; UV[:, 1] = 1 - UV[:, 1]
    T = np.array(m['triangles']).reshape(-1, 3)[:, ::-1]
    center = np.array([-1.0239047, 0, -1.2153458]) * 0.01
    P -= center
    fuse = P[76:564]
    dvec = fuse.mean(0); dvec /= np.linalg.norm(dvec)
    q = fuse - fuse.mean(0); _, _, vt = np.linalg.svd(q, full_matrices=False); nrm = vt[2]
    s1 = dvec; s2 = nrm - nrm.dot(s1) * s1; s2 /= np.linalg.norm(s2); s3 = np.cross(s1, s2)
    a = math.radians(34)
    t1 = np.array([math.sin(a), 0, math.cos(a)]); t2 = np.array([0, 1.0, 0]); t3 = np.cross(t1, t2)
    R = np.stack([t1, t2, t3], 1) @ np.stack([s1, s2, s3], 0)
    P = P @ R.T; N = N @ R.T
    ob = from_arrays('Bomb', P, T, N, UV)
    if MODE == 'clay':
        ob.data.materials.append(clay_mat())
    else:
        mt, nt, out = node_mat('BombIron')
        b = nt.nodes.new('ShaderNodeBsdfPrincipled'); nt.links.new(b.outputs[0], out.inputs[0])
        def img(path, color):
            n = nt.nodes.new('ShaderNodeTexImage'); n.image = bpy.data.images.load(path)
            n.image.colorspace_settings.name = 'sRGB' if color else 'Non-Color'; return n
        bc = img(f'{SRC}/bomb_t0.png', True); orm = img(f'{SRC}/bomb_t1.png', False); nm = img(f'{SRC}/bomb_t2.png', False)
        sep = nt.nodes.new('ShaderNodeSeparateColor'); nt.links.new(orm.outputs[0], sep.inputs[0])
        mul = nt.nodes.new('ShaderNodeMix'); mul.data_type = 'RGBA'; mul.blend_type = 'MULTIPLY'; mul.inputs['Factor'].default_value = 1.0
        nt.links.new(bc.outputs[0], mul.inputs[6]); nt.links.new(sep.outputs[0], mul.inputs[7])
        boost = nt.nodes.new('ShaderNodeMix'); boost.data_type = 'RGBA'; boost.blend_type = 'MULTIPLY'; boost.inputs['Factor'].default_value = 1.0
        boost.inputs[7].default_value = (2.1, 2.1, 2.1, 1)
        nt.links.new(mul.outputs[2], boost.inputs[6]); nt.links.new(boost.outputs[2], b.inputs['Base Color'])
        mm = nt.nodes.new('ShaderNodeMath'); mm.operation = 'MULTIPLY'; mm.inputs[1].default_value = 0.75
        nt.links.new(sep.outputs[2], mm.inputs[0]); nt.links.new(mm.outputs[0], b.inputs['Metallic'])
        rr = nt.nodes.new('ShaderNodeMapRange'); rr.inputs['To Min'].default_value = 0.22; rr.inputs['To Max'].default_value = 0.95
        nt.links.new(sep.outputs[1], rr.inputs['Value']); nt.links.new(rr.outputs[0], b.inputs['Roughness'])
        nmap = nt.nodes.new('ShaderNodeNormalMap'); nmap.uv_map = 'UVMap'
        nt.links.new(nm.outputs[0], nmap.inputs['Color']); nt.links.new(nmap.outputs[0], b.inputs['Normal'])
        ob.data.materials.append(mt)
    return [ob], dict(roll=0, elev=10)

def build_oil():
    spec = importlib.util.spec_from_file_location('bottlesource', f'{UP}/Tools/Oil/BottleSource.py')
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    src = mod.source_mesh()
    A = np.array(src['vertices']); T = np.array(src['triangles']).reshape(-1, 3); S = np.array(src['slots'])
    P = A[:, 0:3] * 0.01; N = A[:, 3:6].copy(); UV = A[:, 6:8].copy()
    P[:, 1] *= -1; N[:, 1] *= -1; UV[:, 1] = 1 - UV[:, 1]
    T = T[:, ::-1]
    body_t = T[S == 0]; cork_t = T[S == 1]
    def sub(tris):
        ids = np.unique(tris); remap = -np.ones(len(P), int); remap[ids] = np.arange(len(ids))
        return P[ids], remap[tris], N[ids], UV[ids]
    bp, bt, bn, bu = sub(body_t); cp, ct, cn, cu = sub(cork_t)
    axis = (bp[:, :2].min(0) + bp[:, :2].max(0)) / 2
    bp[:, :2] -= axis; cp[:, :2] -= axis
    body = from_arrays('Glass', bp, bt, None, bu); cork = from_arrays('Cork', cp, ct, None, cu)
    for o in (body, cork):  # consistent outward normals, drop custom split normals
        bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(o.data); bm.free()
    import os
    sub = body.modifiers.new('smooth', 'SUBSURF'); sub.levels = sub.render_levels = 2
    if not os.environ.get('NOSOLID'):
        sol = body.modifiers.new('wall', 'SOLIDIFY'); sol.thickness = 0.0022; sol.offset = -1; sol.use_even_offset = True
    print('BODY faces', len(body.data.polygons), 'verts', len(body.data.vertices), 'nonmanifold?')
    # liquid: lathe of the inner profile up to the fill line
    r = np.hypot(bp[:, 0], bp[:, 1]); z = bp[:, 2]
    H = z.max(); fill = 0.60 * H
    zs = np.linspace(0.006, fill, 70)
    prof = []
    for zz in zs:
        sel = np.abs(z - zz) < 0.004
        rr = (r[sel].max() if sel.any() else r.max()) - 0.0034
        prof.append((zz, max(rr, 0.002)))
    bm = bmesh.new()
    rings = lathe(bm, [(prof[0][0], 0.0)] + prof + [(prof[-1][0], 0.0)], 72)
    for v in bm.verts: v.co = Vector((v.co.y, v.co.z, v.co.x))
    if MODE == 'clay':
        cm = clay_mat()
        liq = bm_object('Oil', bm, cm)
        body.data.materials.append(cm); cork.data.materials.append(cm)
        liq.hide_render = True
    else:
        gm, nt, out = node_mat('Glass')
        g = nt.nodes.new('ShaderNodeBsdfPrincipled')
        g.inputs['Base Color'].default_value = (0.94, 0.985, 0.96, 1)
        g.inputs['Transmission Weight'].default_value = 1.0
        g.inputs['Roughness'].default_value = 0.02; g.inputs['IOR'].default_value = 1.5
        nt.links.new(g.outputs[0], out.inputs[0]); body.data.materials.append(gm)
        lm, nt, out = node_mat('Oil')
        gl = nt.nodes.new('ShaderNodeBsdfPrincipled')
        gl.inputs['Base Color'].default_value = (1, 1, 1, 1)
        gl.inputs['Transmission Weight'].default_value = 1.0
        gl.inputs['Roughness'].default_value = 0.02; gl.inputs['IOR'].default_value = 1.47
        va = nt.nodes.new('ShaderNodeVolumeAbsorption')
        va.inputs['Color'].default_value = (0.72, 0.32, 0.018, 1); va.inputs['Density'].default_value = 52
        nt.links.new(gl.outputs[0], out.inputs['Surface']); nt.links.new(va.outputs[0], out.inputs['Volume'])
        liqo = bm_object('Oil', bm, lm)
        if os.environ.get('NOLIQ'): liqo.hide_render = True
        cork.data.materials.append(principled('Cork', (0.10, 0.048, 0.018), 0.0, 0.82,
            bump=((900, 900, 900), 0.45, 0.0005), base_var=((500, 500, 500), 0.55)))
    return [o for o in sc.objects if o.type == 'MESH'], dict(roll=0, elev=9)

objs, view = {'sword': build_sword, 'spear': build_spear, 'bomb': build_bomb, 'oil': build_oil}[WEAPON]()

# roll long weapons around their length so the facets catch light
root = bpy.data.objects.new('Root', None); sc.collection.objects.link(root)
for o in objs:
    if o.parent is None: o.parent = root
root.rotation_euler = (math.radians(view['roll']), 0, 0)
bpy.context.view_layer.update()

# ---------------------------------------------------------------- camera fit
elev = math.radians(view['elev'])
cam_dir = Vector((0, math.cos(elev), -math.sin(elev)))  # camera looks along this
cam_rot = cam_dir.to_track_quat('-Z', 'Y').to_matrix().to_4x4()
pts = []
for o in sc.objects:
    if o.type == 'MESH' and not o.hide_render:
        ev = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
        pts += [ev.matrix_world @ v.co for v in ev.data.vertices]
P = np.array([tuple(p) for p in pts])
inv = np.array(cam_rot.inverted())[:3, :3]
Q = P @ inv.T
lo, hi = Q.min(0), Q.max(0); c = (lo + hi) / 2; w, h = hi[0] - lo[0], hi[1] - lo[1]
center = Vector(tuple(np.array(cam_rot)[:3, :3] @ c))
R = float(np.linalg.norm(P - P.mean(0), axis=1).max())
cam_data = bpy.data.cameras.new('Cam'); cam_data.type = 'ORTHO'
cam = bpy.data.objects.new('Cam', cam_data); sc.collection.objects.link(cam); sc.camera = cam
cam.matrix_world = Matrix.Translation(center - cam_dir * (R * 4 + 1)) @ cam_rot
cam_data.clip_end = R * 10 + 10
pad = 1.06
LONG = 1500 if WEAPON == 'spear' else 1100 if WEAPON == 'sword' else 700
if w >= h:
    rx = LONG; ry = max(64, int(math.ceil(LONG * h / w * pad / pad)) + 24)
else:
    ry = LONG; rx = max(64, int(math.ceil(LONG * w / h)) + 24)
sc.render.resolution_x, sc.render.resolution_y = rx, ry
cam_data.ortho_scale = max(w, h * rx / ry) * pad if w >= h else max(h, w * ry / rx) * pad
cam_data.sensor_fit = 'AUTO'

# ---------------------------------------------------------------- lights
world = bpy.data.worlds.new('W'); sc.world = world; world.use_nodes = True
wn = world.node_tree; wn.nodes.clear()
env = wn.nodes.new('ShaderNodeTexEnvironment'); env.image = bpy.data.images.load(f'{UP}/Tools/Oil/Source/OilStudio.hdr')
bg = wn.nodes.new('ShaderNodeBackground'); bg.inputs['Strength'].default_value = 0.9
wo = wn.nodes.new('ShaderNodeOutputWorld')
wn.links.new(env.outputs[0], bg.inputs[0]); wn.links.new(bg.outputs[0], wo.inputs[0])

def area(name, loc, energy, size, color=(1, 1, 1)):
    ld = bpy.data.lights.new(name, 'AREA'); ld.energy = energy * R * R; ld.size = size * R; ld.color = color
    lo = bpy.data.objects.new(name, ld); sc.collection.objects.link(lo)
    lo.location = center + Vector(loc) * R
    lo.rotation_euler = (center - lo.location).to_track_quat('-Z', 'Y').to_euler()
    return lo
k = 1.0 if WEAPON in ('sword', 'spear') else 1.15
area('Key', (-1.6, -2.2, 2.2), 260 * k, 2.2, (1.0, 0.97, 0.92))
area('Fill', (2.0, -2.4, -0.4), 60 * k, 3.0, (0.85, 0.92, 1.0))
area('RimTop', (0.6, 2.4, 2.2), 420 * k, 1.2, (1.0, 0.98, 0.95))
area('RimLow', (-1.8, 2.0, -1.4), 260 * k, 1.4, (0.8, 0.9, 1.0))
if WEAPON == 'bomb':
    area('Spec', (-0.9, -2.4, 1.0), 120, 0.6)

bpy.ops.render.render(write_still=False)
bpy.data.images['Render Result'].save_render(OUT)
print('WROTE', OUT, rx, ry)
