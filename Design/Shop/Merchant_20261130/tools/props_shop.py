"""Simple shop props built procedurally: round shield, iron hatchet, bandages, rations.
Each build returns mesh objects in their own frame (Z up, front facing -Y)."""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix


def _noise_bump_mat(P, name, col, rough, metal=0.0, bump=(80, .3, .001), var=(12, .8)):
    return P.principled(name, col, metal, rough, bump=((bump[0],) * 3, bump[1], bump[2]), base_var=((var[0],) * 3, var[1]))


def wood(P, name, base, scale=(1.5, 1.5, 18), axis='Z', rough=.68):
    m, nt, out = P.node_mat(name)
    b = nt.nodes.new('ShaderNodeBsdfPrincipled'); nt.links.new(b.outputs[0], out.inputs[0])
    tc = nt.nodes.new('ShaderNodeTexCoord')
    mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = scale
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    wave = nt.nodes.new('ShaderNodeTexWave'); wave.wave_type = 'BANDS'; wave.bands_direction = axis
    wave.inputs['Scale'].default_value = 3.0; wave.inputs['Distortion'].default_value = 8; wave.inputs['Detail'].default_value = 6
    nt.links.new(mp.outputs[0], wave.inputs['Vector'])
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (base[0] * .55, base[1] * .5, base[2] * .45, 1)
    ramp.color_ramp.elements[1].color = (*base, 1)
    nt.links.new(wave.outputs['Fac'], ramp.inputs['Fac'])
    nt.links.new(ramp.outputs[0], b.inputs['Base Color'])
    b.inputs['Roughness'].default_value = rough
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = .3; bp.inputs['Distance'].default_value = .0015
    nt.links.new(wave.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs[0], b.inputs['Normal'])
    return m


