// SPDX-License-Identifier: GPL-3.0-or-later
// GL world coordinates (X,Z_up,Y). Must match modelshadow.vp exactly.
// params = vec4(faceSize, nearBias, farBias, atlasRows).
void modelCubeProject(vec3 d, out int face, out vec2 uv)
{
    vec3 a = abs(d), q;
    if (a.x >= a.y && a.x >= a.z) {
        if (d.x >= 0.0) { face = 0; q = vec3(-d.z, -d.y, d.x); }
        else { face = 1; q = vec3(d.z, -d.y, -d.x); }
    } else if (a.y >= a.z) {
        if (d.y >= 0.0) { face = 2; q = vec3(d.x, d.z, d.y); }
        else { face = 3; q = vec3(d.x, -d.z, -d.y); }
    } else {
        if (d.z >= 0.0) { face = 4; q = vec3(d.x, -d.y, d.z); }
        else { face = 5; q = vec3(-d.x, -d.y, -d.z); }
    }
    uv = q.xy / q.z * 0.5 + 0.5;
}
vec3 modelCubeRay(vec2 uv, int face)
{
    vec2 p = uv * 2.0 - 1.0;
    if (face == 0) return vec3(1.0, -p.y, -p.x);
    if (face == 1) return vec3(-1.0, -p.y, p.x);
    if (face == 2) return vec3(p.x, 1.0, p.y);
    if (face == 3) return vec3(p.x, -1.0, -p.y);
    if (face == 4) return vec3(p.x, -p.y, 1.0);
    return vec3(-p.x, -p.y, -1.0);
}
float modelRadialDepth(sampler2D atlas, vec3 d, int slot, float faceSize, float atlasRows)
{
    int face; vec2 uv; modelCubeProject(d, face, uv);
    uv = clamp(uv, vec2(0.5 / faceSize), vec2(1.0 - 0.5 / faceSize));
    return texture(atlas, (uv + vec2(float(face), float(slot))) / vec2(6.0, atlasRows)).r;
}
float sampleModelCubeShadow(sampler2D atlas, vec3 d, int slot, int faceMask, vec4 params)
{
    float dist = length(d);
    if (dist < 0.25) return 1.0;
    int face; vec2 uv; modelCubeProject(d, face, uv);
    if ((faceMask & (1 << face)) == 0) return 1.0;
    float faceSize = params.x;
    int faceSizeI = int(faceSize + 0.5);
    float nearEdge = dist - params.y;
    float farEdge = dist - params.z;
    vec2 p = uv * faceSize - 0.5;
    vec2 base = floor(p);
    vec2 f = fract(p);
    float lit = 0.0;
    if (base.x >= 1.0 && base.x <= faceSize - 3.0 && base.y >= 1.0 && base.y <= faceSize - 3.0) {
        ivec2 ib = ivec2(base) + ivec2(face, slot) * faceSizeI;
        float wx[4] = float[4](0.25 - 0.25 * f.x, 0.5 - 0.25 * f.x, 0.25 + 0.25 * f.x, 0.25 * f.x);
        float wy[4] = float[4](0.25 - 0.25 * f.y, 0.5 - 0.25 * f.y, 0.25 + 0.25 * f.y, 0.25 * f.y);
        for (int y = -1; y <= 2; ++y) {
            float row = 0.0;
            for (int x = -1; x <= 2; ++x) {
                float depth = texelFetch(atlas, ib + ivec2(x, y), 0).r;
                row += wx[x + 1] * smoothstep(farEdge, nearEdge, depth);
            }
            lit += wy[y + 1] * row;
        }
        return clamp(lit, 0.0, 1.0);
    }
    // Interpolate 3x3 PCF windows with a continuous four-tap tent per axis.
    // Every tap is reprojected, so taps outside a face use its neighbor,
    // never another light's atlas row. No time noise or moving kernel basis.
    for (int y = -1; y <= 2; ++y) for (int x = -1; x <= 2; ++x) {
        vec2 k = vec2(x, y);
        vec2 weight = max(vec2(0.0), vec2(0.5) - abs(k - f) * 0.25);
        vec3 tap = modelCubeRay((base + k + 0.5) / faceSize, face);
        float depth = modelRadialDepth(atlas, tap, slot, faceSize, params.w);
        lit += weight.x * weight.y * smoothstep(farEdge, nearEdge, depth);
    }
    return clamp(lit, 0.0, 1.0);
}
float sampleModelSpotShadow(sampler2D atlas, vec3 d, int slot, int faceMask, vec4 spotRight, vec3 spotUp, vec3 spotFwd, vec4 params)
{
    if ((faceMask & 1) == 0) return 1.0;
    float dist = length(d);
    if (dist < 0.25) return 1.0;
    float qz = dot(d, spotFwd);
    if (qz <= 0.25) return 1.0;
    vec2 uv = vec2(dot(d, spotRight.xyz), dot(d, spotUp)) / (qz * spotRight.w) * 0.5 + 0.5;
    if (uv.x <= 0.0 || uv.x >= 1.0 || uv.y <= 0.0 || uv.y >= 1.0) return 1.0;
    float faceSize = params.x;
    int faceSizeI = int(faceSize + 0.5);
    float nearEdge = dist - params.y;
    float farEdge = dist - params.z;
    vec2 p = uv * faceSize - 0.5;
    vec2 base = floor(p);
    vec2 f = fract(p);
    float wx[4] = float[4](0.25 - 0.25 * f.x, 0.5 - 0.25 * f.x, 0.25 + 0.25 * f.x, 0.25 * f.x);
    float wy[4] = float[4](0.25 - 0.25 * f.y, 0.5 - 0.25 * f.y, 0.25 + 0.25 * f.y, 0.25 * f.y);
    int rowBase = slot * faceSizeI;
    int maxTex = faceSizeI - 1;
    float lit = 0.0;
    for (int y = -1; y <= 2; ++y) {
        int ty = rowBase + clamp(int(base.y) + y, 0, maxTex);
        float row = 0.0;
        for (int x = -1; x <= 2; ++x) {
            int tx = clamp(int(base.x) + x, 0, maxTex);
            float depth = texelFetch(atlas, ivec2(tx, ty), 0).r;
            row += wx[x + 1] * smoothstep(farEdge, nearEdge, depth);
        }
        lit += wy[y + 1] * row;
    }
    return clamp(lit, 0.0, 1.0);
}
float sampleModelShadowSlot(sampler2D atlas, vec3 d, int slot, int faceMask, vec4 spotRight, vec3 spotUp, vec3 spotFwd, vec4 params)
{
    if (spotRight.w > 0.0)
        return sampleModelSpotShadow(atlas, d, slot, faceMask, spotRight, spotUp, spotFwd, params);
    return sampleModelCubeShadow(atlas, d, slot, faceMask, params);
}
