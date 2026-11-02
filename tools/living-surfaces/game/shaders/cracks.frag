// SPDX-License-Identifier: AGPL-3.0-or-later
// Source operators: HydraPy hydrapy/ops_paint.py crackle (_np_crackle), veins.
// Adaptation: Voronoi F2-F1 borders; persistent mask + finite-lifetime front.
// The source's simplex warp/ridged multifractal veins are NOT ported here.
#version 330 core
// SPDX-License-Identifier: AGPL-3.0-or-later
// Experimental HydraPy-derived material shaders; separate from the GPL engine.
// Expanded by validate.py, not a UZDoom material shader ABI.
uniform sampler2D previousState;
uniform int seedCount;
// xy = normalized position, z = radius in UV units, w = amount.
uniform vec4 seeds[32];
uniform int seedChannels[32];
uniform float time;
uniform float scale;
uniform float width;
uniform bool initializing;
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

float crackMask(vec2 p) {
    p *= max(scale, 2.0);
    vec2 cell = floor(p), f = fract(p);
    float f1 = 8.0, f2 = 8.0;
    for (int y=-1; y<=1; ++y) for (int x=-1; x<=1; ++x) {
        vec2 n=vec2(x,y);
        float d=length(n+hash22(cell+n)-f);
        if(d<f1) { f2=f1; f1=d; } else f2=min(f2,d);
    }
    return 1.0-smoothstep(0.0, max(width,0.01),f2-f1);
}
void main() {
    if(initializing){result=vec4(0,0,0,1);return;}
    vec4 old=readState(uv);
    vec2 px=1.0/vec2(textureSize(previousState,0));
    float front=old.g;
    for(int y=-1;y<=1;++y) for(int x=-1;x<=1;++x)
        front=max(front,readState(uv+vec2(x,y)*px).g);
    // One texel per update, at most sixty updates (~4 s at 15 Hz).
    front=max(0.0,front-1.0/60.0);
    for(int i=0;i<seedCount;++i)
        if(seedChannels[i]==0) front=max(front,clamp(influence(uv,seeds[i]),0.0,1.0));
    float target=max(old.r,crackMask(uv)*smoothstep(0.0,0.15,front));
    result=vec4(min(target,old.r+0.015),front,0.0,1.0);
}
