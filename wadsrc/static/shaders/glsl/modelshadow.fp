// SPDX-License-Identifier: GPL-3.0-or-later
in vec3 FromLight;
layout(location=0) out float RadialDepth;
void main() { RadialDepth=length(FromLight); }
