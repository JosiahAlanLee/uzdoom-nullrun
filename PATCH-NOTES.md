# Wishlist item 22a: actor columns in the existing 2D shadow map

Branch `deepseek/actor-shadow-columns` on the UZDoom 5.0.3 import (17480c8).
GPL-3. Compile-only verification: built with the shared conda toolchain
(`~/dev/shared/codex/nullrun-engine-fork-20261102/env`), Release, Ninja, no LTO,
into `build/` inside this worktree. The engine was NOT launched (playtest
policy; in-engine testing is Codex's).

## What it does

The 1D shadow map (one 1024x1024 R32F texture, four 256-texel directions per
light, built by ray-testing 2D wall lines) now also folds in up to 32 actors
as circle casters. For every shadow-map ray the stored distance becomes
`min(wall_t, actor_far_exit_t)`, where `actor_far_exit_t` is the FAR
ray/circle intersection. The far exit is the self-shadow trick: a fragment on
the caster's own surface is on or inside its circle, at or before the far
exit, so it never exceeds the stored distance and stays lit; a wall or floor
behind the actor is beyond the far exit and is shadowed. Using the near
intersection would black the caster out. The maths is written out in the
comments in `hw_aabbtree.cpp` and `shadowmap.fp`.

Because the map is 2D and z-less, each actor is an infinite vertical column:
"see the shadow before the creature" (the creature's column projected away
from the light onto walls and floors), not a true silhouette. Spot and point
lights both work; the map format and `sampleShadowmap` in `main.fp` are
unchanged, so geometry and models get the columns for free.

## Opt-in, zero cost when off

- New cvar `gl_light_shadowmap_actors` (default **false**, archived, next to
  `gl_light_shadowmap` in `hw_shadowmap.cpp:63`). Both cvars must be on
  (`gl_light_shadowmap` plus this one).
- Caster eligibility mirrors the native blob shadow (monsters and players by
  default; `RF_NOSPRITESHADOW` excludes; `RF_CASTSPRITESHADOW` opts any other
  actor in; flat/wall sprites and `RF_INVISIBLE` actors excluded). So
  decorations are excluded unless flagged - the "actor flag to exclude
  decorations" is the existing `RF_CASTSPRITESHADOW`/`RF_NOSPRITESHADOW` pair.
- Caster gathering is a blockmap scan in `CollectLights`
  (`hw_entrypoint.cpp`), capped at 32 actors nearest the camera within 8192
  map units. Nearest-to-camera is a heuristic: a caster just behind the
  camera can displace a slightly farther but visible one. Accepted for v1.
- With the cvar off the caster list is empty, the uploaded buffer is
  zero-sized, the shader's loop bound (`ActorCasterCount`) is 0 and the CPU
  `ShadowTest` skips the circle fold entirely. The shadowmap path itself is
  unchanged when both cvars were already off.

## Files and lines touched

| File | Change |
|---|---|
| `src/common/rendering/hwrenderer/data/shaderuniforms.h:32` | `LIGHTCASTERS_BINDINGPOINT = 8` (7 is `BONEBUF_BINDINGPOINT`) |
| `src/common/rendering/hwrenderer/data/hw_aabbtree.h:67-72` | `RayTest` gains `(casters, caster_count)` default args |
| `src/common/rendering/hwrenderer/data/hw_aabbtree.cpp:52-141` | `RayTest` folds circle casters; far-exit math + comments at 95-141 |
| `src/common/rendering/hwrenderer/data/hw_cvars.h:41` | `EXTERN_CVAR(Bool, gl_light_shadowmap_actors)` |
| `src/common/rendering/hwrenderer/data/hw_shadowmap.h:77-96,110-112,121-122` | `SetActorCaster`, `SetActorCasterCount`, `ActorCasterCount`, `mCasters`, `mCasterList` |
| `src/common/rendering/hwrenderer/data/hw_shadowmap.cpp:63,92,126-132,160` | cvar; `ShadowTest` passes casters to `RayTest`; caster upload in `UploadLights`; `Reset` |
| `src/common/rendering/hwrenderer/postprocessing/hw_postprocess.h:796-811` | `ShadowMapUniforms` swaps one padding float for `int ActorCasterCount` (struct stays 16 bytes; GL std140 offsets and Vulkan push-constant range unchanged) |
| `src/common/rendering/hwrenderer/postprocessing/hw_postprocess.cpp:884` | sets `ActorCasterCount` |
| `wadsrc/static/shaders/pp/shadowmap.fp:53-59,203-248` | SSBO at binding 8; per-texel circle fold with the far-exit trick |
| `src/rendering/hwrenderer/hw_entrypoint.cpp:64-196` | `ActorCastsShadowColumn`, `CollectActorShadowCasters` (blockmap scan, dedupe, sort, cap 32), `CollectLights` fills and clears the list; lambda at 215 now passes the camera |
| `src/common/rendering/gl/gl_framebuffer.cpp:434` | binds the caster SSBO in `UpdateShadowMap` |
| `src/common/rendering/vulkan/system/vk_buffer.h:57`, `.cpp:64,88` | `LightCasters` member, delete loop, `CreateDataBuffer` case |
| `src/common/rendering/vulkan/renderer/vk_renderpass.cpp:364` | binding 8 in the shadowmap PP descriptor layout |
| `src/common/rendering/vulkan/renderer/vk_descriptorset.cpp:223` | buffer write for the shadowmap PP descriptor set |

Not touched: `main.fp` and the material shaders (the map format is unchanged),
the Vulkan ray-traced shadow path (TLAS is level-mesh only and cannot see
actors; 22a only applies to the raster shadow path), GLES (no shadowmap
support there), the playsim.

## How to enable and what to expect

1. `gl_light_shadowmap 1` and `gl_light_shadowmap_actors 1` (or map/light
   definitions that set `shadowmapped` lights).
2. Stand a monster between a shadowmapped light and a wall/floor.
3. Expected: a column-shaped shadow stretches away from the light along the
   floor and up the wall - the creature's shadow appears on surfaces before
   the creature walks into view, and the creature's own sprite stays lit
   (the far-exit trick). Walls still shadow as before; the column has a
   hard-edged cross section softened by `gl_shadowmap_filter` PCF. The
   creature's column is a circle of `RenderRadius()`, not its sprite
   silhouette (that is 22b). Mirrors/portals: the shadow map is built once
   per frame from the main view, as today.

## Risks (known, accepted for v1)

- **Sprites are CPU-lit.** Sprite shadows come from `IShadowMap::ShadowTest`
  (`hw_spritelight.cpp:171`), now O(sprite x light x caster) with a radius
  early-out per caster; the GPU path covers geometry and models only. A
  crowded scene could add measurable CPU time; measure before shipping the
  cvar on by default (it defaults off).
- **A column with no z.** The map has no height by design; a caster on a
  balcony shadows as if its circle reached from floor to ceiling, and a
  light under a floor already lit through it before this change. Do not use
  on multi-storey set pieces where a wrong column is noticeable.
- **Performance at 1,024 lights.** The shadowmap pass runs the caster loop
  for every texel of every active light (up to 1024x1024 texels x 32
  casters), with a distance cull per caster. This is the same pass that
  already does a full AABB ray walk per texel, but the loop multiplies its
  cost when the cvar is on. Benchmark on the target GPU; consider a smaller
  cap or per-light culling if it hurts.
- **Heuristic caster selection.** Nearest-to-camera within 8192 units, cap
  32; a visible caster can be displaced, and casters beyond 8192 units cast
  nothing. Floats are used for caster positions/radii (like the light list);
  the map stores relative 2D distances, so this matches existing precision.
- **Portal groups (#2).** The CPU sprite test uses raw `light->Pos` while the
  light list uses `PosRelative`; actor columns inherit that pre-existing
  disagreement until #2 lands. Same for the Vulkan RT path, which has no
  actors at all.
- **Binding budget.** Binding 8 is the fifth fragment-stage SSBO in the
  shadowmap PP set (nodes/lines/lights/casters); Vulkan's per-stage minimum
  guarantee is 4 storage buffers, so a minimal-but-conformant device could
  reject it (real GPUs allow 8+). GL needs SSBO support, which the shadowmap
  path already requires.

## Test plan for Codex (in-engine)

1. **Off-by-default equivalence:** with `gl_light_shadowmap_actors 0`, the
   shadow map output must be pixel-identical to main (the loop is bound 0
   and the CPU fold is skipped). Compare screenshots.
2. **Basic column:** MAP with one shadowmapped point light, one monster
   between light and wall. Enable the cvar: column shadow behind the
   monster, monster's own sprite fully lit, shadow moves as the monster
   moves, disappears when it leaves the light radius. Wall shadows still
   present and correct in front of the light.
3. **CPU path:** verify the column also darkens another SPRITE standing
   behind the caster (sprites consume `ShadowTest` on the CPU).
4. **Flags:** decorate a decoration with `+CASTSPRITESHADOW` -> casts; give
   a monster `+NOSPRITESHADOW` -> stops casting; flat/wall sprites never
   cast.
5. **Both backends:** repeat 2 on OpenGL and Vulkan (SSBO binding 8,
   descriptor set 4 buffers, push-constant `ActorCasterCount`).
6. **Self-shadow check:** light touching the caster's circle, and light
   inside a large caster (e.g. radius 64 actor, light at its feet): the
   caster stays lit, walls behind it are shadowed.
7. **Pile-up check:** 40+ eligible actors around the camera: exactly the 32
   nearest cast; no flicker when the camera moves (selection is
   deterministic per frame).
8. **Perf:** `bench`/`stat shadowmap` with 1,024 shadowmapped lights and the
   cvar on vs off on the target GPU (RTX 4090 class and the minimum spec).
9. **Toys:** change the cvar at runtime (console) mid-level, and check a
   portal-adjacent light (known #2 caveat, expect the inherited
   displacement-only behaviour, not a crash).
