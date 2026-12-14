"""Prophecy sky: the volumetric cloud material (Nubis-style shaping on top of UE's cloud lighting).
 /Game/Prophecy/Ambient/Sky/M_ProphecyClouds      - Volume domain material for the Volumetric Cloud component
 /Game/Prophecy/Ambient/Sky/MI_ProphecyClouds_RDR - the tuned instance AProphecySky uses
Shape (Schneider 2015/2017, Hillaire 2016): a low-frequency cloud field gives coverage and cloud type per place, a
height profile per type (flat dark bases, rounded tops, towers where the type says so), a Perlin-Worley base shape
eroded by Worley detail (wispy at the base, billowy at the top), drifting with the global wind direction.
Lighting is UE's (Hillaire 2020): dual-lobe phase, multiple-scattering octaves, ground contribution, cloud shadow map.
Run in the open editor (Tools/RunUnrealRemote.py Exports/Sky/setup_sky.py) or as -run=pythonscript -script=<this file>"""
import os, json
import unreal

DEST = "/Game/Prophecy/Ambient/Sky"
AT = unreal.AssetToolsHelpers.get_asset_tools()
MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary
MP = unreal.MaterialProperty
REPORT = os.path.join(unreal.Paths.project_saved_dir(), "SkyTest", "setup.json")
rep = {"errors": [], "warnings": [], "textures": {}}

BASE_TEX = ["/Engine/EngineSky/VolumetricClouds/VT_PerlinWorley_Balanced", "/Engine/EngineSky/VolumetricClouds/T_VolumeNoiseShape128",
            "/Engine/EngineSky/VolumetricClouds/T_Volume_PerlinWorley_Balanced"]
DETAIL_TEX = ["/Engine/EngineSky/VolumetricClouds/T_VolumeNoiseErosion32", "/Engine/EngineSky/VolumetricClouds/T_VolumeNoiseShape64"]

CLOUD = r"""
// P: world position (cm), H: normalized altitude in the cloud layer (0 bottom .. 1 top), T: time (s)
// Base / Detail: tiling 3D noise (Perlin-Worley + Worley octaves), Wind: MPC_GlobalWind.WindMean (dir.xy, speed)
float T2 = T * TimeScale + TimeOffset;                         // TimeScale 0 = frozen at TimeOffset
float3 Pk = P * 1e-5;                                            // km
float2 wd = dot(Wind.xy, Wind.xy) > 0.01 ? normalize(Wind.xy) : float2(1, 0);
float2 drift = wd * (DriftKmps * T2);
float2 q = Pk.xy - drift;
// weather: where clouds are (coverage) and what kind (type); it evolves very slowly (clouds form and dissolve)
float4 wf = Texture3DSampleLevel(Base, BaseSampler, float3(q / FieldKm, 0.37 + T2 * FieldEvolve), 0);
float4 wt = Texture3DSampleLevel(Base, BaseSampler, float3(q / (FieldKm * 1.73) + 0.31, 0.71 + T2 * FieldEvolve * 0.7), 0);
float field = wf.r * 0.7 + wf.g * 0.3;
float c = smoothstep(1.0 - Coverage - 0.10, 1.0 - Coverage + 0.14, field);
float typ = smoothstep(0.30, 0.78, wt.r * 0.75 + wt.g * 0.25);
// height inside this cloud (0 = its base, 1 = its top); each cloud has its own base altitude
float top = lerp(TopMin, TopMax, typ);
float baseoff = wt.b * BaseVar;
float hb = saturate((H - baseoff) / max(top, 0.01));
float grad = smoothstep(0.0, BaseSharp, hb) * (1.0 - smoothstep(0.85, 1.0, hb));
// base shape (Schneider): Perlin-Worley dilated by Worley octaves; it rises slowly through the noise (convection):
// the profile / coverage below are applied every frame, so every moment is a well formed cloud
float4 n = Texture3DSampleLevel(Base, BaseSampler, float3(q, Pk.z * VertScale - T2 * EvolveKmps) / ShapeKm, 0);
float fbm = n.g * 0.625 + n.b * 0.25 + n.a * 0.125;
float base = saturate((n.r - (fbm - 1.0)) / (1.0 - (fbm - 1.0)));
// coverage narrows toward the top (domes) and slightly at the very bottom (rounded base corners, not boxes)
float pinch = lerp(BottomPinch, 1.0, smoothstep(0.0, BottomRound, hb));
float covh = c * saturate(1.0 - Rounding * pow(hb, RoundExp)) * pinch;
float shape = saturate((base * grad - (1.0 - covh)) / max(covh, 0.001)) * covh;
// erosion: wispy at the base, billowy higher up
float3 dp = float3(q, Pk.z - T2 * EvolveKmps) / DetailKm + (n.gba - 0.5) * Swirl + float3(0.0, 0.0, T2 * DetailRise);
float4 d = Texture3DSampleLevel(Detail, DetailSampler, dp, 0);
float hf = d.r * 0.625 + d.g * 0.25 + d.b * 0.125;
float hfm = lerp(hf, 1.0 - hf, saturate(hb * Wisp));
float dens = saturate((shape - hfm * DetailStrength) / max(1.0 - hfm * DetailStrength, 0.001));
dens *= lerp(BaseDensity, 1.0, saturate(hb * 4.0));            // thinner, softer bases
float conservative = (c > 0.0 && grad > 0.0) ? 1.0 : 0.0;     // where a cloud can be (empty-space skipping)
return float4(dens, conservative, typ, hb);
"""


