// SPDX-License-Identifier: AGPL-3.0-or-later
// Display of experimental HydraPy-derived state: dim, non-emissive compositing.
#version 330 core
uniform sampler2D state;
uniform int mode;
in vec2 uv;
out vec4 result;
void main() {
    vec4 s=texture(state,uv);
    vec3 color;
    if(mode==0) color=mix(vec3(0.40,0.38,0.33),vec3(0.15,0.14,0.12),s.r);
    else if(mode==1) color=mix(vec3(0.12,0.15,0.10),vec3(0.20,0.22,0.13),s.r);
    else color=mix(vec3(0.15,0.16,0.12),vec3(0.12,0.25,0.13),s.r);
    result=vec4(color,1.0);
}
