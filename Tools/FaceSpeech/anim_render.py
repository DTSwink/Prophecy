"""Blender: render a Boss face animation (per-frame vertex deltas) to PNG frames.
usage: python anim_render.py <deltas.npz> <out_dir> [res_x res_y samples]
deltas.npz: bidx (N,), d (frames, N, 3) world-space deltas (float16 ok)."""
import bpy, numpy as np, sys, os
from mathutils import Vector
F = '/home/claude/face/'
args = sys.argv[1:]
src, out = args[0], args[1]
rx, ry = (int(args[2]), int(args[3])) if len(args) > 3 else (480, 600); spp = int(args[4]) if len(args) > 4 else 12
os.makedirs(out, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath='/mnt/user-data/uploads/Prophecy/Saved/BossUEFNCompatible/20260908_Stitched/SKM_Boss_UEFN_Fitted.fbx')
o = [x for x in bpy.data.objects if x.type == 'MESH'][0]; me = o.data
for x in bpy.data.objects:
    if x.type == 'ARMATURE': x.hide_render = True
o.modifiers.clear() if False else None
inv = np.linalg.inv(np.array(o.matrix_world)[:3, :3])
n = len(me.vertices); base = np.zeros(n * 3); me.vertices.foreach_get('co', base); base = base.reshape(-1, 3)
A = np.load(src); bidx = A['bidx']; dl = A['d']
sc = bpy.context.scene
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = spp; sc.cycles.use_denoising = False
sc.render.resolution_x = rx; sc.render.resolution_y = ry
head = np.load(F + 'corr.npz')['b7']
P = np.array([o.matrix_world @ me.vertices[i].co for i in head])
c = Vector(P.mean(0)) + Vector((0, 0, 0.035)); h = np.ptp(P[:, 2])
teeth = np.load(F + 'corr.npz')['b1']
T = np.array([o.matrix_world @ me.vertices[i].co for i in teeth]); facing = 1 if T[:, 1].mean() > c.y else -1
cam_d = bpy.data.cameras.new('cam'); cam_d.lens = 85
cam = bpy.data.objects.new('cam', cam_d); sc.collection.objects.link(cam); sc.camera = cam
cam.location = c + Vector((0.18 * h, facing * 2.6 * h, 0.04 * h))
cam.rotation_euler = (c - cam.location).to_track_quat('-Z', 'Y').to_euler()
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs[0].default_value = (0.32, 0.33, 0.36, 1); w.node_tree.nodes['Background'].inputs[1].default_value = 0.7
L = bpy.data.lights.new('key', 'AREA'); L.energy = 55; L.size = 0.6
lo = bpy.data.objects.new('key', L); sc.collection.objects.link(lo)
lo.location = c + Vector((0.6, facing * 0.8, 0.45)); lo.rotation_euler = (c - lo.location).to_track_quat('-Z', 'Y').to_euler()
cols = {'body': (0.72, 0.52, 0.43), 'head': (0.72, 0.52, 0.43), 'teeth': (0.9, 0.88, 0.8), 'eyeLeft': (0.93, 0.93, 0.93),
        'eyeRight': (0.93, 0.93, 0.93), 'eyeshell': None, 'eyeEdge': None, 'eyelashes': (0.05, 0.04, 0.03)}
for i, m in enumerate(me.materials):
    key = next((k for k in cols if m.name.startswith(k)), None); col = cols.get(key)
    nm = bpy.data.materials.new('pv' + str(i)); nm.use_nodes = True; bs = nm.node_tree.nodes['Principled BSDF']
    if col is None: bs.inputs['Alpha'].default_value = 0.0
    else: bs.inputs['Base Color'].default_value = (*col, 1); bs.inputs['Roughness'].default_value = 0.55
    me.materials[i] = nm
dl_local = None
for f in range(dl.shape[0]):
    co = base.copy(); co[bidx] += (inv @ dl[f].astype(np.float64).T).T
    me.vertices.foreach_set('co', co.ravel()); me.update()
    sc.render.filepath = os.path.join(out, f'{f:05d}.png'); bpy.ops.render.render(write_still=True)
print('DONE', dl.shape[0])
