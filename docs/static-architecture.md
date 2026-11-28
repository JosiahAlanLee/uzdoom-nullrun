# Static architecture models

Derive from `StaticArchitecture`, provide a non-TNT1 spawn sprite and a normal
MODELDEF. Use IQM/OBJ static models, with `FrameIndex <sprite> A 0 0` and an
infinite spawn state. No map or demo package is changed by this engine feature.

The class uses `STAT_ARCHITECTURE` (6), a level-local non-thinking list. Unlike
`STAT_STATIC`, it is destroyed on level changes. Initialization belongs in
`BeginPlay` (call Super); there is no `PostBeginPlay`, Tick, state advance,
physics, skeletal animation update or AI. Do not move it to a thinking statnum.
Position interpolation is disabled because no tick refreshes the previous pose.
It remains sector-linked for rendering but never enters the collision blockmap.
The defaults disable interaction, gravity, solidity, shooting and sprite shadows.
A separate caster predicate excludes the statnum even if a child requests shadows.
The existing nearest-creature caster budget is **32**, not 64.

Normal hardware model rendering is shared by OpenGL and Vulkan. Architecture
receives dynamic light and the shadows supported by each backend. OpenGL supports
IQM mesh shadows; Vulkan currently supports the older actor-column fallback only.
This class does not add a Vulkan mesh-shadow port or cast architectural shadows.
Sectors remain responsible for collision, navigation, doors and acoustics.

Set `RenderRadius` to enclose the mesh in engine units (default 1024). Keep the
actor origin in a visible subsector; split large shells at visibility/portal
boundaries. Sector walls still depth-occlude models: visible relief must extend
onto the room side of the sector surface, or the map must intentionally expose
it. A mesh outside an opaque sector wall is not made visible automatically.

## Animated screens

Use a separate screen surface/model with a skin registered by ANIMDEFS. Model
skins resolve animated textures through `TexMan.GetGameTexture(id, true)`; no
per-actor tick or frame-changing actor action is required. A 16-frame 512x288
RGBA8 loop costs 9 MiB of base texels, 12 MiB with a full mip chain, shared by
all instances of that texture. Driver allocation, CPU decoded images and optional
material maps add overhead. Texture cache eviction can reduce resident frames.
A 4x4 sheet alone does not animate UVs: split into named images and list those in
ANIMDEFS (or supply an authored texture sequence). Bind MODELDEF Skin to the
logical animation name, for example `Skin 0 "SCREEN00"`; a separately loaded
full-path image can produce a distinct nonanimated skin ID. These are discrete frames,
not interpolated shader output.

A live HydraPy GLSL port needs a UZDoom hardware material shader implementing its
Process/SetupMaterial contract, UV/time uniforms, supported sampler/feedback input
bindings and a Vulkan-compatible translation. Hydra/WebGL browser globals and
feedback buffers do not transfer automatically. Budget render targets and passes;
keep live shaders optional and assess screen luminance/temporal safety in situ.

## B-F4: spotlight and actor-owned mesh-shadow limit

Still present. `hw_entrypoint.cpp` ranks only unrestricted unowned room point
lights into the four FogSources slots; the named player lamp has reserved slot 4.
`FGLModelShadowMap::Update` replays six faces for those five slots. Generated
GL material shaders bind their row/position arrays directly from FogSources.
General spots and actor-owned lights therefore have no mesh-shadow row. Simply
removing the fog exclusions would also change volumetric scattering, displace room
light shadows, and leave Don’tLightSelf/Don’tLightOthers policy unspecified.

The atlas is 1536x1280, R32F plus DEPTH_COMPONENT24, approximately 15 MiB combined
with the usual 32-bit depth storage. It is full at four room lights plus lamp:
30 faces, up to 960 caster submissions per frame before multi-surface models.
There is no free row. Adding two cube rows would add about 6 MiB and 40% of its
worst-case replay budget; this round does not assume that is free.

Plan: decouple MeshSources/Positions/Rows from fog, preserve four persistent room
rows plus the lamp, rank eligible spots/owned lights into an explicit budget with
hysteresis, and retain circle fallback for unallocated lights. Apply owner/self
restrictions during per-light caster submission. Spots can reuse cube depth with
the existing spotlight cone applied by the light shader; a dedicated single-face
spot atlas is a later budget optimization. Validate slot handoffs, owner exclusion,
multiple spots and frame-time p05 before increasing rows. Vulkan requires a
separate mesh-depth pass and descriptor plumbing and remains a separate port.

The unchanged stock fallback does not define this fork class. Load shell packages
with the fork runtime on either hardware backend; a stock-compatible content
package must provide its own fallback definition.
