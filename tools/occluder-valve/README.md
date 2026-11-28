RC3 cosmetic Occluder valve toggle

Run prepare.py once to hardlink RC2, rebase private launcher/support paths, and replace interstitials.pk3 by staged rename. Only loop.zs and CVARINFO change. nr_occluder_valve is server bool default false. UpdateValve destroys any previous cosmetic actor when disabled and gates creation, while the existing servo edge/tell and WeakWasOpen update remain outside the gate. DamageMobj/PictureHit, WeakUntil, head bait and rear geometry are byte unchanged. Model assets remain available at 1. No engine rebuild needed.

verify.py uses an isolated native MAP61 fixed-camera probe, rear blunt hit and off/on idle/attack captures. Its forced vulnerable window is diagnostic, not a shipped gameplay change. Standalone audio: tools/arms-r4/plain.py OUTPUT fork stock. These launch no engine during PLAYTEST-IN-PROGRESS and flock GPU-HEAVY.lock. All engines use 12 GiB AS.