def painted_planks(P, paint=(0.30, 0.035, 0.025), wood_col=(0.34, 0.21, 0.10)):
    """Shield face: vertical planks, faded red paint worn through to wood at the edges and in scuffs."""
    m, nt, out = P.node_mat('ShieldFace')
    b = nt.nodes.new('ShaderNodeBsdfPrincipled'); nt.links.new(b.outputs[0], out.inputs[0])
    tc = nt.nodes.new('ShaderNodeTexCoord')
    # planks: bands along x with dark seams
    sep = nt.nodes.new('ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Object'], sep.inputs[0])
    mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; mul.inputs[1].default_value = 1 / 0.1
    nt.links.new(sep.outputs['X'], mul.inputs[0])
    fr = nt.nodes.new('ShaderNodeMath'); fr.operation = 'FRACT'; nt.links.new(mul.outputs[0], fr.inputs[0])
    seam = nt.nodes.new('ShaderNodeMapRange'); seam.inputs['From Min'].default_value = 0.0; seam.inputs['From Max'].default_value = 0.04
    nt.links.new(fr.outputs[0], seam.inputs['Value'])               # 0 in the seam, 1 on the plank
    # wood grain along the planks (vertical)
    mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (14, 1.2, 1.2)
    nt.links.new(tc.outputs['Object'], mp.inputs['Vector'])
    wave = nt.nodes.new('ShaderNodeTexWave'); wave.bands_direction = 'X'; wave.inputs['Scale'].default_value = 3
    wave.inputs['Distortion'].default_value = 9; wave.inputs['Detail'].default_value = 6
    nt.links.new(mp.outputs[0], wave.inputs['Vector'])
    wr = nt.nodes.new('ShaderNodeValToRGB')
    wr.color_ramp.elements[0].color = (wood_col[0] * .55, wood_col[1] * .5, wood_col[2] * .45, 1); wr.color_ramp.elements[1].color = (*wood_col, 1)
    nt.links.new(wave.outputs['Fac'], wr.inputs['Fac'])
    # wear mask: more wear toward the rim, plus scuffs
    rad = nt.nodes.new('ShaderNodeVectorMath'); rad.operation = 'LENGTH'
    xz = nt.nodes.new('ShaderNodeCombineXYZ'); nt.links.new(sep.outputs['X'], xz.inputs['X']); nt.links.new(sep.outputs['Z'], xz.inputs['Z'])
    nt.links.new(xz.outputs[0], rad.inputs[0])
    nz = nt.nodes.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 14; nz.inputs['Detail'].default_value = 10; nz.inputs['Roughness'].default_value = .65
    nt.links.new(tc.outputs['Object'], nz.inputs['Vector'])
    add = nt.nodes.new('ShaderNodeMath'); add.operation = 'MULTIPLY_ADD'; add.inputs[1].default_value = 1.15
    nt.links.new(rad.outputs['Value'], add.inputs[0]); nt.links.new(nz.outputs['Fac'], add.inputs[2])
    wear = nt.nodes.new('ShaderNodeMapRange'); wear.inputs['From Min'].default_value = 0.86; wear.inputs['From Max'].default_value = 0.93
    nt.links.new(add.outputs[0], wear.inputs['Value'])               # 1 = bare wood
    paintc = nt.nodes.new('ShaderNodeMix'); paintc.data_type = 'RGBA'; paintc.blend_type = 'MULTIPLY'
    paintc.inputs[6].default_value = (*paint, 1); paintc.inputs['Factor'].default_value = 1.0
    pn = nt.nodes.new('ShaderNodeTexNoise'); pn.inputs['Scale'].default_value = 30; pn.inputs['Detail'].default_value = 6
    nt.links.new(tc.outputs['Object'], pn.inputs['Vector'])
    pm = nt.nodes.new('ShaderNodeMapRange'); pm.inputs['To Min'].default_value = .72; pm.inputs['To Max'].default_value = 1.08
    nt.links.new(pn.outputs['Fac'], pm.inputs['Value']); nt.links.new(pm.outputs[0], paintc.inputs[7])
    surf = nt.nodes.new('ShaderNodeMix'); surf.data_type = 'RGBA'
    nt.links.new(wear.outputs[0], surf.inputs['Factor']); nt.links.new(paintc.outputs[2], surf.inputs[6]); nt.links.new(wr.outputs[0], surf.inputs[7])
    dark = nt.nodes.new('ShaderNodeMix'); dark.data_type = 'RGBA'; dark.blend_type = 'MULTIPLY'
    inv = nt.nodes.new('ShaderNodeMath'); inv.operation = 'SUBTRACT'; inv.inputs[0].default_value = 1
    nt.links.new(seam.outputs[0], inv.inputs[1]); nt.links.new(inv.outputs[0], dark.inputs['Factor'])
    nt.links.new(surf.outputs[2], dark.inputs[6]); dark.inputs[7].default_value = (0.15, 0.1, 0.07, 1)
    nt.links.new(dark.outputs[2], b.inputs['Base Color'])
    rr = nt.nodes.new('ShaderNodeMapRange'); rr.inputs['To Min'].default_value = .55; rr.inputs['To Max'].default_value = .78
    nt.links.new(wear.outputs[0], rr.inputs['Value']); nt.links.new(rr.outputs[0], b.inputs['Roughness'])
    bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = .16; bp.inputs['Distance'].default_value = .0015
    hh = nt.nodes.new('ShaderNodeMath'); hh.operation = 'ADD'
    nt.links.new(seam.outputs[0], hh.inputs[0]); nt.links.new(wave.outputs['Fac'], hh.inputs[1])
    nt.links.new(hh.outputs[0], bp.inputs['Height']); nt.links.new(bp.outputs[0], b.inputs['Normal'])
    return m


def iron(P):
    return _noise_bump_mat(P, 'Iron', (0.20, 0.19, 0.18), .42, 1.0, bump=(70, .3, .001), var=(9, .55))


def sphere(P, mat, c, r, seg=20, squash=1.0):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=r)
    for v in bm.verts: v.co = Vector((c[0] + v.co.x, c[1] + v.co.y * squash, c[2] + v.co.z))
    return P.bm_object('Ball', bm, mat)


def tube(P, mat, pts, r, seg=10, name='Tube', closed=False):
    """A round tube along a polyline."""
    pts = [Vector(p) for p in pts]
    bm = bmesh.new(); rings = []
    n = len(pts)
    for i, p in enumerate(pts):
        t = (pts[(i + 1) % n] - pts[i - 1]) if closed else (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)])
        t.normalize()
        a = t.orthogonal().normalized(); b = t.cross(a)
        rings.append([bm.verts.new(p + (a * math.cos(2 * math.pi * k / seg) + b * math.sin(2 * math.pi * k / seg)) * r) for k in range(seg)])
    rng = range(n) if closed else range(n - 1)
    for i in rng:
        A, B = rings[i], rings[(i + 1) % n]
        for k in range(seg): bm.faces.new((A[k], A[(k + 1) % seg], B[(k + 1) % seg], B[k]))
    if not closed:
        bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
    return P.bm_object(name, bm, mat)


