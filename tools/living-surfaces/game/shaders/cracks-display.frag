// SPDX-License-Identifier: AGPL-3.0-or-later
// Display of HydraPy crackle-derived permanent damage, composited on plaster.
#version 330 core
uniform sampler2D state;
uniform sampler2D baseTexture;
in vec2 uv;
out vec4 result;
void main(){vec4 base=texture(baseTexture,uv);float crack=texture(state,uv).r;result=vec4(mix(base.rgb,base.rgb*0.14,crack),base.a);}
