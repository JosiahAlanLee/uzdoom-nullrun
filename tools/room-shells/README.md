# Fitted, baked generated-room shells

Current candidate: `shared/codex/nullrun-combined-20261104/shells-r3/trial`, based
on shells-r2-1, retaining the 12 GiB engine limit and 8 GiB live-host limit.
Promotion is Josiah's decision. Historical r1/r2 evidence remains in its own
folders; consult this candidate's report for current results.

The twelve supported chunk-library IDs are in `room_shells.IDS`. Curated target
coverage is 14/18, 14/22 and 13/19 rooms on seeds 1/3/12. Unsupported kinds stay
unplaced with a reason. Template dimensions and sockets are never resized.
StaticArchitecture, sector collision/navigation, doors, acoustics and the live
Chladni contract remain inherited. MODELDEF offsets keep each mesh's original
local frame while placing its actor in a visible room subsector. RenderRadius
encloses the full fitted mesh.

## Source repair and verification

Copy the read-only Claude-built round-4 source into an owned job folder.
`make_repair_regions.py` constructs the 3-u inset footprint and solid-obstacle
exclusions, plus a lower wall band no deeper than 7.5 u (0.234375 m). A new live
Geometry Nodes stage (`repair_blender.py`) projects evaluated positions into
these regions and clamps floor/ceiling clearance to 3 u. Full-face envelopes
remove geometry that could cross full doorway prisms. The six original node
groups remain live, including pipe Seed mutation. No 0.30-m proud-item
exceptions are needed.

`verify_blender_geometry.py` invokes the supplied verifier's unchanged TEST1
and all per-room geometry assertions and negative controls, using its original
predicates and exact doorway triangle clipper. It deliberately does not invoke
anchor safety/luminance/image sections. Reports retain the supplied verifier
SHA and per-room results for all four rotations. Do not call a geometry-only
pass a full verifier pass.

`source-r4/repaired.blend` and the candidate's bake job folders contain the
complete reproduction inputs. Local Blender bakes are uncapped per Josiah's
render rule, after Mac gate refusals, under GPU-HEAVY.lock with playtest yields.
The first-party fitting/audit Python remains capped at 8 GiB.

## Atlas and engine material binding

Cycles bakes each repaired room variant to a nonoverlapping 2048 atlas, retaining
all original per-family material graphs, room attributes, procedural stains,
source UV scale and normal-map tangent basis as inputs. Albedo is a color-only
bake; normals, roughness, AO and metallic are separate outputs. Specular derives
from roughness and metallic. All nine families occupy charts of the room atlas,
rather than allocating nine full atlases per room. A new BakeUV drives the IQM;
original UVMap remains the shader input during baking.

The emitted GLDEFS binds the actual IQM atlas material path, with normal,
specular and PBR layers. The supplied GLDEFS entries pointing at nonexistent
per-family albedo files are not used. Static source display faces are omitted
because inherited live Chladni actors own the same displays. Both placeholder
states and stock ANIMDEFS loops are retained.

## Exact fit and build-time placement

`shell_geometry.py` clips complete triangle polygons against room and walk-height
prisms, retaining interpolated UVs/normals. Door intersections additionally use
the 13-axis triangle/box separating-axis test. A regression triangle intersects
a box even though its vertices, edge midpoints and centroid all miss it. Concave
dogleg origin controls reject old local (64,-96) and accept (64,-32).

Every asset requires `exports/<id>_fit.json`: successful exact audit, source SHA,
algorithm SHA and fitted IQM SHA. Placement verifies the fitted SHA, exact room
footprint/headroom and explicit origin containment in both local and actual
world polygons, plus actual obstacle/portal checks. Template Z is normalized
relative to its floor; anchor Z is converted from template absolute coordinates.
Coordinate tolerance is 0.0001 u; triangle area tolerance is 0.001 u². The audit
is local-frame exact; right-angle rotation and translation preserve it for each
reported placement. Actual stair bands and sector solids participate.

Copy room_shells.py, room_screens.py and shell_geometry.py beside the private
trial's build_depths.py. The existing demo-v1.4-generator.patch integrates
prepare/emit. NR_SHELL_SOURCE defaults to `<trial>/shell-assets`. Export assets
and textures are read-only during seed generation. NumPy/Pillow use the existing
hydrapy Python; Shapely 2.1.2 is vendored for Python 3.11 with its licence.

All output packages use staged writes plus rename after inspecting existing
link counts. Base packages and bank are hardlinks. Preserve all launchers and
load order; shell/generated/late Chladni driver replacement remains by basename
for NR_SEED and live launches. Editor IDs 31200..31224 skip legacy screen ID
31220; Chladni room IDs retain their existing 31300+ mapping.

`nr_room_shells` defaults true; false at map load removes new architecture,
screens and anchor light TIDs only. `nr_chladni` and its musical drive are
unchanged. See room_screens.py and the candidate's CHLADNI-SCREENS.md for the
shared GL/Vulkan shader and stock loop contract.

The expanded room set also exposed an existing Chladni mode search bug: cycling
only n could exhaust one m's five partners while valid pairs remained. The
allocator searches all fifteen unordered families first. Seed 0 has sixteen
supported rooms, so it then uses the remaining legal ordered pairs, up to a
finite thirty-mode guard; m and n remain integers 2..7. Reversing a pair shifts
the travelling-ripple phase within the same nodal family. `chladni-baseline-profiles.json`, extracted unchanged from the
r2 shells package, reserves inherited room figures before new rooms are
assigned. This preserves all earlier m/n figures while adding new screens.

Albedo emits the complete unlit Principled Base Color graph during baking.
Diffuse-color contribution is not a valid metal albedo: a fully metallic known
color bakes black through that pass. A retained 16×16 CPU negative control
proves the distinction. Roughness/metallic, normals and AO keep their dedicated
passes; specular is derived afterwards. This avoids darkening metals twice.
