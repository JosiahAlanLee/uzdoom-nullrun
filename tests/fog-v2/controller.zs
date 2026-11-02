// SPDX-License-Identifier: GPL-3.0-or-later
version "4.14"
class NRFogV2Controller : EventHandler
{
    override void RenderOverlay(RenderEvent e)
    {
        PPShader.SetUniform3f("NRFogV2", "CameraPosition", e.ViewPos);
        // One authored doorway source; other three designated slots remain off.
        PPShader.SetUniform4f("NRFogV2", "LightPosition0", (164, 240, 144, 720));
        PPShader.SetUniform4f("NRFogV2", "LightDirection0", (-0.76, -0.25, -0.60, 0.86));
        PPShader.SetUniform4f("NRFogV2", "LightColor0", (30.0, 33.0, 36.0, 0.96));
        PPShader.SetUniform1f("NRFogV2", "FogFloor", 0);
    }
}
