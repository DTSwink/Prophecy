"""Bake one item's procedural materials to textures and export its geometry.
usage: python3 bake.py -- <item> <outdir> [texsize]
writes <item>.glb (geometry + UVs), <item>_bc.png, _orm.png (R = AO, G = roughness, B = metal), _n.png, and <item>.json"""
import bpy, sys, math, json, os
sys.path.insert(0, '/home/claude/shop2/models')
import numpy as np
from mathutils import Vector, Matrix
a = sys.argv[sys.argv.index('--') + 1:]
ITEM, OUT = a[0], a[1]; TS = int(a[2]) if len(a) > 2 else 2048
os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'
import common
objs = common.build(sc, ITEM, False)
dg = bpy.context.evaluated_depsgraph_get(); new = []
for o in objs:   # freeze modifiers; remember each part's own coordinates, which the procedural textures are drawn in
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); n = bpy.data.objects.new(o.name + '_m', me); n.matrix_world = o.matrix_world.copy()
    at = me.attributes.new('objco', 'FLOAT_VECTOR', 'POINT'); at.data.foreach_set('vector', np.array([v.co[:] for v in me.vertices], np.float32).ravel())
    sc.collection.objects.link(n); new.append(n)
for m in bpy.data.materials:
    if not m.use_nodes: continue
    nt = m.node_tree
    for tc in [x for x in nt.nodes if x.type == 'TEX_COORD']:
        for l in list(tc.outputs['Object'].links):
            an = nt.nodes.new('ShaderNodeAttribute'); an.attribute_name = 'objco'; to = l.to_socket; nt.links.remove(l); nt.links.new(an.outputs['Vector'], to)
        used = [o.name for o in tc.outputs if o.is_linked]
        if used: print('NOTE', m.name, 'still uses', used)
for o in objs: bpy.data.objects.remove(o)
for o in bpy.data.objects: o.select_set(False)
for o in new: o.select_set(True)
bpy.context.view_layer.objects.active = new[0]
bpy.ops.object.join(); ob = bpy.context.view_layer.objects.active
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
co = np.array([v.co[:] for v in ob.data.vertices]); lo, hi = co.min(0), co.max(0)
shift = Vector((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))
ob.data.transform(Matrix.Translation(shift)); ob.data.update()
size = [float(hi[k] - lo[k]) for k in range(3)]
tris = sum(len(p.vertices) - 2 for p in ob.data.polygons); print('TRIS', tris, 'SIZE', [round(s, 3) for s in size], flush=True)
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.003, area_weight=0.0)
bpy.ops.object.mode_set(mode='OBJECT'); print('UV done', flush=True)

def image(name, noncolor):
    im = bpy.data.images.new(name, TS, TS, alpha=False)
    if noncolor: im.colorspace_settings.name = 'Non-Color'
    return im
mats = [s.material for s in ob.material_slots if s.material]
nodes = {}
for m in mats:
    nt = m.node_tree; n = nt.nodes.new('ShaderNodeTexImage'); nt.nodes.active = n; n.select = True
    pr = next(x for x in nt.nodes if x.type == 'BSDF_PRINCIPLED'); out = next(x for x in nt.nodes if x.type == 'OUTPUT_MATERIAL')
    em = nt.nodes.new('ShaderNodeEmission'); nodes[m.name] = (nt, n, pr, out, em)
def set_img(im):
    for nt, n, pr, out, em in nodes.values(): n.image = im; nt.nodes.active = n
def emit(sock):
    for nt, n, pr, out, em in nodes.values():
        for l in list(em.inputs[0].links): nt.links.remove(l)
        s = pr.inputs[sock]
        if s.is_linked: nt.links.new(s.links[0].from_socket, em.inputs[0])
        else:
            v = s.default_value; em.inputs[0].default_value = (v, v, v, 1) if isinstance(v, float) else tuple(v)
        nt.links.new(em.outputs[0], out.inputs['Surface'])
def restore():
    for nt, n, pr, out, em in nodes.values(): nt.links.new(pr.outputs[0], out.inputs['Surface'])
def save(im, name):
    im.filepath_raw = os.path.join(OUT, name); im.file_format = 'PNG'; im.save()
sc.render.bake.margin = 10; sc.render.bake.use_clear = True
res = {}
for key, sock, nc in (('bc', 'Base Color', False), ('rough', 'Roughness', True), ('metal', 'Metallic', True)):
    im = image(key, nc); set_img(im); emit(sock); sc.cycles.samples = 1
    bpy.ops.object.bake(type='EMIT'); save(im, f'{ITEM}_{key}.png'); res[key] = im; print('baked', key, flush=True)
restore()
im = image('n', True); set_img(im); sc.cycles.samples = 4
bpy.ops.object.bake(type='NORMAL', normal_space='TANGENT'); save(im, f'{ITEM}_n.png'); print('baked n', flush=True)
im = image('ao', True); set_img(im); sc.cycles.samples = 48
try: sc.world = bpy.data.worlds.new('W')
except Exception: pass
bpy.ops.object.bake(type='AO'); save(im, f'{ITEM}_ao.png'); print('baked ao', flush=True)
# geometry
for m in list(ob.data.materials): pass
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, f'{ITEM}.glb'), export_format='GLB', use_selection=True, export_materials='NONE', export_normals=True,
                          export_texcoords=True, export_tangents=False, export_yup=True, export_apply=True)
json.dump({'item': ITEM, 'size': size, 'tris': tris}, open(os.path.join(OUT, f'{ITEM}.json'), 'w'))
print('DONE', ITEM, flush=True)
