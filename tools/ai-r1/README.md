AI r1 integrates Argon's GPL design (shared/argon/20261106-221454-argon-ai-design-r1). No Half-Life SDK code copied. This is a separate RC3-derived trial, not a play-copy change.

Source: src/ai-{sound,squad,director}.zs are Argon's modules adapted for UZDoom script APIs and compile scopes. src/ai-integration.zs connects to the shipped LoopMob/TrialVisitor controllers; src/ai-graph.zs is generated from RC3 metadata by graph.py. Dynamic Vector3 arrays become small NRPoint objects because this ZScript only allows integral/object dynamic array elements. Vector3 output parameters become result fields because they produced internal JIT emission errors. AI diagnostics are PRINT_LOG|PRINT_NONOTIFY.

build.py always reconstructs modified packages from immutable RC3, then staged renames. Mutually dependent actor/AI types compile in the Loop script unit; mobs.pk3's duplicate root is empty but its classes are included unchanged from the latest trial-mobs.zs. Every existing resource/include and model remains. ai-r1.pk3 joins every route. No engine C++ change or rebuild.

Flags default true: nr_ai_director (master; false restores legacy paths), nr_ai_sound, nr_ai_squad, nr_ai_ambush, nr_ai_occluder, nr_ai_visitor, nr_ai_menace. nr_ai_crouch48 false selects accepted 28u; true selects original spec48. Master is trial default1; limits unchanged12GiB.

Original ArmTick, CreatureAttackTick clocks and weapon service rates remain; only barge displacement becomes accepted8.5u/tic in master-on. Combat event hooks are additive. Damage outside active rooms is allowed under master for actual hunters. Under master, Occluder weak point is always rear, including alternative weakpoint cvar; master-off restores original alternative. RC3 valve default0 stays.

compile.py: native fork -norun; successful special exit1337 mod256=57. test.py: private native probe cases; never confuse design Python simulations with in-engine results. tools/arms-r4/plain.py provides ordinary launcher audio proof. All launches honor marker and GPU flock, engines12GiB, analysis8GiB, private capture/audio.

Resumed verification: accept.zs implements the eight BOT-TESTS cases, including
both physical reserve-slot arrivals, every-tic token caps, actual damage cover
repetitions, line-traced headshots, physical leash return and21,000-tic hunter
trace. Bot clock is accelerated; FPS/video/audio use normal wall time.
controls.py save/map48/doors checks serialization, flags, fallback graph and a
real moving MAP46 door. capture.py writes the90s native review; fps.py and
fps_report.py measure native swap timing in three1080p rooms. plain_audio.py
wraps ordinary fork/stock launchers with wave output and playtest protection;
NR_SEED=7 also records the generated graph and preserves its separate evidence.
live_proof.py checks the actual private Rack/Pd route and menace transport.
resume_checks.py serializes the main sequence; a failed assertion stops it.
report.py reads only BOT-RUN.json (latest explicit final run); finish.py requires
completed evidence, preserved timing tables and final-package hash equality.
finalize.py is the historical interrupted-run report; do not use it to finalize
a resumed successful run. repair_config.py is a one-time historical repair,
not part of normal build/verification.

Final follow-up evidence lives in shared/codex/nullrun-combined-20261104/ai-r1/:
BOT-RESULTS.json (8/8), ACCEPTANCE-DETAIL.json, FPS-RESULTS.json,
CONTROL-{save,map48,doors}.json, SEED-GRAPH-PROOF.json, PLAIN-AUDIO.json,
LIVE-AI-PROOF.json and the music-checked90s video under review/.
The image bridge throttles pictures to~60Hz; swap_counter.cpp chains its
SDL_GL_SwapWindow hook to count every real swap instead. fps_report.py joins
those monotonic timestamps to native room/tic samples, including readback cost.
The observed serialized observer emitted no WorldLoaded callback on load;
save_report.py checks the native save archive, actual clock rewind and restored
AI memory/identity/LKP hash instead. Server cvar tests wait for propagation
between toggles. review.zs uses nextPhase to avoid ZScript's case-insensitive
phase/Phase shadowing, and the final capture asserts actual wall-backing motion.
Final timing preservation and archive hashes must match the final bot run.
