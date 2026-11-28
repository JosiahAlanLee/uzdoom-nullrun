# Practical-light fog, round 2 (OpenGL)

The fog branch is rebased onto the working IQM model-shadow branch `94b325d`.
This overlay targets the existing loop-v4-2 scene. It replaces dense native
sector fog in rooms 2–3 with a continuous depth-integrated medium and moves the
practical lamps behind the Occluder lanes. Stock omits this fork-only package
and retains plain native fog.

## Stable light selection

An enabled FogLayer may declare a `vec3 FogLightAnchor` uniform. It selects
practicals around an authored room anchor instead of the camera. The controller
holds the anchor within each room and blends it across 192–224-unit transition
zones, beginning before the next doorway to preselect its practical lamp.
Selected sources receive a 0.72 squared-distance priority (hysteresis). Four
persistent slots fade out/in over 0.65 seconds each; a slot is reassigned only at
zero weight. Source intensity fades, never the source position or atlas row.
All live positions, radii and exact polar rows refresh together every frame.
Sources that disappear entirely cannot retain a valid atlas row and are removed.

`FogLightPosition0..3` contain Doom XYZ and radius; `FogLightColor0..3` contain
weighted RGB and the exact polar row. The same stable slots feed the optional
IQM depth atlas. `FogModelVisibility` samples that atlas when enabled, while
`FogShadowMap` supplies wall/column visibility. Owned, spot, subtractive,
restricted and minimum-radius placeholder lights are excluded. Shaders without
an anchor retain the previous nearest-camera selection. A single anchor-owning
medium is supported; independent simultaneous anchored media share this pool.
`gl_fog_trace` is off by default and logs slot identity/row/weight without HUD
notifications. Identity pointers are compared to live candidates, never retained
for dereferencing; map/time resets discard the state.

## Fog integration

The shader reconstructs the current eye from the inverse projection/view
matrix and near distance. It no longer relies on a camera uniform supplied in
RenderOverlay after the fog pass. Overlapping Gaussian-like banks have no hard
sector/doorway boundary. Density falls exponentially from the floor, with a soft
top from 92–180 units, and a small near-eye mist term. Three smooth spatial noise
scales advect below 0.1 Hz in game time. There is no changing random sample phase.

One view ray uses fixed eight-unit strata, up to 768 units. The last partial
interval grows continuously with real depth; varying depth never redistributes
all samples or switches an integer quality level. Integrated optical density
controls bounded extinction and source integration. A smooth quadratic optical
term models contrast loss in dense fog, with nearby geometry remaining clearer.
Ambient cool mist, forward-scattered warm/cool point-light halos and shadowed
in-scattering are integrated together. Interpolated polar PCF windows and a smooth hit-distance boundary soften
the anti-shafts. The model helper uses continuous 4x4 tent PCF, remapping taps
across cube faces, for finite-height IQM shadows without texel-snapped kernels.
A 12-unit finite-emitter phase core removes the directional singularity at a
point lamp origin. Surface model-shadow visibility receives the same slot fade
as the fog, so the shared atlas cannot pop a surface shadow at reassignment.

`FogNoHistory` avoids camera-space EMA ghosts. The default FogLayer temporal
path is unchanged for other shaders. No claim is made that arbitrary camera
motion, visibility disocclusion, light deletion or effect toggles are temporally
bounded. Half-resolution bilateral upsampling is retained. Vulkan/GLES/software,
transformed portals and orthographic reconstruction remain unsupported.
`FogDiagnostic=1` exposes inscattered RGB with opacity one for diagnosis only;
ordinary gameplay uses zero.

## Rebuild and verification

`make_fixture.py OUTPUT.pk3` packages the controller, shader and GLDEFS. Run
`verify.py` with NumPy and an 8 GiB cap for polar mapping, analytic nonuniform
integration, partial-step continuity, bounded extinction/energy conservation,
and inverse-projection eye tests. `local_safety.py` remains a conservative tile
instrument; calibrated video-safety-v2.1 distinguishes transported edges from
qualifying flashes. Tile steps are still reported, not discarded as evidence.

Trial, fixed-path recordings, per-frame candidate lists, before/after stills,
light-slot traces and review pack are under
`/home/echevarian/dev/shared/codex/fog-round2-20261103/`. See its verification
report for measured results and incomplete checks. The new real-speed fixture
uses the unchanged Occluder AI (`MoveTo(..., 3.186)`), not the former diagnostic's
0.65-units/tic position animation.

The fork overlay stages the room-3 Occluder at (1228,-140), rather than
(1060,-140): the original position was already inside its 88-unit attack band
when the entry trigger woke it. AI timing and the 3.186-unit/tic movement are
unchanged. Stock placement remains original.
