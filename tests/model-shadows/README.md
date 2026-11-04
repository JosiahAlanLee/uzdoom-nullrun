# Experimental OpenGL IQM shadows (#28)

`gl_light_shadowmap_models` defaults to false. The Null Run trial opts in in
its fork config and launcher; stock uses its unchanged package manifest.
The branch starts from `codex/engine-fog-anti-shafts` (`57363fb`).

The GL pass submits opaque IQM meshes through `RenderModel`, using MODELDEF
transforms, interpolated actor positions, animation layers, bone overrides and
the existing bone buffer at binding **7** (UBO ranges on native GL, SSBO where
the backend uses one). Geometry/bone submissions are recorded
once per actor and replayed for six cube faces for each of the four practical
lights already selected by fog. A 1536x1024 R32F atlas stores radial world-space
depth; a matching depth attachment selects the nearest triangle. This is about
12 MiB of attachments, allocated only after enabling with eligible casters.
No new SSBO binding is consumed (circle casters remain at binding 8).
Material and polar-map shaders have separate lazy mesh-aware variants. The
feature-off variants preserve their original source, avoiding even one-level
colour differences caused by compiling an extra disabled shadow operation.
The first opt-in draw can therefore incur a shader-compilation hitch.

GPU-lit surfaces and models sample the atlas alongside wall shadows.
FogLayer shaders can call `FogModelVisibility(doomXYZ, lightSlot)` for their
in-scattering samples. This returns one when depth is unavailable or disabled.
The automatic `FogModelShadowMap` sampler and `FogModelShadows` flag are also
available. The trial extends the preceding fog shader with this call.

A successfully submitted IQM replaces its circle only in the four atlas-backed
polar rows. Other lights, actors and unsupported model types retain circles.
CPU-lit sprites retain the existing circle approximation. A soft radial floor
patch supplies contact under eligible models, independently of practical-light
selection; it fades out over 24 units of floor separation. `NOSPRITESHADOW`
opts out. Its opacity is intentionally conservative (0.25 maximum).

`modelshadowstats` reports live light rows and submitted geometry.
`gl_light_shadowmap_models_debug true` logs geometry and periodically reads
back depth coverage without on-screen notifications. This diagnostic can stall
the GPU; leave it false in play configs and in dedicated performance runs.

## Reproduce

Run `python3 tests/model-shadows/verify.py` for cube camera/radial-depth checks.
Run `python3 tests/model-shadows/stage.py NEW_TRIAL_DIRECTORY` to copy fixtures
from the workstation's existing loop/fog/Armature inputs. Never stage over an
existing trial. Copy `capture.py` here to that trial alongside `capture_run.py`.
Install the built executable and engine PK3s into its `fork-runtime/`.

From the trial, run `python3 capture.py lab-on`, `lab-off`,
`lab-baseline-off`, `loop-on`, `loop-off`, and `stock-off`. The baseline is the
preceding fog engine, used to check feature-off behavior. Capture scripts use
the GPU flock and playtest marker, with 8 GiB Python/ffmpeg address-space caps;
only the native engine lifts that cap for its driver mappings. FPS reports
measure native swaps at a 60 FPS cap while recording 20 FPS, not uncapped GPU
cost. Feed every full audio capture through `tests/fog-v2/video_safety.py` and
`tests/fog-anti-shafts/local_safety.py` before reviewing at 10 FPS.

## Scope requiring further review

- OpenGL only. Vulkan retains its old circle path, including when the new cvar
  is true. GLES has no mesh depth pass.
- Skinning matches this branch's native linear blend skinning. When merging
  the separate DQS/rim branch, port its DQS position transform into the depth
  shader as well; enabling DQS only in the colour pass would mismatch shadows.
- Opaque triangle silhouettes only; alpha-tested skins, translucent materials,
  MD2/MD3/OBJ, portals and transformed portal groups are not covered.
- The existing 32 nearest blockmap-linked caster cap and search distance apply.
  `NOINTERACTION`/unlinked actors are not discovered. The lab deliberately uses
  a linked actor rather than the old viewer's `NOINTERACTION` actor.
- Render-scope `AnimateBones` hooks are shared by shadow and colour passes,
  once per actor per main view while enabled, including offscreen casters.
  Complex procedural hooks and multi-view/portal combinations need coverage.
- The contact patch follows sector floor slope at the actor's current floor
  height; complex 3D-floor slope transitions need review.
- Four nearest eligible practicals, 256 texels per face, fixed 0.25 near plane
  and 0.5–2 unit depth bias. Thin limbs, light-slot changes, self-shadow acne,
  minimum-spec GPUs and long play sessions need coverage.

Validation results and review artifacts belong in the isolated trial, not in
the source asset folders. Do not infer visual acceptance from the math tests.
