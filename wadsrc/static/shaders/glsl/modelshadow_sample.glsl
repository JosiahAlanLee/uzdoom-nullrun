// SPDX-License-Identifier: GPL-3.0-or-later
// GL world coordinates (X,Z,Y). Must match modelshadow.vp exactly.
float sampleModelShadow(sampler2D atlas, vec3 d, int slot)
{
    vec3 a=abs(d),q;
    int face;
    if(a.x>=a.y && a.x>=a.z) {
        if(d.x>=0.0) { face=0;q=vec3(-d.z,-d.y,d.x); }
        else { face=1;q=vec3(d.z,-d.y,-d.x); }
    } else if(a.y>=a.z) {
        if(d.y>=0.0) { face=2;q=vec3(d.x,d.z,d.y); }
        else { face=3;q=vec3(d.x,-d.z,-d.y); }
    } else {
        if(d.z>=0.0) { face=4;q=vec3(d.x,-d.y,d.z); }
        else { face=5;q=vec3(-d.x,-d.y,-d.z); }
    }
    if(q.z<.25) return 1.0;
    vec2 uv=clamp(q.xy/q.z*.5+.5,vec2(.5/256.0),vec2(1.0-.5/256.0));
    uv=(uv+vec2(face,slot))/vec2(6,4);
    float depth=texture(atlas,uv).r;
    // World-space bias suppresses mesh acne without time-dependent noise.
    return smoothstep(length(d)-2.0,length(d)-.5,depth);
}