def fresh(name, cls, factory):
    # always a brand-new asset: re-using one and clearing its graph left a second Volumetric Advanced Output behind
    full = f"{DEST}/{name}"
    if EAL.does_asset_exist(full):
        if not EAL.delete_asset(full):
            rep["errors"].append("could not delete " + full)
    return AT.create_asset(name, DEST, cls, factory)


def drop_old():
    for n in ("MI_ProphecyClouds_RDR", "M_ProphecyClouds"):		# instance first (it references the material)
        full = f"{DEST}/{n}"
        if EAL.does_asset_exist(full) and not EAL.delete_asset(full):
            rep["errors"].append("could not delete " + full)


def pick_tex(paths, key):
    for p in paths:
        t = unreal.load_asset(p)
        if t:
            info = {"path": p, "class": t.get_class().get_name()}
            for prop in ("srgb", "compression_settings"):
                try: info[prop] = str(t.get_editor_property(prop))
                except Exception: pass
            rep["textures"][key] = info
            return t
    rep["errors"].append("no texture for " + key)
    return None


def sampler_for(t):
    try:
        cs = t.get_editor_property("compression_settings")
        srgb = bool(t.get_editor_property("srgb"))
    except Exception:
        return unreal.MaterialSamplerType.SAMPLERTYPE_LINEAR_COLOR
    S = unreal.MaterialSamplerType
    if cs == unreal.TextureCompressionSettings.TC_GRAYSCALE: return S.SAMPLERTYPE_GRAYSCALE if srgb else S.SAMPLERTYPE_LINEAR_GRAYSCALE
    if cs == unreal.TextureCompressionSettings.TC_MASKS: return S.SAMPLERTYPE_MASKS
    if cs == unreal.TextureCompressionSettings.TC_ALPHA: return S.SAMPLERTYPE_ALPHA
    if cs == unreal.TextureCompressionSettings.TC_DISTANCE_FIELD_FONT: return S.SAMPLERTYPE_DISTANCE_FIELD_FONT
    return S.SAMPLERTYPE_COLOR if srgb else S.SAMPLERTYPE_LINEAR_COLOR


def scalar(m, name, v, x, y, group="Clouds"):
    p = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, x, y)
    p.set_editor_property("parameter_name", name); p.set_editor_property("default_value", v); p.set_editor_property("group", group)
    return p


