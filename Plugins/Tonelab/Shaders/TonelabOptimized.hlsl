// Tonelab brushwork gather and resolve. Plus uses a checkerboard and a
// supplementary pass, with full-resolution evaluation for sparse sectors.
#if TONELAB_PLUS
struct FTonelabExtra
{
  int2 Anchor(int2 tile)
  {
    int y = tile.y * 4 + (tile.x & 3);
    // The supplementary pass fills holes in the primary checkerboard.
    int x = tile.x * 4 + 1 - (y & 1) + 2 * (tile.y & 1);
    return int2(x, y);
  }

  int2 Alternate(int2 tile)
  {
    int2 p = Anchor(tile);
    return tile * 4 + ((p - tile * 4 + 2) & 3);
  }

  float Contrast(int2 p, float2 invFull, uint sceneId)
  {
    float2 center = (float2(p) + 0.5) * invFull;
    float2 dx = float2(invFull.x, 0.0);
    float2 dy = float2(0.0, invFull.y);
    float3 c = SceneTextureLookup(ViewportUVToSceneTextureUV(center, sceneId), sceneId, false).rgb;
    float3 x = SceneTextureLookup(ClampSceneTextureUV(ViewportUVToSceneTextureUV(center + dx, sceneId), sceneId), sceneId, false).rgb;
    float3 y = SceneTextureLookup(ClampSceneTextureUV(ViewportUVToSceneTextureUV(center + dy, sceneId), sceneId), sceneId, false).rgb;
    return max(dot(c - x, c - x), dot(c - y, c - y));
  }

  int2 Select(int2 tile, float2 invFull, int2 size, uint sceneId)
  {
    int2 a = Anchor(tile);
    int2 b = Alternate(tile);
    if (any(b >= size)) return a;
    if (any(a >= size)) return b;
    return Contrast(b, invFull, sceneId) > Contrast(a, invFull, sceneId) ? b : a;
  }
};
FTonelabExtra extra;
#endif

const uint sceneId = PPI_PostProcessInput0;
float2 viewUV = GetViewportUV(Parameters);
#if TONELAB_PLUS
const float2 divisor = float2(2, 1);
#if TONELAB_RESOLVE || TONELAB_PLUS_EXTRA
const uint paintId = PPI_UserSceneTexture0;
const float4 lowSize = GetSceneTextureViewSize(paintId);
float2 fullSize = lowSize.xy * divisor;
#else
float2 fullSize = round(GetPixelPosition(Parameters) / viewUV) * divisor;
#endif
// Keep the anchor layout relative to the actual intermediate view, including
// when the scene buffer was rendered using a different screen percentage.
const float2 viewSize = GetSceneTextureViewSize(sceneId).xy;
fullSize.x = abs(viewSize.x - fullSize.x) < 2.0 ? viewSize.x : fullSize.x;
const float2 invFull = rcp(fullSize);
#if TONELAB_RESOLVE
const int2 pixelIndex = min(int2(viewUV * fullSize), int2(fullSize) - 1);
#else
const int2 pixelIndex = int2(GetPixelPosition(Parameters));
#if TONELAB_PLUS_EXTRA
int2 centerPixel = extra.Select(pixelIndex, invFull, int2(fullSize), sceneId);
#else
int phase = pixelIndex.y & 1;
int2 centerPixel = int2(pixelIndex.x * 2 + phase, pixelIndex.y);
#endif
viewUV = (min(float2(centerPixel), fullSize - 1.0) + 0.5) * invFull;
#endif
#endif
float2 uv = ViewportUVToSceneTextureUV(viewUV, sceneId);
float3 src = SceneTextureLookup(uv, sceneId, false).rgb;
int mode = (int)(BlendMode + 0.5);
bool blend = mode > 0;
if (Strength <= 0.0 && (!blend || FarStrength <= 0.0)) return src;

