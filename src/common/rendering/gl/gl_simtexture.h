// SPDX-License-Identifier: GPL-3.0-or-later
#pragma once
class FTexture;
namespace OpenGLRenderer
{
void UpdateSimulationTextures();
unsigned BindSimulationTexture(FTexture*);
void ReleaseSimulationTextures();
}