def make_material(base, detail, mpc):
    m = fresh("M_ProphecyClouds", unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("material_domain", unreal.MaterialDomain.MD_VOLUME)
    m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
    wp = MEL.create_material_expression(m, unreal.MaterialExpressionWorldPosition, -2200, -400)
    csa = MEL.create_material_expression(m, unreal.MaterialExpressionCloudSampleAttribute, -2200, -250)
    tm = MEL.create_material_expression(m, unreal.MaterialExpressionTime, -2200, -100)
    tb = MEL.create_material_expression(m, unreal.MaterialExpressionTextureObject, -2200, 50); tb.set_editor_property("texture", base)
    try: tb.set_editor_property("sampler_type", sampler_for(base))
    except Exception as e: rep["warnings"].append("base sampler " + str(e))
    td = MEL.create_material_expression(m, unreal.MaterialExpressionTextureObject, -2200, 200); td.set_editor_property("texture", detail)
    try: td.set_editor_property("sampler_type", sampler_for(detail))
    except Exception as e: rep["warnings"].append("detail sampler " + str(e))
    wind = MEL.create_material_expression(m, unreal.MaterialExpressionCollectionParameter, -2200, 350)
    wind.set_editor_property("collection", mpc); wind.set_editor_property("parameter_name", "WindMean")
    params = [("Coverage", 0.38), ("FieldKm", 24.0), ("ShapeKm", 6.5), ("DetailKm", 3.0), ("DetailStrength", 0.32), ("Wisp", 4.0),
              ("BaseSharp", 0.07), ("TopMin", 0.28), ("TopMax", 0.95), ("DriftKmps", 0.004), ("Rounding", 1.2), ("RoundExp", 1.3),
              ("Swirl", 0.0), ("BaseDensity", 0.55),
              ("BaseVar", 0.06), ("BottomPinch", 0.7), ("BottomRound", 0.25), ("VertScale", 2.0),
              ("EvolveKmps", 0.0006), ("FieldEvolve", 0.00006), ("TimeOffset", 0.0), ("DetailRise", 0.002), ("TimeScale", 1.0)]
    c = MEL.create_material_expression(m, unreal.MaterialExpressionCustom, -1300, 0)
    c.set_editor_property("code", CLOUD); c.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT4)
    c.set_editor_property("description", "Prophecy cloud density")
    ins = []
    for n in ["P", "H", "T", "Base", "Detail", "Wind"] + [p[0] for p in params]:
        ci = unreal.CustomInput(); ci.set_editor_property("input_name", n); ins.append(ci)
    c.set_editor_property("inputs", ins)
    MEL.connect_material_expressions(wp, "", c, "P")
    rep["csa_out"] = next((o for o in ("NormAltitudeInLayer", "Normalized Altitude in Layer", "NormalizedAltitudeInLayer") if MEL.connect_material_expressions(csa, o, c, "H")), None)
    MEL.connect_material_expressions(tm, "", c, "T")
    MEL.connect_material_expressions(tb, "", c, "Base")
    MEL.connect_material_expressions(td, "", c, "Detail")
    MEL.connect_material_expressions(wind, "", c, "Wind")
    for i, (n, v) in enumerate(params):
        MEL.connect_material_expressions(scalar(m, n, v, -1800, 450 + i * 70), "", c, n)
    # density -> extinction (1/m), albedo
    dens = MEL.create_material_expression(m, unreal.MaterialExpressionComponentMask, -1000, 0)
    dens.set_editor_property("r", True); dens.set_editor_property("g", False); dens.set_editor_property("b", False); dens.set_editor_property("a", False)
    MEL.connect_material_expressions(c, "", dens, "")
    ext = scalar(m, "Extinction", 0.045, -1000, 150)
    mul = MEL.create_material_expression(m, unreal.MaterialExpressionMultiply, -800, 0)
    MEL.connect_material_expressions(dens, "", mul, "A"); MEL.connect_material_expressions(ext, "", mul, "B")
    MEL.connect_material_property(mul, "", MP.MP_SUBSURFACE_COLOR)
    alb = MEL.create_material_expression(m, unreal.MaterialExpressionVectorParameter, -800, -200)
    alb.set_editor_property("parameter_name", "Albedo"); alb.set_editor_property("default_value", unreal.LinearColor(0.96, 0.96, 0.96, 1)); alb.set_editor_property("group", "Clouds")
    MEL.connect_material_property(alb, "", MP.MP_BASE_COLOR)
    # advanced output: dual-lobe phase (silver lining + back glow), 2 multiple-scattering octaves, ground bounce,
    # conservative density for empty-space skipping
    adv = MEL.create_material_expression(m, unreal.MaterialExpressionVolumetricAdvancedMaterialOutput, -500, 300)
    for k, v in (("const_phase_g", 0.78), ("const_phase_g2", -0.22), ("const_phase_blend", 0.28), ("multi_scattering_approximation_octave_count", 2),
                 ("const_multi_scattering_contribution", 0.55), ("const_multi_scattering_occlusion", 0.45), ("const_multi_scattering_eccentricity", 0.55),
                 ("ground_contribution", True), ("clamp_multi_scattering_contribution", True), ("gray_scale_material", True)):
        try: adv.set_editor_property(k, v)
        except Exception as e: rep["warnings"].append(f"adv {k}: {e}")
    # phase and multiple-scattering as parameters (AProphecySky's lighting knobs); an unconnected pin uses the constant above
    rep["lighting_pins"] = {}
    for i, (pn, pin, v) in enumerate((("PhaseG", "PhaseG", 0.78), ("PhaseG2", "PhaseG2", -0.22), ("PhaseBlend", "PhaseBlend", 0.28),
                                      ("MSContribution", "MultiScatteringContribution", 0.55), ("MSOcclusion", "MultiScatteringOcclusion", 0.45),
                                      ("MSEccentricity", "MultiScatteringEccentricity", 0.55))):
        sp = scalar(m, pn, v, -800, 450 + i * 70, group="Lighting")
        rep["lighting_pins"][pn] = bool(MEL.connect_material_expressions(sp, "", adv, pin))
    cons = MEL.create_material_expression(m, unreal.MaterialExpressionComponentMask, -1000, 300)
    cons.set_editor_property("r", False); cons.set_editor_property("g", True); cons.set_editor_property("b", False); cons.set_editor_property("a", False)
    MEL.connect_material_expressions(c, "", cons, "")
    rep["conservative"] = next((n for n in ("ConservativeDensity", "Conservative Density") if MEL.connect_material_expressions(cons, "", adv, n)), None)
    # the cloud renderer's shaders (view, shadow map, sky AO) only exist in the shader map with the Volumetric Cloud
    # usage; an editor sets it when the material is assigned in a level, a game build cannot -> fallback -> assert
    rep["cloud_props"] = [p for p in dir(m) if "cloud" in p.lower()]
    rep["cloud_usages"] = [u for u in dir(unreal.MaterialUsage) if "VOLUMETRIC_CLOUD" in u.upper()]
    done = False
    for u in rep["cloud_usages"]:
        try:
            ok = MEL.set_material_usage(m, getattr(unreal.MaterialUsage, u))
            rep["usage_set"] = f"{u}: {ok}"; done = True
        except Exception as e:
            rep["warnings"].append(f"usage {u}: {e}")
    for p in ("used_with_volumetric_cloud",):
        try:
            m.set_editor_property(p, True); rep["usage_prop"] = p; done = True; break
        except Exception as e:
            rep["warnings"].append(f"prop {p}: {e}")
    if not done:
        rep["errors"].append("could not set the volumetric cloud usage")
    MEL.recompile_material(m)
    return m


