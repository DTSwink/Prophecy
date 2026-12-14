// Custom node for the BODY material (same character): death pallor only, matches FaceWrinkles.hlsl so the
// collar never shows a line. Output CMOT Float 3 -> Base Color. ALU only, no textures.
// Inputs: BaseColor (linear float3), GameTime (Time node), DeathTime (param, default -1),
//         PaleDuration (param, default 8), PaleStrength (param, default 1)
float3 c = BaseColor;
[branch] if (DeathTime >= 0) {
    float pale = PaleStrength * smoothstep(0, 1, saturate((GameTime - DeathTime) / max(PaleDuration, 0.01)));
    float lum = dot(c, float3(0.2126, 0.7152, 0.0722));
    c = lerp(c, lum * float3(0.95, 0.97, 1.0) * 1.05, 0.35 * pale);
}
return c;
