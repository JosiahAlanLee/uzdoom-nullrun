// SPDX-License-Identifier: GPL-3.0-or-later
// Fog layer only: premultiplied inscattering RGB and extinction opacity A.
layout(location=0) in vec2 TexCoord;
layout(location=0) out vec4 FragColor;
layout(binding=0) uniform sampler2D CurrentFog;
layout(binding=1) uniform sampler2D PreviousFog;
void main()
{
    vec4 previous = HistoryValid != 0 ? texture(PreviousFog, TexCoord) : vec4(0.0);
    vec4 current = max(texture(CurrentFog, TexCoord), vec4(0.0));
    current.a = min(current.a, 1.0);
    vec4 blended = mix(previous, current, 0.18);
    vec3 luma = vec3(0.2126, 0.7152, 0.0722);
    float oldY = dot(previous.rgb, luma);
    float newY = dot(blended.rgb, luma);
    // Pointwise bound is stronger than a whole-frame mean bound. Headroom for FP16.
    float stepY = 0.075 * max(oldY, 0.0001);
    float targetY = clamp(newY, max(0.0, oldY-stepY), oldY+stepY);
    blended.rgb *= targetY / max(newY, 1e-20);
    float stepA = 0.075 * max(previous.a, 0.0001);
    blended.a = clamp(blended.a, max(0.0, previous.a-stepA), min(1.0, previous.a+stepA));
    FragColor = blended;
}