int distanceMode = (int)(DWhat + 0.5);
int curve = (int)((blend ? BlendCurve : DCurve) + 0.5);
float depth = 0.0;
float t = 0.0;
float ramp = 0.0;
#if TONELAB_RESOLVE
depth = SceneTextureLookup(ViewportUVToSceneTextureUV(viewUV, PPI_SceneDepth), PPI_SceneDepth, false).r;
#endif
if (mode == 3) ramp = 1.0;
else if (mode != 2 && (blend || distanceMode > 0 || FarSize != 1.0))
{
#if !TONELAB_RESOLVE
  depth = SceneTextureLookup(ViewportUVToSceneTextureUV(viewUV, PPI_SceneDepth), PPI_SceneDepth, false).r;
#endif
  float metres = depth * 0.01;
  t = blend ? metres : saturate(metres / max(MaxDistance, 1.0));
  float start = blend ? BlendStart : DStart;
  float end = blend ? BlendEnd : DEnd;
  float a = min(start, end);
  float b = max(start, end);
  float x = saturate((t - a) / max(b - a, 1e-4));
  ramp = x;
  if (curve == 1) ramp = x * x * (3.0 - 2.0 * x);
  else if (curve == 2) ramp = x * x * x * (x * (6.0 * x - 15.0) + 10.0);
  else if (curve == 3) ramp = x * x;
  else if (curve == 4) ramp = 1.0 - (1.0 - x) * (1.0 - x);
  if (curve == 5 || a == b) ramp = step(a, t);
  if (!blend && DDir >= 0.5) ramp = 1.0 - ramp;
}

float amount = blend ? lerp(Strength, FarStrength, ramp) : Strength;
if (!blend && (distanceMode == 1 || distanceMode == 3)) amount *= ramp;
if (amount <= 0.0) return src;

struct FTonelabFinish
{
  float3 Quantize(float3 paint, float flat)
  {
    // Match the reference OKLab lightness quantization.
    if (flat > 0.0)
    {
      float levels = exp2(6.0 - 4.0 * min(1.0, flat));
#if TONELAB_BEFORE_AA
      // Keep the HDR peak when quantizing the hue and lightness of a dab.
      float peak = max(1.0, max(paint.r, max(paint.g, paint.b)));
      paint /= peak;
#endif
      float3 linearRGB = pow(saturate(paint), 2.2);
      float3 lms = float3(dot(linearRGB, float3(0.4122214708, 0.5363325363, 0.0514459929)),
                          dot(linearRGB, float3(0.2119034982, 0.6806995451, 0.1073969566)),
                          dot(linearRGB, float3(0.0883024619, 0.2817188376, 0.6299787005)));
      lms = pow(lms, 1.0 / 3.0);
      float L = dot(lms, float3(0.2104542553, 0.7936177850, -0.0040720468));
      float A = dot(lms, float3(1.9779984951, -2.4285922050, 0.4505937099));
      float B = dot(lms, float3(0.0259040371, 0.7827717662, -0.8086757660));
      L = floor(L * levels + 0.5) / levels;
      lms = L + A * float3(0.3963377774, -0.1055613458, -0.0894841775)
              + B * float3(0.2158037573, -0.0638541728, -1.2914855480);
      lms = lms * lms * lms;
      linearRGB = float3(dot(lms, float3( 4.0767416621, -3.3077115913,  0.2309699292)),
                      dot(lms, float3(-1.2684380046,  2.6097574011, -0.3413193965)),
                      dot(lms, float3(-0.0041960863, -0.7034186147,  1.7076147010)));
      paint = pow(saturate(linearRGB), 1.0 / 2.2);
#if TONELAB_BEFORE_AA
      paint *= peak;
#endif
    }
    return paint;
  }

  float3 Paint(float4 moments[8], float evenMass, float oddMass, float sharpness, float3 src)
  {
    float sig[8];
    float minVariance = 1e9;
    [unroll] for (int q = 0; q < 8; ++q)
    {
      moments[q] *= rcp((q & 1) ? oddMass : evenMass);
      sig[q] = max(0.0, moments[q].w - dot(moments[q].rgb, moments[q].rgb));
      minVariance = min(minVariance, sig[q]);
    }
    float4 acc = 0;
    [unroll] for (int q = 0; q < 8; ++q)
    {
      float w = exp(-(sig[q] - minVariance) * max(sharpness, 0.0) * 300.0);
      acc += float4(moments[q].rgb * w, w);
    }
    return acc.w > 0.0 ? acc.rgb / acc.w : src;
  }
};
FTonelabFinish brushFinish;