# ---------------------------------------------------------------- round shield (faces -Y)
def shield(P, clay):
    face = P.clay_mat() if clay else painted_planks(P)
    back = P.clay_mat() if clay else wood(P, 'ShieldBack', (0.30, 0.18, 0.09))
    ir = P.clay_mat() if clay else iron(P)
    R, T = 0.30, 0.02
    objs = []
    bm = bmesh.new()
    prof = [(-T / 2, 0.0), (-T / 2, R - 0.004), (-T / 2 + 0.002, R), (T / 2, R), (T / 2, 0.0)]
    rings = P.lathe(bm, prof, 96)
    for v in bm.verts: v.co = Vector((v.co.z, v.co.x, v.co.y))      # axis X -> Y: the face looks down -Y
    o = P.bm_object('ShieldBody', bm, face)
    o.data.materials.append(back)
    for p in o.data.polygons:   # back half of the body gets the plain wood
        if p.center.y > 0.0: p.material_index = 1
    objs.append(o)
    # iron rim
    bm = bmesh.new()
    prof = [(-T / 2 - 0.004, R - 0.012), (-T / 2 - 0.006, R - 0.004), (-T / 2 - 0.004, R + 0.006), (0, R + 0.009), (T / 2 + 0.004, R + 0.006), (T / 2 + 0.006, R - 0.004), (T / 2 + 0.004, R - 0.012)]
    P.lathe(bm, prof, 96)
    for v in bm.verts: v.co = Vector((v.co.z, v.co.x, v.co.y))
    objs.append(P.bm_object('Rim', bm, ir))
    # boss: flange + dome
    bm = bmesh.new()
    prof = [(-T / 2, 0.095), (-T / 2 - 0.006, 0.092), (-T / 2 - 0.008, 0.07)] + [(-T / 2 - 0.008 - 0.06 * math.sin(a), 0.07 * math.cos(a)) for a in np.linspace(0, math.pi / 2, 14)]
    P.lathe(bm, prof, 64)
    for v in bm.verts: v.co = Vector((v.co.z, v.co.x, v.co.y))
    objs.append(P.bm_object('Boss', bm, ir))
    for k in range(8):   # boss rivets
        a = 2 * math.pi * k / 8 + 0.2
        objs.append(sphere(P, ir, (0.083 * math.cos(a), -T / 2 - 0.006, 0.083 * math.sin(a)), 0.006, 12, .6))
    for k in range(20):  # rim rivets
        a = 2 * math.pi * k / 20
        objs.append(sphere(P, ir, ((R - 0.022) * math.cos(a), -T / 2 - 0.001, (R - 0.022) * math.sin(a)), 0.0055, 12, .55))
    return objs


# ---------------------------------------------------------------- iron hatchet (handle along +Z, blade to +X, flat faces -Y)
def hatchet(P, clay):
    ash = P.clay_mat() if clay else wood(P, 'Ash', (0.55, 0.38, 0.22), scale=(30, 30, 1.6), axis='Z', rough=.55)
    ir = P.clay_mat() if clay else iron(P)
    edge = P.clay_mat() if clay else P.principled('Edge', (0.62, 0.62, 0.62), 1.0, .22, rough_tex=((120, 120, 120), .16, .32))
    leather = P.clay_mat() if clay else _noise_bump_mat(P, 'Leather', (0.16, 0.08, 0.04), .62, bump=(160, .35, .0008), var=(30, .75))
    objs = []
    L = 0.46
    # handle: slightly curved, oval, swelling at the butt
    pts, prof = [], []
    for t in np.linspace(0, 1, 40):
        z = t * L; x = 0.012 * math.sin(math.pi * t) - 0.006 * t
        pts.append((x, 0, z))
    bm = bmesh.new(); rings = []
    for i, (x, y, z) in enumerate(pts):
        t = i / (len(pts) - 1)
        r = 0.0145 + 0.006 * max(0, (0.12 - t) / 0.12) ** 1.5
        ring = [bm.verts.new((x + r * 1.15 * math.cos(2 * math.pi * k / 16), r * 0.85 * math.sin(2 * math.pi * k / 16), z)) for k in range(16)]
        rings.append(ring)
    for A, B in zip(rings[:-1], rings[1:]):
        for k in range(16): bm.faces.new((A[k], A[(k + 1) % 16], B[(k + 1) % 16], B[k]))
    bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
    objs.append(P.bm_object('Handle', bm, ash))
    # leather grip wrap near the butt
    grip = []
    for t in np.linspace(0, 1, 160):
        z = 0.03 + t * 0.12; a = t * 2 * math.pi * 11
        grip.append((0.0185 * 1.1 * math.cos(a), 0.0185 * 0.9 * math.sin(a), z))
    objs.append(tube(P, leather, grip, 0.0045, 8, 'Wrap'))
    # head: lofted slices from the poll (-X) through the eye to a bearded blade (+X)
    zc = L - 0.035
    def section(x):
        """(z bottom, z top, half thickness) of the head at x."""
        if x < -0.03:   # poll
            return zc - 0.022, zc + 0.022, 0.016
        if x < 0.025:   # eye
            return zc - 0.026, zc + 0.026, 0.019
        u = (x - 0.025) / 0.095
        top = zc + 0.026 + 0.02 * u ** 1.4
        bot = zc - 0.026 - 0.075 * u ** 1.6          # the beard drops down toward the edge
        th = 0.017 * (1 - u) ** 1.3 + 0.0012
        return bot, top, th
    xs = list(np.linspace(-0.045, 0.12, 46))
    bm = bmesh.new(); rings = []
    for x in xs:
        z0, z1, th = section(x)
        ring = []
        for k in range(12):
            a = 2 * math.pi * k / 12
            cz, rz = (z0 + z1) / 2, (z1 - z0) / 2
            ring.append(bm.verts.new((x, th * math.sin(a) * 1.0, cz + rz * max(-1, min(1, 1.25 * math.cos(a))))))
        rings.append(ring)
    for A, B in zip(rings[:-1], rings[1:]):
        for k in range(12): bm.faces.new((A[k], A[(k + 1) % 12], B[(k + 1) % 12], B[k]))
    bm.faces.new(list(reversed(rings[0]))); bm.faces.new(rings[-1])
    head = P.bm_object('Head', bm, ir)
    head.data.materials.append(edge)
    for p in head.data.polygons:
        if p.center.x > 0.10: p.material_index = 1         # a freshly honed bright edge
    objs.append(head)
    # wedge in the top of the handle
    objs.append(sphere(P, ir, (0.0, 0.0, L + 0.001), 0.006, 10, .5))
    return objs


