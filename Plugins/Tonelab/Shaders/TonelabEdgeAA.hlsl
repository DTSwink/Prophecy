// A light spatial edge pass on the final, tonemapped brushwork.
const uint sceneId = PPI_PostProcessInput0;
const float2 viewUV = GetViewportUV(Parameters);
const float2 stepUV = GetSceneTextureViewSize(sceneId).zw;
struct FEdgeAA
{
    float3 Sample(float2 uv, uint id, bool filtered)
    {
        return SceneTextureLookup(ClampSceneTextureUV(ViewportUVToSceneTextureUV(uv, id), id), id, filtered).rgb;
    }
};
FEdgeAA edge;
float3 center = edge.Sample(viewUV, sceneId, false);
float3 nw = edge.Sample(viewUV + stepUV * float2(-1, -1), sceneId, false);
float3 ne = edge.Sample(viewUV + stepUV * float2( 1, -1), sceneId, false);
float3 sw = edge.Sample(viewUV + stepUV * float2(-1,  1), sceneId, false);
float3 se = edge.Sample(viewUV + stepUV * float2( 1,  1), sceneId, false);
const float3 luma = float3(0.2126, 0.7152, 0.0722);
float4 corners = float4(dot(nw, luma), dot(ne, luma), dot(sw, luma), dot(se, luma));
float c = dot(center, luma);
float low = min(c, min(min(corners.x, corners.y), min(corners.z, corners.w)));
float high = max(c, max(max(corners.x, corners.y), max(corners.z, corners.w)));
if (high - low < max(0.035, high * 0.15)) return center;
float2 tangent = float2(corners.z + corners.w - corners.x - corners.y,
                        corners.x + corners.z - corners.y - corners.w);
float stabilizer = max(dot(corners, 0.03125), 0.01);
tangent = clamp(tangent / (min(abs(tangent.x), abs(tangent.y)) + stabilizer), -4.0, 4.0);
float2 offset = tangent * stepUV * 0.20;
float3 filtered = 0.5 * (edge.Sample(viewUV - offset, sceneId, true) + edge.Sample(viewUV + offset, sceneId, true));
return lerp(center, filtered, 0.65);
