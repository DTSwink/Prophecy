"""usage: python3 preview.py -- <item> <tex|clay> <out.png> [size] [spp] [yaw,yaw,...]"""
import bpy, sys, math
sys.path.insert(0, '/home/claude/shop2/models')
from mathutils import Vector
a = sys.argv[sys.argv.index('--') + 1:]
ITEM, MODE, OUT = a[0], a[1], a[2]; SZ = int(a[3]) if len(a) > 3 else 420; SPP = int(a[4]) if len(a) > 4 else 12
YAWS = [float(x) for x in a[5].split(',')] if len(a) > 5 else [25, 205]
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = SPP; sc.cycles.use_denoising = True; sc.cycles.max_bounces = 6
sc.render.resolution_x = sc.render.resolution_y = SZ
sc.view_settings.view_transform = 'AgX'
import common
objs = common.build(sc, ITEM, MODE == 'clay'); lo, hi = common.bbox(objs); c = (lo + hi) / 2; ext = hi - lo
print('BBOX', [round(v, 3) for v in lo], [round(v, 3) for v in hi], 'tris', sum(len(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data.loop_triangles) or 0 for o in objs))
w = bpy.data.worlds.new('W'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (.9, .82, .72, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .55
sun = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN')); sun.data.energy = 4.2; sun.data.angle = math.radians(6); sun.data.color = (1, .9, .78)
sc.collection.objects.link(sun)
me = bpy.data.meshes.new('G'); me.from_pydata([(-9, -9, lo.z - .001), (9, -9, lo.z - .001), (9, 9, lo.z - .001), (-9, 9, lo.z - .001)], [], [(0, 1, 2, 3)])
g = bpy.data.objects.new('G', me); sc.collection.objects.link(g)
import props_lib as P
me.materials.append(P.principled('Gr', (.75, .66, .55), 0, .9))
cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam')); cam.data.lens = 70; sc.collection.objects.link(cam); sc.camera = cam
R = max(ext.x, ext.y, ext.z) * .5 + ext.length * .22
import numpy as np
from PIL import Image
tiles = []
for i, yaw in enumerate(YAWS):
    y = math.radians(yaw); p = math.radians(14); d = R / math.tan(math.atan(18 / 70)) * 1.06
    v = Vector((math.sin(y) * math.cos(p), -math.cos(y) * math.cos(p), math.sin(p)))
    cam.location = c + v * d; cam.rotation_euler = (-v).to_track_quat('-Z', 'Y').to_euler()
    ly = y - math.radians(40); sv = Vector((math.sin(ly), -math.cos(ly), 1.1)).normalized(); sun.rotation_euler = sv.to_track_quat('Z', 'Y').to_euler()
    sc.render.filepath = f'/tmp/pv_{i}.png'; bpy.ops.render.render(write_still=True); tiles.append(Image.open(f'/tmp/pv_{i}.png').convert('RGB'))
o = Image.new('RGB', (SZ * len(tiles), SZ))
for i, t in enumerate(tiles): o.paste(t, (i * SZ, 0))
o.save(OUT); print('WROTE', OUT)
