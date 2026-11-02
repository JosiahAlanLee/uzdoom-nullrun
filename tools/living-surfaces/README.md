# Living surfaces: game proof and research harness

The engine integration and playable cracks/sludge proof are described in the
repository root FEATURE-NOTES.md. Build the game PK3 with `make-game.py`.

This directory also retains the earlier **isolated research harness** below.
Its ABI, snapshots, Spindle approximation and shader-only PK3 are separate from
the engine integration. Spindle is not included in the playable game PK3.

Run `python -I /absolute/path/tools/living-surfaces/validate.py --output /output/path`
with numpy, moderngl and EGL/OpenGL 3.3. No window, sound, engine or player config
is used. The script produces GPU timer results, snapshots, PPM images and a
shader-only PK3. That PK3 has no GLDEFS or map and does nothing when loaded.

The shaders use periodic square RGBA32F state, two framebuffer targets and at most
32 seeds per update. The standalone scheduler defaults to 15 Hz, caps at 35 Hz,
keeps seeds during pause, wakes on a seed, stops after two unseen frames and drops
elapsed time while hidden. Queue overflow returns false. Parameters are passed in
a vec4; this is a prototype ABI, not the proposed named engine parameter API.
Validation calls `step()` directly for numerical/benchmark work; only `advance()`
applies the visibility/rate policy. A seed wakes one update; an unseen crack front
then freezes until visible again. This follows the requested visibility policy.

Cracks: R permanent damage, G finite-lived front. A seed starts a front that
travels at most 60 texels in ~4 seconds at 15 Hz. Voronoi borders reveal gradually.
Resolution changes growth distance in UV units; this needs artist calibration.
Marble: RG pigment, event-driven inverse swirl plus viscosity; not Gray–Scott.
Spindle: R trail, G diffused attractor; a field approximation, not agent Physarum.
Channel 0 seeds damage/pigment/colony; channel 1 seeds Spindle attractor.

Snapshot tests store the current full float target plus clock, pending seeds,
parameters, paused flag and shader hash; reload uploads it to both targets.
They check byte-exact state and subsequent steps on the same GPU, and reject a
corrupt checksum. These are standalone NPZ snapshots, **not UZDoom savegames**.
Shader hashes deliberately reject incompatible snapshots. No cross-GPU floating
point determinism is assumed. A production loader needs allocation limits and
full schema validation before accepting untrusted saves.

The display shader uses a constant base palette for numerical safety checks;
it does not yet sample a wall/flat/model base texture. No emission or temporal
oscillator is present. Readback tests measure per-step per-pixel and image-mean
luminance changes, not gameplay/video safety certification. Benchmark times
exclude game rendering, uploads, uniform submission, snapshots and scene cost.
