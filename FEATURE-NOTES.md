# Living surfaces — OpenGL engine feature

**Cracks and foot-disturbed marbling run in-engine under native SDL-input tests.
Both simulation states survive native save/load byte-for-byte. Spindle and NCA
are not included in the test PK3.**

Plain run.sh startup/rendering is verified without a capture bridge or extra
control config. A no-bridge desktop-input playthrough remains unverified: XTest
automation produced no game actions in this headless session. Human Mouse1/WASD
and normal save/load should be checked before promotion. The delivered clip
uses private native SDL input, not physical desktop input.

## Mechanism and opt-in

A GLDEFS `simulationtexture` attaches a simulation to an existing named base
texture. Supply that texture normally (e.g. `textures/LPLASTER.png`); its ordinary
world dimensions, scale and name remain the material identity. Walls, flats and
models use the normal texture-binding path. Walls and flats were exercised;
model use shares that path but has not been visually tested.

Each level owns independent instances. A visible instance allocates two square
RGBA32F state targets, a rendered display texture, its original base image and
small framebuffer/VAO/program/query objects. A fullscreen GLSL step reads the
previous target and writes the other; the display pass composites state with the
original image. State is never sampled from the target being written. Output is
bound through the existing material system, so scene lighting still applies.

Only materials bound in the last two frames, or instances with pending events,
advance. Hidden time does not accumulate a catch-up burst. Simulation time counts
completed updates, not elapsed hidden time. The game clock schedules the declared
rate (15 Hz default); a wall-clock guard prevents more than 35 updates/second even
if game time is accelerated. At most one update runs per rendered frame. Low FPS
or hitches slow the simulation rather than issuing a burst. A pending seed wakes
an unseen texture for an update; an unseen front then freezes until visible.

With no declarations, there are no simulation allocations, passes, timer queries,
readbacks, or state archives. Render hooks return behind an empty-registry flag;
normal texture binding has one conditional check. The C++ engine contains no
HydraPy simulation maths. The AGPL GLSL lives in the separate game PK3.

## GLDEFS syntax

```text
simulationtexture LPLASTER
{
    stepshader "shaders/cracks.frag"
    displayshader "shaders/cracks-display.frag"
    resolution 256
    updaterate 15
    parameter scale 10
    parameter width .06
}
```

Resolution is a square integer from 128 to 512. Rate must be finite, positive and
at most 35. Each parameter is a named float uniform; up to 64 are allowed. Names
must be identifiers, unique, and must not collide with the engine ABI below.
Missing shaders/base textures, duplicate texture registration and invalid values
are declaration errors. Refer to the test builder for two complete declarations.

Step shader ABI (standalone GLSL 330, not the postprocess/material snippet ABI):

```glsl
uniform sampler2D previousState;
uniform bool initializing;
uniform float time; // completed steps / declared rate
uniform float dt;   // 1 / declared rate
uniform int seedCount;
uniform vec4 seeds[32]; // u, v, radius, amount
uniform int seedChannels[32];
// Additional named float uniforms come from parameter declarations.
in vec2 uv;
out vec4 result;
```

`initializing=true` is one full initialization pass with no seeds. The shader
must initialize every component of every pixel. Ordinary updates receive false.
State channels are generic floats: e.g. sludge uses signed velocity channels.
All passes overwrite the full target. Display shaders receive `state` at unit 0,
`baseTexture` at unit 1, `uv`, `time`, `dt` and the same named parameters, and emit
`result`. State targets use linear filtering/repeat; shaders choose boundary
behavior. Display output clamps maximum mip level to zero while respecting the
material sampler's wrap/clamp policy.

## ZScript API

```text
bool SimTexture.Seed(string name, double u, double v,
                     double radius, int channel, double amount)
bool SimTexture.SetParam(string name, string param, double value)
bool SimTexture.Pause(string name, bool paused)
bool, Vector2 SimTexture.WallUV(Line hitLine, int side,
                               Vector3 hitPosition, int part = -1)
```

