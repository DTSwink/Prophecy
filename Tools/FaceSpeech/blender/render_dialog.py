"""Two Boss heads side by side, fixed camera: dialogue render (face deltas via shared PCA basis, wrinkle/colour map
weights per object, head/neck rotation from the tracks). Eevee on GPU by default.
usage: blender -b -P render_dialog.py -- <pack_dir> <boss.fbx> <out.mp4|out_dir> [res_x res_y] [still_frame]
env: FACE_ENGINE (EEVEE|CYCLES), FACE_SPP, FACE_WRINKLE_GAIN, FACE_SSS, FACE_DEVTYPES
"""
import bpy, numpy as np, sys, os, time
from mathutils import Vector, Matrix, Quaternion
a = sys.argv[sys.argv.index('--') + 1:]
PK, FBX, OUT = a[0], a[1], a[2]
RX, RY = (int(a[3]), int(a[4])) if len(a) > 4 else (1280, 720)
STILL = int(a[5]) if len(a) > 5 else None
ENGINE = os.environ.get('FACE_ENGINE', 'EEVEE'); SPP = int(os.environ.get('FACE_SPP', '24'))
GAIN = float(os.environ.get('FACE_WRINKLE_GAIN', '1'))
A = np.load(os.path.join(PK, os.environ.get('FACE_NPZ', 'dialog.npz')))
NAMES = [str(n) for n in A['names']]; bidx = A['bidx']; mu = A['mu'].astype(np.float32); basis = A['basis'].astype(np.float32)
NF = A['c_S1'].shape[0]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

chars = {}
for c in ('S1', 'S2'):
    before = set(bpy.data.objects)
    if hasattr(bpy.ops.wm, 'fbx_import'): bpy.ops.wm.fbx_import(filepath=FBX)
    else: bpy.ops.import_scene.fbx(filepath=FBX)
    new = [x for x in bpy.data.objects if x not in before]
    arm = [x for x in new if x.type == 'ARMATURE'][0]; o = [x for x in new if x.type == 'MESH'][0]
    chars[c] = dict(arm=arm, o=o)
# geometry info from the first (unmoved) character
o0 = chars['S1']['o']; me0 = o0.data
M0 = np.array(o0.matrix_world); inv = np.linalg.inv(M0[:3, :3]).astype(np.float32)
P = np.array([o0.matrix_world @ v.co for v in me0.vertices])
names_m = [m.name for m in me0.materials]
def verts_of(prefix):
    ids = [i for i, nm in enumerate(names_m) if nm.startswith(prefix)]
    return np.array(sorted({v for p in me0.polygons if p.material_index in ids for v in p.vertices}))
hv = verts_of('head'); tv = verts_of('teeth')
hc = Vector(P[hv].mean(0)); hh = np.ptp(P[hv][:, 2])
facing = 1 if P[tv][:, 1].mean() > hc.y else -1
fwd = Vector((0, facing, 0)); up = Vector((0, 0, 1)); right_c = fwd.cross(up)   # character's right
cam_right = -right_c   # camera looks back at the character: camera right = character left
SEP = float(os.environ.get('FACE_SEP', '0.2')); TURN = float(os.environ.get('FACE_TURN', '35'))
# S1 screen-left turns to its left (toward S2), S2 screen-right turns to its right
for c, side, turn in (('S1', -1, +TURN), ('S2', +1, -TURN)):
    arm = chars[c]['arm']
    arm.location = cam_right * (side * SEP)
    arm.rotation_euler = (0, 0, np.radians(turn))
    chars[c]['base'] = np.array([v.co[:] for v in chars[c]['o'].data.vertices], np.float32)
