# Water engine round1

Adapted from Argon's GPL3 look development at
shared/argon/20261107-015141-argon-water-r1/water-sketch.fp and its measured
WATER-TARGETS.md. No Argon input is edited. Source engine lineage remains
codex/engine-combined-r1; output is shared/codex/nullrun-combined-20261104/water-r1.

## Reproduce

Use hydrapy Python with OPENBLAS_NUM_THREADS=1. setup.py hardlinks arms-argon-r1,
rebases private launcher paths, installs the generator helper, appends non-solid
3D liquid controls to the three generated maps and records append-only proofs.
package.py emits the water module and NR_SEED postbuild emitter. The trial's own
live supervisor/Pd support is a hardlinked private copy under the output/live;
its paths point to output sessions, never to arms-r5 sessions. No user's audio
configuration or patches are accessed. Native launchers retain12GiB AS; host8GiB.

Run the output/build.sh (release GL+Vulkan-enabled build) then install.py. The
installer stages replacements, patches only the new binary's RPATH to
$ORIGIN/lib, installs resource packages, and checks the exact shader bytes.
The existing stock runtime stays unchanged. package.py adds water-r1.pk3 to both
load lists, keeping all previous items/routes. NR_SEED generates its own sibling
water package with that seed's control tags and room lookup. Never emit volumes
twice into one generated package; rebuild the original map first.

check.py verifies optical reference values, original collision element prefixes,
package/bank hardlinks, INIs and load-order preservation. probe.py stills61
captures native1080p steep/grazing/below pairs; compare.py lays them beside
Argon's renders and applies its percentile measurements. Different room geometry,
lighting and composition make these comparisons descriptive, not calibration.
probe.py bench61 62 63 measures5s per state per room from RenderOverlay MSTimeF
intervals, uncapped at1080p with native GPU rendering and no framebuffer polling.
No sound/live host in FPS checks; ordinary audio smokes are separate.
probe.py route61 62 63 drives normal engine collision with scripted velocity
between room centres and connected door approaches, teleporting only to start.
probe.py hook61 shows an opt-in private moving disturbance actor before/after.
All GPU work holds GPU-HEAVY.lock and yields to PLAYTEST-IN-PROGRESS.

## Limits

OpenGL water optics only. Projected reflected rays are a screen-space
approximation, not the separate offscreen planar mirror requested. Exported
shells contain no water-volume anchor; DECAY.Tide_Line_Z is recorded as the
provisional depth source. Solid routes stay intact; swimming changes movement
physics. No actual basin lowering, new shallow ledges, or mass model is added.
Exposure/reference reflection quality is not matched; particle sizes/density
are shader proxies. Temporal phases and strength ramps are bounded in code;
full empirical/calibrated temporal safety is not certified. No video is retained.

No inherited arms, weapons, score, creatures, shells, screens, menus or audio
routes are removed. The original Argon mace visibility defect remains inherited.

The mod sends accumulated advection displacement (map units) through
nr_water_advection_x/y/z. The renderer never multiplies a changing flow velocity
by absolute time. Legacy gl_water-only callers retain constant-time drift.

Native dimensions are checked twice: Screen.GetWidth/GetHeight at render time,
and PNG dimensions for every still. CLI startup resolution is insufficient:
saved win_w/win_h can override it after startup. Only private diagnostic INIs
replace win_w/h and vid_defwidth/height; shipped display defaults stay unchanged.
Earlier low-resolution outputs are explicitly marked superseded.