These are playscope calls. Names refer to the primary level's instances. Seed UVs
wrap into [0,1); radius is in UV units, >0 and <=.5; channels are 0..3 and amounts
are -1..1. The queue holds 32 events and returns false when full. Unknown names,
unknown parameters and invalid/nonfinite values also return false. Seed callers
must handle backpressure. Pause retains events. Parameters apply at the next
step, with display uniforms refreshed even while the state is paused.

WallUV returns success plus **unwrapped** UV; Seed performs wrapping. Part is
0 upper, 1 middle, 2 lower, matching FLineTraceData.LinePart; -1 infers a part.
It shares FTexCoordInfo and renderer reference-height/pegging conventions,
including per-part offsets/scales, negative scale, side orientation, world
panning and explicit skew. Front/back middle, upper/lower pegging, scaled offsets
and negative scaling were checked through the native API. The ordinary shot
trace and actual hitscan have identical origins/directions in the test weapon.

Example from the map (after checking a wall hit and Hit3DFloor==null):

```text
let [ok, uv] = SimTexture.WallUV(hit.HitLine, hit.LineSide,
                               hit.HitLocation, hit.LinePart);
if (ok) SimTexture.Seed(TexMan.GetName(hit.HitTexture),
                       uv.x, uv.y, .025, 0, 1);
```

Visual portals and heightsec fake geometry return false. 3D floor side hits need
their master wall/part, and are deliberately excluded by the example. Linked
portal displacement, sloped/skewed and both-sky lower-wall edge cases have not
received visual regression testing. Extreme/zero wall scales return false.
The helper does not promise a generic flat-hit UV conversion. The test floor's
foot coordinates use its authored unrotated, unscaled 512-unit mapping.

## Persistence

Native level saves contain a versioned snapshot of the current RGBA32F target,
shader/parameter-name signature, resolution/rate, CRC32, step count, next game
update boundary, parameter values, pause flag and pending events. Readback occurs
on the context-owning thread when saving. Restore uploads the saved current
plane to both ping-pong targets; the other plane is scratch. No GL object IDs
enter the archive. Incompatible declarations, invalid sizes/rates/controls,
nonfinite state and state-checksum failures are rejected. Archive allocation is
bounded by the already validated declaration size and 32-event queue.

This uses state readback, **not seed replay**. Floating-point behavior, visibility
and parameters make long replay logs unsuitable for exact preservation across
GPU/shader changes. Snapshot size is bounded by texture size and game duration
does not increase it. Readback stalls and archive compression happen only on
save/context teardown. Saves are IEEE float state on this tested x86-64 build;
cross-endian and cross-driver continuation have not been qualified.

The native proof saves a settled shot, makes another shot and saves that changed
state, reloads the first save, then saves again. The first/restored crack planes
are byte-identical; the intervening changed plane differs. Separate controls
checks exercise pause, queued seeds during pause, saved parameters and visibility
stopping/waking. Corruption is checked against an altered engine save archive.

## Cost and limitations

`simtexture_stats` prints each texture's resolution, completed step count, last
asynchronously resolved GPU elapsed time, peak elapsed time, pending events and
pause state. Two reused query objects per allocated texture avoid blocking timer
readback. Timing covers step plus display and submission spacing inside the
query, not whole game frame time or the CPU cost of GL state preservation.
Initial allocation/explicit compilation and save readback are outside the update
timers; driver warm-up can still affect peaks. Queries are
skipped while the engine's `stat gpu` timer is active to avoid nested queries.

Native RTX 4090 measurements at 256² and 512² are in the evidence directory's
`performance.json`; values and exact commands are also summarized in its review.
| Texture | Resolution | Median GPU ms/update | p95 GPU ms/update |
|---|---:|---:|---:|
| LPLASTER | 256² | 0.025600 | 0.025651 |
| LSLUDGE | 256² | 0.024576 | 0.024576 |
| LPLASTER | 512² | 0.045056 | 0.072704 |
| LSLUDGE | 512² | 0.039936 | 0.180429 |

