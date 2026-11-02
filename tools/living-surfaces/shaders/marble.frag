// SPDX-License-Identifier: AGPL-3.0-or-later
// Source operator: HydraPy hydrapy/ops_marble.py swirl (_np_swirl).
// Inverse circular displacement and exponential radial falloff, on saved pigment.
#version 330 core
// COMMON
// Manual bilinear advection: state storage is nearest-filtered for the other
// simulations, and subtexel stylus motion must not vanish at 128/256 resolution.
vec4 pigment(vec2 p) {
    vec2 size=vec2(textureSize(previousState,0));
    vec2 q=p*size-0.5, f=fract(q), c=(floor(q)+0.5)/size;
    vec2 px=1.0/size;
    return mix(mix(readState(c),readState(c+vec2(px.x,0)),f.x),
               mix(readState(c+vec2(0,px.y)),readState(c+px),f.x),f.y);
}
void main() {
    vec4 old=readState(uv);
    vec2 p=uv;
    for(int i=0;i<seedCount;++i) {
        if(seedChannels[i]!=0) continue;
        vec2 q=fract(p-seeds[i].xy+0.5)-0.5;
        float r=length(q), radius=max(seeds[i].z,0.001);
        float angle=-clamp(seeds[i].w,-1.0,1.0)*0.0015*
            pow(0.5,abs(r-radius)/max(radius*0.35,0.001))/max(r,0.001);
        float c=cos(angle),s=sin(angle);
        p=seeds[i].xy+vec2(c*q.x-s*q.y,s*q.x+c*q.y);
    }
    vec2 px=1.0/vec2(textureSize(previousState,0));
    vec4 col=pigment(p);
    vec4 blur=(pigment(p+vec2(px.x,0))+pigment(p-vec2(px.x,0))+
               pigment(p+vec2(0,px.y))+pigment(p-vec2(0,px.y)))*0.25;
    // No autonomous oscillation; viscosity only, capped pigment movement.
    result=clamp(mix(col,blur,clamp(parameters.x,0.0,0.05)),old-0.02,old+0.02);
    result.a=1.0;
}
