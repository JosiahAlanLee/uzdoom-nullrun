# Mace r3: batter cycle and body-anchored sleeves

Run from this branch, with Python numpy/scipy in the hydrapy environment:

```
OPENBLAS_NUM_THREADS=1 python -B tools/mace-r3/author.py OUTPUT
OPENBLAS_NUM_THREADS=1 python -B tools/mace-r3/pack_models.py OUTPUT
OPENBLAS_NUM_THREADS=1 python -B tools/mace-r3/audit.py OUTPUT
python -B tools/mace-r3/package.py OUTPUT
```

OUTPUT is `shared/codex/nullrun-combined-20261104/mace-r3`, with a hardlinked copy of `demo-v1-5/trial` and the read-only weapons-r2 combined meshes/GRIP-DERIVATION.json beside it. No runtime binary changes. All replacements are staged and renamed; packages in the source trial remain untouched.

The original frames, weapons, grips, scale (mace factor 1.966573949), materials, sound and alternate push/grab remain. Three 35 Hz clips add a right-shoulder-to-left-hip overhand and alternating level swings. State phases are 11/4/2/10/16 tics; contact begins at frame 15. A new press during recovery interrupts it into the opposite level swing with a two-tic visual blend. The head accelerates late relative to hand translation; recovery follows a lower path than load. Camera recoil at contact settles independently of the MAP46 director, so generated rooms settle too.

The v3 asset has forearms but no body connection. New 16-sided sleeves use the existing hands material charts. Upper ends follow existing forearms, and lower ends use independent fixed HUD body anchors, 20 u below the accepted shoulder origins. Shoulder origins and ready elbow/grip transforms remain unchanged. This avoids moving the cut into view when Transit dynamically rotates VM_root. The decoded IQM root-ring audit covers every action frame at both 16:9 resolutions. A continuous 15-degree rotation-ball and +/-2 u per-axis translation envelope makes the pixel bound conservative for bob/sway, rather than checking only a few sampled poses. Tuck/lower VM_root motion cannot move the independent lower sleeve roots.

Comparison flags default true: `nr_mace_batter` (false restores LegacyFire) and `nr_arms_anchored` (false degenerates the added sleeve surfaces, restoring original arm geometry). The sprite comparison remains inherited. No safety/luminance checks belong to this job.

Native animation-clock alignment uses primary `SAF_INSTANT/startFrame=1`, and repeat `startFrame=3` with a two-tic blend, compensating the engine’s timer/blend lead. The two contact keys15/16 have identical extension. The inherited HEAVY_LATCH shove is also played on alternate magnetic push, without changing its immediate response, cooldown, grab branch or emergency behaviour. A pose-only timer returns it to HOLD and is cancelled by other actions. New swing elbows obey the original55degree wrist cone and12.96u forearm length.

Final captures use a private passive observer every tic and a realtime-paced35Hz bridge acknowledgement; PNGs are deferred until shutdown. This is outside the shipped trial. Earlier development captures are retained separately and are not final evidence. The shipped launchers and INIs are unchanged except absolute path rebasing.
