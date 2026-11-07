# Argon arms r1 integration and native capture

No authoring, posing, fitting, texture, model transform, animation or state-table
changes are made here. The six supplied archive members are installed exactly;
MODELDEF happens to match the inherited member. New trial starts from arms-r5.
Base packages/bank/runtimes are hardlinks; replacements stage then rename.

Run with hydrapy Python and OPENBLAS_NUM_THREADS=1:

1. integrate.py — clone/rebase private launcher paths and install exact sources.
2. verify.py — check source bytes, package scope, INIs, launch/load lists, hardlinks.
3. capture.py stills — inherited display settings at1920x1080; fixed MAP61 camera,
   inventory grant/selection and no enemies only in a private fixture. Explicit
   pause binding holds each native rendered pose for default/no-HUD/empty pairs.
   hud_toggled hides2D drawing; it does not disable weapon rendering. Empty
   background additionally disables r_drawplayersprites. No game clock override.
4. measure.py — image differences on identical-tic pairs. Upper barrel centreline
   extrapolation is a silhouette proxy, not an engine ballistic/aim-ray query.
5. capture.py video; export.py —20s current score with official music gate.
6. ../arms-r4/plain.py OUTPUT — fork/stock ordinary input/audio/exit smoke.

The original Transit has no pump geometry/stroke; its mid-pump-labelled image
is a post-shot timing sample, not proof of a pump action. The second mace sample
is later in the swing, not a certified contact instant. Failure frames with an
empty weapon silhouette are reported as zero coverage, never discarded.

A successful capture is not approval of the weapon hold. Final review notes
identify hidden gun hands and disappearance in the two mace swing samples.
No repair was attempted. There is no new engine build. All captures use private
wave audio, blocked physical endpoints, the shared GPU flock and playtest marker;
engine AS remains12GiB, analysis8GiB soft/12GiB hard. No safety/luminance analysis.
