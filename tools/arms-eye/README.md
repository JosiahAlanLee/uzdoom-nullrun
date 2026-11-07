# Arms eye-height trial: one rigid gun offset

Base arms-argon-r2/trial, hardlinked with its private live support. Only MODELDEF
inside magmace-lit.pk3 changes: Offset0 -16 -3 identically for LoopTransit,
LoopTransit74 and LoopTransitErgo. All other archive members, including every
IQM, weapon.zs and mace definition, remain byte-identical. Replacements stage
then rename after checking link count. Launch/support path rebases are private.

Axis proof: src/r_data/models.cpp RenderHUDModel scales by(xscale,zscale,
yscale/fovscale), translates by(xoffset/xscale,zoffset/zscale,yoffset/yscale),
then applies90deg followed by-angleoffset. With Scale1 -1 1 / AngleOffset90,
Offset0 -16 -3 adds camera(0,-3,-16/fovscale): precisely the same +16forward,
-3up translation in the70deg HUD camera as Claude's eye_variants.py. The90deg
rotations cancel; no rotation or bone override is added. Native ready top edges
match the three supplied reference images within1pixel.

Run hydrapy Python, OPENBLAS_NUM_THREADS=1:
- integrate.py: fresh output clone, exact scoped package patch/preservation checks
- capture.py stills; measure.py: native1080 default/noHUD/same-tic empty triples,
  comparison panels and normalized screen measures beside Claude's pick renders
- capture.py video; export.py:20s clip and official retired-music check
- ../arms-r4/plain.py OUTPUT fork stock: ordinary launcher audio checks

Private review selection waits35tics after map initialization (rather than
forcing psprite/weapon pointers during WorldLoaded), to avoid the previous
capture helper's startup coupling. This does not alter the trial. Camera,
inventory and enemy removal are confined to the private capture fixture. Pause
holds still triples; no game-clock override is used. Resolution alone is changed
in the inherited display config. Native dimensions are checked from PNGs.

Coverage is a conservative RGB-difference mask, not identical to a semantic
raster mask. Claude's original/ergonomic action references were not supplied,
so their fire/post-shot panels use the ready reference and are labelled as such.
Original lacks PUMP; its third capture is a post-shot sample. Stock body versus
end-on butt cap are reported separately. No geometry, posing, fit, recoil,
viewmodel FOV, world eye height, cvar default or resource cap changed.