#if TONELAB_PLUS
struct FTonelabSparse
{
  float4 Sample(float2 uv, float4 bounds, float2 offset, uint sceneId)
  {
    float3 c = SceneTextureLookup(clamp(uv + offset, bounds.xy, bounds.zw), sceneId, false).rgb;
    return float4(c, dot(c, c));
  }

  float2 Weights(float distance, float zeta)
  {
    float2 w = float2(zeta + distance, max(0.0, zeta - distance));
    w *= w;
    return w * (exp(-3.125 * distance * distance) * rcp(w.x + w.y));
  }
};

float narrowRadius = max(1.0, blend ? lerp(Radius, FarRadius, ramp) :
    Radius * lerp(1.0, FarSize, distanceMode >= 2 ? ramp : t));
int narrowN = (int)clamp(ceil(blend ? max(Radius, FarRadius) : narrowRadius), 1.0, 7.0);
float narrowOverlap = blend ? lerp(Overlap, FarOverlap, ramp) : Overlap;
float narrowZeta = 2.0 / narrowRadius;
float aperture = sin(narrowOverlap);
float narrowEta = (narrowZeta + cos(narrowOverlap)) / max(aperture * aperture, 1e-4);
bool nearRegular = Variant >= 0.5 && (Variant < 1.5 || Stretch <= 0.0);
bool farRegular = !blend || (FarVariant >= 0.5 && (FarVariant < 1.5 || FarStretch <= 0.0));
// Any nonzero coordinate in the rotated disk is at least 1/(sqrt(8)*N).
// Above this threshold, all off-axis and off-diagonal weights are exactly zero.
[branch] if (nearRegular && farRegular &&
    narrowEta > (narrowZeta + 0.50001) * (8.0 * narrowN * narrowN))
{
#if TONELAB_PLUS_EXTRA
  // The full-resolution resolve already handles this pixel exactly.
  return src;
#else
  const float4 bounds = blend ? GetSceneTextureUVMinMax(sceneId) : float4(0.0, 0.0, 1.0, 1.0);
  float4 moments[8];
  [unroll] for (int q = 0; q < 8; ++q) moments[q] = float4(src, dot(src, src)) * 0.125;
  float evenMass = 0.125;
  float oddMass = 0.125;
  float nInv = rcp(narrowN);
  float2 stride = View.BufferSizeAndInvSize.zw * (narrowRadius * nInv);
  FTonelabSparse kernel;
  [loop] for (int k = 1; k <= narrowN; ++k)
  {
    float2 w = kernel.Weights(k * (0.5 * nInv), narrowZeta);
    float2 d = stride * k;
    float4 x0 = kernel.Sample(uv, bounds, float2(d.x, 0.0), sceneId);
    float4 x1 = kernel.Sample(uv, bounds, float2(-d.x, 0.0), sceneId);
    float4 y0 = kernel.Sample(uv, bounds, float2(0.0, d.y), sceneId);
    float4 y1 = kernel.Sample(uv, bounds, float2(0.0, -d.y), sceneId);
    moments[0] += y0 * w.x + y1 * w.y;
    moments[2] += x1 * w.x + x0 * w.y;
    moments[4] += y1 * w.x + y0 * w.y;
    moments[6] += x0 * w.x + x1 * w.y;
    evenMass += w.x + w.y;
  }
  [loop] for (int k = 1; k * k * 2 <= narrowN * narrowN; ++k)
  {
    float2 w = kernel.Weights(k * (0.70710678 * nInv), narrowZeta);
    float2 d = stride * k;
    float4 d0 = kernel.Sample(uv, bounds, d, sceneId);
    float4 d1 = kernel.Sample(uv, bounds, float2(-d.x, d.y), sceneId);
    float4 d2 = kernel.Sample(uv, bounds, -d, sceneId);
    float4 d3 = kernel.Sample(uv, bounds, float2(d.x, -d.y), sceneId);
    moments[1] += d0 * w.x + d2 * w.y;
    moments[3] += d1 * w.x + d3 * w.y;
    moments[5] += d2 * w.x + d0 * w.y;
    moments[7] += d3 * w.x + d1 * w.y;
    oddMass += w.x + w.y;
  }
  float sharp = blend ? lerp(Sharpness, FarSharpness, ramp) : Sharpness;
  float flatness = blend ? lerp(Flat, FarFlat, ramp) : Flat;
  float3 painted = brushFinish.Quantize(brushFinish.Paint(moments, evenMass, oddMass, sharp, src), flatness);
#if TONELAB_RESOLVE
  return lerp(src, painted, saturate(amount));
#else
  return painted;
#endif
#endif
}
#endif

