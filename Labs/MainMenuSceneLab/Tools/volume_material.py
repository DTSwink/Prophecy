"""Prepare the lab's native heterogeneous-volume material; engine assets are read-only.

Executed by prepare_materials.py in Unreal's existing preparation commandlet.
Density is a real 3D field sampled by UE's volume renderer: a thin sheet of
cold smoke lying on the liquid, broken into drifting filaments. No surface
mesh, screen-space raymarch, fog sheet, or baked smoke image is used.
"""
import pathlib
import unreal


def prepare_volume_material():
    assert pathlib.Path(unreal.Paths.get_project_file_path()).stem == 'MainMenuSceneLab'
    lib = unreal.MaterialEditingLibrary
    root, name = '/Game/MenuScene', 'M_VolumetricSmoke'
    material = unreal.load_asset(root + '/' + name)
    if not material:
        material = unreal.AssetToolsHelpers.get_asset_tools().create_asset(
            name, root, unreal.Material, unreal.MaterialFactoryNew())
    lib.delete_all_material_expressions(material)
    material.set_editor_property('material_domain', unreal.MaterialDomain.MD_VOLUME)
    material.set_editor_property('blend_mode', unreal.BlendMode.BLEND_ADDITIVE)
    material.set_editor_property('shading_model', unreal.MaterialShadingModel.MSM_DEFAULT_LIT)
    lib.set_material_usage(material, unreal.MaterialUsage.MATUSAGE_HETEROGENEOUS_VOLUMES)

    def expr(cls, **props):
        result = lib.create_material_expression(material, cls)
        for key, value in props.items():
            result.set_editor_property(key, value)
        return result

    def scalar(parameter, value):
        return expr(unreal.MaterialExpressionScalarParameter,
                    parameter_name=parameter, default_value=value)

    def vector(parameter, value):
        return expr(unreal.MaterialExpressionVectorParameter,
                    parameter_name=parameter, default_value=unreal.LinearColor(*value, 0))

    # Epic's authored, tileable volume texture provides actual xyz structure.
    noise = unreal.load_asset('/Engine/EngineSky/VolumetricClouds/VT_PerlinWorley_Balanced')
    if not isinstance(noise, unreal.VolumeTexture):
        raise RuntimeError('Expected installed Epic VolumeTexture VT_PerlinWorley_Balanced')
    texture = expr(unreal.MaterialExpressionTextureObjectParameter,
                   parameter_name='DensityNoise', texture=noise,
                   sampler_type=unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR)
    inputs = {
        'P': expr(unreal.MaterialExpressionWorldPosition),
        'Noise': texture,
        'Center': vector('VolumeCenter', (0, 140, 20)),
        'Extent': vector('VolumeExtent', (260, 260, 18)),
        'Density': scalar('SmokeDensity', .0006),
        'Softness': scalar('SmokeSoftness', .6),
        'Clock': scalar('SceneTime', 0),
        'Scale': scalar('SmokeScale', 160),
        'Sharp': scalar('SmokeSharp', 3),
        'Fade': scalar('SmokeFade', .47),
    }
    code = r'''
// Cold smoke lying on the liquid. Extent.xy is the reach (depth, width),
// Extent.z the half height; the slab's bottom rests on the water. Returns
// extinction in inverse centimetres.
float3 q = (P - Center.xyz) / max(Extent.xyz, 1.0);
float soft = saturate(Softness);
// Fade: 0 keeps the layer dense right to its edge, 1 thins it gradually from the centre outward.
float radial = 1.0 - smoothstep(lerp(.95,0.0,saturate(Fade)),1.0,length(q.xy));
float h = saturate(q.z*.5 + .5);
float s = max(Scale,10.0);
float3 uv = P / float3(s,s,s*.5);
// The smoke churns in place: two slow, opposed warp fields fold the billows
// over each other. Nothing slides across the view as a fixed pattern.
float w1 = Texture3DSampleLevel(Noise,NoiseSampler,frac(uv*.31+float3(.37,.11,.53)+Clock*float3(.020,.013,.004)),0).r;
float w2 = Texture3DSampleLevel(Noise,NoiseSampler,frac(uv*.31+float3(.81,.63,.29)-Clock*float3(.014,.019,.003)),0).r;
float3 w = uv + float3(w1-.5,w2-.5,(w1*w2-.25))*1.5 + Clock*float3(0,.003,0);
float n1 = Texture3DSampleLevel(Noise,NoiseSampler,frac(w),0).r;
float n2 = Texture3DSampleLevel(Noise,NoiseSampler,frac(w*2.1+float3(.23,.57,.13)),0).r;
float n3 = Texture3DSampleLevel(Noise,NoiseSampler,frac(w*4.3+float3(.61,.19,.77)),0).r;
float cloud = .58*n1 + .30*n2 + .12*n3;
// Uneven top: in places the layer is a thin skin, in places it billows up.
float lift = Texture3DSampleLevel(Noise,NoiseSampler,frac(uv*.19+float3(.2,.7,.1)+Clock*float3(.006,-.004,0)),0).r;
float top = lerp(.18,1.0,smoothstep(.3,.8,lift));
float vertical = 1.0 - smoothstep(top*.35,top,h);
// Sharp separates the billows with clear air; Softness merges them into a veil.
float edge = lerp(.5,.3,soft);
float body = smoothstep(edge,edge+lerp(.18,.4,soft),cloud);
body = pow(body,max(Sharp,.5)*.5);
float extinction = max(0,Density) * radial * vertical * body;
return extinction.xxx;
'''
    pins = []
    for key in inputs:
        pin = unreal.CustomInput()
        pin.set_editor_property('input_name', key)
        pins.append(pin)
    density = expr(unreal.MaterialExpressionCustom,
                   output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3,
                   inputs=pins, code=code)
    for key, expression in inputs.items():
        lib.connect_material_expressions(expression, '', density, key)

    # UE's legacy Volume-domain path uses SubsurfaceColor as extinction and
    # BaseColor as single-scattering albedo, not the surface Opacity input.
    lib.connect_material_property(density, '', unreal.MaterialProperty.MP_SUBSURFACE_COLOR)
    albedo = expr(unreal.MaterialExpressionConstant3Vector,
                  constant=unreal.LinearColor(.9, .9, .92, 1))
    lib.connect_material_property(albedo, '', unreal.MaterialProperty.MP_BASE_COLOR)
    # SmokeGlow lets strands outside the show light's footprint still read, as if
    # lit by its spill and the pool. Zero leaves the smoke purely light-driven.
    glow_inputs = {'E': density, 'Glow': scalar('SmokeGlow', 0), 'Tint': vector('SmokeGlowTint', (1, .82, .8))}
    glow_pins = []
    for key in glow_inputs:
        pin = unreal.CustomInput()
        pin.set_editor_property('input_name', key)
        glow_pins.append(pin)
    glow = expr(unreal.MaterialExpressionCustom,
                output_type=unreal.CustomMaterialOutputType.CMOT_FLOAT3,
                inputs=glow_pins, code='return Tint.rgb*E.x*max(0,Glow);')
    for key, expression in glow_inputs.items():
        lib.connect_material_expressions(expression, '', glow, key)
    lib.connect_material_property(glow, '', unreal.MaterialProperty.MP_EMISSIVE_COLOR)
    lib.recompile_material(material)
    assert unreal.EditorAssetLibrary.save_loaded_asset(material, only_if_is_dirty=False), 'Could not save volume material; close the scene preview first'
    unreal.log('Prepared native heterogeneous smoke material: ' + material.get_path_name())
    return material


prepare_volume_material()
