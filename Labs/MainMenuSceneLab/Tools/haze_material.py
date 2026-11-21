"""Executed in the isolated scene material builder's namespace.

M_BeamHaze makes the air in the show light uneven. It is a Volume-domain
material on a large sphere; Unreal voxelizes it into the volumetric fog, so the
spotlight scatters more in the drifting wisps and less between them. That is
what gives the shafts their natural variation along their length. Density zero
adds nothing.
"""
assert pathlib.Path(unreal.Paths.get_project_file_path()).stem == 'MainMenuSceneLab'
m=material('M_BeamHaze')
m.set_editor_property('material_domain',unreal.MaterialDomain.MD_VOLUME)
m.set_editor_property('blend_mode',unreal.BlendMode.BLEND_ADDITIVE)
haze_noise=unreal.load_asset('/Engine/EngineSky/VolumetricClouds/VT_PerlinWorley_Balanced')
assert isinstance(haze_noise,unreal.VolumeTexture)
haze=custom(m,'''
float s=max(Scale,10.0);
// Slow drift, sinking slightly, like cold haze settling through the beam.
float3 drift=T*float3(.015,.035,-.05)*Speed;
float3 uv=P/s+drift;
float wa=Texture3DSampleLevel(Noise,NoiseSampler,frac(uv*.43+float3(.37,.11,.53)),0).r;
float wb=Texture3DSampleLevel(Noise,NoiseSampler,frac(uv*.43+float3(.81,.63,.29)-drift*.5),0).r;
float3 w=uv+float3(wa-.5,wb-.5,wa*wb-.25)*.8;
float n1=Texture3DSampleLevel(Noise,NoiseSampler,frac(w),0).r;
float n2=Texture3DSampleLevel(Noise,NoiseSampler,frac(w*2.3+float3(.2,.5,.1)),0).r;
float f=.65*n1+.35*n2;
float wisp=saturate((f-.5)*(1.0+6.0*saturate(Contrast))+.5);
// Extinction in inverse centimetres; 1e-4 is about twice the uniform beam haze.
float e=max(0,Density)*.0001*wisp;
return float3(e,e,e);
''',{'P':node(m,unreal.MaterialExpressionWorldPosition),'T':node(m,unreal.MaterialExpressionTime),
 'Noise':node(m,unreal.MaterialExpressionTextureObjectParameter,parameter_name='HazeNoise',texture=haze_noise,sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR),
 'Density':scalar(m,0,'HazeDensity'),'Speed':scalar(m,1,'HazeSpeed'),'Scale':scalar(m,140,'HazeScale'),'Contrast':scalar(m,.6,'HazeContrast')})
# Fog voxelization reads extinction from SubsurfaceColor and albedo from BaseColor.
prop(haze,unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
prop(vector(m,(1,1,1)),unreal.MaterialProperty.MP_BASE_COLOR)
save(m)
print('BEAM_HAZE_READY')
