import bpy, sys, math
sys.path.insert(0, '/home/claude/shop'); sys.path.insert(0, '/home/claude/shop2/models')
from mathutils import Vector
import props_lib as P
OLD = ('shield', 'hatchet', 'bandages', 'rations')
def build(sc, name, clay=False):
    P.bind(sc, 'clay' if clay else 'tex')
    if name in OLD:
        import props_shop; objs = props_shop.build(name, P, clay)
    else:
        import items2; objs = items2.build(name, P, clay)
    objs = [o for o in objs if o is not None]
    if clay:
        cm = P.clay_mat()
        for o in objs: o.data.materials.clear(); o.data.materials.append(cm)
    bpy.context.view_layer.update()
    return objs
def bbox(objs):
    dg = bpy.context.evaluated_depsgraph_get(); lo = Vector((1e9,) * 3); hi = Vector((-1e9,) * 3)
    for o in objs:
        e = o.evaluated_get(dg); me = e.to_mesh()
        for v in me.vertices:
            w = o.matrix_world @ v.co
            for k in range(3): lo[k] = min(lo[k], w[k]); hi[k] = max(hi[k], w[k])
        e.to_mesh_clear()
    return lo, hi
