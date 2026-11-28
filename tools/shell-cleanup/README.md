# Room-shell hidden-layer cleanup

This is the reproducible code for `shells-zfight-r1`. It changes static IQM
surface coverage, not the engine. The trial changes **only shells.pk3**.
Artifacts, original audit tools, copied Argon builder and evidence live under:
`/home/echevarian/dev/shared/codex/nullrun-combined-20261104/shells-zfight-r1`.

## Cleanup contract

`cleanup.clean_until_clear(path, template)` reads an IQM, retains the nearest
interior-facing detail and subtracts its projected footprint from hidden backing
triangles. Fully covered faces disappear. Partly hidden faces are triangulated
only over their visible remainder. UV, normal and tangent attributes interpolate
barycentrically on the original face; material and winding are preserved.
Coincident vertices merge only when **all** their attributes match, preserving UV
and hard-normal seams. No geometry is offset. This preserves the fitted room
clearance; moving a detail inward by 1 u could violate the narrow walkable band.

Opaque shell models are double-sided in this fork. Exactly coincident opposite
sheets (all vertices within 0.0001 u of the other face plane) are also
subtracted, prioritizing the stored normal toward the interior.
Distinct front/back surfaces of thin components remain: the reference tool's
0.5-u tolerance reports them too. The exporter reverses triangle indices and the
engine swaps Y/Z, so raw IQM winding is not a reliable interior-side normal.

Run after **all** geometry fitting. `clean_until_clear` repeats after splitting
because new face normals can change the reference detector's rounded plane
bucket. It fails after eight passes rather than silently exporting residuals.
It also checks for exactly coincident opposite-facing pairs after re-triangulation.
It uses float64, matching Claude's unchanged reference detector.

Requirements: Python with NumPy >=1.26 and Shapely >=2.1 (constrained Delaunay).
The job uses hydrapy Python and a local Shapely wheel in artifact `vendor/`;
it does not modify a shared Python environment. Set `NR_SHELL_CLEANUP_VENDOR`
when running this repository copy. Analysis children have 8 GiB RLIMIT_AS.

## Permanent exporter integration

The copied `builder/build_room_shells.py` calls `cleanup_export_iqm` at the end
of `export_iqm_v2`; a separate Python process avoids Blender wheel ABI issues.
`NR_SHELL_CLEANUP_PYTHON` selects that interpreter. `patch_builder.py` installs
this hook and helper files in the artifact copy, never in Claude's source folder.
The Blender `blender_hook_test.py` fixture exercises that real exporter using
fully covered and partially overlapping faces, without rendering or baking.

The inherited runtime fitter projects boundary vertices onto its 3-u inset and
can recreate flat overlaps even after a clean raw export. The artifact
`generator/shell_geometry.py` copy therefore adds a cleanup immediately after
fitting. Forward **both** hooks to Argon. They are outside the one-file trial.
`clean-shell-assets/` is an optional hash-bound fitted export root for future seed
builds: set `NR_SHELL_SOURCE` to it; the trial's inherited cached source remains
byte-identical to comply with the requested scope.

## Verification / reproduction

Pass the artifact directory as `OUT` to these helpers. Preparation and package
scripts are explicit mutations; do not run them over another job's folder.

- `reference_batch.py OUT before|after`: unchanged supplied `python -I
  coplanar.py FILE .5`, all 72 files. Optional filenames rerun and merge a subset.
- `audit_batch.py OUT before|after`: accelerated equivalent for iteration.
- `clean_batch.py OUT`: initial cleanup; `refine.py OUT`: initial residuals;
  `robust_refine.py OUT`: converge both same-facing and physical opposite sheets.
- `final_proof.py OUT`: final package, independent audits, current-score native
  captures, generator integration and report (expects the job baseline/cache).
- `verify_geometry.py OUT before|after`: unchanged Argon pure geometry functions,
  all four rotations. This deliberately returns failure for inherited full-height
  header/doorway intersections; do not substitute it for the runtime door audit.
- `runtime_geometry.py OUT`: inherited fitted-room whole-triangle/SAT test.
- `audio_session.py OUT`: private Wave Writer audio checks through both plain
  launchers with real attack/walk input.
- `postfit_test.py OUT`: real fitted-room integration and 24 hash-bound assets.
- `verify_package.py OUT`: every inherited file and every archive entry;
  only 72 IQM entries may differ; new SHA256SUMS/ledger are outside the trial.
- `run_capture.py OUT`: private capture copies, real walking input; flock and
  playtest protection; current native score and private Wave Writer.
- `masks.py OUT`: separate native ID renders at measured camera poses, private
  MODELDEF skin override placed **before FrameIndex** (definitions snapshot there).
- `analyze_capture.py OUT`: two native consecutive tics with displacement <1 u,
  shell-mask intersection, max RGB-channel difference >25% of full scale.
  No registration or smoothing; normal subpixel parallax is included.

No safety/luminance test is part of this job. Review PNGs and MP4s are native
engine frames. Diagnostics clear NPCs only in private fixtures, not in the trial.
