AI r1 integrates Argon's GPL design (shared/argon/20261106-221454-argon-ai-design-r1). No Half-Life SDK code copied. This is a separate RC3-derived trial, not a play-copy change.

Source: src/ai-{sound,squad,director}.zs are Argon's modules adapted for UZDoom script APIs and compile scopes. src/ai-integration.zs connects to the shipped LoopMob/TrialVisitor controllers; src/ai-graph.zs is generated from RC3 metadata by graph.py. Dynamic Vector3 arrays become small NRPoint objects because this ZScript only allows integral/object dynamic array elements. Vector3 output parameters become result fields because they produced internal JIT emission errors. AI diagnostics are PRINT_LOG|PRINT_NONOTIFY.

build.py always reconstructs modified packages from immutable RC3, then staged renames. Mutually dependent actor/AI types compile in the Loop script unit; mobs.pk3's duplicate root is empty but its classes are included unchanged from the latest trial-mobs.zs. Every existing resource/include and model remains. ai-r1.pk3 joins every route. No engine C++ change or rebuild.

Flags default true: nr_ai_director (master; false restores legacy paths), nr_ai_sound, nr_ai_squad, nr_ai_ambush, nr_ai_occluder, nr_ai_visitor, nr_ai_menace. nr_ai_crouch48 false selects accepted 28u; true selects original spec48. Master is trial default1; limits unchanged12GiB.

Original ArmTick, CreatureAttackTick clocks and weapon service rates remain; only barge displacement becomes accepted8.5u/tic in master-on. Combat event hooks are additive. Damage outside active rooms is allowed under master for actual hunters. Under master, Occluder weak point is always rear, including alternative weakpoint cvar; master-off restores original alternative. RC3 valve default0 stays.

compile.py: native fork -norun; successful special exit1337 mod256=57. test.py: private native probe cases; never confuse design Python simulations with in-engine results. tools/arms-r4/plain.py provides ordinary launcher audio proof. All launches honor marker and GPU flock, engines12GiB, analysis8GiB, private capture/audio.