bpy.context.view_layer.update()
mid = hc  # centre between the two heads (they are placed symmetrically about the original head position)
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); cam.data.lens = float(os.environ.get('FACE_LENS', '70'))
sc.collection.objects.link(cam); sc.camera = cam
dist = float(os.environ.get('FACE_DIST', '1.5'))
cam.location = mid + fwd * dist + Vector((0, 0, 0.02)); cam.rotation_euler = (mid - cam.location).to_track_quat('-Z', 'Y').to_euler()
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (0.16, 0.17, 0.19, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 0.5
def area(name, pos, energy, size, col=(1, 1, 1), target=None):
    L = bpy.data.lights.new(name, 'AREA'); L.energy = energy; L.size = size; L.color = col
    lo = bpy.data.objects.new(name, L); sc.collection.objects.link(lo); lo.location = pos
    lo.rotation_euler = ((target or mid) - lo.location).to_track_quat('-Z', 'Y').to_euler()
# side/raking key from above camera-right, soft fill camera-left, rim behind
area('key', mid + fwd * 0.55 + cam_right * 0.75 + up * 0.75, 160, 0.35, (1.0, 0.98, 0.95))
area('fill', mid + fwd * 0.9 - cam_right * 0.8 + up * 0.05, 22, 1.2, (0.9, 0.95, 1.0))
area('rim', mid - fwd * 0.6 + up * 0.5, 60, 0.8)
PK_ = PK
def img(f, cs):
    i = bpy.data.images.load(os.path.join(PK_, f)); i.colorspace_settings.name = cs; return i
def bsdf_mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True; return m, m.node_tree, m.node_tree.nodes['Principled BSDF']
def tex(nt, image, x, y):
    t = nt.nodes.new('ShaderNodeTexImage'); t.image = image; t.location = (x, y); return t

# head skin with animated wrinkle/colour maps
head, nt, bs = bsdf_mat('head_skin'); L = nt.links
vals = {}
groups = {}
for i, nm in enumerate(NAMES):
    mp, reg = nm.split('.')
    groups.setdefault(mp, []).append((i, reg))
# the 37 region masks are packed 4 per RGBA texture (sorted region names), Eevee allows only 32 samplers
REGS = sorted({nm.split('.')[1] for nm in NAMES})
pack_nodes = {}
def mask_node(reg, x, y):
    k, ch = divmod(REGS.index(reg), 4)
    if k not in pack_nodes:
        im = img(f'maskpack/mask_{k}.png', 'Non-Color'); im.alpha_mode = 'CHANNEL_PACKED'
        t = tex(nt, im, x, y); t.interpolation = 'Linear'
        sp = nt.nodes.new('ShaderNodeSeparateColor'); L.new(t.outputs['Color'], sp.inputs[0])
        pack_nodes[k] = (t, sp)
    t, sp = pack_nodes[k]
    return t.outputs['Alpha'] if ch == 3 else sp.outputs[ch]
weight_out = {}
for gi, (mp, items) in enumerate(sorted(groups.items())):
    acc = None
    for k, (i, reg) in enumerate(items):
        # weight comes from an object custom property via an Attribute node: changing it per frame does not
        # touch the shader graph (node value edits made Cycles rebuild the whole GPU session every frame)
        v = nt.nodes.new('ShaderNodeAttribute'); v.attribute_type = 'OBJECT'; v.attribute_name = f'w{i}'; vals[i] = v
        mn = mask_node(reg, -2400, -gi * 900 - k * 40)
        if acc is None:
            mul = nt.nodes.new('ShaderNodeMath'); mul.operation = 'MULTIPLY'
            L.new(mn, mul.inputs[0]); L.new(v.outputs['Fac'], mul.inputs[1]); acc = mul
        else:
            ma = nt.nodes.new('ShaderNodeMath'); ma.operation = 'MULTIPLY_ADD'
            L.new(mn, ma.inputs[0]); L.new(v.outputs['Fac'], ma.inputs[1]); L.new(acc.outputs[0], ma.inputs[2]); acc = ma
    cl = nt.nodes.new('ShaderNodeClamp'); L.new(acc.outputs[0], cl.inputs[0]); weight_out[mp] = cl.outputs[0]
    if mp.endswith('_normal') and GAIN != 1.0:
        g = nt.nodes.new('ShaderNodeMath'); g.operation = 'MULTIPLY'; g.inputs[1].default_value = GAIN
        L.new(cl.outputs[0], g.inputs[0]); weight_out[mp] = g.outputs[0]
def mix(a_sock, b_sock, fac_sock):
    m = nt.nodes.new('ShaderNodeMix'); m.data_type = 'RGBA'; m.blend_type = 'MIX'; m.clamp_factor = False
    L.new(fac_sock, m.inputs['Factor']); L.new(a_sock, m.inputs['A']); L.new(b_sock, m.inputs['B']); return m.outputs['Result']
col = tex(nt, img('tex/head_color_map.png', 'sRGB'), -600, 400).outputs['Color']
for k in ('cm1', 'cm2', 'cm3'):
    key = f'head_{k}_color'
    if key in weight_out: col = mix(col, tex(nt, img(f'tex/head_{k}_color_map.png', 'sRGB'), -600, 300).outputs['Color'], weight_out[key])
nrm = tex(nt, img('tex/head_normal_map.png', 'Non-Color'), -600, -200).outputs['Color']
for k in ('wm1', 'wm2', 'wm3'):
    key = f'head_{k}_normal'
    if key in weight_out: nrm = mix(nrm, tex(nt, img(f'tex/head_{k}_normal_map.png', 'Non-Color'), -600, -300).outputs['Color'], weight_out[key])
nm_node = nt.nodes.new('ShaderNodeNormalMap'); L.new(nrm, nm_node.inputs['Color'])
# MetaHuman maps are DirectX green; Blender wants OpenGL: flip G before the normal map node
sep = nt.nodes.new('ShaderNodeSeparateColor'); comb = nt.nodes.new('ShaderNodeCombineColor'); inv_g = nt.nodes.new('ShaderNodeMath'); inv_g.operation = 'SUBTRACT'
inv_g.inputs[0].default_value = 1.0
L.new(nrm, sep.inputs[0]); L.new(sep.outputs[0], comb.inputs[0]); L.new(sep.outputs[1], inv_g.inputs[1]); L.new(inv_g.outputs[0], comb.inputs[1]); L.new(sep.outputs[2], comb.inputs[2])
L.new(comb.outputs[0], nm_node.inputs['Color'])
L.new(col, bs.inputs['Base Color']); L.new(nm_node.outputs[0], bs.inputs['Normal'])
rough = tex(nt, img('tex/head_roughness_map.png', 'Non-Color'), -600, 0)
rs = nt.nodes.new('ShaderNodeSeparateColor'); L.new(rough.outputs['Color'], rs.inputs[0])  # roughness lives in R only
rm = nt.nodes.new('ShaderNodeMath'); rm.operation = 'MULTIPLY'; rm.inputs[1].default_value = 0.85
L.new(rs.outputs[0], rm.inputs[0]); L.new(rm.outputs[0], bs.inputs['Roughness'])
bs.inputs['Specular IOR Level'].default_value = 0.4
bs.inputs['Subsurface Weight'].default_value = float(os.environ.get('FACE_SSS', '0.5'))
bs.inputs['Subsurface Radius'].default_value = (1.0, 0.35, 0.2)
bs.inputs['Subsurface Scale'].default_value = 0.004

def simple(name, rgb, rough=0.5, **kw):
    m, nt2, b = bsdf_mat(name); b.inputs['Base Color'].default_value = (*rgb, 1); b.inputs['Roughness'].default_value = rough
    for k, v in kw.items(): b.inputs[k].default_value = v
    return m, nt2, b
body, _, bb = simple('body', (0.40, 0.27, 0.21), 0.8, **{'Subsurface Weight': 1.0, 'Subsurface Scale': 0.004, 'Specular IOR Level': 0.4})
eye, ent, eb = simple('eye', (1, 1, 1), 0.3)
ent.links.new(tex(ent, img('tex/eyes_color_map.png', 'sRGB'), -400, 0).outputs['Color'], eb.inputs['Base Color'])
teeth, tnt, tb = simple('teeth', (1, 1, 1), 0.35)
tnt.links.new(tex(tnt, img('tex/teeth_color_map.png', 'sRGB'), -400, 0).outputs['Color'], tb.inputs['Base Color'])
lash, lnt, lb = simple('lash', (0.02, 0.015, 0.012), 0.6)
lt = tex(lnt, img('tex/eyelashes_color_map.png', 'sRGB'), -400, 0); lnt.links.new(lt.outputs['Alpha'], lb.inputs['Alpha'])
clear = bpy.data.materials.new('clear'); clear.use_nodes = True; cn = clear.node_tree
cn.nodes.remove(cn.nodes['Principled BSDF'])
tr = cn.nodes.new('ShaderNodeBsdfTransparent'); gl = cn.nodes.new('ShaderNodeBsdfGlossy'); gl.inputs['Roughness'].default_value = 0.02
fr = cn.nodes.new('ShaderNodeFresnel'); fr.inputs['IOR'].default_value = 1.38; mx = cn.nodes.new('ShaderNodeMixShader')
cn.links.new(fr.outputs[0], mx.inputs[0]); cn.links.new(tr.outputs[0], mx.inputs[1]); cn.links.new(gl.outputs[0], mx.inputs[2])
cn.links.new(mx.outputs[0], cn.nodes['Material Output'].inputs['Surface'])
hidden = bpy.data.materials.new('hidden'); hidden.use_nodes = True; hn = hidden.node_tree
hn.nodes.remove(hn.nodes['Principled BSDF']); ht = hn.nodes.new('ShaderNodeBsdfTransparent')
hn.links.new(ht.outputs[0], hn.nodes['Material Output'].inputs['Surface'])

for c in ('S1', 'S2'):
    me = chars[c]['o'].data
    for i, nm in enumerate(names_m):
        me.materials[i] = (head if nm.startswith('head') else teeth if nm.startswith('teeth') else
                           eye if nm.startswith('eyeLeft') or nm.startswith('eyeRight') else clear if nm.startswith('eyeshell') else
                           hidden if nm.startswith('eyeEdge') else lash if nm.startswith('eyelash') else body)
    for i in vals: chars[c]['o'][f'w{i}'] = 0.0

# head/neck rotation: yaw + = turn to own left (about up), pitch + = look up (about own right axis), roll + = right ear down
SPLIT = (('neck_01', 0.3), ('neck_02', 0.3), ('head', 0.4))
for c in chars:
    for bn, _ in SPLIT: chars[c]['arm'].pose.bones[bn].rotation_mode = 'QUATERNION'
def pose_head(c, yaw, pitch, roll):
    arm = chars[c]['arm']; Rarm = arm.matrix_world.to_3x3().normalized()
    for bn, frac in SPLIT:
        # armature space keeps the import orientation (only the object is turned), so the character's axes there are
        # the original world axes: up, own right, forward
        q = (Quaternion(up, np.radians(yaw * frac)) @ Quaternion(right_c, np.radians(pitch * frac))
             @ Quaternion(fwd, np.radians(roll * frac)))
        rest = arm.data.bones[bn].matrix_local.to_3x3()
        arm.pose.bones[bn].rotation_quaternion = (rest.inverted() @ q.to_matrix() @ rest).to_quaternion()

def apply(f):
    f = int(min(max(f, 0), NF - 1))
    for c in chars:
        o = chars[c]['o']; me = o.data
        d = (A['c_' + c][f] @ basis + mu).reshape(-1, 3)
        co = chars[c]['base'].copy(); co[bidx] += d @ inv.T
        me.vertices.foreach_set('co', co.ravel()); me.update()
        W = A['w_' + c][f]
        for i in vals: o[f'w{i}'] = float(W[i])
        o.update_tag()
        h = A['h_' + c][f]
        if os.environ.get('FACE_TEST_HEAD'): h = [float(x) for x in os.environ['FACE_TEST_HEAD'].split(',')]
        pose_head(c, float(h[0]), float(h[1]), float(h[2]))
def handler(scene, depsgraph=None): apply(scene.frame_current - 1)
bpy.app.handlers.frame_change_pre.append(handler)

sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = RX, RY, 100
sc.render.fps = int(A['fps']); sc.frame_start, sc.frame_end = 1, NF
sc.view_settings.view_transform = 'AgX'
sc.render.use_persistent_data = True
sc.render.threads_mode = 'FIXED'; sc.render.threads = 4
if ENGINE == 'EEVEE':
    sc.render.engine = 'BLENDER_EEVEE'
    ee = sc.eevee; ee.taa_render_samples = SPP
    for k, v in (('use_raytracing', True), ('use_shadows', True), ('shadow_ray_count', 2), ('shadow_step_count', 6)):
        if hasattr(ee, k): setattr(ee, k, v)
    for m in (clear, hidden, lash):
        try: m.surface_render_method = 'BLENDED'
        except Exception: pass
else:
    sc.render.engine = 'CYCLES'; sc.cycles.samples = SPP; sc.cycles.use_denoising = True; sc.cycles.device = 'CPU'
    if os.environ.get('FACE_GPU'):
        pr = bpy.context.preferences.addons['cycles'].preferences
        for t in ('OPTIX', 'CUDA'):
            pr.compute_device_type = t; pr.get_devices()
            if any(d.type == t for d in pr.devices):
                for d in pr.devices: d.use = d.type == t
                break
        sc.cycles.device = 'GPU'; sc.cycles.denoiser = 'OPTIX'
print('engine', sc.render.engine, 'frames', NF, flush=True)
if STILL is not None:
    sc.frame_set(STILL + 1); sc.render.image_settings.file_format = 'PNG'
    sc.render.filepath = OUT; bpy.ops.render.render(write_still=True); print('STILL', OUT, flush=True)
else:
    sc.render.image_settings.media_type = 'VIDEO'; sc.render.image_settings.file_format = 'FFMPEG'
    sc.render.ffmpeg.format = 'MPEG4'; sc.render.ffmpeg.codec = 'H264'; sc.render.ffmpeg.constant_rate_factor = 'HIGH'
    sc.render.filepath = OUT; t0 = time.time(); bpy.ops.render.render(animation=True)
    print('DONE', NF, 'frames', round(time.time() - t0, 1), 's', flush=True)
