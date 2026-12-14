"""Cycles render of the Boss face animation (MetaHuman audio-driven curves, baked to vertex deltas) with
MetaHuman-style animated wrinkle normal maps + blood-flow colour maps (Ada's maps as stand-ins).

usage: blender -b -P render_face.py -- <pack_dir> <boss.fbx> <out_dir> [lines=all] [res_x res_y samples] [device]
pack_dir: anim.npz (bidx, names, d_<line> (F,N,3) f16 world deltas, w_<line> (F,82) map weights), tex/, masks/
Writes <out_dir>/<line>.mp4 (25 fps, no audio).
"""
import bpy, numpy as np, sys, os, time
from mathutils import Vector

a = sys.argv[sys.argv.index('--') + 1:]
PK, FBX, OUT = a[0], a[1], a[2]
LINES = a[3].split(',') if len(a) > 3 and a[3] != 'all' else None
RX, RY, SPP = (int(a[4]), int(a[5]), int(a[6])) if len(a) > 6 else (720, 900, 48)
DEV = a[7] if len(a) > 7 else 'GPU'
GAIN = float(os.environ.get('FACE_WRINKLE_GAIN', '1'))
MAXF = int(a[8]) if len(a) > 8 else 100000
os.makedirs(OUT, exist_ok=True)
A = np.load(os.path.join(PK, 'anim.npz'))
NAMES = [str(n) for n in A['names']]; bidx = A['bidx']
all_lines = sorted(k[2:] for k in A.files if k.startswith('d_'))
LINES = LINES or all_lines

bpy.ops.wm.read_factory_settings(use_empty=True)
if hasattr(bpy.ops.wm, 'fbx_import'): bpy.ops.wm.fbx_import(filepath=FBX)
else: bpy.ops.import_scene.fbx(filepath=FBX)
o = [x for x in bpy.data.objects if x.type == 'MESH'][0]; me = o.data
for x in bpy.data.objects:
    if x.type == 'ARMATURE': x.hide_render = True
o.modifiers.clear()  # the bind pose is the rest pose here; deltas are applied directly
M = np.array(o.matrix_world); inv = np.linalg.inv(M[:3, :3])
n = len(me.vertices); base = np.zeros(n * 3); me.vertices.foreach_get('co', base); base = base.reshape(-1, 3)

sc = bpy.context.scene
ENGINE = os.environ.get('FACE_ENGINE', 'CYCLES')
sc.render.engine = 'CYCLES'
if DEV == 'GPU':
    pr = bpy.context.preferences.addons['cycles'].preferences
    for t in os.environ.get('FACE_DEVTYPES', 'OPTIX,CUDA').split(','):
        try:
            pr.compute_device_type = t; pr.get_devices()
            gpus = [d for d in pr.devices if d.type == t]
            if gpus:
                for d in pr.devices: d.use = d.type == t
                print('device', t, [d.name for d in gpus], flush=True); break
        except Exception as e: print('no', t, e)
    sc.cycles.device = 'GPU'
else: sc.cycles.device = 'CPU'
print('cycles device', sc.cycles.device, flush=True)
sc.cycles.samples = SPP; sc.cycles.use_adaptive_sampling = True; sc.cycles.use_denoising = True
if DEV == 'GPU':  # denoise on the GPU too: on the CPU it took 7.5 of every 10 s per frame
    try: sc.cycles.denoiser = os.environ.get('FACE_DENOISER', 'OPTIX')
    except Exception as e: print('denoiser set failed', repr(e), flush=True)
    if hasattr(sc.cycles, 'denoising_use_gpu'): sc.cycles.denoising_use_gpu = True
    print('denoiser', sc.cycles.denoiser, 'gpu', getattr(sc.cycles, 'denoising_use_gpu', None), flush=True)
sc.cycles.max_bounces = 6; sc.cycles.transparent_max_bounces = 16
sc.render.use_persistent_data = True
sc.render.threads_mode = 'FIXED'; sc.render.threads = 4   # leave CPU for the other agents
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = RX, RY, 100
sc.render.fps = 25
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast' if 'AgX - Medium High Contrast' in [i.identifier for i in sc.view_settings.bl_rna.properties['look'].enum_items] else 'None'

# camera / lights (same framing as the preview: head close-up)
import pickle
corr_b7 = None
P = np.array([o.matrix_world @ v.co for v in me.vertices])
mats = np.zeros(len(me.polygons), np.int32); me.polygons.foreach_get('material_index', mats)
names_m = [m.name for m in me.materials]
def verts_of(prefix):
    ids = [i for i, nm in enumerate(names_m) if nm.startswith(prefix)]
    vs = set()
    for p in me.polygons:
        if p.material_index in ids: vs.update(p.vertices)
    return np.array(sorted(vs))
