// SPDX-License-Identifier: AGPL-3.0-or-later
// Non-emissive silt and separated sludge, no temporal oscillation.
#version 330 core
uniform sampler2D state;
uniform sampler2D baseTexture;
in vec2 uv;
out vec4 result;
void main(){vec4 s=texture(state,uv);vec3 base=texture(baseTexture,uv).rgb;
vec3 pigment=mix(base*.45,base*1.8,s.r);
result=vec4(mix(pigment,vec3(.31,.36,.18),s.g*.8),1);}
