import bpy, numpy as np
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.fbx(filepath='/mnt/user-data/uploads/Prophecy/Saved/BossUEFNCompatible/20260908_Stitched/SKM_Boss_UEFN_Fitted.fbx')
for o in bpy.data.objects:
    print(o.type, o.name, o.parent.name if o.parent else None, tuple(round(s,3) for s in o.scale), tuple(round(r,3) for r in o.rotation_euler))
    if o.type=='MESH':
        me=o.data; print('  verts',len(me.vertices),'polys',len(me.polygons),'uv layers',[u.name for u in me.uv_layers],'mats',[m.name for m in me.materials],'shapekeys',me.shape_keys and len(me.shape_keys.key_blocks))
        mats=np.array([p.material_index for p in me.polygons])
        for i,m in enumerate(me.materials):
            vs=set(v for p in me.polygons if p.material_index==i for v in p.vertices)
            print('   mat',i,m.name,'polys',(mats==i).sum(),'verts',len(vs))
        print('  vgroups',len(o.vertex_groups),[g.name for g in o.vertex_groups][:100])
    if o.type=='ARMATURE': print('  bones',len(o.data.bones))
