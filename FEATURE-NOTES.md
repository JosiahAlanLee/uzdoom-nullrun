# Living surfaces — research checkpoint, 2026-11-02

**No simulations run in-engine. Engine save/load preservation is unimplemented
and untested. This branch is not a playable feature and must not be promoted.**

The committed work is an isolated GLSL prototype with real RTX 4090 execution,
not an engine implementation. There are no C++ changes. GLDEFS, ZScript, texture
lookup, engine saves, wall UV conversion and rendering behave exactly as main.
The shader-only PK3 intentionally contains no unsupported GLDEFS or test map.

## Implemented outside the engine

`tools/living-surfaces/validate.py` runs two RGBA32F render targets per named
simulation through EGL OpenGL 3.3. Cracks use HydraPy's crackle Voronoi distance
borders, with a newly added finite-duration advancing front and permanent damage
mask. Marbling ports HydraPy's inverse swirl to advect stored pigment. Spindle is
an explicitly approximate trail-field simulation, using HydraPy's trail
blur/decay and food weighting; it has no agents or deposit pass. The preview is currently a small smooth
patch, without the requested faceted fungus/plastic tendon morphology. Display palettes
are dim and non-emissive. See the shader headers and NOTICE for attribution and
omitted source operations. HydraPy was inspected at commit
`804420fba42d2782f01514de23338eb44c1d90e3`; it was not modified or imported.

A bounded 32-event queue, 15 Hz default / 35 Hz maximum scheduling, pause, a
two-frame visibility window and pending-seed wakeup are demonstrated in Python.
Hidden time is discarded, with no catch-up burst. Seeds wait while paused. The
prototype uses one simulation tick per render at most, so low frame rates slow
time rather than destabilizing integration. This is an explicit policy choice
to revisit during engine integration, particularly for multiplayer/demo timing.

## Proposed engine declaration — NOT accepted by this branch

```text
simulationtexture LIVING_PLASTER
{
    stepshader "shaders/living-surfaces/cracks.frag"
    displayshader "shaders/living-surfaces/display.frag"
    resolution 256
    updaterate 15
    parameter scale 8.0
    parameter width 0.09
}
```

This proposed GLDEFS block would register a named texture usable by wall, flat
and model material lookup. It needs the engine to create a texture proxy with
normal dimensions and base-texture compositing. The prototype display shader
has fixed palettes and the standalone GLSL ABI; it cannot be plugged directly
into UZDoom's material ABI. The parser must reject duplicate names, unknown
parameters, missing shader resources, invalid/nonfinite rates or resolutions,
and unsupported backends with actionable diagnostics. Resolution range: 128–512;
rate: positive and at most 35. No allocation or renderer callbacks unless at
least one simulation is declared. Unsupported renderers should retain the base
texture and report the unsupported simulation once.

## Proposed ZScript API — NOT registered

* `SimTexture.Seed(name, u, v, radius, channel, amount)` queues a normalized,
  wrapping UV event. Radius uses UV units. Prototype channels are 0 for
  damage/pigment/colony, 1 for Spindle attractor. An engine API should return a
  success boolean for unknown names and full queues, and reject nonfinite data.
* `SimTexture.SetParam(name, param, value)` validates against declaration metadata.
  Parameter changes take effect at the next simulation boundary and are saved.
* `SimTexture.Pause(name, paused)` freezes stepping and retains queued events.
* A wall-hit helper should return success and UV given line, side, hit position
  and resolved upper/middle/lower part. Do not infer the part from height alone
  around 3D floors, slopes, portals or overlapping middle textures.

Wall UV conversion must share renderer calculations rather than assume
`distance / width` and `z / height`. The relevant code is
`src/rendering/hwrenderer/scene/hw_walls.cpp`, notably
`HWWall::SetWallCoordinates`, `FTexCoordInfo`, pegging/reference height,
per-part offsets, sidedef scales, flips and skew. Include tests for front/back
sides, upper/lower/middle walls, negative scale, scrolling, slopes and 3D floors.
No wall-hit conversion implementation or test is provided here.

## Persistence decision

Use **state readback**, not seed replay. Floating-point shader execution differs
across GPUs, shader revisions and sampling modes. Replay would also need every
parameter change, pause, visibility decision and ordering boundary; its cost and
log size grow with game duration. A full current-state snapshot bounds the data
and directly preserves the visible damage.

