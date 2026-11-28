# Water R2: independent planar reflection

Continue on codex/engine-combined-r1. setup.py hardlinks water-r1/trial and its
private live support into water-r2, stages text path rebases and creates private
validation scripts. Existing gameplay overlays, volume layout, score and cvars
are preserved. Install from the incremental release build with output/install.py;
R1's build directory is reused, but its shipped runtime is never changed.

The renderer collects the same real swimmable prisms as R1, chooses the nearest
horizontal surface above which the eye lies, and renders a mirrored half-size
view with the native plane-mirror handedness and clip-height convention. Its
separate Rgba16f texture is copied before clearing and rendering the main eye.
No HUD or postprocess runs in the reflection, and the shadow atlas is reused.
Main clipping, viewport, pass type, matrices and GL texture bindings are restored.
Water samples that texture with ripple displacement and a short elongated filter;
Fresnel mixes it after Beer transport. It is an actual reflected scene, including
offscreen geometry, rather than an SSR hit on the original camera's depth.

One dominant horizontal plane per eye; different plane heights fall back to R1
SSR. Sloped liquids, underwater upward reflections, reflected postprocess fog,
and Vulkan water optics are not implemented in this round. Exposure and the
big-thing look remain unchanged. gl_water_planar_reflect defaults true but does
nothing unless the existing GL water pass is enabled; false retains the R1 route.

Private output/probe.py uses f4/f5 to switch only gl_water_planar_reflect. Both
A/B sides keep murk, waves, caustics and all inherited gameplay. Native1920x1080
stills assert engine render and PNG dimensions. Bench timings are uncapped5s
per state/room from RenderOverlay; no framebuffer polling or sound/live host.
All GPU runs use flock GPU-HEAVY.lock and honor PLAYTEST-IN-PROGRESS. Engine12GiB,
analysis8GiB; private audio only. See output PLAYTEST.md for actual outcomes.
