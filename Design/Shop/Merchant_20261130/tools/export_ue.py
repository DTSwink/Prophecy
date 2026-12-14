"""Blender: each baked item (.glb) -> SM_<Name>.fbx for Unreal, origin at the bottom centre, metres."""
import bpy, sys, os
a = sys.argv[sys.argv.index('--') + 1:]; src, dst, name = a
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
obs = [o for o in bpy.context.scene.objects if o.type == 'MESH']
for o in obs: o.name = name; o.data.name = name
bpy.ops.export_scene.fbx(filepath=dst, use_selection=False, object_types={'MESH'}, apply_unit_scale=True, apply_scale_options='FBX_SCALE_UNITS',
                         axis_forward='-Z', axis_up='Y', mesh_smooth_type='FACE', use_tspace=True, add_leaf_bones=False, bake_space_transform=False)
print('FBX', dst, len(obs))