These are exploratory warmed timings in this standalone scene, not a frame-rate
guarantee for a production level.

RGBA32F state pairs occupy 2 MiB at 256² and 8 MiB at 512²; display adds 1 MiB or 4 MiB
respectively, plus the base image and driver overhead. Each saved plane is 1 MiB or 4 MiB
raw respectively (then base64/archive compression). CPU snapshots remain
allocated after a save. Memory scales with allocated textures and live levels.

Cracks adapt HydraPy crackle Voronoi borders with a persistent mask and finite
front; simplex warp and ridged veins are not implemented. Growth lasts about
four active seconds at 15 Hz, then stops. Distance is measured in state texels,
so higher resolution shortens its UV-space reach. Sludge adapts HydraPy inverse
swirl with persistent pigment, velocity and decaying wake; it is marbling, not
Gray–Scott. Named textures share state across every surface using that name,
including repeated tiles. Periodic crack edges can therefore wrap. Use distinct
names for independent walls. No Spindle placeholder is loaded. NCA weights exist
in HydraPy but are not integrated; trained bark and branching Spindle remain
follow-ups. The old isolated harness stays as research, not playable content.

The display shaders have no temporal oscillation or emission. Crack/pigment/wake
increments are bounded and growth is slow. Native video_safety evaluates the
whole 30-second capture including shots, motion and reload, without excluded
frames. It is an engineering luminance screen, not medical certification.

## Backends and upstream review

OpenGL hardware rendering only. Vulkan/GLES/software display the original base
texture; no simulation pass is installed there. Vulkan should share registry,
event queue and snapshot format, with VkImage pairs, sampled/attachment barriers,
descriptor updates and an explicit fullscreen pass. It is not implemented.

Registry/serialization/ZScript are backend-neutral. Raw GL resources live only in
the GL backend, whose guard preserves framebuffer, program/VAO, sampler/texture,
viewport, write mask, pixel transfer, clipping and raster state. Context teardown
snapshots/releases active level resources before losing the context. Context
recreation, linked levels, stereo and multiplayer/demo behavior still need wider
qualification. This is a local visual simulation, not authoritative gameplay.

A separate upstream bug fix synchronizes the active world-shader cache after
incremental compilation: otherwise a vanilla scene can draw with program 0 while
the manager thinks its default shader is bound. It was exposed by the standalone
map and reproduced with the earlier vanilla binary, with simulations removed.
The fix is isolated in commit 241a16b.

## Reproduction and proof

Build with the private conda toolchain used for the earlier engine fork. Run:

```text
python -I tools/living-surfaces/make-game.py --output /your/output/proof.pk3
python -I tools/living-surfaces/make-game.py --size 512 --output /your/output/proof-512.pk3
```

The builder requires numpy/Pillow, bundles source GLSL and AGPL notices/license,
and generates a small standalone UDMF room plus unreachable UV-check cells. It
uses Freedoom as a separately supplied IWAD. It does not include the cistern.
Use Mouse1 to fire, WASD to wade and the usual keyboard look controls to inspect
the floor. The test pistol omits muzzle flashing. No enemies/pickups are included.
The `surface_pause`, `surface_width` and `surface_uvtest` netevents are explicit
**test-map-only** controls; none can seed damage.

Artifacts, isolated run.sh, build script, native-input harness, saves, clip,
video_safety and exact evidence paths are under:
`/home/echevarian/dev/shared/codex/living-surfaces-engine-20261102/`.
Its run.sh starts just the game with an isolated config/cache/save directory,
no capture preload, job, bridge, Pd or extra controls file. Every launcher checks
`~/dev/shared/PLAYTEST-IN-PROGRESS` before starting an engine. Test launches use
-nosound and touch no play runtime or user ini. Capture input is automated native
SDL mouse/keyboard input; it is not a human playthrough or fullscreen validation.
