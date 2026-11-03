# FlatUV proof fixture

`SimTexture.FlatUV(sec, plane, worldPos)` returns `(bool, Vector2)`. The UV is
wrapped to [0,1), as specified by E1 (WallUV remains unwrapped). Plane is
`Sector.floor` (0) or `Sector.ceiling` (1). World Z does not affect the planar
projection, including sloped planes. Supply the sector owning the rendered
texture transform: a 3D floor's control sector where appropriate. This helper
does not resolve a contact's 3D-floor owner or transfer-height/fake-flat mapping.

The native calculation follows `hw_SetPlaneTextureRotation` and
`HWSectorPlane::GetFromSector`: `S(scale) * T(offset/displaySize) *
S(64/displaySize) * R(-angle)` applied to `(X/64,-Y/64)`. GetYOffset and
GetAngle include the base terms; canvas textures use the renderer's Y flip.
Offsets are scaled, and rotation precedes nonuniform scaling. Negative and zero
scales follow the renderer. Invalid pointers, planes, textures and nonfinite
positions/transforms return false and zero UV.

Generate the standalone map (Pillow required):

```sh
python3 tools/flat-uv/make-fixture.py /path/to/fixture.pk3 \
  --music /path/to/nr4-0.wav --sfx /path/to/impact.wav
```

The map has a floor at 37 degrees with scales (1.5,.75), offsets (31,-47)
and a ceiling at -23 degrees with scales (.625,1.75), offsets (-19,53).
Texture display sizes differ: 256x128 and 128x256. On map load, the proof event
handler logs native UVs for these planes, then identity, mirrored, base-transform
and zero-scale cases, restoring the UDMF values afterwards. It also tests null
sectors and invalid plane indices. Validate a console log with NumPy:

```sh
python3 tools/flat-uv/check.py /path/to/engine.log
```

The reference independently composes 3x3 matrices in renderer order. Its negative
control omits rotation and must miss all six UDMF points by more than 1/128 UV,
even after wrapping.

Console `netevent flatuv_seed 0` seeds both planes at (-80,16), (-16,48), (48,80).
Narrow cyan sprites mark the exact world XY; their bottoms touch the floor or
their tops touch the ceiling. Persistent amber seed centres must meet those
contacts. Repeated amber marks are expected: textures tile, and SimTexture state
is per texture. `netevent flatuv_seed 1` deliberately ignores rotation for visual
negative evidence. `netevent flatuv_view 0` looks down and `1` looks up. Seed events
also play the optional proof SFX while the optional nr_music bank plays normally.

The fixture uses ordinary engine defaults except selecting OpenGL (required by
the existing SimTexture backend), a private window, and the test view pitch.
Do not launch while PLAYTEST-IN-PROGRESS exists. Hold the shared GPU flock for
engine captures. Keep audio on a private wave writer, block real audio devices,
and run audio/video safety checks on captures.
