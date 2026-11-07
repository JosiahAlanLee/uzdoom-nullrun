Vore Spindle gameplay integration

Source: Codex's accepted r2 rig, vore-spindle-rig-20261104/trial-r2/vore-spindle-r2.pk3.
Meshes, bind weights, animations, materials and source textures are unmodified.
The separate viewer controller, its map overrides and scaffold stands are not loaded.
The 0.32 uniform world-model scale makes the 146.855u model 46.994u tall;
actor collision is radius32 / height48, versus the player's native60u actor (56u canonical height reference).
There is a canon discrepancy: the accepted rig has four support legs, not three.
No leg was removed during integration. The clay sheet is rendered from its r2 blend.

vore.zs is a separate Actor adapter (not a replacement for LoopMob). It registers
an NRSensorMemory with the existing AI director, using territorial/Occluder hearing
and sight thresholds and the existing menace/breather admission. It never pursues
or changes its station. It turns to heard last-known positions; release requires
current sight, a64..448u target, and the full50-tic visible launch animation tell.
The unmodified launch clip discharges on its local frame50, then recovers through
112; cooldown105tics follows. Other mobs' state tables are byte-identical.

Spore:2.4u/tic,105tics/252u maximum horizontal travel (at most263u in3D),24 fixed direct damage. For the first53tics
it turns at most1degree/tic within±25degrees of the committed launch direction.
Vertical correction is capped0.7u/tic. It cannot steer without current sight;
normal missile/world collision stops it. No splash, teleport or pathfinding.
Launch sound attenuates over160..1200u; AI acoustic event radius900u, beyond range.
Tell reuses the inherited coil cue; launch reuses the inherited plate cue.

Placement is deterministic from actual generated metadata. Prioritize sump, then
weir/lightwell; two stations maximum per generated map, two dry banks on MAP46.
Keep64u from the rectangular room walls, outside the central walking line. Native
CheckPosition rejects blocked stations. No floors, navigation, routes or existing
spawns are changed. NR_SEED rebuilds the overlay through levelgen/vore/build.py.
Cvars: nr_vore_spindle=1; nr_vore_spindle_count=2 (0..2 effective, initial placement).
Turning the enable off also hides/disables live residents. Counts apply on map load.

prepare.py hardlinks the requested base, stages text rebases and never modifies a
shared inode. integrate.py appends package routes, adds the generator hook, and
carries the completed environment engine binary/resources. It does not introduce
unrequested environment packages into this base. Package replacement is staged
and renamed; the source link count is logged before every replacement.

Native tests use private configs,12GiB engine caps, GPU flock and the playtest
watchdog. tests.py captures default model idle/tell/launch and checks real missile
collision in a dedicated L-shaped UDMF fixture. perf.py counts every native GL
swap at1080p; plain audio checks use private Wave File Writer, normal SDL input,
no gameplay helper or custom config overlay. Numeric work stays under8GiB soft /
12GiB hard. No external posts or personal play/config writes.
