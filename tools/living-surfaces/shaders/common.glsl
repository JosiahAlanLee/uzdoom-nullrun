// SPDX-License-Identifier: AGPL-3.0-or-later
// Experimental HydraPy-derived material shaders; separate from the GPL engine.
// Expanded by validate.py, not a UZDoom material shader ABI.
uniform sampler2D previousState;
uniform int seedCount;
// xy = normalized position, z = radius in UV units, w = amount.
uniform vec4 seeds[32];
uniform int seedChannels[32];
uniform float time;
uniform vec4 parameters;
in vec2 uv;
out vec4 result;
vec4 readState(vec2 p) { return texture(previousState, fract(p)); }
float influence(vec2 p, vec4 seed) {
    vec2 d = abs(p - fract(seed.xy));
    d = min(d, 1.0 - d);
    return (1.0 - smoothstep(0.0, max(seed.z, 0.0001), length(d))) * seed.w;
}
vec2 hash22(vec2 p) {
    // Same trigonometric hash family as HydraPy noise.h22.
    return fract(sin(vec2(dot(p,vec2(127.1,311.7)),
                          dot(p,vec2(269.5,183.3)))) * 43758.5453);
}
