"""Executed in the isolated scene material builder's namespace, after M_Water is built.

M_WaterSSR: an exact duplicate of Codex's M_Water with one difference, screen-space
reflections enabled on the translucent surface. Used only when perf_water_ssr is on
(performance test: screen-space reflections instead of the planar reflection).
M_Water itself is not modified.
"""
assert pathlib.Path(unreal.Paths.get_project_file_path()).stem == 'MainMenuSceneLab'
src, dst = ROOT + '/M_Water', ROOT + '/M_WaterSSR'
if unreal.EditorAssetLibrary.does_asset_exist(dst):
    unreal.EditorAssetLibrary.delete_asset(dst)
copy = unreal.EditorAssetLibrary.duplicate_asset(src, dst)
assert copy, 'Could not duplicate M_Water'
copy.set_editor_property('screen_space_reflections', True)
LIB.recompile_material(copy)
assert unreal.EditorAssetLibrary.save_loaded_asset(copy, only_if_is_dirty=False)
print('WATER_SSR_READY')
