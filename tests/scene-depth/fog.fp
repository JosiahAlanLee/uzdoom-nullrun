// SPDX-License-Identifier: GPL-3.0-or-later
vec3 worldAt(vec2 uv, float depth) {
    vec2 sceneUV = (uv - DepthViewport.zw) / DepthViewport.xy;
    vec4 p = DepthInverseViewProjection * vec4(sceneUV * 2.0 - 1.0, depth * 2.0 - 1.0, 1.0);
    return p.xyz / p.w; // renderer coordinates: Doom X, Z, Y
}
// Solenoidal XY velocity (psi_y, -psi_x); do not normalize.
vec2 flow(vec2 q, float t) {
    return vec2(-0.15 * sin(15.0*q.y - 2.0*t), -0.15 * cos(15.0*q.x + 1.5*t));
}
void main() {
    vec4 color = texture(InputTexture, TexCoord);
    float depth = texture(DepthTexture, TexCoord).r;
    if (depth >= 1.0) { FragColor = color; return; }
    vec3 nearPoint = worldAt(TexCoord, 0.0);
    vec3 endPoint = worldAt(TexCoord, depth);
    float distance = length(endPoint - nearPoint);
    float density = 0.0;
    for (int i=0; i<8; ++i) {
        vec3 p = mix(nearPoint, endPoint, (float(i)+0.5)/8.0);
        vec3 q = p * 0.006;
        float t = InputTime * 0.025;
        q.xz -= 0.15 * flow(q.xz, t);
        float noise = 0.75 + 0.25*sin(q.x+t)*sin(q.y+0.4*t)*sin(q.z-0.3*t);
        density += (0.2 + exp(-max(p.y - FogFloor, 0.0)/128.0))*noise/8.0;
    }
    float amount = 1.0-exp(-distance*FogDensity*density);
    // Zone color/density must be ramped by the mod; no flashing oscillator.
    FragColor = vec4(mix(color.rgb, FogColor, amount * clamp(InputTime/4.0, 0.0, 1.0)), color.a);
}
