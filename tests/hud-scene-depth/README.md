# Scene depth with a 3D HUD model

The regression was that EndDrawScene cleared the world depth attachment for a
HUD model before Pass1 copied it for NeedsDepth/FogLayer shaders. Non-weapon
pixels consequently read far depth, so fog integrated through opaque geometry.

The renderer now snapshots requested depth before the HUD clear and reuses the
snapshot for the current main-view eye. Each eye invalidates it before rendering;
2D-only scenes keep the late copy. No depth user means no added GPU copy. The
GL backend restores the scene framebuffer/viewport and invalidates geometry
bindings; Vulkan resumes the scene attachments in attachment layouts with LOAD
semantics. HUD depth testing/clear and colour rendering retain their original
ordering. Vulkan NeedsDepth/FogLayer shaders are enabled; large custom uniform
blocks use a per-draw UBO instead of exceeding Vulkan's push-constant limit.
Water absorption and model-shadow atlas rendering remain GL-only.

Generate the local diagnostic overlay (no game/model assets are copied):

```
python3 tests/hud-scene-depth/make_fixture.py /your/output/views.pk3 --trial /path/to/combined/trial
```

Load it last over the combined v1 manifest and Claude's nr_fog_sigma-enabled
anti-shafts.pk3. Use -nosound and isolated configuration/output folders. The
fixture deliberately immobilizes the camera/player and disables enemy activation
for visual measurements; it is not a human playthrough.

- `netevent r2_stage N`: Room 0..3 for N=0..3; N=4 looks toward a static side wall.
- `r2_depth true`: probe the actual DepthTexture seen by a NeedsDepth shader.
  Red=far-depth flag. Green/blue encode 16-bit ray distance in map units.
- `r2_height true`: green/blue instead encode world Z +32768, for floor/ceiling
  reconstruction checks across GL and Vulkan.
- `give R2StaticTransit; use R2StaticTransit`: the original IQM HUD asset held at
  one pose for whole-frame fog-off parity. Normal readability captures use the
  unmodified LoopTransit and its normal motion.
- `give pistol; use pistol`: 2D sprite control, retaining world models.

Regression evidence belongs in the round-2 artifact folder:
`/home/echevarian/dev/shared/codex/engine-combined-r2-20261104/`.
The initial old-runtime probe has far depth across the wall with LoopTransit,
but finite wall depth with the 2D pistol. Read the final verification report for
backend/MSAA results, exact colour parity, attenuation and visual limits.
