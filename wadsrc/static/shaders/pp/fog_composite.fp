// SPDX-License-Identifier: GPL-3.0-or-later
layout(location=0) in vec2 TexCoord;
layout(location=0) out vec4 FragColor;
layout(binding=0) uniform sampler2D Scene;
layout(binding=1) uniform sampler2D Fog;
layout(binding=2) uniform sampler2D SceneDepth;
layout(binding=3) uniform sampler2D FogDepth;
float linearDepth(float z) { return 1.0 / max(z*DepthA+DepthB, 1e-8); }
void main()
{
    vec2 size = vec2(textureSize(Fog, 0));
    vec2 p = TexCoord*size-0.5;
    ivec2 base = ivec2(floor(p));
    vec2 f = fract(p);
    float centre = linearDepth(texture(SceneDepth, TexCoord).r);
    vec4 fog = vec4(0.0);
    float total = 0.0;
    for (int y=0; y<2; ++y) for (int x=0; x<2; ++x)
    {
        ivec2 q = clamp(base+ivec2(x,y), ivec2(0), textureSize(Fog,0)-1);
        float depth = linearDepth(texelFetch(FogDepth,q,0).r);
        float spatial = (x==0 ? 1.0-f.x : f.x)*(y==0 ? 1.0-f.y : f.y);
        float w = spatial * max(exp(-abs(depth-centre)/max(2.0, centre*0.02)), 1e-5);
        fog += texelFetch(Fog,q,0)*w;
        total += w;
    }
    fog /= max(total,1e-8);
    vec4 scene = texture(Scene,TexCoord);
    // No clamp or temporal filtering of scene colour, including HDR scene values.
    FragColor = vec4(scene.rgb*(1.0-fog.a)+fog.rgb,scene.a);
}
