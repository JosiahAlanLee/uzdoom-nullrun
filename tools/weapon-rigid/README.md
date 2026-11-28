# Fixed-length player and creature rigs

The supplied r3 HUD arms stretched shoulder-to-elbow offsets and compressed the
entire chain near walls. The native IQM constraint runs after clip interpolation
and bone overrides, only on rigs carrying `NR_WeaponMotion` and both complete
`NR_GripCentre/Axis/Free` tag sets. Untagged models retain their original path.
It aligns each palm with its actual moving socket and solves the two-link arm by
rotating shoulder, elbow and wrist. It never scales or translates an anatomical
child. The left service hand can be released by the Free tag. Common reach
correction moves the weapon driver, preserving mesh proportions.

The authoring pipeline builds one canonical hand skeleton, rigid upper sleeves,
spherical joint cuffs and off-screen body connections. Anatomy uses fixed local
translations and unit scale; mesh pieces retain their original bone-local shape.
The ergonomic importer fixes inward source face winding and assigns whole pump
components to the pump bone. `regrip.py` fits projected triangles against the
shaft cylinder using finger-joint rotations; it must run once after `author.py`.
Creature repairs constrain blends to adjacent bones inside short joint zones and
move Occluder body bob to the root, preserving each pose's original ground bound.

Reproduction uses the supplied r3 job's JSON inputs, v3 grip derivation and the
read-only ergonomic GLB copied into OUTPUT/inputs. Run with NumPy/SciPy/Pillow:

```
python inventory.py OUTPUT
python author.py OUTPUT
python regrip.py OUTPUT
python creatures.py OUTPUT
python pack.py OUTPUT mace original model74 ergonomic armature visitor occluder
python audit.py OUTPUT
g++ -O2 -std=c++17 -Isrc/common/models tools/weapon-rigid/test_rigid_ik.cpp -o OUTPUT/test-rigid-ik
g++ -O2 -std=c++17 -Isrc/common/models tools/weapon-rigid/test_packed_rigs.cpp -o OUTPUT/test-packed-rigs
OUTPUT/test-rigid-ik
python test_packed.py OUTPUT
python package.py OUTPUT
```

`package.py` stages replacements, records link counts and retains the old models.
It expects fork and stock builds in OUTPUT/build and OUTPUT/stock-build. Stock is
the local 5.0.3 import with only this IQM constraint backported. Game default
`nr_transit_model=2`; 1 retains the original, 3 selects the ergonomic remodel.
`nr_rigid_skeletons=true` selects fixed player rigs; false is an explicit r3 player
comparison. Creature repairs always apply. No resource limits change: engine
12 GiB, live host 8 GiB, analysis 8 GiB. GPU checks use the shared lock and yield
to the playtest marker. The job folder contains the native capture harness.
