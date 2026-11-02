// SPDX-License-Identifier: GPL-3.0-or-later
layout(location=0) in vec2 TexCoord;
layout(location=0) out vec4 FragColor;
layout(binding=0) uniform sampler2D SceneDepth;
void main() { FragColor = vec4(texture(SceneDepth, TexCoord).r, 0.0, 0.0, 1.0); }
