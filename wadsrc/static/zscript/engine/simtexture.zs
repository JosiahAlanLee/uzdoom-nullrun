// SPDX-License-Identifier: GPL-3.0-or-later
// State-changing calls are playscope; this is a local visual simulation, not
// authoritative network gameplay. Unknown names/params and full queues return false.
struct SimTexture native
{
    native static bool Seed(string name, double u, double v, double radius, int channel, double amount);
    native static bool SetParam(string name, string param, double value);
    native static bool Pause(string name, bool paused);
    // part: -1 infer, 0 upper, 1 middle, 2 lower (FLineTraceData.LinePart).
    // Unsupported visual portals/heightsec geometry returns false.
    native static bool, Vector2 WallUV(Line hitLine, int side, Vector3 hitPosition, int part = -1);
    // plane: Sector.floor or Sector.ceiling. UV wraps to [0,1).
    // Use the sector owning the rendered plane (control sector for 3D floors).
    // Null sector, invalid plane/texture or non-finite inputs return false, (0,0).
    native static bool, Vector2 FlatUV(Sector sec, int plane, Vector3 worldPos);
}