#if TONELAB_RESOLVE
#if TONELAB_PLUS
int2 storedIndex = int2(pixelIndex.x / 2, pixelIndex.y);
float2 paintUV = (float2(storedIndex) + 0.5) * lowSize.zw;
float3 paint = SceneTextureLookup(ViewportUVToSceneTextureUV(paintUV, paintId), paintId, false).rgb;
int phase = (pixelIndex.x ^ pixelIndex.y) & 1;
if (phase == 0)
{
  return lerp(src, paint, saturate(amount));
}
const uint extraId = PPI_UserSceneTexture1;
const int2 extraTile = pixelIndex / 4;
const int2 extraAnchor = extra.Anchor(extraTile);
const float4 extraSize = GetSceneTextureViewSize(extraId);
const int2 alternate = extra.Alternate(extraTile);
[branch] if ((all(pixelIndex == extraAnchor) || all(pixelIndex == alternate)) &&
    all(pixelIndex == extra.Select(extraTile, invFull, int2(fullSize), sceneId)))
{
  float2 extraUV = (float2(extraTile) + 0.5) * extraSize.zw;
  float3 additionalPaint = SceneTextureLookup(ViewportUVToSceneTextureUV(extraUV, extraId), extraId, false).rgb;
  return lerp(src, additionalPaint, saturate(amount));
}
float4 result = 0.0;
[unroll] for (int i = 0; i < 4; ++i)
{
  const int2 offset = i < 2 ? int2(i * 2 - 1, 0) : int2(0, i * 2 - 5);
  int2 tapIndex = pixelIndex + offset;
  if (any(tapIndex < 0) || any(tapIndex >= int2(fullSize))) continue;
  float2 tapView = (float2(tapIndex) + 0.5) * invFull;
  float2 depthUV = ClampSceneTextureUV(ViewportUVToSceneTextureUV(tapView, PPI_SceneDepth), PPI_SceneDepth);
  float tapDepth = SceneTextureLookup(depthUV, PPI_SceneDepth, false).r;
  float dz = abs(tapDepth - depth) / max(min(tapDepth, depth), 100.0);
  float affinity = rcp(1.0 + 300.0 * dz * dz);
  float3 guide = SceneTextureLookup(ClampSceneTextureUV(ViewportUVToSceneTextureUV(tapView, sceneId), sceneId), sceneId, false).rgb;
  float3 delta = guide - src;
  affinity *= rcp(1.0 + 90.0 * dot(delta, delta));
  float2 tap = (float2(tapIndex.x / 2, tapIndex.y) + 0.5) * lowSize.zw;
  float3 color = SceneTextureLookup(ViewportUVToSceneTextureUV(tap, paintId), paintId, false).rgb;
  result += float4(color * affinity, affinity);
}
// A thin foreground feature may have no corresponding low-resolution sample.
if (result.w < 1e-4) return src;
return lerp(src, result.rgb / result.w, saturate(amount));

