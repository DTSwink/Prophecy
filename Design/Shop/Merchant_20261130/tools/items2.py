"""New shop items built procedurally: longsword, traveler's pack, leather jerkin, hooded cloak.
Each build returns mesh objects in their own frame: Z up, front facing -Y, standing on z = 0."""
import bpy, bmesh, math
import numpy as np
from mathutils import Vector, Matrix
import props_shop as PS

pi = math.pi


def sgnpow(x, p): return math.copysign(abs(x) ** p, x)
def lerp(a, b, t): return a + (b - a) * t
def clamp(x, a=0.0, b=1.0): return max(a, min(b, x))
def smooth(t): t = clamp(t); return t * t * (3 - 2 * t)


def curve(keys):
    """Smooth interpolation through (x, y) keys (monotone x)."""
    xs = np.array([k[0] for k in keys], float); ys = np.array([k[1] for k in keys], float)
    def f(x):
        x = float(np.clip(x, xs[0], xs[-1])); i = int(np.clip(np.searchsorted(xs, x) - 1, 0, len(xs) - 2))
        t = (x - xs[i]) / (xs[i + 1] - xs[i])
        m0 = (ys[i + 1] - ys[i - 1]) / (xs[i + 1] - xs[i - 1]) if i > 0 else (ys[1] - ys[0]) / (xs[1] - xs[0])
        m1 = (ys[i + 2] - ys[i]) / (xs[i + 2] - xs[i]) if i < len(xs) - 2 else (ys[-1] - ys[-2]) / (xs[-1] - xs[-2])
        h = xs[i + 1] - xs[i]; t2, t3 = t * t, t * t * t
        return (2 * t3 - 3 * t2 + 1) * ys[i] + (t3 - 2 * t2 + t) * h * m0 + (-2 * t3 + 3 * t2) * ys[i + 1] + (t3 - t2) * h * m1
    return f


def grid(bm, f, nu, nv, wrap=False, keep=None):
    """Quad grid from f(u, v) -> Vector with u, v in 0..1. wrap closes the u direction. keep(u, v) filters faces by their centre."""
    du = 1.0 / (nu if wrap else nu - 1); dv = 1.0 / (nv - 1)
    V = [[bm.verts.new(f(i * du, j * dv)) for j in range(nv)] for i in range(nu)]
    for i in range(nu if wrap else nu - 1):
        for j in range(nv - 1):
            if keep and not keep((i + .5) * du, (j + .5) * dv): continue
            bm.faces.new((V[i][j], V[(i + 1) % nu][j], V[(i + 1) % nu][j + 1], V[i][j + 1]))
    loose = [v for v in bm.verts if not v.link_faces]
    if loose: bmesh.ops.delete(bm, geom=loose, context='VERTS')
    return V


def finish(ob, solid=0.0, subsurf=0, offset=0.0, disp=None, smooth_shade=True):
    if solid:
        m = ob.modifiers.new('Solid', 'SOLIDIFY'); m.thickness = solid; m.offset = offset
    if subsurf:
        m = ob.modifiers.new('Sub', 'SUBSURF'); m.levels = subsurf; m.render_levels = subsurf
    if disp:   # (strength, noise size[, crease strength, crease size])
        tex = bpy.data.textures.new('Disp', 'CLOUDS'); tex.noise_scale = disp[1]; tex.noise_depth = 2
        m = ob.modifiers.new('Disp', 'DISPLACE'); m.texture = tex; m.strength = disp[0]; m.mid_level = .5; m.texture_coords = 'GLOBAL'
        if len(disp) > 2:
            t2 = bpy.data.textures.new('Crease', 'MARBLE'); t2.noise_scale = disp[3]; t2.turbulence = 9; t2.noise_depth = 2; t2.marble_type = 'SHARP'
            m = ob.modifiers.new('Crease', 'DISPLACE'); m.texture = t2; m.strength = disp[2]; m.mid_level = .75; m.texture_coords = 'GLOBAL'
    return ob