# ---------------------------------------------------------------- bandages: five linen rolls (axes along X)
def bandages(P, clay):
    lin = P.clay_mat() if clay else _noise_bump_mat(P, 'Gauze', (0.64, 0.57, 0.45), .92, bump=(420, 1.0, .0007), var=(26, .78))
    ends = lin if clay else None
    if not clay:
        m, nt, out = P.node_mat('RollEnd')
        b = nt.nodes.new('ShaderNodeBsdfPrincipled'); nt.links.new(b.outputs[0], out.inputs[0])
        tc = nt.nodes.new('ShaderNodeTexCoord')
        w = nt.nodes.new('ShaderNodeTexWave'); w.wave_type = 'RINGS'; w.rings_direction = 'Y'
        w.inputs['Scale'].default_value = 130; w.inputs['Distortion'].default_value = .7; w.inputs['Detail'].default_value = 2
        nt.links.new(tc.outputs['Object'], w.inputs['Vector'])
        r = nt.nodes.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].color = (0.36, 0.31, 0.24, 1); r.color_ramp.elements[1].color = (0.66, 0.59, 0.47, 1)
        nt.links.new(w.outputs['Fac'], r.inputs['Fac']); nt.links.new(r.outputs[0], b.inputs['Base Color'])
        b.inputs['Roughness'].default_value = .9
        bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = .35; bp.inputs['Distance'].default_value = .0005
        nt.links.new(w.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs[0], b.inputs['Normal'])
        ends = m
    objs = []
    R, Lr = 0.032, 0.078
    spots = [(-0.067, 0, R), (0.0, 0, R), (0.067, 0, R), (-0.0335, 0.004, R * 2.73), (0.0335, -0.004, R * 2.73)]
    rng = np.random.default_rng(3)
    for i, (x, y, z) in enumerate(spots):
        bm = bmesh.new()
        prof = [(-Lr / 2, 0.0), (-Lr / 2, R - 0.003), (-Lr / 2 + 0.003, R), (Lr / 2 - 0.003, R), (Lr / 2, R - 0.003), (Lr / 2, 0.0)]
        P.lathe(bm, prof, 40)
        yaw = rng.uniform(-0.12, 0.12); sq = rng.uniform(0.9, 1.0); bulge = rng.uniform(0.0, 0.06)
        for v in bm.verts:
            px, py, pz = v.co.x, v.co.y, v.co.z
            rr = math.hypot(py, pz)
            if rr > 1e-6:   # a little squashed by its own weight, a little fatter in the middle where it was wound
                k = 1 + bulge * (1 - (2 * px / Lr) ** 2)
                py *= k; pz *= k * sq         # lathe axis is X; roll axis should be Y (front-to-back) so ends face the camera
            v.co = Vector((py, px, pz))          # roll axis along Y, centred on its own origin
        o = P.bm_object('Roll', bm, lin)
        o.location = Vector((x, y, z)); o.rotation_euler = (0, 0, yaw)   # own origin, so the end spiral is centred
        o.data.materials.append(ends)
        for p in o.data.polygons:
            n = p.normal
            if abs(n.y) > 0.9: p.material_index = 1
        objs.append(o)
    # a loose tail unrolled from the front bottom roll, lying on the cloth
    tail = []
    for t in np.linspace(0, 1, 30):
        tail.append((0.067 + 0.004 * math.sin(t * 6), -0.0 - 0.13 * t, max(0.0015, R * (1 - t) ** 3 * 2 - 0.0 if t < 0.3 else 0.0015)))
    bm = bmesh.new(); prev = None
    for (px, py, pz) in tail:
        a = bm.verts.new((px - Lr / 2 * 0.86, py, pz)); b = bm.verts.new((px + Lr / 2 * 0.86, py, pz))
        if prev: bm.faces.new((prev[0], prev[1], b, a))
        prev = (a, b)
    o = P.bm_object('Tail', bm, lin)
    so = o.modifiers.new('t', 'SOLIDIFY'); so.thickness = 0.0012
    objs.append(o)
    return objs


