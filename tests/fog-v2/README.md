# Fog v2: reviewed analytic fog and designated shafts

This fixture runs natively in the scene-depth fork. The default is half-resolution volumetrics (960×540) composited at 1920×1080. Full-resolution and four-light stress variants are generated alongside it. The ordinary Null Run build/launcher is unchanged.

## Run and evidence

Generate with `python3 tests/fog-v2/make_fixture.py`. It reads existing local Null Run textures without modifying them. The generated PK3s stay local and are ignored by git; they are not a licence grant for the project artwork. Build the engine as described in FORK.md, then launch with Freedoom2 and `-file tests/fog-v2/fog-v2-half.pk3 -warp 1`.

The self-contained private demo launcher is `/home/echevarian/dev/shared/codex/nullrun-fog-v2-20261102/run.sh`. It launches no bridge, Pd, job or extra controls; use `--nosound` during automation. `--resolution full` selects the alternative. Existing gameplay/accessibility settings are not relaxed for the delivered native video; only isolated config, OpenGL, offscreen capture, 1920×1080, vsync-off and no audio are capture overrides. The default HUD/weapon remain visible.

Native proof, 15-second video, GPU cost table, shader/math tests, video_safety results and exact run logs live beside that launcher. The target image is used only in the labelled comparison sheet; it is not pasted into the engine or the video. The corridor reproduces the right-hand doorway/angled door, cool shaft, dim plaster/tile walls and floor haze as a lighting fixture. It is not a reproduction of all the target's art or character.

## Fog-layer engine contract

```
HardwareShader PostProcess beforebloom
{
    Name NRFogV2
    Shader "shaders/fog-v2.fp" 330
    FogLayer
    ResolutionScale 0.5
    Enabled
    // Ordinary uniforms follow; see make_fixture.py.
}
```

`FogLayer` implies `NeedsDepth`. Its shader returns **inscattered RGB and opacity A**, not scene colour. `ResolutionScale` accepts only 1 or 0.5 and requires FogLayer. Each instance owns raw fog, low-resolution depth, and a double-buffered RGBA16F fog-only history. The temporal shader reads no scene texture. The composite reads the current scene exactly once and calculates `scene*(1-opacity)+inscattering`; it never clamps, averages or stores the scene in the fog history. Existing LastInputTexture scene feedback is not used by this fog shader.

The engine applies EMA alpha 0.18, then constrains each pixel's fog RGB luminance and opacity change. The ceiling is 8% of the previous value with a 1e-4 black floor; the implementation uses 7.5% for FP16 rounding headroom. Pointwise bounds imply the corresponding fog-buffer mean bound. Startup uses zero history and fades in. Scene motion, tone mapping and bilateral weights can affect the displayed whole-frame result, so video_safety audits that result separately. There is no claim that arbitrary scene flashes are bounded by this effect. The alpha channel is bounded too, so extinction does not bypass fog history.

Half resolution uses four depth-aware reconstruction taps at full resolution. A separate low-resolution R32f depth stores the depth sampled at fog texel centres. This avoids blending high-contrast foreground/background fog indiscriminately.

## Maths and intentional differences from Argon's example

The immutable source was copied as `argon_reference.py` with its GPL-3.0-or-later notice. It was read and run using `python -I`. Claude's review is at `shared/claude/engine/ARGON-FORK-MATH-REVIEW.md`.

* Ambient optical depth is the closed-form exponential height integral. Cubic Taylor expansion handles `abs(beta*ray.z*distance)<1e-4`, including exactly horizontal rays. No ambient raymarch is needed.
* Up to four designated lights use six samples by default, with a supported range of 6–8. Each view ray is clipped to BOTH its sphere and forward cone before marching. Argon's supplied code clipped the sphere and attenuated the cone at samples; the GLSL additionally clips the actual cone interval.
* HG is normalized and clamps anisotropy to [-0.95,0.95]. Incoming propagation is light-to-sample; outgoing propagation to camera is **negative view-ray direction**, so GLSL uses `dot(fromLight,-viewRay)`. This makes the scattering-angle convention explicit rather than copying the example's positive-view-ray sign.
* IGN uses the reviewed eight-phase/golden-ratio sequence. A three-dimensional analytic curl of the trigonometric vector potential warps the scalar density. The **velocity field**, not the scalar density, is divergence-free. A finite spatial warp is not claimed to exactly preserve volume.
* Geometry and optical depth use Doom units; distance attenuation and curl spatial scale are explicitly converted in the shader. The fixture's ZScript RenderOverlay supplies camera and shaft position/range/direction/cone/colour uniforms; no new light-discovery API is implied.
* This is single scattering with designated cones. It does not sample a light shadow map or perform source-to-sample occlusion tests. The corridor is authored around the doorway cone; view depth clips the integral at visible geometry.

## Tests

Run with a NumPy-capable interpreter:

```
python -I tests/fog-v2/verify_math.py
python -I tests/fog-v2/video_safety.py <native-video.mp4> <report.json>
```

The original analytic test fails at 1024 midpoint samples because quadrature error is 6.45e-6 against 1e-6 tolerance. `verify_math.py` leaves the analytic formula unchanged and refines the reference to 8192 steps. On this NumPy build, the curl finite-difference test at 1e-5 has cancellation error 3.34e-11 against 1e-11; a 1e-4 spacing yields 3.02e-12. Only numerical test spacings are changed in the in-memory test module. The original file remains unchanged.

An independent dense cone-membership reference checks 600 random rays against 8192 sample positions each. The temporal test exercises 300 frames × 4096 FP16 fog pixels with abrupt high-intensity changes and black startup; it checks both fog-luma and opacity limits. `video_safety` preserves the Omission audit's 160×90 mean-luma/full-white metric, checks every frame, and allows no cuts/exclusions in the delivered clip.

## Measured cost and profiling

The local `COST.md` and `gpu-cost.json` contain real 1080p NVIDIA RTX 4090 elapsed-query measurements, including depth copy, raw fog, temporal, low-resolution depth and full-resolution composite. These are not Argon's hypothetical mid-tier costs. Use `gl_pp_timing true` only for profiling: each draw gets an asynchronous GL_TIME_ELAPSED query, with results logged as `PPGPU <shader> <ms>`. It is false by default and does not create queries in ordinary play. It yields to the existing stat-gpu facility to avoid nesting elapsed queries. Readback/capture and logging can affect clocks/scheduling; GPU times exclude CPU setup/allocation and other scene rendering.

## Limits for reviewers

History is screen-space EMA, without camera reprojection, and can trail during fast motion. The per-buffer 8% bound applies to consecutive active history updates; resizing, disabling the whole effect or losing the graphics context is not a promise about continuous displayed contribution. Vulkan remains skipped and GLES/software unsupported, as with the initial depth feature. Portal/mirror remote-world reconstruction, special camera/viewport configurations, stereo and source shadowing remain outside this fixture's validation. Keep these limitations when describing or publishing the prototype.