def mat_worn(P, name, dark, mid, light, rough=.85, scale=6.0, fine=700, bump=(.6, .0008), wear=1.0):
    """Mottled cloth or hide: blotchy colour, lighter on raised edges, darker in hollows."""
    m, nt, out = P.node_mat(name); N = nt.nodes; Lk = nt.links.new
    b = N.new('ShaderNodeBsdfPrincipled'); Lk(b.outputs[0], out.inputs[0]); tc = N.new('ShaderNodeTexCoord')
    def noise(sc_, det, rgh=.55):
        n = N.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = sc_; n.inputs['Detail'].default_value = det; n.inputs['Roughness'].default_value = rgh
        Lk(tc.outputs['Object'], n.inputs['Vector']); return n
    n1 = noise(scale, 9, .62); ramp = N.new('ShaderNodeValToRGB'); e = ramp.color_ramp.elements
    e[0].position = .30; e[0].color = (*dark, 1); e[1].position = .74; e[1].color = (*light, 1); k = ramp.color_ramp.elements.new(.52); k.color = (*mid, 1)
    Lk(n1.outputs['Fac'], ramp.inputs['Fac'])
    n2 = noise(scale * 11, 5); mr = N.new('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = .3; mr.inputs['From Max'].default_value = .7; mr.inputs['To Min'].default_value = .74; mr.inputs['To Max'].default_value = 1.08
    Lk(n2.outputs['Fac'], mr.inputs['Value'])
    geo = N.new('ShaderNodeNewGeometry'); pr = N.new('ShaderNodeMapRange'); pr.inputs['From Min'].default_value = .44; pr.inputs['From Max'].default_value = .58
    pr.inputs['To Min'].default_value = 1 - .42 * wear; pr.inputs['To Max'].default_value = 1 + .42 * wear; Lk(geo.outputs['Pointiness'], pr.inputs['Value'])
    mul = N.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'; Lk(mr.outputs[0], mul.inputs[0]); Lk(pr.outputs[0], mul.inputs[1])
    mx = N.new('ShaderNodeVectorMath'); mx.operation = 'SCALE'; Lk(ramp.outputs['Color'], mx.inputs[0]); Lk(mul.outputs[0], mx.inputs['Scale'])
    Lk(mx.outputs[0], b.inputs['Base Color'])
    rr = N.new('ShaderNodeMapRange'); rr.inputs['From Min'].default_value = .44; rr.inputs['From Max'].default_value = .58; rr.inputs['To Min'].default_value = min(1, rough + .08); rr.inputs['To Max'].default_value = rough - .2
    Lk(geo.outputs['Pointiness'], rr.inputs['Value']); Lk(rr.outputs[0], b.inputs['Roughness'])
    n3 = noise(fine, 6); bp = N.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump[0]; bp.inputs['Distance'].default_value = bump[1]
    Lk(n3.outputs['Fac'], bp.inputs['Height']); Lk(bp.outputs[0], b.inputs['Normal'])
    return m


def stitches(P, mat, pts, nrm, step=.011, length=.0062, lift=.0005, name='Stitch'):
    """Short thread dashes along a path lying on a surface."""
    bm = bmesh.new(); acc = 0.0
    for a, b_ in zip(pts[:-1], pts[1:]):
        d = (b_ - a); L = d.length
        if L < 1e-6: continue
        t = d / L; pos = step - acc
        while pos < L:
            c = a + t * pos; n = nrm(c); side = t.cross(n).normalized(); n2 = side.cross(t).normalized()
            M = Matrix((t, side, n2)).transposed().to_4x4(); M.translation = c + n2 * lift
            bmesh.ops.create_cube(bm, size=1.0, matrix=M @ Matrix.Diagonal((length, .0017, .0016, 1)))
            pos += step
        acc = (acc + L) % step
    return P.bm_object(name, bm, mat, False)


def ribbon(P, mat, pts, width, wdir, name='Strap', closed=False):
    """A flat band along a polyline; wdir gives the width direction (a Vector or a function of index)."""
    bm = bmesh.new(); n = len(pts); L = []; R = []
    for i, p in enumerate(pts):
        w = Vector(wdir(i) if callable(wdir) else wdir).normalized() * (width / 2)
        L.append(bm.verts.new(Vector(p) - w)); R.append(bm.verts.new(Vector(p) + w))
    for i in range(n if closed else n - 1):
        j = (i + 1) % n; bm.faces.new((L[i], R[i], R[j], L[j]))
    return P.bm_object(name, bm, mat)


def rect_ring(P, mat, c, ax, ay, w, h, r, name='Buckle', seg=8, corner=4):
    """A rounded rectangular wire frame (buckle) centred at c in the plane spanned by ax, ay."""
    ax = Vector(ax).normalized(); ay = Vector(ay).normalized(); c = Vector(c); pts = []; cr = min(w, h) * .22
    for k, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        cx, cy = sx * (w / 2 - cr), sy * (h / 2 - cr)
        for s in range(corner + 1):
            a = pi / 2 * k + pi / 2 * s / corner
            pts.append(c + ax * (cx + cr * math.cos(a)) + ay * (cy + cr * math.sin(a)))
    return PS.tube(P, mat, pts, r, seg=seg, name=name, closed=True)


def catmull(pts, n=10):
    pts = [Vector(p) for p in pts]; out = []
    for i in range(len(pts) - 1):
        p0 = pts[max(i - 1, 0)]; p1 = pts[i]; p2 = pts[i + 1]; p3 = pts[min(i + 2, len(pts) - 1)]
        for k in range(n):
            t = k / n; t2 = t * t; t3 = t2 * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    out.append(pts[-1]); return out


# ---------------------------------------------------------------- materials
def mat_cloth(P, name, col, rough=.9, bump=(900, .5, .0006), var=(7, .62)):
    return P.principled(name, col, 0, rough, bump=((bump[0],) * 3, bump[1], bump[2]), base_var=((var[0],) * 3, var[1]))
def mat_leather(P, name, col, rough=.52):
    return P.principled(name, col, 0, rough, bump=((260,) * 3, .35, .0007), base_var=((14,) * 3, .6), rough_tex=((30,) * 3, rough - .12, rough + .14))
def mat_brass(P): return P.principled('Brass', (0.80, 0.56, 0.20), 1, .3, base_var=((40,) * 3, .75), rough_tex=((60,) * 3, .2, .45))
def mat_steel(P): return P.principled('Steel', (0.72, 0.73, 0.75), 1, .22, rough_tex=((6, 6, 90), .14, .36), bump=((8, 8, 400), .06, .0002))
def mat_darksteel(P): return P.principled('DarkSteel', (0.30, 0.29, 0.28), 1, .38, bump=((90,) * 3, .25, .0006), base_var=((12,) * 3, .6), rough_tex=((40,) * 3, .28, .5))


# ================================================================ longsword (stands point down)
def longsword(P, clay):
    steel = mat_steel(P); dark = mat_darksteel(P); grip_m = mat_leather(P, 'Grip', (0.11, 0.05, 0.025), .6); brass = mat_brass(P)
    BL, GW = 0.86, 0.026           # blade length, half width at the guard
    z0 = 0.02                      # tip height
    def hw(t):                     # half width along the blade, t = 0 at guard, 1 at tip
        if t > .86: return lerp(GW * .62, 0.0006, ((t - .86) / .14) ** 1.25)
        return lerp(GW, GW * .62, t / .86)
    def ht(t): return lerp(.0030, .0012, t) if t < .97 else lerp(.0012, .0003, (t - .97) / .03)
    bm = bmesh.new(); rings = []; N = 60
    for i in range(N + 1):
        t = i / N; z = z0 + BL * (1 - t); w = hw(t); th = ht(t); ful = clamp(1 - t / .62) ** .5   # fuller fades out
        sec = [(-w, 0), (-w * .42, th), (-w * .16, th * lerp(1, .45, ful)), (w * .16, th * lerp(1, .45, ful)), (w * .42, th), (w, 0),
               (w * .42, -th), (w * .16, -th * lerp(1, .45, ful)), (-w * .16, -th * lerp(1, .45, ful)), (-w * .42, -th)]
        rings.append([bm.verts.new((x, y, z)) for x, y in sec])
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(10): bm.faces.new((a[k], a[(k + 1) % 10], b[(k + 1) % 10], b[k]))
    bm.faces.new(rings[0]); bm.faces.new(list(reversed(rings[-1])))
    blade = P.bm_object('Blade', bm, steel, True, 28)
    zg = z0 + BL                  # guard
    bm = bmesh.new(); prof = []
    for i in range(33):
        s = i / 32 * 2 - 1; x = s * .115; k = abs(s)
        prof.append((x, lerp(.011, .0065, k ** 1.5), lerp(.0085, .0055, k), -.012 * k * k))   # x, half height, half depth, droop
    rings = []
    for x, hh, hd, dz in prof:
        rings.append([bm.verts.new((x, hd * sgnpow(math.cos(a), .6), zg + .010 + dz + hh * sgnpow(math.sin(a), .6))) for a in [2 * pi * k / 12 for k in range(12)]])
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(12): bm.faces.new((a[k], a[(k + 1) % 12], b[(k + 1) % 12], b[k]))
    bm.faces.new(rings[0]); bm.faces.new(list(reversed(rings[-1])))
    guard = finish(P.bm_object('Guard', bm, dark), subsurf=1)
    ends = [PS.sphere(P, dark, (sx * .118, 0, zg - .002), .0105, 16) for sx in (-1, 1)]
    bm = bmesh.new()             # grip, turned around Z
    gp = [(zg + .020, .0125), (zg + .05, .0138), (zg + .10, .0128), (zg + .16, .0112), (zg + .178, .0118)]
    f = curve(gp); rings = []
    for i in range(41):
        z = lerp(gp[0][0], gp[-1][0], i / 40); r = f(z) + .0009 * math.sin((z - zg) * 2 * pi / .0125)   # cord wrap ridges
        rings.append([bm.verts.new((r * math.cos(a), r * .86 * math.sin(a), z)) for a in [2 * pi * k / 20 for k in range(20)]])
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(20): bm.faces.new((a[k], a[(k + 1) % 20], b[(k + 1) % 20], b[k]))
    grip = P.bm_object('Grip', bm, grip_m)
    bm = bmesh.new()             # wheel pommel: a disc facing front
    zp = zg + .205; prof = [(-.011, 0), (-.011, .019), (-.0085, .026), (-.004, .0285), (.004, .0285), (.0085, .026), (.011, .019), (.011, 0)]
    rings = []
    for y, r in prof:
        rings.append([bm.verts.new((r * math.cos(a), y, zp + r * math.sin(a))) for a in [2 * pi * k / 32 for k in range(32)]] if r > 0 else [bm.verts.new((0, y, zp))])
    for a, b in zip(rings[:-1], rings[1:]):
        if len(a) == 1:
            for k in range(32): bm.faces.new((a[0], b[k], b[(k + 1) % 32]))
        elif len(b) == 1:
            for k in range(32): bm.faces.new((a[k], b[0], a[(k + 1) % 32]))
        else:
            for k in range(32): bm.faces.new((a[k], a[(k + 1) % 32], b[(k + 1) % 32], b[k]))
    pommel = P.bm_object('Pommel', bm, dark, True, 40)
    ferr = [PS.tube(P, brass, [(0, 0, zg + .019), (0, 0, zg + .025)], .0145, 20, 'Ferrule'), PS.tube(P, brass, [(0, 0, zg + .174), (0, 0, zg + .181)], .013, 20, 'Ferrule')]
    studs = [PS.sphere(P, brass, (0, sy * .0118, zp), .006, 12, .6) for sy in (-1, 1)]
    return [blade, guard, grip, pommel] + ends + ferr + studs


# ================================================================ traveler's pack
class SQ:
    """Superquadric |x/a|^n1 + |y/b|^n1 )^(n2/n1) + |z/c|^n2 = 1 about a centre."""
    def __init__(s, c, a, b, cz, n1=3.2, n2=3.0): s.c = Vector(c); s.h = (a, b, cz); s.n1 = n1; s.n2 = n2
    def F(s, p):
        q = p - s.c; a, b, c = s.h
        return (abs(q.x / a) ** s.n1 + abs(q.y / b) ** s.n1) ** (s.n2 / s.n1) + abs(q.z / c) ** s.n2
    def hit(s, o, d):
        """Point where the ray o + t d (o inside) meets the surface."""
        lo, hi = 0.0, 2.0
        for _ in range(40):
            mid = (lo + hi) / 2
            if s.F(o + d * mid) < 1: lo = mid
            else: hi = mid
        return o + d * lo
    def normal(s, p):
        e = 1e-4; g = Vector((s.F(p + Vector((e, 0, 0))) - s.F(p - Vector((e, 0, 0))), s.F(p + Vector((0, e, 0))) - s.F(p - Vector((0, e, 0))), s.F(p + Vector((0, 0, e))) - s.F(p - Vector((0, 0, e)))))
        return g.normalized()
    def uv(s, u, v):
        a, b, c = s.h; cu, su = math.cos(u), math.sin(u); cv, sv = math.cos(v), math.sin(v)
        return s.c + Vector((a * sgnpow(cv, 2 / s.n2) * sgnpow(cu, 2 / s.n1), b * sgnpow(cv, 2 / s.n2) * sgnpow(su, 2 / s.n1), c * sgnpow(sv, 2 / s.n2)))
    def mesh(s, bm, nu=48, nv=28, vmin=-pi / 2, vmax=pi / 2, warp=None):
        w = warp or (lambda p: p); rings = []
        for j in range(nv + 1):
            v = lerp(vmin, vmax, j / nv)
            if abs(abs(v) - pi / 2) < 1e-6: rings.append([bm.verts.new(w(s.uv(0, v)))])
            else: rings.append([bm.verts.new(w(s.uv(2 * pi * i / nu, v))) for i in range(nu)])
        for a, b in zip(rings[:-1], rings[1:]):
            if len(a) == 1:
                for i in range(nu): bm.faces.new((a[0], b[i], b[(i + 1) % nu]))
            elif len(b) == 1:
                for i in range(nu): bm.faces.new((a[i], b[0], a[(i + 1) % nu]))
            else:
                for i in range(nu): bm.faces.new((a[i], a[(i + 1) % nu], b[(i + 1) % nu], b[i]))


def pack(P, clay):
    canvas = mat_worn(P, 'Canvas', (0.105, 0.026, 0.006), (0.33, 0.100, 0.020), (0.58, 0.235, 0.065), .86, 8.0, wear=1.25)
    flapm = mat_worn(P, 'FlapCanvas', (0.100, 0.024, 0.006), (0.31, 0.092, 0.018), (0.56, 0.22, 0.060), .82, 9.0, wear=1.25)
    leather = mat_worn(P, 'Strap', (0.060, 0.018, 0.006), (0.150, 0.048, 0.014), (0.30, 0.115, 0.036), .55, 14.0, fine=300, bump=(.4, .0006), wear=.8)
    thread = P.principled('Thread', (0.55, 0.36, 0.17), 0, .8)
    wool = mat_worn(P, 'Bedroll', (0.150, 0.040, 0.010), (0.40, 0.135, 0.032), (0.66, 0.30, 0.090), .95, 10.0, fine=450, bump=(.9, .0015), wear=1.2)
    brass = mat_brass(P)
    A, B, C = .232, .150, .196
    body = SQ((0, 0, C), A, B, C, 4.2, 3.4)
    def warp(p):   # sack shape: fuller low, narrower at the top, a slight forward belly
        t = p.z / (2 * C); s = lerp(1.04, .90, smooth(t)); belly = .014 * math.sin(pi * clamp(t / .7)) * (1 if p.y < 0 else .3)
        return Vector((p.x * s, p.y * s - belly * (1 if p.y < 0 else 0), p.z))
    out = []
    bm = bmesh.new(); body.mesh(bm, 72, 40, warp=warp)
    out.append(finish(P.bm_object('PackBody', bm, canvas), subsurf=1, disp=(.020, .10, .016, .15)))
    # anything lying on the body: a point given by x and an angle phi in the YZ plane (0 = front, 90 = top, 180 = back)
    def on_body(x, phi, off):
        o = Vector((x, 0, C)); d = Vector((0, -math.cos(phi), math.sin(phi))) * .3
        p = body.hit(o, d); n = body.normal(p)
        return warp(p + n * off)
    # the big flap: over the top and down the front
    XF = A * .86; P0, P1 = math.radians(-2), math.radians(132)
    def flap(u, v):
        vr = .17; w = 1 - .30 * (1 - math.sqrt(max(0.0, 1 - (1 - min(v / vr, 1)) ** 2)))     # the two lower corners are rounded
        x = lerp(-XF, XF, u) * w; phi = lerp(P0, P1, v)
        lift = .007 + .011 * math.exp(-((math.degrees(phi) - 8) / 22) ** 2)      # the lower lip stands off the body
        return on_body(x, phi, lift)
    bm = bmesh.new(); grid(bm, flap, 33, 49)
    out.append(finish(P.bm_object('Flap', bm, flapm), solid=.007, subsurf=1, offset=1, disp=(.008, .07, .008, .13)))
    edge = [flap(0, 1 - k / 40) for k in range(41)] + [flap(k / 24, 0) for k in range(1, 24)] + [flap(1, k / 40) for k in range(41)]
    nrm = lambda p: (p - Vector((p.x * .9, 0, C))).normalized()
    out.append(PS.tube(P, leather, [p + nrm(p) * .0085 for p in edge], .0042, 8, 'FlapPiping'))
    seam = [flap(.055, 1 - k / 60 * .93) for k in range(61)] + [flap(.055 + .89 * k / 30, .075) for k in range(1, 30)] + [flap(.945, .07 + k / 60 * .93) for k in range(61)]
    out.append(stitches(P, thread, [p + nrm(p) * .0108 for p in seam], nrm))
    # centre strap with a square buckle
    def strap(u, v):
        x = lerp(-.021, .021, u); phi = lerp(math.radians(-46), math.radians(128), v); d = math.degrees(phi)
        off = (.017 + .011 * math.exp(-((d - 8) / 22) ** 2)) if d > -2 else lerp(.004, .018, clamp((d + 46) / 42))
        return on_body(x, phi, off)
    bm = bmesh.new(); grid(bm, strap, 5, 60)
    out.append(finish(P.bm_object('FrontStrap', bm, leather), solid=.004, subsurf=1, offset=1))
    pb = on_body(0, math.radians(-12), .026); nb = (pb - on_body(0, math.radians(-12), .0)).normalized(); up = (on_body(0, math.radians(-5), .026) - on_body(0, math.radians(-19), .026)).normalized()
    out.append(rect_ring(P, brass, pb, Vector((1, 0, 0)), up, .060, .050, .0042))
    out.append(PS.tube(P, brass, [pb - up * .025 + nb * .001, pb + up * .004 + nb * .005], .0026, 8, 'Prong'))
    def keeper(u, v):
        x = lerp(-.027, .027, u); phi = lerp(math.radians(-34), math.radians(-28), v); return on_body(x, phi, .0165)
    bm = bmesh.new(); grid(bm, keeper, 7, 3)
    out.append(finish(P.bm_object('Keeper', bm, leather), solid=.003, subsurf=1, offset=1))
    # side pockets with their own flap, strap and buckle
    for sx in (-1, 1):
        pc = Vector((sx * (A * 1.01), -.018, .128)); pk = SQ(pc, .050, .088, .098, 3.2, 3.2)
        bm = bmesh.new(); pk.mesh(bm, 32, 18)
        out.append(finish(P.bm_object('Pocket', bm, canvas), subsurf=1, disp=(.007, .06, .004, .12)))
        lid = SQ(pc + Vector((0, 0, .004)), .050 * 1.13, .088 * 1.08, .098 * 1.06, 3.2, 3.2)
        bm = bmesh.new(); lid.mesh(bm, 32, 10, vmin=math.radians(8), vmax=pi / 2)
        out.append(finish(P.bm_object('PocketFlap', bm, flapm), solid=.005, subsurf=1, offset=1, disp=(.004, .05)))
        def pstrap(u, v, sx=sx, pk=pk, lid=lid, pc=pc):
            y = pc.y + lerp(-.011, .011, u); psi = lerp(math.radians(-38), math.radians(80), v)
            o = Vector((pc.x, y, pc.z)); d = Vector((sx * math.cos(psi), 0, math.sin(psi))) * .2
            s_ = lid if psi > math.radians(8) else pk
            p = s_.hit(o, d); return p + s_.normal(p) * (.008 if psi > math.radians(8) else .004)
        bm = bmesh.new(); grid(bm, pstrap, 4, 26)
        out.append(finish(P.bm_object('PocketStrap', bm, leather), solid=.003, subsurf=1, offset=1))
        pbk = pstrap(.5, .40) + Vector((sx * .004, 0, 0))
        out.append(rect_ring(P, brass, pbk, Vector((0, 1, 0)), Vector((0, 0, 1)), .034, .028, .0028, name='PocketBuckle'))
    # bedroll: a blanket rolled into a spiral, lying across the top
    R, r0, turns, LEN = .094, .012, 3.9, .56
    zc = 2 * C + R - .010; yc = .016; rng = np.random.default_rng(4)
    wob = [.0035 * math.sin(k * .21) + .002 * math.sin(k * .57 + 1) for k in range(200)]
    def roll(u, v):
        th = u * turns * 2 * pi; r = lerp(r0, R, u ** .92) + .0025 * math.sin(th * 3.1 + v * 9) * u
        k = int(u * 149); end = (LEN / 2 + wob[k]) * (1 if v > .5 else -1) if v in (0.0, 1.0) else 0
        x = lerp(-LEN / 2, LEN / 2, v) + (end - lerp(-LEN / 2, LEN / 2, v) if v in (0.0, 1.0) else 0)
        a = -th + turns * 2 * pi - pi * .36     # the loose outer edge ends low at the back, against the pack
        sag = -.012 * (2 * v - 1) ** 2 + .020 * (2 * v - 1)          # it lies a little askew
        return Vector((x, yc + r * math.cos(a), zc + sag + r * math.sin(a)))
    bm = bmesh.new(); grid(bm, roll, 150, 19)
    out.append(finish(P.bm_object('Bedroll', bm, wool), solid=.0125, subsurf=0, offset=0, disp=(.007, .05, .004, .12)))
    for sx in (-1, 1):   # two straps hold it down
        x = sx * .150; zs_ = zc - .012 * (2 * (x / LEN + .5) - 1) ** 2 + .020 * (2 * (x / LEN + .5) - 1); pts = []
        for k in range(40):
            a = 2 * pi * k / 40; pts.append(Vector((x, yc + (R + .0075) * math.cos(a), zs_ + (R + .0075) * math.sin(a))))
        ctr = Vector((x, yc, zc))
        rb = ribbon(P, leather, pts, .030, Vector((1, 0, 0)), 'RollStrap', closed=True)
        out.append(finish(rb, solid=.004, subsurf=1, offset=1))
        a = math.radians(-52); pbk = Vector((x, yc + (R + .012) * math.cos(a) * -1, zs_ + (R + .012) * math.sin(-a)))
        tang = Vector((0, math.sin(a) * -1 * -1, math.cos(a))).normalized()
        out.append(rect_ring(P, brass, pbk, Vector((1, 0, 0)), Vector((0, -math.sin(-a), -math.cos(a) * -1)).normalized(), .040, .030, .003, name='RollBuckle'))
    # shoulder straps down the back
    for sx in (-1, 1):
        pts = catmull([warp(Vector((sx * .090, B * .88, .365))), Vector((sx * .108, B + .044, .30)), Vector((sx * .140, B + .054, .19)), Vector((sx * .176, B + .032, .10)), warp(Vector((sx * .188, B * .80, .06)))], 9)
        rb = ribbon(P, leather, pts, .046, Vector((1, 0, .15 * sx)), 'ShoulderStrap')
        out.append(finish(rb, solid=.006, subsurf=1, offset=0))
    return out


# ================================================================ leather jerkin (worn by nobody)
def jerkin(P, clay):
    leather = mat_leather(P, 'JerkinLeather', (0.155, 0.060, 0.022), .48)
    trim = mat_leather(P, 'JerkinTrim', (0.065, 0.026, 0.012), .42)
    cord = mat_cloth(P, 'Cord', (0.38, 0.26, 0.13), .8, bump=(1500, .4, .0004), var=(30, .8))
    brass = mat_brass(P)
    ZA, ZV = .40, .385                       # armpit height, where the neck V starts
    SN, ST = (.074, .615), (.186, .566)      # shoulder seam: neck end, arm end (x, z)
    a_f = curve([(0, .190), (.10, .176), (.21, .166), (.32, .186), (.40, .200), (.50, .204), (.62, .200)])     # half width
    b_f = curve([(0, .128), (.21, .112), (.40, .132), (.52, .122), (.62, .105)])                                # half depth
    GAP = .011
    def seam_z(x): return SN[1] + (abs(x) - SN[0]) * (ST[1] - SN[1]) / (ST[0] - SN[0]) if abs(x) > SN[0] else SN[1]
    def x_out(z):
        if z <= ZA: return a_f(z)
        t = (z - ZA) / (ST[1] - ZA); return lerp(a_f(ZA), ST[0], t) - .050 * math.sin(pi * clamp(t)) ** .9
    def x_in(z, front):
        if front: return GAP / 2 if z < ZV else lerp(GAP / 2, SN[0], ((z - ZV) / (SN[1] - ZV)) ** 1.15)
        zb = SN[1] - .028
        return 0 if z < zb else SN[0] * math.sin(pi / 2 * (z - zb) / (SN[1] - zb))
    def depth(x, z, front):
        e = math.sqrt(max(0.0, 1 - (x / a_f(z)) ** 2)); d = clamp((seam_z(x) - z) / .075)
        g = math.sqrt(max(0.0, 1 - (1 - d) ** 2))
        chest = 1 + (.10 * math.exp(-((z - .43) / .09) ** 2) if front else .04 * math.exp(-((z - .47) / .1) ** 2))
        return b_f(z) * e * g * chest
    def panel(front, sx):
        def f(s, t):
            z = t * lerp(SN[1], ST[1], s); xi = x_in(z, front); xo = x_out(z); x = lerp(xi, xo, s)
            y = depth(x, z, front) * (-1 if front else 1)
            flare = .012 * (1 - smooth(z / .12))                       # the skirt kicks out a little at the hem
            return Vector((sx * x * (1 + flare / .19), y * (1 + flare / .12), z))
        return f
    bm = bmesh.new()
    for front in (True, False):
        for sx in (1, -1): grid(bm, panel(front, sx), 22, 50)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.0016)
    out = [finish(P.bm_object('Jerkin', bm, leather), solid=.0045, subsurf=1, offset=1, disp=(.004, .08))]
    # piping along the armholes, the neck and the hem
    for sx in (1, -1):
        f, b = panel(True, sx), panel(False, sx)
        t0 = ZA / ST[1]
        arm = [f(1, lerp(t0, 1, k / 22)) for k in range(23)] + [b(1, lerp(1, t0, k / 22)) for k in range(1, 23)]
        out.append(PS.tube(P, trim, arm, .0048, 8, 'ArmPiping', closed=True))
    neck = [panel(True, 1)(0, lerp(0, 1, k / 44)) for k in range(45)] + [panel(False, 1)(0, lerp(1, (SN[1] - .028) / SN[1], k / 10)) for k in range(1, 11)] \
         + [panel(False, -1)(0, lerp((SN[1] - .028) / SN[1], 1, k / 10)) for k in range(1, 11)] + [panel(True, -1)(0, lerp(1, 0, k / 44)) for k in range(1, 45)]
    out.append(PS.tube(P, trim, neck, .0045, 8, 'NeckPiping'))
    hem = []
    for front, sx, rev in ((True, 1, False), (False, 1, True), (False, -1, False), (True, -1, True)):
        seq = [panel(front, sx)(k / 24, 0) for k in range(25)]
        hem += (list(reversed(seq)) if rev else seq)[:-1]
    hem.append(panel(True, -1)(0, 0))
    out.append(PS.tube(P, trim, hem, .0048, 8, 'HemPiping'))
    # lacing across the front opening
    zs = [lerp(.105, .365, k / 6) for k in range(7)]; ex = .024
    def fr(x, z): return Vector((x, -depth(abs(x), z, True) - .0065, z))
    pts = []
    for k, z in enumerate(zs):
        s = 1 if k % 2 == 0 else -1
        pts += [fr(-s * ex, z), fr(s * ex, z)] if k else [fr(s * ex, z)]
        if k < len(zs) - 1: pass
    lace = []
    for k in range(len(zs) - 1):   # two cords crossing
        z0_, z1_ = zs[k], zs[k + 1]
        for s in (1, -1):
            out.append(PS.tube(P, cord, [fr(s * ex, z0_), fr(s * ex * .3, lerp(z0_, z1_, .35)) + Vector((0, -.003, 0)), fr(-s * ex * .3, lerp(z0_, z1_, .65)) + Vector((0, -.003 - .002 * (s > 0), 0)), fr(-s * ex, z1_)], .0017, 6, 'Lace'))
    for z in zs:
        for s in (1, -1):
            c = fr(s * ex, z) + Vector((0, .004, 0))
            ring = [c + Vector((.0052 * math.cos(a), 0, .0052 * math.sin(a))) for a in [2 * pi * k / 12 for k in range(12)]]
            out.append(PS.tube(P, brass, ring, .0016, 6, 'Eyelet', closed=True))
    for s in (1, -1):   # the loose ends hang from the top pair
        out.append(PS.tube(P, cord, catmull([fr(s * ex, zs[-1]), fr(s * ex * 1.1, zs[-1] - .03) + Vector((0, -.004, 0)), fr(s * ex * 1.5, zs[-1] - .075) + Vector((0, -.003, 0)), fr(s * ex * 1.3, zs[-1] - .105)], 6), .0017, 6, 'LaceEnd'))
    # belt
    ZB = .205
    def belt(u, v):
        th = u * 2 * pi; z = ZB + lerp(-.017, .017, v) - .006 * math.cos(th + pi / 2) * 0
        a = a_f(z) + .0062; b = (b_f(z)) + .0062
        x = a * math.cos(th); front = math.sin(th) < 0
        y = (depth(min(abs(x), a_f(z) * .999), z, front) + .0062) * (-1 if front else 1)
        return Vector((x, y, z))
    bm = bmesh.new(); grid(bm, belt, 96, 4, wrap=True)
    out.append(finish(P.bm_object('Belt', bm, trim), solid=.004, subsurf=1, offset=1))
    c = belt(.75 - .018, .5) + Vector((0, -.006, 0))
    out.append(rect_ring(P, brass, c, Vector((1, 0, 0)), Vector((0, 0, 1)), .046, .052, .0036, name='BeltBuckle'))
    out.append(PS.tube(P, brass, [c + Vector((-.021, -.001, 0)), c + Vector((.02, -.004, 0))], .0024, 8, 'BeltProng'))
    return out