# ---------------------------------------------------------------- rations: three cloth-wrapped parcels tied with twine
def rations(P, clay):
    canvas = P.clay_mat() if clay else _noise_bump_mat(P, 'Canvas', (0.44, 0.33, 0.20), .9, bump=(260, .9, .0008), var=(14, .72))
    twine = P.clay_mat() if clay else _noise_bump_mat(P, 'Twine', (0.62, 0.50, 0.32), .8, bump=(900, .6, .0004), var=(60, .8))
    objs = []
    def parcel(c, size, yaw):
        sx, sy, sz = size
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.022, segments=5, affect='EDGES')
        bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=2, use_grid_fill=True)
        rng = np.random.default_rng(abs(int(c[0] * 1000)) + 7)
        for v in bm.verts:
            p = Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
            p.z *= 1 + 0.05 * math.sin(p.x * 60) * (p.z > 0)              # puffy, slightly wrinkled cloth
            p.x += 0.0025 * math.sin(p.z * 140 + p.y * 40); p.y += 0.0025 * math.sin(p.z * 120 + p.x * 50)   # creases on the sides
            p += Vector(rng.normal(0, 0.0012, 3))
            p.rotate(Matrix.Rotation(yaw, 3, 'Z'))
            v.co = p + Vector(c)
        o = P.bm_object('Parcel', bm, canvas); objs.append(o)
        # twine: once around the long way, once around the short way, knot on top
        for axis in ('x', 'y'):
            pts = []
            for k in range(48):
                a = 2 * math.pi * k / 48
                if axis == 'x':
                    p = Vector((0.0, (sy / 2 + 0.003) * math.cos(a), (sz / 2 + 0.003) * math.sin(a)))
                else:
                    p = Vector(((sx / 2 + 0.003) * math.cos(a), 0.0, (sz / 2 + 0.003) * math.sin(a)))
                # squarish loop hugging the parcel
                if axis == 'x': p.y = max(-sy / 2 - 0.003, min(sy / 2 + 0.003, p.y * 1.4)); p.z = max(-sz / 2 - 0.003, min(sz / 2 + 0.003, p.z * 1.4))
                else: p.x = max(-sx / 2 - 0.003, min(sx / 2 + 0.003, p.x * 1.4)); p.z = max(-sz / 2 - 0.003, min(sz / 2 + 0.003, p.z * 1.4))
                p.rotate(Matrix.Rotation(yaw, 3, 'Z')); pts.append(p + Vector(c))
            objs.append(tube(P, twine, pts, 0.0022, 6, 'Twine', closed=True))
        k = Vector((0, 0, sz / 2 + 0.006)); k.rotate(Matrix.Rotation(yaw, 3, 'Z'))
        objs.append(sphere(P, twine, tuple(Vector(c) + k), 0.007, 12, 1.0))
    parcel((-0.075, 0.0, 0.032), (0.14, 0.10, 0.064), 0.08)
    parcel((0.08, 0.01, 0.032), (0.14, 0.10, 0.064), -0.12)
    parcel((0.0, 0.0, 0.098), (0.15, 0.105, 0.066), 0.35)
    return objs


def build(name, P, clay):
    return {'shield': shield, 'hatchet': hatchet, 'bandages': bandages, 'rations': rations}[name](P, clay)
