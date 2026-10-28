// Existing ground must remain visible. This is a translucent red energy tint,
// not a new floor texture. 192 is the existing VFX canvas, not the 32x32 player.
float2 cell = floor(UV * 192.0) + 0.5;
float2 q = (cell - 96.0) / 80.0;
float r = length(q);
float p = saturate(Progress);
// Match the original flame artwork's visible footprint, not the large canvas.
const float visibleRadius = 0.67;
float soft = pow(saturate(1.0 - r * r / (visibleRadius * visibleRadius)), 2.0);
float alpha;
float3 color;
if (Burst < 0.5) {
    float energy = p * p * (3.0 - 2.0 * p);
    float pulse = 0.93 + 0.07 * sin(p * 18.84956 - r * 5.0);
    alpha = soft * (0.012 + 0.135 * energy) * pulse;
    color = lerp(float3(0.52, 0.008, 0.002), float3(0.82, 0.035, 0.004), energy);
} else {
    float front = visibleRadius * lerp(0.12, 1.0, smoothstep(0.0, 0.8, p));
    float band = 1.0 - smoothstep(0.015, 0.055, abs(r - front));
    float fade = pow(1.0 - p, 1.5);
    float grain = frac(sin(dot(floor(cell / 2.0), float2(12.9898, 78.233))) * 43758.5453);
    float ember = step(0.988, grain) * step(abs(r - front), 0.09);
    alpha = (soft * 0.15 + band * 0.26 + ember * 0.35) * fade * step(r, visibleRadius + 0.03);
    color = lerp(float3(0.85, 0.025, 0.003), float3(1.0, 0.22, 0.018), band * 0.5 + ember * 0.5);
}
// Do not ceil to 0.25: that made even a faint glow an opaque-looking floor.
alpha = floor(saturate(alpha) * 255.0 + 0.5) / 255.0;
return float4(color, alpha);
