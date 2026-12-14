"""Prophecy sky (v2, test asset): screen-space crepuscular rays from the clouds (post-process material).
 /Game/Prophecy/Ambient/Sky/M_ProphecyCloudRays - used by AProphecySky's post-process component (Docs/Sky.md)
Mitchell 2007 (GPU Gems 3 ch. 13) radial blur, with the sky as the light source: every pixel marches toward the sun's
screen position and sums how bright the *sky* is along the way (cloud bodies are dark, gaps and silver linings bright;
opaque geometry blocks). Bright gaps between clouds become rays, cloud bodies become the dark gaps between rays.
Runs at render resolution before the temporal upscaler (After DOF), so a per-pixel jitter lets few samples (Samples) look like many.
Run: UnrealEditor-Cmd <project> -run=pythonscript -script=<this file>, or in the editor via Tools/RunUnrealRemote.py"""
import os, json
import unreal

DEST = "/Game/Prophecy/Ambient/Sky"
NAME = "M_ProphecyCloudRays2"
AT = unreal.AssetToolsHelpers.get_asset_tools()
MEL = unreal.MaterialEditingLibrary
EAL = unreal.EditorAssetLibrary
MP = unreal.MaterialProperty
REPORT = os.path.join(unreal.Paths.project_saved_dir(), "SkyTest", "setup_rays2.json")
rep = {"errors": [], "warnings": []}

RAYS = r"""
// v2 (AAA pass): the light source is the sun's corona only, not the whole sky. Each pixel looks along its line to the sun
// and averages how much of the corona is open sky along the part of that line that lies inside the corona (SourceRadius).
// Cloud bodies far from the sun therefore never emit (no blurred copies of bright clouds), cloud edges crossing the corona
// cut dark beams, gaps let bright beams through, and the beams reach across the screen (Radius = fade distance).
// VUV: this pixel's viewport UV. SunUV.xy: the sun's viewport UV (set by AProphecySky each frame). Facing: 0..1.
if (Facing <= 0.001 || Intensity <= 0.0) return float3(0, 0, 0);
float2 aspect = float2(View.ViewSizeAndInvSize.x * View.ViewSizeAndInvSize.w, 1.0);
float2 toSun = SunUV.xy - VUV;
float distS = length(toSun * aspect);                       // screen heights
float fall = exp(-distS / max(Radius, 1e-3));               // beams fade with distance from the sun
if (fall < 0.002) return float3(0, 0, 0);
float open = 0.0;
[unroll] for (int k = 0; k < 5; k++)
{
    float2 o = (k == 0) ? float2(0, 0) : float2(k == 1 ? 1 : (k == 2 ? -1 : 0), k == 3 ? 1 : (k == 4 ? -1 : 0)) * GateRadius / aspect;
    float2 su = clamp(SunUV.xy + o, 0.001, 0.999);
    float2 sb = (su * View.ViewSizeAndInvSize.xy + View.ViewRectMin.xy) * View.BufferSizeAndInvSize.zw;
    open += (SceneTextureLookup(sb, 1, false).r > SkyDepth) ? 0.2 : 0.0;
}
float gate = saturate((open - 0.3) / 0.5);
if (gate <= 0.0) return float3(0, 0, 0);
const int N = (int)clamp(Samples, 4.0, 64.0);
float seg = min(distS, SourceRadius);                        // the part of the line inside the corona
float2 p0 = SunUV.xy - toSun * (seg / max(distS, 1e-5));
float2 stepUV = (SunUV.xy - p0) / N;
float2 px = VUV * View.ViewSizeAndInvSize.xy;
float jit = (Jitter > 0.5) ? frac(52.9829189 * frac(dot(px + float(View.StateFrameIndexMod8) * 5.588238, float2(0.06711056, 0.00583715)))) : 0.5;
float sum = 0.0, wsum = 0.0;
[loop] for (int i = 0; i < N; i++)
{
    float t = (i + jit) / N;
    float2 uv = p0 + (SunUV.xy - p0) * t;
    float r = seg * (1.0 - t) / max(SourceRadius, 1e-4);    // 0 at the sun, 1 at the corona's rim
    float wgt = exp(-3.0 * r * r) * pow(Decay, (1.0 - t) * N);
    float2 bu = (clamp(uv, 0.0, 1.0) * View.ViewSizeAndInvSize.xy + View.ViewRectMin.xy) * View.BufferSizeAndInvSize.zw;
    float depth = SceneTextureLookup(bu, 1, false).r;
    float3 c = SceneTextureLookup(bu, 14, false).rgb;
    float l = dot(c, float3(0.2126, 0.7152, 0.0722));
    sum += (depth > SkyDepth ? min(max(l - Threshold, 0.0), Cap) : 0.0) * wgt;
    wsum += wgt;
}
return Tint.rgb * (sum / max(wsum, 1e-4)) * Intensity * fall * Facing * gate + D * 0.0;
"""


def scalar(m, name, v, x, y):
    p = MEL.create_material_expression(m, unreal.MaterialExpressionScalarParameter, x, y)
    p.set_editor_property("parameter_name", name); p.set_editor_property("default_value", v); p.set_editor_property("group", "Cloud rays")
    return p


