# Null Run scene-depth prototype

Native OpenGL depth and fog rendering work in the tested views. This is a prototype for review, not a promoted Null Run release. The ordinary Null Run launcher and shipped engine are unchanged. This checkout is based on the unchanged UZDoom 5.0.3 source import, commit 17480c8; all upstream licences and notices remain.

## Mod API

```text
HardwareShader PostProcess beforebloom
{
    Name ExampleDepth
    Shader "shaders/example.fp" 330
    NeedsDepth
    Enabled
}
```

`NeedsDepth` is optional. It reserves these built-in names (do not declare them as user textures/uniforms):

* `sampler2D DepthTexture`: raw window depth, nearest filtered, single sample, same full-screen texture coordinates as InputTexture. Background/sky is 1, using the existing SSAO scene-colour-alpha convention.
* `vec2 DepthLinearize`: perspective forward distance = `1 / (depth * x + y)`, in map units. The terms are `(1/far - 1/near, 1/near)`.
* `vec4 DepthViewport`: scene scale in xy and offset in zw relative to the screen texture.
* `mat4 DepthInverseViewProjection`: inverse of the actual main eye projection * view matrix, captured before portal/HUD state changes. For OpenGL, use clip position `vec4(2*((uv-offset)/scale)-1, 2*depth-1, 1)`, multiply, then divide xyz by w. Renderer coordinates are `(Doom X, Doom Z, Doom Y)`, so the reconstructed y component is world height.

The inverse matrix also supports orthographic position reconstruction; the reciprocal near/far distance formula above is for perspective views only. Sky is a far/background sentinel, not a meaningful world position.

Only `beforebloom` is accepted: scene/screen processing can follow lens distortion, FXAA, HUD or menus, making scene-depth coordinate correspondence ambiguous. Vulkan skips requesting shaders; GLES/software are not supported or validated. This prototype does not add a ZScript API: the existing PPShader uniform setters control ordinary fog parameters.

## Rendering and cost

With no enabled request (or gl_custompost off), there is no new depth texture allocation, copy draw or matrix inversion. A small CPU scan checks requests. Previously allocated depth-copy storage may remain cached after disabling a request. Enabled requests share one full-screen R32f copy per eye before custom passes. OpenGL independently requests sampleable scene buffers even with SSAO off; it currently reuses the SSAO allocation path, including auxiliary normal/fog attachments. Splitting out a depth-only allocation is a possible optimization.

MSAA uses sample zero, matching the existing SSAO convention, rather than averaging depths or pretending to reconstruct an averaged surface. Edges can differ from resolved scene colour. Transparent surfaces that do not write depth reconstruct the opaque surface behind them. Weapons/HUD drawn after beforebloom are not fogged by the example. R32f keeps raw depth precision in the copy.

Portal/mirror depth is the final main-view depth buffer: engine portal restoration can leave aperture depth. Reconstructed positions in portal regions are main-view/aperture positions, **not remote-world coordinates**. Remote absolute world height would require separate portal-aware data. No portal, mirror, stereo, skybox or arbitrary-camera correctness claim is made in this pass.

## Fixtures and fog

Run `python3 tests/scene-depth/make-fixtures.py` to generate `depth.pk3` and `fog.pk3`. `depth.pk3` shows forward distance / 2048 on the left and world height / 256 on the right. The separate `sky.pk3`/`sky-room.udmf` provide a controlled sky room.

The fog fixture integrates eight density samples along the reconstructed ray, with exponential distance extinction, floor-height falloff, and slowly drifting smooth trigonometric 3D density. The XY flow is `(psi_y,-psi_x)` from the sinusoidal stream-function terms documented in the Omission MATH.md; equality of mixed partials makes the raw field divergence-free. The field is not normalized. A finite displacement is not claimed to be an exactly volume-preserving simulation.

A fixture EventHandler sends colour/density/floor uniforms from ZScript, smoothing them toward sector-dependent demonstration targets. Sector index parity is illustrative, not authored Null Run zone design. There is no flashing oscillator. A slow startup ramp is included. No full photosensitivity certification is implied by the formula or short capture.

## Build and run

Local artifacts: `/home/echevarian/dev/shared/codex/nullrun-engine-fork-20261102/`. `build.sh` configures Ninja Release without LTO using the private conda compiler and headers; `conda-explicit.txt` pins the environment. To recreate the environment, set CONDA_PKGS_DIRS inside that artifact folder and use `conda create -p <artifact>/env --file <artifact>/conda-explicit.txt`. System GCC 11 fails upstream constexpr vector evaluation; the tested conda compiler is newer. All build dependencies came from conda-forge. No sudo or shared hydrapy environment changes were needed.

