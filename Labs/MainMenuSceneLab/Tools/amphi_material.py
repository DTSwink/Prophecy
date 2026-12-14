"""Executed in the isolated scene material builder's namespace.

M_Amphitheatre: the painted background plate behind the stage. The user asked for a
"fake background" and painted six of them (Resources/Showtime/backgrounds/bg-N.png,
imported as T_Background_N). The runtime swaps the Plate texture for the one chosen
in the Background tab and fits the plate to the camera frame. Unlit; brightness and colour
grading (saturation, contrast, shadow lift, tint) are parameters. UVSwap and the flips orient the image on the upright plane.
"""
assert pathlib.Path(unreal.Paths.get_project_file_path()).stem == 'MainMenuSceneLab'
backgrounds = pathlib.Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())) / 'Resources/Showtime/backgrounds'
plates = []
for index in range(1, 7):
    source = backgrounds / f'bg-{index}.png'
    if not source.exists():
        continue
    task = unreal.AssetImportTask()
    task.set_editor_property('filename', str(source))
    task.set_editor_property('destination_path', ROOT)
    task.set_editor_property('destination_name', f'T_Background_{index}')
    task.set_editor_property('automated', True)
    task.set_editor_property('replace_existing', True)
    task.set_editor_property('save', False)
    unreal.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    tex = unreal.load_asset(f'{ROOT}/T_Background_{index}')
    assert tex, f'Background {index} import failed'
    tex.set_editor_property('srgb', True)
    # BC7 keeps the dark gradients free of blocks; always shown at full screen, so no mips or streaming.
    tex.set_editor_property('compression_settings', unreal.TextureCompressionSettings.TC_BC7)
    tex.set_editor_property('mip_gen_settings', unreal.TextureMipGenSettings.TMGS_NO_MIPMAPS)
    tex.set_editor_property('never_stream', True)
    tex.set_editor_property('lod_group', unreal.TextureGroup.TEXTUREGROUP_UI)
    assert unreal.EditorAssetLibrary.save_loaded_asset(tex, only_if_is_dirty=False)
    plates.append(tex)
if plates:
    m = material('M_Amphitheatre')
    m.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_UNLIT)
    m.set_editor_property('two_sided', True)
    sample = node(m, unreal.MaterialExpressionTextureObjectParameter, parameter_name='Plate', texture=plates[0])
    col = custom(m, '''
float2 uv = UV;
if (Swap > .5) uv = uv.yx;
if (FlipU > .5) uv.x = 1 - uv.x;
if (FlipV > .5) uv.y = 1 - uv.y;
float3 c = Texture2DSample(Plate, PlateSampler, uv).rgb;
// Colour grading, all neutral by default: saturation around the pixel's luminance, contrast as a power
// curve around a dark mid-tone (the plates are mostly shadows), shadow lift or crush, then the tint.
float lum = dot(c, float3(.2126, .7152, .0722));
c = max(lerp(lum.xxx, c, Saturation), 0);
const float pivot = .04;
c = pivot * pow(c / pivot, max(Contrast, .05));
c = max(c + Lift * .01, 0);
return c * Tint.rgb * max(0, Brightness);
''', {'UV': node(m, unreal.MaterialExpressionTextureCoordinate), 'Plate': sample,
      'Swap': scalar(m, 1, 'UVSwap'), 'FlipU': scalar(m, 0, 'FlipU'), 'FlipV': scalar(m, 0, 'FlipV'),
      'Brightness': scalar(m, 0, 'Brightness'), 'Saturation': scalar(m, 1, 'Saturation'),
      'Contrast': scalar(m, 1, 'Contrast'), 'Lift': scalar(m, 0, 'Lift'),
      'Tint': node(m, unreal.MaterialExpressionVectorParameter, parameter_name='Tint', default_value=unreal.LinearColor(1, 1, 1, 0))})
    prop(col, unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    save(m)
    print(f'AMPHI_READY backgrounds={len(plates)}')
else:
    print('AMPHI_SKIPPED no backgrounds')
