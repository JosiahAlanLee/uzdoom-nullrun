# Argon arms R2 integration / native capture

Integrate.py hardlinks arms-r5/trial and installs six supplied members from
shared/argon/20261107-025456-argon-arms-repair-r2 exactly, staged then renamed.
Only four IQMs and weapon.zs differ; MODELDEF already matches. No authored
geometry, fitting, posing, transform or animation/state repair is performed.
Private live support is hardlinked under the new output and paths rebased, so
sessions never write back to arms-r5. Binaries, overlays, INIs, load lists,
cvars, sprite fallback, hook, fixed-arms0 and Transit1/2/3 routes are retained.

Use hydrapy Python with OPENBLAS_NUM_THREADS=1, from repository root:
- integrate.py; verify.py (exact bytes and inheritance)
- capture.py stills (native1080, inherited display except required resolution)
- measure.py (same-tic HUD-hidden minus empty background masks)
- capture.py video; export.py (20s current score, official music check)
- ../arms-r4/plain.py OUTPUT fork stock (ordinary launcher audio checks)

Private fixture sets the MAP61 camera/player location, grants/selects weapons
and removes enemies only in review sessions. It does not change trial assets.
Pause freezes each default/no-HUD/background triple at one game tic. The no-HUD
setting hides2D only, while the third frame also hides player sprites/models.
FPS20 capture has no game clock override. Actual PNG dimensions are asserted.
Silhouette RGB differences>12/255 and64px components conservatively estimate
coverage; they differ from Argon's semantic Z-buffer raster masks. Barrel-axis
extrapolation is a screen-silhouette proxy, not a ballistic/muzzle ray query.
Stock/cut-ring visibility is visually assessed on the native frames.

Model74/ergonomic FIRE clips include a pump segment. Original has no PUMP
animation/stroke: its third labelled image is a post-shot timing sample. Mace
sample names describe timed samples, not certified exact contact instants.
No new Blender render, skeleton authoring or engine build. GPU flock/playtest
protection, private wave audio and12GiB engine/8GiB analysis caps are retained.
No safety/luminance analysis. See output PLAYTEST.md for actual outcomes.