def make_instance(m):
    mi = fresh("MI_ProphecyClouds_RDR", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    MEL.set_material_instance_parent(mi, m)
    MEL.update_material_instance(mi)
    return mi


try:
    drop_old()
    base = pick_tex(BASE_TEX, "base")
    detail = pick_tex(DETAIL_TEX, "detail")
    mpc = unreal.load_asset("/Game/Prophecy/Ambient/Wind/MPC_GlobalWind")
    m = make_material(base, detail, mpc)
    mi = make_instance(m)
    rep["saved"] = bool(EAL.save_directory(DEST, only_if_is_dirty=False, recursive=True))
    try:
        s = MEL.get_statistics(m)
        rep["stats"] = {"ps": s.num_pixel_shader_instructions, "vs": s.num_vertex_shader_instructions, "samplers": s.num_samplers}
        if s.num_pixel_shader_instructions <= 0: rep["warnings"].append("no pixel shader stats (compile failed, or not compiled in a commandlet)")
    except Exception as e:
        rep["warnings"].append("stats " + str(e))
except Exception:
    import traceback
    rep["errors"].append(traceback.format_exc())
os.makedirs(os.path.dirname(REPORT), exist_ok=True)
json.dump(rep, open(REPORT, "w"), indent=1)
unreal.log("SKYSETUP errors=%d" % len(rep["errors"]))
