"""Executed in the isolated scene material builder's namespace.

M_Backdrop is a dim strip of red glow standing low behind the scene. The camera
never sees it directly: it is rendered only into the liquid's planar
reflection, where the moving waves stretch its mirror image into streaks.
"""
assert pathlib.Path(unreal.Paths.get_project_file_path()).stem == 'MainMenuSceneLab'
m=material('M_Backdrop')
m.set_editor_property('shading_model',unreal.MaterialShadingModel.MSM_UNLIT)
m.set_editor_property('two_sided',True)
glow=custom(m,'''
// Soft along its height and fading toward both ends, so no hard edge is mirrored.
float across=saturate(4.0*UV.x*(1.0-UV.x));
float along=smoothstep(0.0,.3,UV.y)*smoothstep(0.0,.3,1.0-UV.y);
return Color.rgb*max(0,Gain)*across*along;
''',{'UV':node(m,unreal.MaterialExpressionTextureCoordinate),'Gain':scalar(m,0,'BackdropGain'),
 'Color':node(m,unreal.MaterialExpressionVectorParameter,parameter_name='BackdropColor',default_value=unreal.LinearColor(1,.03,.04,0))})
prop(glow,unreal.MaterialProperty.MP_EMISSIVE_COLOR)
save(m)
print('BACKDROP_READY')
