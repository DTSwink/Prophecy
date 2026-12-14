// Custom material node: cheap expression wrinkles + skin colour for MetaHuman-UV heads (Boss first).
// Output type: CMOT Float 3 = tangent-space normal -> material Normal pin.
// Additional output (Custom node > Additional Outputs): OutColor, CMOT Float 3 -> Base Color.
//
// Inputs (exact names):
//   UV            TexCoord[0]
//   BaseNormal    float3 tangent normal already used by the head (normalized, DirectX/UE convention)
//   BaseColor     float3 linear base colour already used by the head
//   Detail        Texture Object T_Face_WrinkleDetail  (sRGB OFF) RG = stretch normal XY, BA = compress normal XY
//   M0..M3        Texture Objects T_Face_WrinkleMasks_0..3 (sRGB OFF); M3.BA = relative blood change
//   Flush         Texture Object T_Face_FlushRegion (sRGB OFF, R)
//   Blink_L, Blink_R, JawOpen, Effort, Pain, Shout, Anger, Fear, Grin, Dead, LookDown   scalar params 0..1,
//     same names as the morph targets (one curve flagged Morph + Material drives both)
//   FlushExtra (default 0), FlushStrength (default 1)   scalar params
//   GameTime      Time node (default: game time, respects pause/dilation = UWorld::GetTimeSeconds)
//   DeathTime     scalar param, default -1 (alive). Set ONCE at death to World->GetTimeSeconds();
//                 set back to -1 on revive/reset. The fade then runs on the GPU clock, no per-tick CPU work.
//   PaleDuration  scalar param, default 8 (seconds for blood to drain), PaleStrength default 1
//
// Cost: alive + neutral face = 0 texture reads (uniform branch). Expressive = 5 reads (1x1024, 4x256)
//       + 1 read of a 128 texture when flushed, ~50 ALU. Face pixels only.
// Pallor: smoothstep over PaleDuration after DeathTime, independent of the Dead morph curve (never snaps).
// Copy the PALLOR block (with GameTime/DeathTime/PaleDuration/PaleStrength) into the body material too,
// and set the parameters on all of the mesh's materials (SetScalarParameterValueOnMaterials).
float3 c = BaseColor;
float3 n = BaseNormal;
float bl = Blink_L + Dead + 0.7 * LookDown;
float br = Blink_R + Dead + 0.7 * LookDown;
float total = bl + br + JawOpen + Effort + Pain + Shout + Anger + Fear + Grin + FlushExtra;
[branch] if (total > 0.001) {
    float4 m0 = M0.Sample(M0Sampler, UV);   // Blink_L.s  Blink_R.s  JawOpen.s  Effort.s
    float4 m1 = M1.Sample(M1Sampler, UV);   // Effort.c   Pain.s     Pain.c     Shout.s
    float4 m2 = M2.Sample(M2Sampler, UV);   // Shout.c    Anger.s    Anger.c    Fear.s
    float4 m3 = M3.Sample(M3Sampler, UV);   // Fear.c     Grin.s     blood.s    blood.c
    float ws = saturate(dot(m0, float4(bl, br, JawOpen, Effort)) + m1.y * Pain + m1.w * Shout + m2.y * Anger + m2.w * Fear + m3.y * Grin);
    float wc = saturate(m1.x * Effort + m1.z * Pain + m2.x * Shout + m2.z * Anger + m3.x * Fear);

    // colour: local blood displacement (relative, along one red direction), then whole-face flush
    const float3 RedDir = float3(0.9558, 0.2452, 0.1671);
    float blood = (ws * (m3.z * 2 - 1) + wc * (m3.w * 2 - 1)) * 0.35;
    c += blood * dot(c, RedDir) * RedDir;
    float flush = saturate(0.6 * Effort + 0.8 * Shout + 0.6 * Anger + 0.35 * Pain + FlushExtra) * FlushStrength;
    [branch] if (flush > 0.001) {
        float fr = Flush.Sample(FlushSampler, UV).r;
        c *= lerp(float3(1, 1, 1), float3(1.0, 0.78, 0.80), flush * fr);
    }

    // normal: derivative-space add of the two wrinkle layers
    float4 d = Detail.Sample(DetailSampler, UV) * 2 - 1;
    float2 ss = -d.xy / max(sqrt(saturate(1 - dot(d.xy, d.xy))), 0.05);
    float2 sc = -d.zw / max(sqrt(saturate(1 - dot(d.zw, d.zw))), 0.05);
    float2 sb = -n.xy / max(n.z, 0.05);
    n = normalize(float3(-(sb + ws * ss + wc * sc), 1));
}

// PALLOR (also used in the body material): eases in over PaleDuration seconds after DeathTime
float pale = 0;
[branch] if (DeathTime >= 0) {
    pale = PaleStrength * smoothstep(0, 1, saturate((GameTime - DeathTime) / max(PaleDuration, 0.01)));
    float lum = dot(c, float3(0.2126, 0.7152, 0.0722));
    c = lerp(c, lum * float3(0.95, 0.97, 1.0) * 1.05, 0.35 * pale);
}
OutColor = c;
return n;