hv = verts_of('head'); tv = verts_of('teeth')
c = Vector(P[hv].mean(0)); h = np.ptp(P[hv][:, 2])
facing = 1 if P[tv][:, 1].mean() > c.y else -1
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); cam.data.lens = 115; sc.collection.objects.link(cam); sc.camera = cam
cam.location = c + Vector((0.18 * h, facing * 2.6 * h, 0.04 * h)); cam.rotation_euler = (c - cam.location).to_track_quat('-Z', 'Y').to_euler()
cam.data.dof.use_dof = False
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (0.16, 0.17, 0.19, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 0.6
def area(name, off, energy, size, col=(1, 1, 1)):
    L = bpy.data.lights.new(name, 'AREA'); L.energy = energy; L.size = size; L.color = col
    lo = bpy.data.objects.new(name, L); sc.collection.objects.link(lo)
    lo.location = c + Vector((off[0], facing * off[1], off[2])); lo.rotation_euler = (c - lo.location).to_track_quat('-Z', 'Y').to_euler()
if os.environ.get('FACE_LIGHT') == 'raking':
    area('key', (0.75, 0.25, 0.75), 110, 0.3, (1.0, 0.96, 0.9))
    area('fill', (-0.7, 0.6, 0.05), 8, 1.0, (0.9, 0.95, 1.0))
    area('rim', (-0.3, -0.6, 0.5), 35, 0.5)
else:
    area('key', (0.55, 0.75, 0.45), 70, 0.7, (1.0, 0.96, 0.9))
    area('fill', (-0.7, 0.6, 0.05), 18, 1.0, (0.9, 0.95, 1.0))
    area('rim', (-0.3, -0.6, 0.5), 45, 0.5)

def img(f, cs):
    i = bpy.data.images.load(os.path.join(PK, f)); i.colorspace_settings.name = cs; return i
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
        o[f'w{i}'] = 0.0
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
bs.inputs['Subsurface Weight'].default_value = float(os.environ.get('FACE_SSS', '1.0'))
bs.inputs['Subsurface Radius'].default_value = (1.0, 0.35, 0.2)
bs.inputs['Subsurface Scale'].default_value = 0.004

def simple(name, rgb, rough=0.5, **kw):
    m, nt2, b = bsdf_mat(name); b.inputs['Base Color'].default_value = (*rgb, 1); b.inputs['Roughness'].default_value = rough
    for k, v in kw.items(): b.inputs[k].default_value = v
    return m, nt2, b
body, _, bb = simple('body', (0.55, 0.38, 0.30), 0.7, **{'Subsurface Weight': 1.0, 'Subsurface Scale': 0.004, 'Specular IOR Level': 0.4})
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
for i, nm in enumerate(names_m):
    me.materials[i] = (head if nm.startswith('head') else teeth if nm.startswith('teeth') else
                       eye if nm.startswith('eyeLeft') or nm.startswith('eyeRight') else clear if nm.startswith('eyeshell') else
                       hidden if nm.startswith('eyeEdge') else lash if nm.startswith('eyelash') else body)
me.shade_smooth() if hasattr(me, 'shade_smooth') else None

cur = {}
def apply(f):
    D, W = cur['d'], cur['w']; f = min(max(f, 0), D.shape[0] - 1)
    co = base.copy(); co[bidx] += (inv @ D[f].astype(np.float64).T).T
    me.vertices.foreach_set('co', co.ravel()); me.update()
    for i in vals: o[f'w{i}'] = float(W[f, i])
    o.update_tag()
def handler(scene, depsgraph=None): apply(scene.frame_current - 1)
bpy.app.handlers.frame_change_pre.append(handler)
_T = {}
def _pre(scene, d=None): _T['pre'] = time.time(); print('T frame_change', scene.frame_current, round(_T['pre'] - _T.get('post', _T['pre']), 2), flush=True)
def _rpre(scene, d=None): _T['r'] = time.time(); print('T to render_pre', round(_T['r'] - _T['pre'], 2), flush=True)
def _rpost(scene, d=None): _T['post'] = time.time(); print('T render', round(_T['post'] - _T['r'], 2), flush=True)
if os.environ.get('FACE_TIMING'):
    bpy.app.handlers.frame_change_post.append(_pre); bpy.app.handlers.render_pre.append(_rpre); bpy.app.handlers.render_post.append(_rpost)

if ENGINE == 'EEVEE':
    sc.render.engine = 'BLENDER_EEVEE' if 'BLENDER_EEVEE' in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items] else 'BLENDER_EEVEE_NEXT'
    ee = sc.eevee; ee.taa_render_samples = int(os.environ.get('FACE_EEVEE_SPP', '32'))
    for k, v in (('use_raytracing', True), ('use_shadows', True), ('shadow_ray_count', 2), ('shadow_step_count', 6)):
        if hasattr(ee, k): setattr(ee, k, v)
    for m in (clear, hidden, lash):
        try: m.surface_render_method = 'BLENDED'
        except Exception:
            try: m.blend_method = 'BLEND'
            except Exception: pass
    for L_ in bpy.data.lights: L_.use_shadow = True
    print('engine', sc.render.engine, flush=True)
sc.render.image_settings.media_type = 'VIDEO'
sc.render.image_settings.file_format = 'FFMPEG'
sc.render.ffmpeg.format = 'MPEG4'; sc.render.ffmpeg.codec = 'H264'; sc.render.ffmpeg.constant_rate_factor = 'HIGH'
sc.render.ffmpeg.ffmpeg_preset = 'GOOD'
if os.environ.get('FACE_STILL'):
    ln, fi = os.environ['FACE_STILL'].split(':'); fi = int(fi)
    cur['d'] = A['d_' + ln]; cur['w'] = A['w_' + ln]; sc.frame_set(fi + 1)  # the frame handler applies frame fi
    sc.render.image_settings.media_type = 'IMAGE'; sc.render.image_settings.file_format = 'PNG'
    sc.render.filepath = os.path.join(OUT, os.environ.get('FACE_STILL_NAME', f'{ln}_{fi:04d}') + '.png')
    bpy.ops.render.render(write_still=True); print('STILL', sc.render.filepath, flush=True); LINES = []
for ln in LINES:
    cur['d'] = A['d_' + ln]; cur['w'] = A['w_' + ln]
    sc.frame_start, sc.frame_end = 1, min(cur['d'].shape[0], MAXF)
    sc.render.filepath = os.path.join(OUT, ln + '_')
    t0 = time.time(); bpy.ops.render.render(animation=True)
    print('LINE', ln, cur['d'].shape[0], 'frames', round(time.time() - t0, 1), 's', flush=True)
print('DONE')
