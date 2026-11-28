# Visible fixed-length weapon rigs

This job retargets the mace-r3b assemblies to the weapons-r2 camera framing.
It changes the held assembly, preserving anatomical bone lengths, shoulder
origins, all animation names/counts/rates, triangles, weights and UVs. Every mesh
piece retains its bone-local shape. The 60u torso sleeves and their below-frame
cuts remain anchored; neither the torso nor shoulders is lowered. Native IK
seats both palms on their sockets after interpolation. The bind pose is solved
as well. Model74's support contact moves0.713601u backward along the existing
10.62u pump; the pump geometry and weapon scale are unchanged.

`reference-fit.json` is the measured release fit against the supplied source
assets. The ergonomic model did not exist in weapons-r2: its reference is the
Model74 framing. Diagnostic color-ID meshes render in a separate fixture,
never in the game package. Measurements use weapon bbox centres and visible
hand pixel centroids, with Euclidean errors measured in full-frame heights.

The output folder is shared/codex/nullrun-combined-20261104/mace-r3c.
Reproduce with the hydrapy Python environment (NumPy, SciPy, Pillow) and g++:

```
python -B tools/weapon-placement/prepare.py
g++ -O2 -std=c++17 -Isrc/common/models tools/weapon-placement/solve.cpp -o OUTPUT/solve
python -B tools/weapon-placement/retarget.py OUTPUT
python -B tools/weapon-rigid/pack.py OUTPUT mace original model74 ergonomic
python -B tools/weapon-placement/package.py OUTPUT
python -B tools/weapon-placement/invariants.py OUTPUT
python -B tools/weapon-rigid/audit.py OUTPUT
g++ -O2 -std=c++17 -Isrc/common/models tools/weapon-rigid/test_packed_rigs.cpp -o OUTPUT/test-packed-rigs
python -B tools/weapon-rigid/test_packed.py OUTPUT
```

The fitters can recalibrate against changed assets; keep the measured reference
fit when reproducing this release. `fit-model74.py` normalizes transformed bone
axes before solving in HUD units and bounds the support contact within the pump.
The fit is then checked against actual rendered pixel masks, not accepted merely
from joint projection. `idpass.py`, `measure-render.py` and `analyze.py` supply
those independent render checks. `placement-report.py` also samples the actual
lit ergonomic skin through that visibility mask, with the lamp off under sector
light192. That specific material test is
not a video/global-luminance or safety run.

Every package is replaced by staged write and rename, recording its old link
count. All base packages, audio bank, binaries and unmodified overlays are
hardlinked from mace-r3b. `nr_weapon_placement=true` is the sole new default;
false retains the r3b models/mount coordinates. Model74 remains the starting
gun, models1/3 and the sprite route remain selectable. Sector/lamp lighting is
retained; there is no emissive/fullbright material on the actual ergonomic gun.
Muzzle/light mounts move with the held assemblies. No attack state or damage
change is made. Engine12GiB and live-host8GiB caps remain explicit and unchanged.

The private capture harness copies from the earlier job, rebases its root, uses
only private Wave File Writer audio and protects GPU/playtest access. Stills are
native1920x1080. The review movie carries the inherited mace-r3b native score,
including native/loop-v3.wav; the brief explicitly permits that score here.
No Blender rendering or bake is needed; all review renders use the PC engine.
