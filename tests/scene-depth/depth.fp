// SPDX-License-Identifier: GPL-3.0-or-later
vec3 worldAt(vec2 uv, float depth) {
    vec2 sceneUV = (uv - DepthViewport.zw) / DepthViewport.xy;
    vec4 p = DepthInverseViewProjection * vec4(sceneUV * 2.0 - 1.0, depth * 2.0 - 1.0, 1.0);
    return p.xyz / p.w; // renderer coordinates: Doom X, Z, Y
}
void main() {
    float d = texture(DepthTexture, TexCoord).r;
    float distance = 1.0 / (d * DepthLinearize.x + DepthLinearize.y);
    vec3 world = worldAt(TexCoord, d);
    float value = TexCoord.x < 0.5 ? clamp(distance / 2048.0, 0.0, 1.0) : clamp(world.y / 256.0, 0.0, 1.0);
    FragColor = vec4(vec3(value), 1.0);
}
