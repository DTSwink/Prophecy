// Tonelab brushwork (Kuwahara) for a post-process material Custom node. Port of the web lab's brush pass.
// Pasted verbatim into the Custom node of /Game/Tonelab/M_Tonelab by the Tonelab panel ("Rebuild material").
// Inputs: Scene (dummy PostProcessInput0 hookup) + scalar parameters with the same names as below.
// The two-look mode reads SceneDepth once and morphs the kernel before its single gather.
float2 uv = GetDefaultSceneTextureUV(Parameters, 14);
float2 px = View.BufferSizeAndInvSize.zw;
float3 src = SceneTextureLookup(uv, 14, false).rgb;
int mode = (int)(BlendMode + 0.5);
bool blend = mode > 0;
if (mode != 4 && Strength <= 0.0 && (!blend || FarStrength <= 0.0)) return src;
int variant = (int)(Variant + 0.5);
int farVariant = (int)(FarVariant + 0.5);
int dWhat = (int)(DWhat + 0.5);
int dCurve = (int)((blend ? BlendCurve : DCurve) + 0.5);
float t = 0.0;
float pr = 0.0;
if (mode == 3) pr = 1.0;
else if (mode != 2 && (blend || dWhat > 0 || FarSize != 1.0)) {
  float distM = SceneTextureLookup(GetDefaultSceneTextureUV(Parameters, 1), 1, false).r * 0.01;
  t = blend ? distM : saturate(distM / max(MaxDistance, 1.0));
  float start = blend ? BlendStart : DStart;
  float end = blend ? BlendEnd : DEnd;
  float a = min(start, end), b = max(start, end);
  float x = saturate((t - a) / max(b - a, 1e-4));
  pr = x;
  if (dCurve == 1) pr = x * x * (3.0 - 2.0 * x);
  else if (dCurve == 2) pr = x * x * x * (x * (6.0 * x - 15.0) + 10.0);
  else if (dCurve == 3) pr = x * x;
  else if (dCurve == 4) pr = 1.0 - (1.0 - x) * (1.0 - x);
  if (dCurve == 5 || a == b) pr = step(a, t);
  if (!blend && DDir >= 0.5) pr = 1.0 - pr;
}
if (mode == 4) return pr.xxx;

float amt = blend ? lerp(Strength, FarStrength, pr) : Strength;
if (!blend && (dWhat == 1 || dWhat == 3)) amt *= pr;
if (amt <= 0.0) return src;
float rr = blend ? lerp(Radius, FarRadius, pr) : Radius * lerp(1.0, FarSize, dWhat >= 2 ? pr : t);
rr = max(rr, 1.0);
float overlap = blend ? lerp(Overlap, FarOverlap, pr) : Overlap;
float sharpness = blend ? lerp(Sharpness, FarSharpness, pr) : Sharpness;
float flat = blend ? lerp(Flat, FarFlat, pr) : Flat;
float classic = variant == 0 ? 1.0 : 0.0;
if (blend) classic = lerp(classic, farVariant == 0 ? 1.0 : 0.0, pr);

// Sample one structure tensor when either endpoint uses stretched strokes.
float2 dir = float2(1.0, 0.0);
float k = 0.0;
float nearStretch = variant == 2 ? Stretch : 0.0;
float farStretch = blend && farVariant == 2 ? FarStretch : 0.0;
if (max(nearStretch, farStretch) > 0.0) {
  float3 sx = 0, sy = 0;
  float fs = max(blend ? lerp(Flow, FarFlow, pr) : Flow, 0.5);
  [unroll] for (int j = -1; j <= 1; j++) {
    [unroll] for (int i = -1; i <= 1; i++) {
      float3 c = SceneTextureLookup(uv + float2(i, j) * px * fs, 14, false).rgb;
      float wx = (j == 0 ? 2.0 : 1.0) * i, wy = (i == 0 ? 2.0 : 1.0) * j;
      sx += c * wx; sy += c * wy;
    }
  }
  float E = dot(sx, sx), F = dot(sx, sy), G = dot(sy, sy);
  float root = sqrt((E - G) * (E - G) + 4.0 * F * F);
  float l1 = 0.5 * (E + G + root), l2 = 0.5 * (E + G - root);
  float2 tv = float2(l1 - E, -F);
  float stretch = blend ? lerp(nearStretch, farStretch, pr) : nearStretch;
  if (stretch > 0.0) dir = dot(tv, tv) > 1e-8 ? normalize(tv) : float2(0.0, 1.0);
  float A = (l1 + l2) > 1e-6 ? (l1 - l2) / (l1 + l2) : 0.0;
  k = stretch * A;
}
float ax = rr * (1.0 + k), by = rr / (1.0 + k);
float2 perp = float2(-dir.y, dir.x);

// Both endpoints share a radius-independent disk of taps. Scale and rotate it
// in screen space while the acceptance test stays in the same unit disk.
int N = (int)clamp(ceil(blend ? max(Radius, FarRadius) : ax), 1.0, 7.0);
float stride = ax / N;
float zeta = 2.0 / rr;
float sz = sin(overlap);
float eta = (zeta + cos(overlap)) / max(sz * sz, 1e-4);
float4 m[8]; float3 s[8];
[unroll] for (int q1 = 0; q1 < 8; q1++) { m[q1] = 0; s[q1] = 0; }

