"""Import one prepared Mixamo clip, IK-retarget it to the UEFN mannequin, export animation-only FBX.

Reuses the Oct 24 Mixamo source skeleton and RTG_MixamoThrows_to_UEFN retargeter
(same mixamorig skeleton). Job is read from the JSON file named by env MIXAMO_UEFN_JOB:
  {"fbx": "<prepared fbx>", "name": "Hard_Landing", "out_dir": "...", "report": "..."}
Run only in an owned UnrealEditor-Cmd process (it quits the editor):
  UnrealEditor-Cmd Prophecy.uproject /Engine/Maps/Entry -nullrhi -nocef -unattended
    -NoSplash -NoSound -ExecutePythonScript="<abs path to this file>"
"""
import json
import os
import traceback
from pathlib import Path
import unreal as u

JOB = json.loads(Path(os.environ['MIXAMO_UEFN_JOB']).read_text(encoding='utf-8'))
REPORT = Path(JOB['report'])
SHARED = '/Game/_mygame/animations/MixamoThrows20261024'
PACKAGE = '/Game/_mygame/animations/Mixamo'
report = {'job': JOB}


def save_report():
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2), encoding='utf-8')


def main():
    name = JOB['name']
    target = u.load_asset('/Game/Characters/UEFN_Mannequin/Meshes/SKM_UEFN_Mannequin')
    source_mesh = u.load_asset(SHARED + '/Source/Throwing/Throwing')
    rtg = u.load_asset(SHARED + '/RTG_MixamoThrows_to_UEFN')
    assert target and source_mesh and rtg

    folder = PACKAGE + '/Source'
    options = u.FbxImportUI()
    options.automated_import_should_detect_type = False
    options.import_mesh = False
    options.import_as_skeletal = True
    options.import_animations = True
    options.import_materials = False
    options.import_textures = False
    options.create_physics_asset = False
    options.mesh_type_to_import = u.FBXImportType.FBXIT_ANIMATION
    options.skeleton = source_mesh.skeleton
    ad = options.anim_sequence_import_data
    ad.set_editor_property('animation_length', u.FBXAnimationLengthImportType.FBXALIT_EXPORTED_TIME)
    ad.set_editor_property('use_default_sample_rate', False)
    ad.set_editor_property('custom_sample_rate', 30)
    ad.set_editor_property('snap_to_closest_frame_boundary', True)
    task = u.AssetImportTask()
    task.filename = JOB['fbx']
    task.destination_path = folder
    task.destination_name = name
    task.automated = True
    task.replace_existing = True
    task.save = True
    task.options = options
    task.factory = u.FbxFactory()
    u.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    source_anim = u.load_asset(folder + '/' + name)
    assert isinstance(source_anim, u.AnimSequence), list(task.imported_object_paths)
    report['source_anim'] = source_anim.get_path_name()
    report['source_seconds'] = source_anim.get_play_length()
    save_report()

    dest = PACKAGE + '/UEFN_' + name
    if u.EditorAssetLibrary.does_asset_exist(dest):
        u.EditorAssetLibrary.delete_asset(dest)
    data = u.get_editor_subsystem(u.EditorAssetSubsystem).find_asset_data(source_anim.get_path_name())
    results = u.IKRetargetBatchOperation.duplicate_and_retarget(
        [data], source_mesh, target, rtg, prefix='UEFN_', suffix='',
        include_referenced_assets=False, overwrite_existing_files=True)
    assert len(results) == 1, results
    anim = results[0].get_asset()
    if anim.get_path_name().split('.')[0] != dest:
        assert u.EditorAssetLibrary.rename_asset(anim.get_path_name(), dest)
        anim = u.load_asset(dest)
    assert anim.get_editor_property('skeleton') == target.skeleton
    anim.set_preview_skeletal_mesh(target)
    assert abs(anim.get_play_length() - source_anim.get_play_length()) < 1e-5
    assert u.EditorAssetLibrary.save_loaded_asset(anim, only_if_is_dirty=False)
    report['uefn_anim'] = anim.get_path_name()

    out = Path(JOB['out_dir'])
    out.mkdir(parents=True, exist_ok=True)
    path = out / ('UEFN_' + name + '_AnimationOnly.fbx')
    eo = u.FbxExportOption()
    eo.ascii = False
    eo.collision = False
    eo.level_of_detail = False
    eo.export_morph_targets = False
    eo.export_preview_mesh = False  # animation-only: mesh exports broke in Cascadeur
    eo.force_front_x_axis = False
    eo.map_skeletal_motion_to_root = False
    eo.export_local_time = True
    et = u.AssetExportTask()
    et.object = anim
    et.filename = str(path)
    et.automated = True
    et.prompt = False
    et.replace_identical = True
    et.options = eo
    assert u.Exporter.run_asset_export_task(et), list(et.errors)
    report['export'] = {'file': str(path), 'bytes': path.stat().st_size, 'seconds': anim.get_play_length()}
    report['success'] = True
    save_report()


try:
    main()
except Exception:
    report['error'] = traceback.format_exc()
    save_report()
    u.log_error(report['error'])
finally:
    u.SystemLibrary.quit_editor()