The prototype saves float state plus shader hash, mode, size, rate, step index,
parameters, pause, fractional clock and pending events into NPZ. It uploads the
saved current target into both targets on restore. The other target is scratch:
every pass overwrites every pixel. Byte-exact snapshot and continued evolution
were tested on the same GPU, including a queued event and paused save. Corrupt
state checksums are rejected. This does NOT exercise UZDoom serialization.

Production saves need a bounded versioned binary payload in the save archive,
a shader/definition compatibility policy, render-thread synchronization before
readback, decompression/allocation limits before upload, map/hub lifecycle and
context-loss handling. Persist no GL object IDs. A mismatching shader must not
silently discard damage. Snapshotting should work while paused and when the
texture has been invisible for a long time.

## Measured prototype costs

See the adjacent evidence link below for final per-texture GPU elapsed query
medians, p95, 32-seed batches and display-pass timings at 256² and 512². Results
are isolated EGL workloads on an NVIDIA RTX 4090, driver 580.178.04. They exclude
native game scene rendering and snapshot stalls; GPU clocks and timer
quantization affect these very short passes. They are not game frame-time costs.
The reference render target pair occupies 2 MiB at 256² and 8 MiB at 512²,
excluding display output/driver overhead. RGBA16F could halve this, but has not
been validated for persistence precision or slow growth.

| Material | Size | Step median (ms) | Step p95 (ms) | 32-seed median (ms) | Display median (ms) |
|---|---:|---:|---:|---:|---:|
| cracks | 256² | 0.004096 | 0.005120 | 0.008192 | 0.001024 |
| marble | 256² | 0.006144 | 0.007168 | 0.011264 | 0.001024 |
| spindle | 256² | 0.004096 | 0.004096 | 0.008192 | 0.001024 |
| cracks | 512² | 0.007168 | 0.008192 | 0.017920 | 0.003072 |
| marble | 512² | 0.043008 | 0.044032 | 0.076800 | 0.011264 |
| spindle | 512² | 0.017408 | 0.018432 | 0.050176 | 0.011264 |

Validation includes seeded-vs-unseeded **visible-channel** differences,
nonfinite/range checks, front expiry with permanent damage, unchanged unseeded
crack mask, pause/visibility/queue/rate behavior, and snapshot continuation.
The maximum measured display luminance change was below 1% per update. There
are no temporal oscillators or glow. These material-only readbacks do not
constitute native video_safety or default-settings gameplay verification.

Evidence (outside the repository):
`/home/echevarian/dev/shared/codex/living-surfaces-20261102/final-validation/`
contains `results.json`, saved states, images and `experimental-shaders.pk3`.

## OpenGL integration and Vulkan plan

The next step is a level-owned generic registry, GLDEFS parser and texture proxy,
then a render-thread OpenGL pass before world rendering. Camera updates in
`src/rendering/hwrenderer/hw_entrypoint.cpp` provide a lifecycle reference, but
simulation state must not masquerade as an actor camera. Mark texture use at
material binding, not map enumeration; that also covers models. Two unseen
frames or a queued seed activate stepping. Cache GPU timer queries and read them
asynchronously for a per-texture console report. Return immediately for an empty
registry. Keep all HydraPy maths in game assets, not engine C++.

Vulkan would share declarations, queued events, clock/state serialization and
texture identity, with VkImage pairs, explicit sampled-to-color-attachment
barriers, descriptor sets and a fullscreen pass. Expose simulation samplers to
the material binding path. Do not put OpenGL identifiers into shared state.
Vulkan is not implemented here; neither is the GL engine integration.

## Remaining proof and NCA

Still required: actual GLDEFS and ZScript integration; correct wall-hit UVs;
base-material compositing; game-event hooks; engine save/load test; a separate
playable plaster/sludge/Spindle map; an unassisted default-settings run.sh
playthrough; a 30-second native clip and video_safety; in-game cost reporting and
4090 measurements. No engine was launched and no player runtime/config touched.

HydraPy **does carry trained NCA weights**: cells.npz, gravel.npz and painted.npz,
each 12 state channels / 96 hidden units. Their metadata identifies microscopy,
gravel and painted exemplars, not Hollow bark. NCA remains unimplemented; it
would need three packed RGBA state planes per ping-pong side, a weight ABI,
weight/source licensing provenance and visual evaluation of those existing
weights or a suitable bark model. Do not report "no weights available".

## Upstream-friendliness

No source renderer behavior is altered by this checkpoint. A future engine
patch should remain GPL, backend-neutral at the registry boundary, and opt-in
with zero pass/allocation/query overhead for an empty registry. The separate
AGPL shader assets and attribution must stay with their game PK3. This research
checkpoint is reviewable preparation, not the approved showpiece feature.
