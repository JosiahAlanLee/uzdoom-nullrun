# Arms r4 fixed rig candidate

These are offline weapon-asset and HUD authoring tools, not an engine change.
They read the demo v1.6 rc2 trial and accepted v3 arms, and write only the Codex
`nullrun-combined-20261104/arms-r4` candidate. Run with the hydrapy Python and
`OPENBLAS_NUM_THREADS=1`. Inputs in other jobs remain read-only.

The rig has two fixed shoulder anchors and immutable upper-arm/forearm lengths.
Only the original v3 hand and forearm skin is retained. There is no upper-arm
mesh, sleeve tube, added elbow ball or per-weapon skin scale. Segment skin has
one bone influence; finger blending cannot stretch an anatomical segment.
The new `AR4_WeaponMotion` driver avoids the earlier engine profile's automatic
per-weapon IK. `AR4_Torso` rocks about the line joining the two shoulders, so
HUD weight does not move either anchor. HUD coordinates: +Y forward, +Z up.

Authoring order:

1. `prepare.py` hardlinks the base trial and extracts read-only input snapshots.
2. `fit.py OUTPUT` solves weapon placement with fixed arm lengths and ready-pose
   elbow targets. A nonzero socket residual is reported; it is never closed by
   resizing an arm. Shotguns stay upright and muzzle-down 15–30 degrees.
3. `author.py OUTPUT [WEAPON]` authors bounded shoulder/elbow/wrist rotations,
   preserving source weapon mechanical actions and finger poses. Free service
   gestures are limited in joint space when their arm cut would enter frame.
4. `repair_mace.py OUTPUT` searches the full shoulder-pole circle for the
   overhand contact frames whose proximal forearm cut otherwise enters view.
   `seat_stock.py OUTPUT` seats each gun rear envelope at the fixed shoulder
   pocket and reports any resulting socket error without moving a hand.
   Then `../weapon-rigid/pack.py OUTPUT WEAPON` packs each combined IQM atomically.
5. `package.py OUTPUT` rebuilds only the weapon overlay from the base, stages
   and renames it, and rebases inherited absolute paths into the candidate.
6. `audit.py OUTPUT`, `report_metrics.py OUTPUT`, `inheritance.py OUTPUT`, `pose_targets.py OUTPUT`
   independently inspect the packed IQMs and inherited payloads.

`capture.py OUTPUT probe|video|audio-stock` uses a private MAP70 lab, private
X server, and private OpenAL wave writer. It is diagnostic evidence, not an
unassisted playthrough. Its map-specific score handler plays the unchanged
current field61 score because MAP70 is outside the shipped score map table.
`plain.py OUTPUT` launches the inherited plain launchers on MAP61, with only
passive SDL input/swap instrumentation and private wave audio; no extra game
package, fixture, clock override or configuration is loaded. GPU locking and the playtest marker
apply to both. `heldpose.py OUTPUT` stages the requested Claude render template
for the Mac; it frames the full asset rather than hiding distant parts.

The candidate is not certified solely by the numeric audit. Inspect the native
ready sheet and clip, and read `MEASUREMENTS.md`, `PLAYTEST.md` and `OPEN.md` in
the output. The brief's ready-elbow rule is measured as +/-15 degrees about one
common value, allowing a 30-degree total span, not a 15-degree pairwise span.
Stock seating, cheek contact, mesh-to-finger contact and the inherited sprite
weapons require separate visual review. No creature, score, damage, ammo,
weapon state/contact clock, engine binary, resource cap or load order changes.
