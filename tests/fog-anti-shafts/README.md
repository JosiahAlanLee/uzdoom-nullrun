# Practical-light fog and anti-shafts (OpenGL trial)

FogLayer shaders now receive four nearest eligible live practical point lights
and the existing polar shadow texture. `FogLightPosition0` through `3` are Doom
XYZ plus radius; `FogLightColor0` through `3` are RGB scaled by light definition
intensity, plus the exact shadowmap row. A zero radius marks an unused slot.
`FogShadowMap` stores squared XY hit distance, with four square-face projections
and 1024 light rows, as in surface lighting. Wall segments and enabled actor
columns therefore occlude in-scattering using the same source as surfaces.

Carried/owned, spot, subtractive, and map/other-restricted lights are excluded.
The actor-shadow cvar still controls actor casters. Disabled/unavailable maps
supply zero-radius lights and ambient fog remains. Portal groups and mirrors are
not supported. Actor shadows are infinite vertical collision-radius columns,
not a skeletal silhouette or height-aware shadow map.

The fixture uses 16 static interleaved samples in each light's view-ray/sphere
interval, three polar shadow taps, and a smooth 1–7 unit shadow boundary. There
is no time/frame noise phase. Three-point quadrature integrates static world
banks plus a small camera-relative near mist. Density is masked to the showcase
rooms in world space, so doorway views retain haze before the player enters. A separate contrast-extinction
knee preserves near combat while obscuring distant bodies. These are perceptual
fog controls, not a multiple-scattering solver.

`FogNoHistory` is an opt-in GLDEFS keyword requiring `FogLayer`. It composites
the current raw fog through the existing bilateral upsampler and skips the
screen-space EMA/limiter; the default FogLayer history behavior is unchanged.
It is appropriate here because samples and density do not change over time at
a stationary view. It does **not** bound changes caused by camera/light/actor
motion, startup, scene color, or enabling the effect. Native video must be
audited separately. The two history textures are currently allocated even when
unused. Half-resolution reconstruction and changing nearest-light membership
remain potential sources of motion artifacts.

The isolated trial, package sources, build logs, captures and review outputs
are under `/home/echevarian/dev/shared/codex/fog-shafts-trial-20261103/`.
Stock's launcher and load-order exclude the new package, retaining loop-v4-2's
plain sector fog. Fork appends `anti-shafts.pk3`. The approach fixture is separate
from ordinary play: it moves an Occluder slowly along a fixed lane in room 2,
with a practical lamp behind it and other lamps dimmed, to expose shadow lead.
It is not evidence of the lead time during full-speed unscripted combat.

Run `python3 tests/fog-anti-shafts/verify.py` for polar mapping/extinction checks
and `python3 tests/fog-anti-shafts/local_safety.py --selftest` for localized pulse
controls. `local_safety.py VIDEO REPORT.json` checks whole-frame and 8x6 tile
luminance, saturated red, and opposing transitions in sliding one-second
windows on every decoded frame, with no exclusions. Audio must be present.
The threshold is conservative: any tile step >=0.10 or more than four opposing
>=0.02 transitions per second fails. This supplements, not replaces, the
existing video_safety tool and is not photosensitivity certification. Sampling
20fps cannot establish the absence of higher-frequency events above Nyquist.
Python and ffmpeg processing must run with 8 GiB caps; capture code lifts the
inherited limit only for the native engine's graphics-driver address space.
