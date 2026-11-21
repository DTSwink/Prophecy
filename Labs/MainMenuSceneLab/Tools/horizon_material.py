"""Executed in the isolated scene material builder's namespace.

M_HorizonLamp: the distant lamps on the horizon. Each lamp is a tiny real
sphere far behind the scene, glowing by itself (unlit emissive), so bloom and
the liquid's planar reflection treat it like any bright object. Per-instance
data gives each lamp its own brightness; atmospheric twinkle is a slow,
per-lamp flicker of that brightness.

T_StarKernel: the lens point-spread image used by convolution bloom (see
make_star_kernel.py).
"""
assert pathlib.Path(unreal.Paths.get_project_file_path()).stem == 'MainMenuSceneLab'
m=material('M_HorizonLamp')
m.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_UNLIT)
LIB.set_material_usage(m,unreal.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
lamp=custom(m,'''
// Twinkle: two slow incommensurate waves per lamp, so no two lamps pulse together.
float phase=Rand*61.7;
float w=.5+.25*sin(T*Speed*(.7+.6*Rand)+phase)+.25*sin(T*Speed*1.93*(.8+.4*frac(Rand*7.3))+phase*1.7);
float twinkle=1.0-saturate(Twinkle)*w;
return Tint.rgb*max(0,Gain)*max(0,Own)*twinkle;
''',{'T':node(m,unreal.MaterialExpressionTime),'Rand':node(m,unreal.MaterialExpressionPerInstanceRandom),
 'Own':node(m,unreal.MaterialExpressionPerInstanceCustomData,data_index=0,const_default_value=1.0),
 'Gain':scalar(m,0,'LampGain'),'Twinkle':scalar(m,0,'Twinkle'),'Speed':scalar(m,1.5,'TwinkleSpeed'),
 'Tint':node(m,unreal.MaterialExpressionVectorParameter,parameter_name='LampColor',default_value=unreal.LinearColor(1,.92,.85,0))})
prop(lamp,unreal.MaterialProperty.MP_EMISSIVE_COLOR)
save(m)

source=pathlib.Path(__file__).with_name('star_kernel.png')
task=unreal.AssetImportTask()
task.set_editor_property('filename',str(source))
task.set_editor_property('destination_path',ROOT)
task.set_editor_property('destination_name','T_StarKernel')
task.set_editor_property('automated',True)
task.set_editor_property('replace_existing',True)
task.set_editor_property('save',False)
unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
kernel=unreal.load_asset(ROOT+'/T_StarKernel')
assert kernel, 'Star kernel import failed'
kernel.set_editor_property('srgb',False)
kernel.set_editor_property('compression_settings',unreal.TextureCompressionSettings.TC_HDR)
kernel.set_editor_property('mip_gen_settings',unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
kernel.set_editor_property('lod_group',unreal.TextureGroup.TEXTUREGROUP_PIXELS2D)
assert unreal.EditorAssetLibrary.save_loaded_asset(kernel,only_if_is_dirty=False)
print('HORIZON_READY')