#else
const uint paintId = PPI_UserSceneTexture0;
float4 lowSize = GetSceneTextureViewSize(paintId);
float2 pixel = GetViewportUV(Parameters) * lowSize.xy - 0.5;
float2 corner = floor(pixel);
float2 f = frac(pixel);
float4 result = 0;
#if TONELAB_SEMI
float3 colorSum = 0;
float3 colorSquare = 0;
float3 crossSum = 0;
#endif
[unroll] for (int j = 0; j < 2; ++j)
{
  [unroll] for (int i = 0; i < 2; ++i)
  {
    float2 tapView = (clamp(corner + float2(i, j), 0.0, lowSize.xy - 1.0) + 0.5) * lowSize.zw;
    float2 depthUV = ClampSceneTextureUV(ViewportUVToSceneTextureUV(tapView, PPI_SceneDepth), PPI_SceneDepth);
    float tapDepth = SceneTextureLookup(depthUV, PPI_SceneDepth, false).r;
    float dz = abs(tapDepth - depth) / max(min(tapDepth, depth), 100.0);
    float affinity = rcp(1.0 + 300.0 * dz * dz);
    float weight = (i ? f.x : 1.0 - f.x) * (j ? f.y : 1.0 - f.y) * affinity;
    float2 tap = ClampSceneTextureUV(ViewportUVToSceneTextureUV(tapView, paintId), paintId);
    float3 color = SceneTextureLookup(tap, paintId, false).rgb;
#if TONELAB_SEMI
    float2 guideUV = ClampSceneTextureUV(ViewportUVToSceneTextureUV(tapView, sceneId), sceneId);
    float3 guide = SceneTextureLookup(guideUV, sceneId, false).rgb;
    float3 delta = guide - src;
    weight *= rcp(1.0 + 25.0 * dot(delta, delta));
    colorSum += guide * weight;
    colorSquare += guide * guide * weight;
    crossSum += guide * color * weight;
#endif
    result += float4(color * weight, weight);
  }
}
#if TONELAB_SEMI
// Search the neighboring rows when the two horizontal anchors straddle
// another surface. This keeps more of the original paint at silhouettes.
if (result.w < 0.08)
{
  float2 nearest = floor(pixel + 0.5);
  [unroll] for (int j = -1; j <= 1; j += 2)
  {
    float2 tapView = (clamp(nearest + float2(0, j), 0.0, lowSize.xy - 1.0) + 0.5) * lowSize.zw;
    float2 zUV = ClampSceneTextureUV(ViewportUVToSceneTextureUV(tapView, PPI_SceneDepth), PPI_SceneDepth);
    float z = SceneTextureLookup(zUV, PPI_SceneDepth, false).r;
    float dz = abs(z - depth) / max(min(z, depth), 100.0);
    float2 guideUV = ClampSceneTextureUV(ViewportUVToSceneTextureUV(tapView, sceneId), sceneId);
    float3 guide = SceneTextureLookup(guideUV, sceneId, false).rgb;
    float3 delta = guide - src;
    float weight = 0.25 * rcp((1.0 + 300.0 * dz * dz) * (1.0 + 25.0 * dot(delta, delta)));
    float2 paintUV = ClampSceneTextureUV(ViewportUVToSceneTextureUV(tapView, paintId), paintId);
    float3 color = SceneTextureLookup(paintUV, paintId, false).rgb;
    result += float4(color * weight, weight);
    colorSum += guide * weight;
    colorSquare += guide * guide * weight;
    crossSum += guide * color * weight;
  }
}
#endif
// A thin foreground feature may have no corresponding low-resolution sample.
if (result.w < 1e-4) return src;
#if TONELAB_SEMI
// Estimate how strongly source detail survives the paint across nearby anchors.
float invWeight = rcp(result.w);
float3 meanPaint = result.rgb * invWeight;
float3 meanGuide = colorSum * invWeight;
float3 variance = max(0.0, colorSquare * invWeight - meanGuide * meanGuide);
float3 covariance = crossSum * invWeight - meanPaint * meanGuide;
float3 slope = saturate(covariance / (variance + 0.00015));
#if TONELAB_BEFORE_AA
float3 paint = max(0.0, meanPaint + slope * (src - meanGuide));
#else
float3 paint = saturate(meanPaint + slope * (src - meanGuide));
#endif
return lerp(src, paint, saturate(amount));

#else
return lerp(src, result.rgb / result.w, saturate(amount));

#endif

#endif

#else
int variant = (int)(Variant + 0.5);
int farVariant = (int)(FarVariant + 0.5);
float radius = blend ? lerp(Radius, FarRadius, ramp) : Radius * lerp(1.0, FarSize, distanceMode >= 2 ? ramp : t);
radius = max(radius, 1.0);
float overlap = blend ? lerp(Overlap, FarOverlap, ramp) : Overlap;
float sharpness = blend ? lerp(Sharpness, FarSharpness, ramp) : Sharpness;
float flat = blend ? lerp(Flat, FarFlat, ramp) : Flat;
float nearClassic = variant == 0 ? 1.0 : 0.0;
float classic = blend ? lerp(nearClassic, farVariant == 0 ? 1.0 : 0.0, ramp) : nearClassic;

