"""Write compact tables and candid evidence notes from the actual measurements."""
from pathlib import Path
import sys,json,hashlib
O=Path(sys.argv[1]);load=lambda n:json.loads((O/n).read_text())
b={r['file']:r for r in load('before-reference.json')};a={r['file']:r for r in load('after-reference.json')}
assert len(a)==len(b)==72 and sum(r['same'] for r in a.values())==0
rows=['| IQM | Same before | Same after | Opposite before | Opposite after | Area before u² | Area after u² |','|---|---:|---:|---:|---:|---:|---:|']
for n in sorted(b):
 x,y=b[n],a[n];rows.append(f"| {n} | {x['same']} | {y['same']} | {x['opposite']} | {y['opposite']} | {x['overlap_area_rounded']:.0f} | {y['overlap_area_rounded']:.0f} |")
tot=lambda d,k:sum(r[k] for r in d.values())
rows.append('| TOTAL | '+' | '.join(str(tot(d,k)) for d,k in [(b,'same'),(a,'same'),(b,'opposite'),(a,'opposite'),(b,'overlap_area_rounded'),(a,'overlap_area_rounded')])+' |');(O/'COPLANAR-TABLE.md').write_text('\n'.join(rows)+'\n')
fb,fa=load('FLICKER.json')['captures'];runt=load('RUNTIME-GEOMETRY.json');assert len(runt)==72 and all(r['passed'] for r in runt)
winding=load('WINDING.json');before_triangles=sum(r['before']['triangles'] for r in winding);after_triangles=sum(r['after']['triangles'] for r in winding)
opp=load('OPPOSITE.json');assert len(opp)==72 and sum(r['exact_coincident_pairs'] for r in opp)==0
ag=load('ARGON-GEOMETRY-after.json');bg={r['file']:r for r in load('ARGON-GEOMETRY-before.json')};assert len(ag)==72
marg=min(min(rr[k] for k in ['wall_margin_u','floor_margin_u','ceiling_margin_u']) for r in ag for rr in r['rotations']);increase=max(rr['door_overlap_area_m2']-bb['door_overlap_area_m2'] for r in ag for rr,bb in zip(r['rotations'],bg[r['file']]['rotations']));assert increase<1e-5
fr=['| Seed-1 room / template | Before % | After % | Camera movement u/tic |','|---|---:|---:|---:|']
for x,y in zip(fb['rooms'],fa['rooms']):fr.append(f"| {x['room']} / {x['template']} | {100*x['fraction']:.5f} | {100*y['fraction']:.5f} | {y['camera_delta_u']:.9f} |")
(O/'FLICKER-TABLE.md').write_text('\n'.join(fr)+'\n')
text=f'''# PLAYTEST — shells z-fighting r1

This is a headless diagnostic walking review, **not an unassisted combat
playthrough**. The candidate loads and accepts real strafe input on seed 1 with
shells and the new score. NPCs are cleared only by a private capture fixture.
The source opaque fighting sheets are removed. The raw consecutive-tic metric
is mixed: three views improve and three worsen; the largest improvement is
the upper-pipe view. It does not establish that all player-visible shimmer is gone.
The stills preserve the visible screen, pipes, frames, trim and material details.
Josiah's moving review remains the visual verdict.

Trial: `{O/'trial'}`. Only `shells.pk3` differs from shells-r5;
`DROP-CHECK.json` compares all 1,563 files and every archive entry. Base packages
and bank stay hardlinked. The archive has the same entries in the same order;
only its 72 IQMs change. MODELDEF/ZScript and all textures are byte-identical.
Retessellation changes total triangles across the 72 IQMs from
{before_triangles:,} to {after_triangles:,}; material bindings remain identical.
The 35-Hz diagnostic captures are not a free-running FPS benchmark.
No engine build or cvar/default/limit change. Explicit 12-GiB engine cap retained.
The new archive is {(O/'trial/shells.pk3').stat().st_size/1024**2:.2f} MiB; `du -sh trial`
counts inherited hardlinks (~12 GiB) and is not incremental storage.

## Coplanar results

Unchanged supplied `python -I coplanar.py FILE .5` on every before/after IQM:
{tot(b,'same'):,} -> {tot(a,'same'):,} same-facing; {tot(b,'opposite'):,} ->
{tot(a,'opposite'):,} opposite-facing. See [all72 table](COPLANAR-TABLE.md).
Area is the supplied detector's **sampled overlap estimate**, rounded by that
CLI; it is not a union-of-polygons surface-area measurement.
No physically coincident opposite-facing detector pairs remain (maximum
vertex-to-other-plane distance <=0.0001 u, checked in both directions). Other opposite
pairs are near but distinct component surfaces under the tool's 0.5-u tolerance.
They are retained to avoid removing visible component backs.

## Culling and winding

`hw_models.cpp:85` enables culling only for FORCECULLBACKFACES or non-default
render style without DONTCULLBACKFACES. These MODELDEFs have neither flag;
StaticArchitecture is normal opaque. Thus both sides draw. The copied exporter
writes `(v0,v2,v1)` while retaining shading normals; IQM model loading swaps Y/Z.
The packed files are predominantly reversed against stored normals, with
exceptions measured per file in WINDING.json; fitting/triangulation is not a
guarantee of globally uniform winding. Each retained source face keeps its
orientation. Use stored normals toward the footprint interior, not raw triangle winding,
to choose the retained coincident sheet. No culling flag changes are shipped.

## Geometry

Final fitted-runtime whole-triangle/convex-volume and 13-axis doorway SAT:
**72/72 pass**, using the original fitter's floor-normalized template convention.
This normalization matters for raised rooms; an initial unnormalized diagnostic
is retained separately and is not the result. All four Argon rotations have
zero walk intrusions and minimum wall/floor/ceiling clearance {marg:.8f} u.

Argon's original **full-height** door prisms still reject all 72 assets at all
four rotations, including the untouched baseline, because they include headers
above the actual player-height opening. This is **not** reported as a passing
Argon verifier. The maximum change in its doorway intersection area is
{increase:.12f} m² (no increase beyond a 0.00001-m² rounding tolerance). Cleanup only removes triangle subsets and
interpolates vertices on the original face; it cannot introduce new occupied
surface into a doorway. Exact final results: ARGON-GEOMETRY-before.json,
ARGON-GEOMETRY-after.json and RUNTIME-GEOMETRY.json.

## Consecutive native frames

{chr(10).join(fr)}

Both images are one native game tic apart. Camera poses match before/after
exactly; displacement is <1 u. Walking mode onset/coasting, not noclip or a modified movement speed: the first
eligible sub-unit pair is chosen before examining pixel differences. Steady
2.65-m/s walking would exceed 1 u per 35-Hz tic. Masks are separate engine
ID renders of the same meshes/camera poses with a private MODELDEF skin override;
only static shell pixels visible in both frames count. HUD, sector surfaces and
separate animated screens are excluded. Changed means max absolute RGB-channel
change >63.75/255. No registration, interpolation or temporal filtering. This
raw metric includes texture-edge parallax and does not uniquely identify z-fights;
the 25%-full-scale threshold is insensitive to small changes in dark surfaces.
FLICKER.json has native tics, numerators, denominators and package hashes.

## Review and audio

`review/` contains six pairs per state (24 native 1920x1080 PNGs), matching mask
and difference evidence under `evidence/`, and two 30-second 1920x1080 MP4s:
roughly half in the tidal hub and half in the gallery, strafing along the walls
with a private fixture camera relocation between rooms.
The clips carry shells-r5's **new score-redo** in native mode, never the retired
bank. `clip-music-check.py`: both PASS, zero retired-bank matches.
Fork and stock plain-launcher Wave Writer checks use private capture copies,
blocked real devices, real attack/walk input and active score events; AUDIO.json
has non-silent samples/RMS and event logs. Final fork review also records its
private Wave Writer. No safety or luminance check was run, as instructed.
No Mac render was needed: all stills are native engine frames; Blender was used
only for a tiny export integration fixture, without rendering/baking.

## Generator permanence

Copied builder: `builder/build_room_shells.py`, export function
`cleanup_export_iqm` calls `cleanup.clean_until_clear`. The real Blender
export integration test passes duplicate and partial-overlap controls.
`builder/CLEANUP.md` explains the transplant for Argon. Also take
`generator/shell_geometry.py`: the final cleanup follows the fitter's inset,
which can otherwise flatten new layers after a clean raw export.

The trial's cached source meshes/generator remain unchanged under the explicit
one-file scope. For future NR_SEED generation use `NR_SHELL_SOURCE={O/'clean-shell-assets'}`;
this external root has the cleaned 72 IQMs and fresh hash-bound fit audits.
No trial launcher or file list is silently rewritten.

## Open / OBJECTIONS

- The numerical metric is mixed; do not describe this as proven zero moving
  shimmer. Remaining close opposite component faces and ordinary texture aliasing
  may merit a follow-up if Josiah still sees flicker.
- The original full-height door verifier disagrees with the inherited runtime
  doorway contract. Visible headers were retained; deleting them would exceed
  the authorized hidden/duplicate-surface scope.
- Exact hidden-footprint clipping replaces the preferred 1-u layer offsets so
  no relief moves into the walk/door clearance. Visible detail faces remain.
- Stock uses its inherited separate stock-shells archive; it is unchanged by the
  requested shells.pk3-only fork patch. No Vulkan visual claim this round.
- For regenerated seeds, use the external clean source root or transplant both
  hooks. The unchanged inherited source cache can regenerate the original mesh.
- Inherited trial SHA256SUMS deliberately stays byte-identical; the new archive
  checksum is in this job's external SHA256SUMS.

Defaults changed: none. Features ABSENT: none. Candidate delivered for review;
no promotion or push performed.
'''
(O/'PLAYTEST.md').write_text(text);(O/'REVIEW.md').write_text('Read [PLAYTEST.md](PLAYTEST.md) first. Native review files are in review/.\n');(O/'OPEN.md').write_text(text[text.index('## Open / OBJECTIONS'):]);(O/'builder/CLEANUP.md').write_text((Path(__file__).resolve().parent/'README.md').read_text());print('Wrote evidence tables and candid review')