`fork-binary/uzdoom` must stay beside its built PK3 files and uses libraries from `env/lib`. It is a local dynamic build, not a portable AppImage. The private `run.sh` defaults to the existing shipped binary; `run.sh --engine <artifact>/fork-binary/uzdoom` selects the prototype explicitly. Use `--nosound` for automated tests. This wrapper launches no Pd, bridge, job or custom control config. It reads existing Null Run data without modifying them and uses a fresh private run directory. Add `-file <checkout>/tests/scene-depth/fog.pk3` to load the fog example. The original build's run.sh was not edited.

## Verification and limits

See artifact SUMMARY.md, native capture directories, JSON results and logs. The unmodified source was built and loaded MAP01 with the same data as the shipped binary; both rendered and accepted movement. Their stills look closely matched, but deterministic full-playthrough equivalence was not proved. Native proof includes depth/height with SSAO off, MSAA 4, a sky fixture, and a 1920x1080 fullscreen request through SDL offscreen. That last test does **not** prove physical desktop fullscreen behavior. Real player input, portals, aspect/view-size variations, save/load toggles, and a precise GPU performance delta remain review work. A warmed single-view native benchmark measured 275 FPS without the fixture and 261 FPS with depth enabled (about 5% lower); sampled CPU postprocess time was 0.047 vs 0.072 ms. These are exploratory snapshots with capture overhead and changing actors, not stable GPU measurements.

## Upstream-ready change description

Expose opt-in scene depth to custom beforebloom postprocess shaders. Mods can request a shared single-sample raw-depth texture and built-in projection/viewport data to reconstruct distances and world positions without inferring geometry from scene luminance. OpenGL allocates sampleable scene storage independently of SSAO and performs no depth copy when no enabled shader requests it. Preserve the current sky/background convention and define MSAA sample-zero semantics. Add diagnostic/fog examples and document transparent-surface and portal limitations.

Before submission, add capability reporting/fallback for unsupported backends, validate the full matrix of viewports/cameras/toggles, separate depth-only storage if desired, and collect stable GPU timings. Vulkan touch points: `vulkan/textures/vk_renderbuffers.cpp` depth image/view/sample creation, `vk_texture.cpp` SceneDepth binding, `renderer/vk_postprocess.cpp` image transitions and per-eye pass timing, plus Vulkan Y/clip-depth reconstruction conventions. Do not simply remove the Vulkan guard without native tests.

Before publishing, rebase/cherry-pick this small feature onto the real upstream git history at the verified 5.0.3 tag. The current repository imports a source archive as a single commit and has no remote. Verify the release's exact tag/commit and licensing against upstream; do not publish the archive import as if it were upstream ancestry. Keep Null Run demonstration fixtures separate if maintainers prefer engine-only changes.

## Fog v2 follow-up

The opt-in `FogLayer` path now gives beforebloom shaders independent RGBA16F fog-only history, EMA and luminance/opacity limits, plus 1×/½× resolution with depth-aware upsampling. It never applies the temporal limiter to scene colour. The example ports Argon's reviewed closed-form height fog, cone-clipped shafts, HG, IGN and 3D curl density, with designated-light uniforms sent by ZScript. See [tests/fog-v2/README.md](tests/fog-v2/README.md) for the complete contract, math corrections, native proof, measured GPU cost and limitations. Older v1 fixtures remain unchanged.
## Experimental IQM model shadow depth (#28)

`gl_light_shadowmap_models` (default false) adds an OpenGL skinned IQM depth
pass for the four practical point lights selected by FogLayer. It reuses native
MODELDEF transforms, authoritative animation layers and bone buffer binding 7,
then replays recorded meshes into a six-face radial-depth atlas per light.
Walls/flats/models consume mesh depth alongside the wall map; FogLayer shaders
can call `FogModelVisibility(doomXYZ, lightSlot)` for true mesh anti-shafts.
Successful casters replace circles only in atlas-backed rows. Other lights and
unsupported models retain the existing circle path. Eligible models also get
a small floor contact patch. Render-scope bone hooks are shared by depth and
colour passes, once per actor per main view while enabled.

This is an opt-in experimental GL implementation, not a Vulkan implementation.
Opaque IQM only; alpha-cutout skins, portals, unlinked actors and minimum-spec
GPUs need follow-up. `tests/model-shadows/README.md` documents reproduction,
limits and the isolated workstation trial. Visual, parity, performance and
video-safety acceptance must be established from that trial's evidence.

## ENGINE 35 / 36: optional IQM DQS and model readability