float2 texel = View.BufferSizeAndInvSize.zw;
float2 direction = float2(1.0, 0.0);
float stretchFactor = 0.0;
float nearStretch = variant == 2 ? Stretch : 0.0;
float farStretch = blend && farVariant == 2 ? FarStretch : 0.0;
[branch] if (max(nearStretch, farStretch) > 0.0)
{
  float3 sx = 0;
  float3 sy = 0;
  float flow = max(blend ? lerp(Flow, FarFlow, ramp) : Flow, 0.5);
  [unroll] for (int j = -1; j <= 1; ++j)
  {
    [unroll] for (int i = -1; i <= 1; ++i)
    {
      if (i == 0 && j == 0) continue;
      float3 color = SceneTextureLookup(uv + float2(i, j) * texel * flow, sceneId, false).rgb;
      sx += color * ((j == 0 ? 2.0 : 1.0) * i);
      sy += color * ((i == 0 ? 2.0 : 1.0) * j);
    }
  }
  float e = dot(sx, sx);
  float f = dot(sx, sy);
  float g = dot(sy, sy);
  float root = sqrt((e - g) * (e - g) + 4.0 * f * f);
  float lambda = 0.5 * (e + g + root);
  float2 tangent = float2(lambda - e, -f);
  float stretch = blend ? lerp(nearStretch, farStretch, ramp) : nearStretch;
  if (stretch > 0.0) direction = dot(tangent, tangent) > 1e-8 ? normalize(tangent) : float2(0.0, 1.0);
  stretchFactor = stretch * (e + g > 1e-6 ? root / (e + g) : 0.0);
}

float ax = radius * (1.0 + stretchFactor);
float by = radius / (1.0 + stretchFactor);
float2 perpendicular = float2(-direction.y, direction.x);
int n = (int)clamp(ceil(blend ? max(Radius, FarRadius) : ax), 1.0, 7.0);
float invN = rcp(n);
float zeta = 2.0 / radius;
float sz = sin(overlap);
float eta = (zeta + cos(overlap)) / max(sz * sz, 1e-4);

struct FTonelabSectors
{
  void Polynomial(float2 v, float zeta, float eta, out float4 even, out float4 odd)
  {
    float2 d = 0.70710678 * float2(v.x - v.y, v.x + v.y);
    float2 v2 = v * v;
    float2 d2 = d * d;
    even = max(0.0, zeta - eta * v2.xyxy + float4(v.y, -v.x, -v.y, v.x));
    odd = max(0.0, zeta - eta * d2.xyxy + float4(d.y, -d.x, -d.y, d.x));
    even *= even;
    odd *= odd;
    float scale = exp(-3.125 * dot(v, v)) / max(dot(even + odd, 1.0), 1e-6);
    even *= scale;
    odd *= scale;
  }
};
FTonelabSectors sectors;

// RGB means and the sum of the channel-wise second moments.
float4 moments[8];
float masses[8];
float4 center = float4(src, dot(src, src));
float massEven = lerp(0.125, 1.0, classic);
float massOdd = 0.125 * (1.0 - classic);
[unroll] for (int q = 0; q < 8; ++q)
{
  moments[q] = center * ((q & 1) ? massOdd : massEven);
}