def vector(m, name, v, x, y):
    p = MEL.create_material_expression(m, unreal.MaterialExpressionVectorParameter, x, y)
    p.set_editor_property("parameter_name", name); p.set_editor_property("default_value", v); p.set_editor_property("group", "Cloud rays")
    return p


def scene_tex(m, ids, x, y):
    e = MEL.create_material_expression(m, unreal.MaterialExpressionSceneTexture, x, y)
    for i in ids:
        if hasattr(unreal.SceneTextureId, i):
            e.set_editor_property("scene_texture_id", getattr(unreal.SceneTextureId, i)); return e
    rep["errors"].append("no scene texture id among " + str(ids))
    return e


try:
    full = f"{DEST}/{NAME}"
    if EAL.does_asset_exist(full) and not EAL.delete_asset(full):
        rep["errors"].append("could not delete " + full)
    m = AT.create_asset(NAME, DEST, unreal.Material, unreal.MaterialFactoryNew())
    m.set_editor_property("material_domain", unreal.MaterialDomain.MD_POST_PROCESS)
    loc = None
    for n in ("BL_SCENE_COLOR_AFTER_DOF", "BL_AFTER_DOF", "BL_SCENE_COLOR_BEFORE_BLOOM", "BL_BEFORE_TONEMAPPING"):
        if hasattr(unreal.BlendableLocation, n):
            m.set_editor_property("blendable_location", getattr(unreal.BlendableLocation, n)); loc = n; break
    rep["blendable_location"] = loc
    rep["locations_available"] = [n for n in dir(unreal.BlendableLocation) if n.startswith("BL_")]
    sc = scene_tex(m, ("PPI_POST_PROCESS_INPUT0",), -900, -200)
    sd = scene_tex(m, ("PPI_SCENE_DEPTH",), -900, 100)
    sp = MEL.create_material_expression(m, unreal.MaterialExpressionScreenPosition, -900, 300)
    c = MEL.create_material_expression(m, unreal.MaterialExpressionCustom, -500, 100)
    c.set_editor_property("code", RAYS); c.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
    c.set_editor_property("description", "Prophecy cloud rays")
    names = ["VUV", "D", "SunUV", "Tint", "Facing", "Intensity", "Decay", "Threshold", "Radius", "SkyDepth", "Samples", "Cap", "GateRadius", "SourceRadius", "Jitter"]
    ins = []
    for n in names:
        ci = unreal.CustomInput(); ci.set_editor_property("input_name", n); ins.append(ci)
    c.set_editor_property("inputs", ins)
    rep["vuv"] = next((o for o in ("ViewportUV", "Viewport UV") if MEL.connect_material_expressions(sp, o, c, "VUV")), None)
    mask = MEL.create_material_expression(m, unreal.MaterialExpressionComponentMask, -700, 100)
    mask.set_editor_property("r", True); mask.set_editor_property("g", False); mask.set_editor_property("b", False); mask.set_editor_property("a", False)
    MEL.connect_material_expressions(sd, "Color", mask, "")
    MEL.connect_material_expressions(mask, "", c, "D")
    MEL.connect_material_expressions(vector(m, "SunUV", unreal.LinearColor(0.5, 0.4, 0, 0), -900, 450), "", c, "SunUV")
    MEL.connect_material_expressions(vector(m, "Tint", unreal.LinearColor(1.0, 0.88, 0.72, 1), -900, 600), "", c, "Tint")
    for i, (n, v) in enumerate((("Facing", 0.0), ("Intensity", 1.0), ("Decay", 1.0), ("Threshold", 1.0), ("Radius", 0.6), ("SkyDepth", 2.0e6), ("Samples", 24.0), ("Cap", 4.0), ("GateRadius", 0.04), ("SourceRadius", 0.12), ("Jitter", 1.0))):
        MEL.connect_material_expressions(scalar(m, n, v, -1200, -200 + i * 90), "", c, n)
    rgb = MEL.create_material_expression(m, unreal.MaterialExpressionComponentMask, -500, -200)
    rgb.set_editor_property("r", True); rgb.set_editor_property("g", True); rgb.set_editor_property("b", True); rgb.set_editor_property("a", False)
    MEL.connect_material_expressions(sc, "Color", rgb, "")
    add = MEL.create_material_expression(m, unreal.MaterialExpressionAdd, -250, 0)
    MEL.connect_material_expressions(rgb, "", add, "A"); MEL.connect_material_expressions(c, "", add, "B")
    MEL.connect_material_property(add, "", MP.MP_EMISSIVE_COLOR)
    MEL.recompile_material(m)
    rep["saved"] = bool(EAL.save_asset(full, only_if_is_dirty=False))
except Exception:
    import traceback
    rep["errors"].append(traceback.format_exc())
os.makedirs(os.path.dirname(REPORT), exist_ok=True)
json.dump(rep, open(REPORT, "w"), indent=1)
unreal.log("RAYSETUP errors=%d" % len(rep["errors"]))