[loop] for (int yy = -N; yy <= N; yy++) {
  [loop] for (int xx = -N; xx <= N; xx++) {
    float2 grid = float2(xx, yy);
    float2 off = grid * stride;
    float2 v = float2(dot(off, dir) / ax, dot(off, perp) / by) * 0.5;
    if (blend) {
      v = grid * (0.5 / N);
      off = (dir * (grid.x * ax) + perp * (grid.y * by)) / N;
    }
    if (dot(v, v) > 0.25) continue;
    float2 sampleUV = uv + off * px;
    if (blend) sampleUV = ClampSceneTextureUV(sampleUV, 14);
    float3 c = SceneTextureLookup(sampleUV, 14, false).rgb;
    float w[8];
    if (classic < 1.0) {
      float sum = 0, z, vxx, vyy;
      vxx = zeta - eta * v.x * v.x; vyy = zeta - eta * v.y * v.y;
      z = max(0, v.y + vxx);  w[0] = z * z; sum += w[0];
      z = max(0, -v.x + vyy); w[2] = z * z; sum += w[2];
      z = max(0, -v.y + vxx); w[4] = z * z; sum += w[4];
      z = max(0, v.x + vyy);  w[6] = z * z; sum += w[6];
      float2 r2 = 0.70710678 * float2(v.x - v.y, v.x + v.y);
      vxx = zeta - eta * r2.x * r2.x; vyy = zeta - eta * r2.y * r2.y;
      z = max(0, r2.y + vxx);  w[1] = z * z; sum += w[1];
      z = max(0, -r2.x + vyy); w[3] = z * z; sum += w[3];
      z = max(0, -r2.y + vxx); w[5] = z * z; sum += w[5];
      z = max(0, r2.x + vyy);  w[7] = z * z; sum += w[7];
      float g = exp(-3.125 * dot(v, v)) / max(sum, 1e-6);
      [unroll] for (int q2 = 0; q2 < 8; q2++) w[q2] *= g;
    }
    if (classic > 0.0) {
      float4 quadrants;
      quadrants.x = (v.x <= 0 && v.y <= 0) ? 1.0 : 0.0;
      quadrants.y = (v.x >= 0 && v.y <= 0) ? 1.0 : 0.0;
      quadrants.z = (v.x >= 0 && v.y >= 0) ? 1.0 : 0.0;
      quadrants.w = (v.x <= 0 && v.y >= 0) ? 1.0 : 0.0;
      if (classic >= 1.0) {
        w[0] = quadrants.x; w[2] = quadrants.y; w[4] = quadrants.z; w[6] = quadrants.w;
        w[1] = 0; w[3] = 0; w[5] = 0; w[7] = 0;
      } else {
        w[0] = lerp(w[0], quadrants.x, classic); w[2] = lerp(w[2], quadrants.y, classic);
        w[4] = lerp(w[4], quadrants.z, classic); w[6] = lerp(w[6], quadrants.w, classic);
        w[1] *= 1.0 - classic; w[3] *= 1.0 - classic; w[5] *= 1.0 - classic; w[7] *= 1.0 - classic;
      }
    }
    [unroll] for (int q3 = 0; q3 < 8; q3++) { m[q3] += float4(c * w[q3], w[q3]); s[q3] += c * c * w[q3]; }
  }
}

// The calmest sector wins; Sharpness decides how hard (same weighting as the lab).
float sig[8]; float smin = 1e9;
[unroll] for (int q4 = 0; q4 < 8; q4++) {
  if (m[q4].w > 1e-6) { m[q4].rgb /= m[q4].w; float3 vv = abs(s[q4] / m[q4].w - m[q4].rgb * m[q4].rgb); sig[q4] = vv.r + vv.g + vv.b; }
  else sig[q4] = 1e9;
  smin = min(smin, sig[q4]);
}
float4 acc = 0;
[unroll] for (int q5 = 0; q5 < 8; q5++) {
  float wq = sig[q5] >= 1e8 ? 0.0 : exp(-(sig[q5] - smin) * max(sharpness, 0.0) * 300.0);
  acc += float4(m[q5].rgb * wq, wq);
}
float3 paint = acc.w > 0 ? acc.rgb / acc.w : src;

// Flat colour: quantise OKLab lightness so each dab reads as one tone.
float levels = flat > 0 ? exp2(6.0 - 4.0 * min(1.0, flat)) : 0.0;
if (levels >= 2.0) {
#if TONELAB_BEFORE_AA
  // Keep the HDR peak when quantizing the hue and lightness of a dab.
  float peak = max(1.0, max(paint.r, max(paint.g, paint.b)));
  paint /= peak;
#endif
  float3 lin = pow(saturate(paint), 2.2);
  float l_ = pow(0.4122214708 * lin.r + 0.5363325363 * lin.g + 0.0514459929 * lin.b, 1.0 / 3.0);
  float m_ = pow(0.2119034982 * lin.r + 0.6806995451 * lin.g + 0.1073969566 * lin.b, 1.0 / 3.0);
  float s_ = pow(0.0883024619 * lin.r + 0.2817188376 * lin.g + 0.6299787005 * lin.b, 1.0 / 3.0);
  float L = 0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_;
  float A2 = 1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_;
  float B2 = 0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_;
  L = floor(L * levels + 0.5) / levels;
  float l3 = L + 0.3963377774 * A2 + 0.2158037573 * B2;
  float m3 = L - 0.1055613458 * A2 - 0.0638541728 * B2;
  float s3 = L - 0.0894841775 * A2 - 1.2914855480 * B2;
  l3 = l3 * l3 * l3; m3 = m3 * m3 * m3; s3 = s3 * s3 * s3;
  lin = float3(4.0767416621 * l3 - 3.3077115913 * m3 + 0.2309699292 * s3,
              -1.2684380046 * l3 + 2.6097574011 * m3 - 0.3413193965 * s3,
              -0.0041960863 * l3 - 0.7034186147 * m3 + 1.7076147010 * s3);
  paint = pow(saturate(lin), 1.0 / 2.2);
#if TONELAB_BEFORE_AA
  paint *= peak;
#endif
}
return lerp(src, paint, saturate(amt));
