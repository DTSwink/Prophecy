import unreal
L = unreal.MaterialEditingLibrary
code = open(r"C:/Users/singerie/Documents/Unreal Projects/Prophecy/Plugins/Tonelab/Shaders/TonelabBrush.hlsl", encoding="utf-8").read()
names = ["Radius","Strength","Sharpness","Flat","Overlap","Stretch","Variant","FarSize","Flow","DWhat","DStart","DEnd","MaxDistance","DCurve","DDir"]
path = "/Game/Tonelab/M_Tonelab"
m = unreal.load_asset(path) or unreal.AssetToolsHelpers.get_asset_tools().create_asset("M_Tonelab", "/Game/Tonelab", unreal.Material, unreal.MaterialFactoryNew())
L.delete_all_material_expressions(m)
m.set_editor_property("material_domain", unreal.MaterialDomain.MD_POST_PROCESS)
m.set_editor_property("blendable_location", unreal.BlendableLocation.BL_SCENE_COLOR_AFTER_TONEMAPPING)
c = L.create_material_expression(m, unreal.MaterialExpressionCustom, -200, 0)
c.set_editor_property("code", code)
c.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
ins = []
for n in ["Scene"] + names:
    i = unreal.CustomInput(); i.set_editor_property("input_name", n); ins.append(i)
c.set_editor_property("inputs", ins)
st = L.create_material_expression(m, unreal.MaterialExpressionSceneTexture, -600, -200)
st.set_editor_property("scene_texture_id", unreal.SceneTextureId.PPI_POST_PROCESS_INPUT0)
print("scene", L.connect_material_expressions(st, "Color", c, "Scene"))
for k, n in enumerate(names):
    s = L.create_material_expression(m, unreal.MaterialExpressionScalarParameter, -600, k * 60)
    s.set_editor_property("parameter_name", n)
    L.connect_material_expressions(s, "", c, n)
print("emissive", L.connect_material_property(c, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR))
L.recompile_material(m)
unreal.EditorAssetLibrary.save_loaded_asset(m)
print("TONELAB_MATERIAL_OK")