# ================================================================ hooded cloak (worn by nobody)
def cloak(P, clay):
    wool = mat_cloth(P, 'CloakWool', (0.070, 0.105, 0.055), .93, bump=(650, .7, .0010), var=(6, .55))
    hemm = mat_cloth(P, 'CloakHem', (0.045, 0.07, 0.038), .9, bump=(650, .6, .0008), var=(6, .6))
    brass = mat_brass(P)
    ZN, ZT = 1.085, 1.435                      # neck height, hood tip
    # half width a(z) and half depth b(z), hem to hood tip
    a_f = curve([(0, .315), (.45, .268), (.86, .236), (.97, .218), (1.03, .165), (1.065, .098), (ZN, .072), (1.12, .084), (1.18, .108), (1.26, .119), (1.34, .104), (1.40, .062), (ZT, .004)])
    b_f = curve([(0, .285), (.45, .215), (.86, .140), (.97, .122), (1.03, .104), (1.065, .086), (ZN, .078), (1.12, .096), (1.18, .128), (1.26, .142), (1.34, .128), (1.40, .078), (ZT, .004)])
    yc_f = curve([(0, .02), (.9, .0), (ZN, -.004), (1.2, .0), (1.34, .022), (ZT, .060)])   # the hood's point leans back
    TF = -pi / 2
    def dth(th): return (th - TF + pi) % (2 * pi) - pi
    def surf(u, v):
        th = u * 2 * pi; z = ZT * (1 - (1 - v) ** 1.0); z = lerp(0, ZT, v)
        k = clamp((.98 - z) / .98)                      # 0 at the shoulders, 1 at the hem
        ph = 8 * th + 1.3 + .5 * math.sin(3 * th + 1.0) + .35 * k * math.sin(2 * th)
        rid = 1 - abs(math.sin(ph / 2)) ** .75 * 2                      # rounded ridges with tight valleys, like hanging cloth
        fold = .70 * rid + .30 * math.cos(13 * th + 4.1 + 2.2 * k) + .22 * math.cos(5 * th + .7)
        amp = .20 * smooth(k * 1.25) ** 1.1
        a = a_f(z) * (1 + amp * fold); b = b_f(z) * (1 + amp * fold)
        d = abs(dth(th))
        if z > ZN + .03:                                 # the hood's rim pushes forward and out a little around the face
            rim = math.exp(-((d - math.radians(58)) / math.radians(26)) ** 2) * math.exp(-((z - 1.25) / .11) ** 2)
            a *= 1 + .10 * rim; b *= 1 + .16 * rim * (1 if math.sin(th) < 0 else 0)
        zz = z - (.022 * (.5 + .5 * fold) * smooth(k * 2 - 1) if z < .2 else 0) * (1 - z / .2 if z < .2 else 0)
        return Vector((a * math.cos(th), yc_f(z) + b * math.sin(th), max(zz, 0) if v > 0 else .012 * (.5 + .5 * fold)))
    def gap(z):   # half angle of the front opening below the clasp
        return math.radians(lerp(10.5, 1.2, smooth(z / 1.0))) if z < ZN - .035 else 0
    ZF, HF, WF = 1.250, .112, math.radians(66)
    def face(z):  # half angle of the face opening
        t = (z - ZF) / HF
        return WF * math.sqrt(1 - t * t) * (1 - .12 * t) if abs(t) < 1 else 0
    def keep(u, v):
        th = u * 2 * pi; z = lerp(0, ZT, v); d = abs(dth(th))
        return not (d < gap(z) or d < face(z))
    NU, NV = 176, 84
    bm = bmesh.new(); grid(bm, surf, NU, NV, wrap=True, keep=keep)
    bmesh.ops.remove_doubles(bm, verts=[v for v in bm.verts if v.co.z > ZT - .01], dist=.02)
    out = [finish(P.bm_object('Cloak', bm, wool), solid=.006, subsurf=0, offset=1, disp=(.005, .10))]
    # a rolled hem round the face opening and down both front edges
    def uv_of(th, z): return ((th % (2 * pi)) / (2 * pi), z / ZT)
    ring = []
    for k in range(72):
        ph = 2 * pi * k / 72; z = ZF + HF * .985 * math.sin(ph); t = (z - ZF) / HF
        w = WF * math.sqrt(max(0, 1 - t * t)) * (1 - .12 * t) + math.radians(1.6)
        th = TF + (w if math.cos(ph) >= 0 else -w)
        if abs(math.cos(ph)) < .05: th = TF + w * math.cos(ph) / .05 * (1 if True else 1)
        p = surf(*uv_of(th, z)); n = Vector((p.x, p.y - yc_f(z), 0)).normalized()
        ring.append(p + n * .004)
    out.append(PS.tube(P, hemm, ring, .0085, 10, 'HoodRim', closed=True))
    for s in (1, -1):
        edge = []
        for k in range(60):
            z = lerp(.004, ZN - .04, k / 59); th = TF + s * (gap(z) + math.radians(.7))
            p = surf(*uv_of(th, z)); edge.append(Vector((p.x, p.y - .002, max(p.z, .004))))
        out.append(PS.tube(P, hemm, edge, .0062, 8, 'FrontEdge'))
    # clasp: two brass discs and a short chain
    zc_ = ZN - .012; pts = []
    for s in (1, -1):
        th = TF + s * math.radians(17); p = surf(*uv_of(th, zc_)); n = Vector((p.x, p.y - yc_f(zc_), 0)).normalized(); c = p + n * .008
        bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=24, radius1=.019, radius2=.015, depth=.006)
        R_ = Vector((0, 0, 1)).rotation_difference(n).to_matrix().to_4x4()
        bmesh.ops.transform(bm, matrix=Matrix.Translation(c) @ R_, verts=bm.verts)
        out.append(P.bm_object('Clasp', bm, brass, True, 40)); out.append(PS.sphere(P, brass, c + n * .004, .0075, 12)); pts.append(c + n * .004)
    mid = (pts[0] + pts[1]) / 2 + Vector((0, -.006, -.016))
    out.append(PS.tube(P, brass, catmull([pts[0], mid, pts[1]], 8), .0028, 8, 'Chain'))
    return out


def build(name, P, clay):
    return {'longsword': longsword, 'pack': pack, 'jerkin': jerkin, 'cloak': cloak}[name](P, clay)