[branch] if (!blend && stretchFactor > 0.0)
{
  // The legacy anisotropic mode sampled an axis-aligned grid clipped by a
  // rotated ellipse. Keep that footprint for older single-look presets.
  [unroll] for (int q = 0; q < 8; ++q) masses[q] = 0.125;
  float stride = ax * invN;
#if TONELAB_SEMI
  // Opposite taps have identical support and exchange sectors by 180 degrees.
  // Compute one set of weights for both while keeping the legacy ellipse.
#if TONELAB_PLUS
  // Solve the ellipse equation along each row to avoid testing the empty corners.
  const float axisRatio = ax / by;
  const float det = axisRatio * axisRatio;
  const float a = direction.x * direction.x + det * perpendicular.x * perpendicular.x;
  const float b = direction.x * direction.y + det * perpendicular.x * perpendicular.y;
  const float invA = rcp(a);
  const float maxRow = n * sqrt(a / det);
  const int lastRow = min(n, (int)floor(maxRow + 0.001));
  [loop] for (int j = 0; j <= lastRow; ++j)
  {
    float centerX = -b * invA * j;
    float halfWidth = sqrt(max(0.0, n * n * invA - det * invA * invA * (j * j)));
    int left = max(j == 0 ? 1 : -n, (int)ceil(centerX - halfWidth - 0.001));
    int right = min(n, (int)floor(centerX + halfWidth + 0.001));
    [loop] for (int i = left; i <= right; ++i)
    {
#else
  [loop] for (int j = 0; j <= n; ++j)
  {
    [loop] for (int i = (j == 0 ? 1 : -n); i <= n; ++i)
    {
#endif
      float2 offset = float2(i, j) * stride;
      float2 v = 0.5 * float2(dot(offset, direction) / ax, dot(offset, perpendicular) / by);
      if (dot(v, v) > 0.25) continue;
      float4 even, odd;
      sectors.Polynomial(v, zeta, eta, even, odd);
      if (dot(even + odd, 1.0) <= 0.0) continue;
      float2 delta = offset * texel;
      float3 a = SceneTextureLookup(uv + delta, sceneId, false).rgb;
      float3 b = SceneTextureLookup(uv - delta, sceneId, false).rgb;
      float4 ma = float4(a, dot(a, a));
      float4 mb = float4(b, dot(b, b));
      [unroll] for (int q = 0; q < 4; ++q)
      {
        const int opposite = (q + 2) & 3;
        moments[2*q] += ma * even[q] + mb * even[opposite];
        moments[2*q+1] += ma * odd[q] + mb * odd[opposite];
        masses[2*q] += even[q] + even[opposite];
        masses[2*q+1] += odd[q] + odd[opposite];
      }
    }
  }
#else
  [loop] for (int j = -n; j <= n; ++j)
  {
    [loop] for (int i = -n; i <= n; ++i)
    {
      if (i == 0 && j == 0) continue;
      float2 offset = float2(i, j) * stride;
      float2 v = 0.5 * float2(dot(offset, direction) / ax, dot(offset, perpendicular) / by);
      if (dot(v, v) > 0.25) continue;
      float4 even, odd;
      sectors.Polynomial(v, zeta, eta, even, odd);
      float3 color = SceneTextureLookup(uv + offset * texel, sceneId, false).rgb;
      float4 tapMoments = float4(color, dot(color, color));
      [unroll] for (int q = 0; q < 4; ++q)
      {
        moments[2*q] += tapMoments * even[q];
        moments[2*q+1] += tapMoments * odd[q];
        masses[2*q] += even[q];
        masses[2*q+1] += odd[q];
      }
    }
  }
#endif
}
else
{
  // Rotating a tap by 90 degrees rotates its sector weights by two slots.
  // Evaluate the weights once for each group of four taps.
  float2 axisX = direction * (ax * invN) * texel;
  float2 axisY = perpendicular * (by * invN) * texel;
  float4 bounds = GetSceneTextureUVMinMax(sceneId);
#if TONELAB_PLUS
  // Each group contributes a four-point cyclic convolution. Accumulate in
  // the Fourier basis and transform once after the loop to reuse the sums.
  float4 evenDC = 0, evenNyquist = 0, evenCos = 0, evenSin = 0;
  float4 oddDC = 0, oddNyquist = 0, oddCos = 0, oddSin = 0;
#endif
  [loop] for (int gy = 0; gy < n; ++gy)
  {
    [loop] for (int gx = 1; gx <= n; ++gx)
    {
      if (gx * gx + gy * gy > n * n) break;
      float2 v = float2(gx, gy) * (0.5 * invN);
      float4 even = 0;
      float4 odd = 0;
      [branch] if (classic < 1.0)
      {
        sectors.Polynomial(v, zeta, eta, even, odd);
        even *= 1.0 - classic;
        odd *= 1.0 - classic;
      }
      even.z += classic;
      even.y += gy == 0 ? classic : 0.0;
#if TONELAB_SEMI
      // A narrow sector profile can leave this entire rotation group empty.
      if (dot(even + odd, 1.0) <= 0.0) continue;
#endif
      float2 off0 = gx * axisX + gy * axisY;
      float2 off1 = gx * axisY - gy * axisX;
      float3 c0 = SceneTextureLookup(clamp(uv + off0, bounds.xy, bounds.zw), sceneId, false).rgb;
      float3 c1 = SceneTextureLookup(clamp(uv + off1, bounds.xy, bounds.zw), sceneId, false).rgb;
      float3 c2 = SceneTextureLookup(clamp(uv - off0, bounds.xy, bounds.zw), sceneId, false).rgb;
      float3 c3 = SceneTextureLookup(clamp(uv - off1, bounds.xy, bounds.zw), sceneId, false).rgb;
      float4 s0 = float4(c0, dot(c0, c0));
      float4 s1 = float4(c1, dot(c1, c1));
      float4 s2 = float4(c2, dot(c2, c2));
      float4 s3 = float4(c3, dot(c3, c3));
#if TONELAB_PLUS
      float4 sx = s0 + s2;
      float4 sy = s1 + s3;
      float4 sc = s0 - s2;
      float4 ss = s1 - s3;
      float4 dc = sx + sy;
      float4 nq = sx - sy;
      float2 es = even.xy + even.zw;
      float2 os = odd.xy + odd.zw;
      float2 ed = even.xy - even.zw;
      float2 od = odd.xy - odd.zw;
      float eSum = es.x + es.y;
      float oSum = os.x + os.y;
      evenDC += dc * eSum;
      oddDC += dc * oSum;
      evenNyquist += nq * (es.x - es.y);
      oddNyquist += nq * (os.x - os.y);
      evenCos += sc * ed.x - ss * ed.y;
      evenSin += sc * ed.y + ss * ed.x;
      oddCos += sc * od.x - ss * od.y;
      oddSin += sc * od.y + ss * od.x;
      massEven += eSum;
      massOdd += oSum;
#else
      [unroll] for (int q = 0; q < 4; ++q)
      {
        moments[2*q] += s0*even[q] + s1*even[(q+3)&3] + s2*even[(q+2)&3] + s3*even[(q+1)&3];
        moments[2*q+1] += s0*odd[q] + s1*odd[(q+3)&3] + s2*odd[(q+2)&3] + s3*odd[(q+1)&3];
      }
      massEven += dot(even, 1.0);
      massOdd += dot(odd, 1.0);
#endif
    }
  }
#if TONELAB_PLUS
  moments[0] += (evenDC + evenNyquist + 2.0 * evenCos) * 0.25;
  moments[2] += (evenDC - evenNyquist + 2.0 * evenSin) * 0.25;
  moments[4] += (evenDC + evenNyquist - 2.0 * evenCos) * 0.25;
  moments[6] += (evenDC - evenNyquist - 2.0 * evenSin) * 0.25;
  moments[1] += (oddDC + oddNyquist + 2.0 * oddCos) * 0.25;
  moments[3] += (oddDC - oddNyquist + 2.0 * oddSin) * 0.25;
  moments[5] += (oddDC + oddNyquist - 2.0 * oddCos) * 0.25;
  moments[7] += (oddDC - oddNyquist - 2.0 * oddSin) * 0.25;
#endif
  [unroll] for (int q = 0; q < 8; ++q) masses[q] = (q & 1) ? massOdd : massEven;
}

float sig[8];
float leastVariance = 1e9;
[unroll] for (int q = 0; q < 8; ++q)
{
  moments[q] *= rcp(max(masses[q], 1e-6));
  float3 mean = moments[q].rgb;
  sig[q] = masses[q] > 1e-6 ? max(0.0, moments[q].w - dot(mean, mean)) : 1e9;
  leastVariance = min(leastVariance, sig[q]);
}
float4 acc = 0;
[unroll] for (int q = 0; q < 8; ++q)
{
  float weight = sig[q] >= 1e8 ? 0.0 : exp(-(sig[q] - leastVariance) * max(sharpness, 0.0) * 300.0);
  acc += float4(moments[q].rgb * weight, weight);
}
float3 paint = acc.w > 0 ? acc.rgb / acc.w : src;

paint = brushFinish.Quantize(paint, flat);
return paint;
#endif