OpenGL adds default-off `gl_model_dqs` (rigid dual-quaternion blending with
per-vertex LBS fallback for scale/shear) and `gl_model_readability` (squared
half-Lambert diffuse plus a bounded, fogged grazing rim). Original PBR/Blinn
specular lobes and gloss/roughness textures are retained. Other backends keep
stock rendering. No SSBO binding or asset-format changes. Disabled branches
retain the original skinning and lighting arithmetic; runtime pixel parity
must still be measured. See `tests/model-dqs-r3/README.md` for fixtures and limits.

The r3 stack shares `shaders/glsl/modelskinning.glsl` between the visible model
and #28's depth atlas. The depth renderer uploads the same DQS cvar directly;
both passes use identical weights, bone matrices, quaternion normalization and
scale/shear fallback. Single-influence vertices retain the equivalent, cheaper
matrix transform. The combined stack adds opt-in water c12bb51 after OSC r2;
water stays disabled by default. The earlier untracked fixture folders are
preserved outside the checkout; r3 fixtures live in tests/model-dqs-r3.

## #25: liquid depth and underwater absorption (OpenGL, opt in)

`gl_water` defaults off; optional mod `nr_water` also enables the OpenGL pass.
Swimmable3D floors and underwater sectors supply bounded convex BSP prisms.
Water r1 adds per-metre RGB extinction(1.48,.74,1.11), green-brown inscatter,
linear-space transport (decode/encode the legacy scene), exact dielectric
Fresnel, four slow ripple-normal bands, footprint-limited
caustic collars and drifting particulate slices. Eye-plane optical weights
blend over8u. Existing256-prism/16384-row overflow fallback is unchanged.

Water r2 renders a separate half-resolution reflected scene at the selected
horizontal liquid top, using native plane-mirror handedness and above-plane
clipping. Ripple UV distortion/elongated filtering break reflected light bands
into streaks; dielectric Fresnel mixes reflection after absorption. The shadow
atlas is reused, with no reflected HUD or second postprocess pass.
`gl_water_planar_reflect` defaults true when water is enabled; false retains R1
projected-ray SSR. One dominant horizontal plane per eye; other heights fall
back to SSR. Offscreen geometry is available on the selected planar reflection.
Vulkan/software retain water physics without this post-processing water look.
Mod-owned `nr_water_effect_{x,y,z,strength}` and `nr_water_advection_{x,y,z}` provide
actor/director inputs without writing engine cvars. Advection is accumulated
displacement in map units, integrated per tic to avoid phase jumps on flow changes. `gl_water_immersion`,
`gl_water_volumes` and `gl_water_overflow` stay read-only render diagnostics.
Disabled skips volume collection and drawing. `gl_water_density` stays available.

The water-r1 trial enables nr_water=1, keeps nr_water_bigthing=0, and appends
non-solid liquid controls to generated water rooms. An optional
NRWaterDisturbance actor drives a slowly ramped eclipse/swell. facility-state.json
records provisional shell DECAY.Tide_Line_Z sources (no dedicated water anchors
were exported). Exposure matching, precise mote sizing and empirical temporal
safety certification remain incomplete. Original fixture:
`tests/water/README.md`; integration tools: `tools/water-r1/README.md`,
`tools/water-r2/README.md`.

## Embedded Heavy / Pure Data score

The Null Run fork can synthesize Argon's reviewed six-patch Pd score in one
Heavy context on the existing stereo music stream. `nr_music_mode` preserves
numeric compatibility: `0`/`stems`, `1`/`live`, `2`/`heavy`. The delivered Heavy
trial defaults its fork launcher to mode2; other mods do not start a context
without the game-side driver. Explicit VCV/Pd launchers remain available.

CMake runs hvcc0.17.3 at build time (`NR_HVCC` selects the compiler). The executable
needs no Pd or Python to synthesize. Reviewed Pd files are in `src/nr_score_pd`;
generated runtime support retains its original notices. The engine wrapper uses
48k stereo float and64-frame DSP quanta. Main-thread game values reach the audio
thread as atomic scalars; only the callback touches the Heavy context. Custom
stream pause/volume and audio-backend shutdown are honored. `nr_heavy_stats`
reports thread CPU, callback deadlines and actual OpenAL underrun restarts.

The fork-only game driver supplies section/progress, combat intensity, the AI
menace gauge, room archetype and deterministic seed. Impact ducking remains a
post-DSP gain. Chladni material animation uses the stream playback clock in Heavy
mode; existing live/stems clocks are retained. Stock binaries retain stems.
`nr_heavy_render` links the exact DSP wrapper for fixed-input offline comparisons.
See `tools/heavy-score-r1/README.md` and its trial evidence for measured limits.
