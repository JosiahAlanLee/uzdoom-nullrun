# Water optics lab (OpenGL)

Generate with `python3 tests/water/make_fixture.py /path/to/output` (Pillow required).
Load `lab.pk3` over Freedoom/Doom II. The lab has a 32-unit shallow shelf,
768-unit deep basin, a solid crossing and swimmable type-2 3D floors. Its static
water flat avoids the stock frame-animated water texture's luminance steps.

Enable `gl_water true` (engine default **false**). `gl_water_density` defaults to
0.012 per map unit, clamped to [0, 0.1] at rendering. Set `gl_water false` to
return to the integration renderer without liquid collection, depth resolve or
water drawing. Existing depth-using custom shaders still work independently.

For automated views, bind keys to `netevent water_stage N M`: N=1 shallow,
2 deep, 3 submerged, 4 surface crossing; M=0 static, 1 continuous slow motion.
These diagnostic camera overrides and drowning protection apply only to
automated fixture views. Ordinary trial play uses the supplied game's movement,
damage and drowning mechanics.

## Implementation and limits

Author water tops with alpha below 255 so opaque scene depth contains the
submerged geometry; opaque authored tops remain opaque.

The engine collects convex BSP subsectors containing existing, non-solid,
swimmable 3D floors; it also recognizes underwater height-transfer sectors and
fully underwater sectors. Top/bottom planes may slope. Prisms are clipped
against the opaque scene-depth ray. The resulting water path drives RGB
Beer-Lambert extinction and weak black-green inscattering; distant geometry
loses contrast naturally. A continuous analytic normal map drives a restrained
Fresnel surface sheen. There is no refraction, bright specular or caustic pass.

The existing scene-depth API is OpenGL-only. Vulkan and software retain native
liquid rendering. This implementation uses a full-precision R32F data texture,
no SSBO bindings. Unchanged geometry is not uploaded again. Collection is
currently linear in the level's BSP leaves; shading is linear in liquid leaves.
At >256 liquid prisms, >128 edges per leaf, or >16384 data rows the **whole water
pass** falls back to stock (`gl_water_overflow true`). Avoid overlapping liquid
volumes: their optical lengths currently add. View rays through transformed
portals cannot be reconstructed from the main-eye inverse matrix and remain a
known limitation. Translucent objects use the opaque background's depth.

## Pd hook

Read-only `gl_water_immersion` is 0 above the water, ramps over the first eight
units below it, and is 1 deeper down. It follows the interpolated main camera,
including cameras separate from the player. `gl_water_volumes` reports the
active prism count; `gl_water_overflow` reports fallback. Off/Vulkan returns 0.
A Null Run ZScript director can poll `CVar.GetCVar("gl_water_immersion").GetFloat()`
and send that scalar with its existing NRAUDIO/event bridge to Pd. Suggested
mapping: smoothly interpolate the low-pass cutoff from 18000 to 700 Hz and
attenuate the dry send by 6 dB. **No audio filter or external messages are
installed by this patch**; it supplies the hook for the director.

The headless job's captures, throughput samples, safety measurements, trial
launchers and limitations are recorded in
`/home/echevarian/dev/shared/codex/engine-25-water-20261103/REVIEW.md`.
