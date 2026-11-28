# `PARAMS.md` — Null Run Raag Miyan ki Todi Score (`20261126-todi-pd-score-r1`)

Parameter, control-bus, tuning, and engine-integration reference for the six-patch Pure Data 0.57 / Heavy (`hvcc 0.17.3`) generative score in **Raag Miyan ki Todi** ([Rāga Junglism — Raag Todi](https://ragajunglism.org/ragas/todi/), Hindustani counterpart to Carnatic Melakarta #45 [Shubhapantuvarali](https://en.wikipedia.org/wiki/Shubhapantuvarali)).

All objects comply with the [Heavy Compiler Collection Supported Objects](https://wasted-audio.github.io/hvcc/reference/objects/supported/) and [Heavy Patching Guide](https://wasted-audio.github.io/hvcc/getting-started/patching/) specifications (`0` occurrences of `expr~`, `vcf~`, `delread4~`, `vline~`, `clone`, tables/arrays, `makefilename`, `noise~`, or `random`).

## 1. Just Intonation Tuning (`Sa = C2 = 65.4064 Hz`)

Derived from five-limit and Pythagorean *ati-komal* Todi ratios ([SwarGanga — Swar & Natural Ratios](https://www.swarganga.org/articles/swar), [Rāga Junglism — Raag Todi](https://ragajunglism.org/ragas/todi/)):

| Swara | Ratio | Decimal | Cents | Base Hz (`Oct 0`) | Melodic & Structural Role |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Sa (`S`)** | `1/1` | `1.000000` | `0.0` | `65.4064` | Kharaj drone bedrock and mono sub-kick anchor |
| **ati-komal Re (`r`)** | `256/243` | `1.053498` | `90.2` | `68.9055` | Low *Todi-ang* limma; pulls downward into `Sa` in `r–g–r–S` |
| **ati-komal Ga (`g`)** | `32/27` | `1.185185` | `294.1` | `77.5187` | **Samvadi**; isolated swara with slow downward *andolan* (`154.15 Hz ± Δ`) |
| **tivra Ma (`M#`)** | `45/32` | `1.406250` | `590.2` | `91.9777` | Sharp-fourth tritone pillar; replaces `Pa1` in `nr_drone` during Mov IV (*Gujiri* breakdown) |
| **Pa (`P`)** | `3/2` | `1.500000` | `702.0` | `98.1096` | Pure fifth tambura string; **omitted in ascending `nr_meend` phrases**, revealed in oblique *avroh* |
| **ati-komal Dha (`d`)** | `128/81` | `1.580247` | `792.2` | `103.3582` | **Vadi**; exact `3:2` fifth above `r` and `4:3` fourth above `g`, with wide *andolan* |
| **shuddha Ni (`N`)** | `15/8` | `1.875000` | `1088.3` | `122.6370` | Upper leading razor (`4:3` above `M#`), bridging the 296-cent leap above `d` into `Sa'` |

## 2. Exported Heavy Inputs (`@hv_param` in `nr_score.pd`)

Declared as `[r <name> @hv_param <min> <max> <default>]` in `nr_score.pd` for export via the [Heavy C API](https://wasted-audio.github.io/hvcc/reference/c/) (`HV_NR_SCORE_PARAM_IN_*`). The signature matches the existing five-parameter `NRHeavy.SetInputs(section, intensity, menace, room, seed)` host interface with zero C++ changes required for drop-in replacement.

| Receive | `@hv_param` Range | Default | Master (`nr_score`) | `nr_drone` | `nr_kick` | `nr_chords` | `nr_meend` | `nr_perc` |
| :--- | :---: | :---: | :--- | :--- | :--- | :--- | :--- | :--- |
| `nr_section` | `0 .. 299` | `0` | `0..6.999` scrubs proportionally across Movements I–VII; `>= 7` targets bar `floor(nr_section)` directly. Jumps only when `\|target_bar - running_bar\| >= 1.5` bars, preserving `nr_step16` phase | Switches String 1 from `Pa1` (`98.11 Hz`) to `tivra Ma1` (`91.98 Hz`) in Mov IV (`3`, *Gujiri* breakdown); lifts level in Alap & Breakdowns | Silent in Mov I (except rare menace pulse); half-time in Mov II; 4/4 + syncopation in Mov III/V/VII; sparse heartbeat in Mov IV/VI | Sparse even-bar dub stabs in Mov I; 2-hit Jor pattern in Mov II; 3-hit dub groove in Mov III/V/VII; suppresses `Pa` voicings (`v2`, `v4`) in Mov IV | Long contemplative *meend* in Mov I/IV/VI; syncopated 8ths in Mov II; 16th acid-sarangi gat in Mov III/VII; **fast 16th `Sa4`/`Sa5` chikari** on off-steps in Mov V (*Jhala*); skips `Pa` in Mov IV | Mutes valves/hats in Mov I (hydrophone only); mutes hats in Mov IV; full Khanda Chapu 16th alloy drive in Mov V |
| `nr_intensity` | `0 .. 1` | `0.55` | Broadcasts clamped `nr_int` | Adds `+0.18` jawari bridge drive (`*~`) | Scales kick velocity (`0.72..1.0`), dotted-16th cistern rumble (`0.16..0.38`), and fires **double-kick** on step `14` above `0.72` | Scales stab velocity (`0.52..0.86`), adds 3rd off-beat stab on step `14` above `0.45`, and opens dual `[bp~]` formants (`+380 / +620 Hz`) | Scales acid-sarangi velocity, adds 16th pickup on step `15` above `0.60`, and sweeps acid `[bp~]` cutoff (`+780 Hz`) | Switches FM valve pattern from **Euclidean `E(5,16)` to `E(9,16)`** above `0.65`; enables Khanda Chapu (`mod 5`) alloy hat subdivisions above `0.50` |
| `nr_menace` | `0 .. 1` | `0.25` | Broadcasts clamped `nr_men` | Widens *ati-komal* `Ga3` and `Dha3` *andolan* (`±1.15 Hz` to `±4.25 Hz`) and drives jawari wavefolder (`0.52..1.24`) | Increases post-VCA saturation (`1.45..2.40`), enables seeded **ghost kicks** above `0.55`, and enables bar-0 sub-throb in Alap above `0.65` | Drives odd-symmetric wavefolder (`0.55..1.40`) ahead of the dual formant filters | Widens 5.4 Hz sarangi bow shimmer (`0.35..2.00 Hz`) and increases acid wavefolder drive (`1.15..2.80`) | Increases deterministic cistern hydrophone click density (`3/29` up to `12/29` steps) and click gain (`0.28..0.63`) |
| `nr_room` | `0 .. 5` | `0` | Quantizes & deduplicates integer `nr_rm` (`0..5`) | Shifts jawari `[lop~]` cutoff from `380 Hz` (Room 0) to `930 Hz` (Room 5) | Unchanged (sub-kick stays phase-locked mono `< 210 Hz`) | Shifts `[bp~]` formants (`+135 / +210 Hz` per room) and damps 3-tap dub delay `[lop~]` from `2350 Hz` (wet cistern, Room 0) down to `1300 Hz` (ward, Room 5) | Shifts acid formant `[bp~]` (`+120 Hz` per room) | Shifts hydrophone resonant frequency downward (`-60 Hz` per room) across wet-to-dry room families |
| `nr_seed` | `0 .. 65535` | `101` | Quantizes & deduplicates integer `nr_sd` | Deterministic (phase-locked to run start) | Rotates ghost-kick step (`((seed % 5) * 2 + 3) % 16`) | Rotates 6-voicing Todi polychord sequence (`(bar/2 + step/5 + seed) % 6`) | Offsets 19-step Todi phrase cursor (`(bar*5 + step + seed) % 19`) | Offsets Euclidean step rotation (`(step + seed) % 16`), Misra Chapu (`(gstep + seed) % 7`), Khanda Chapu (`(gstep + seed) % 5`), and hydrophone hash (`mod 29`) |

## 3. Internal Control Buses & Seven-Movement Form

| Bus Name | Range | Meaning |
| :--- | :---: | :--- |
| `nr_gstep` | `0 .. 4799` | Master 16th-note step counter across the 300-bar (`600.0 s` @ 120 BPM) cycle |
| `nr_bar` / `nr_eb` | `0 .. 299` | Running bar index (`div 16` of `nr_gstep`) |
| `nr_mov` | `0 .. 6` | Active movement: `0` **I ALAP** (`0..41`), `1` **II JOR** (`42..83`), `2` **III GAT 1** (`84..125`), `3` **IV BREAKDOWN 1 — GUJIRI** (`126..161`), `4` **V JHALA** (`162..221`), `5` **VI BREAKDOWN 2** (`222..251`), `6` **VII SAM** (`252..299`) |
| `nr_step16` | `0 .. 15` | Sixteenth-note step inside the bar (emitted *after* `nr_gstep`, `nr_bar`, and `nr_mov` via right-to-left `[t]`) |

## 4. Optional 6th Input (`nr_raag`) — Exact C++ & ZScript Lines (If Hosting Multi-Raag Switching)

The delivered six patches require **zero** C++ or ZScript signature edits when compiled as the primary score (`nr_section`, `nr_intensity`, `nr_menace`, `nr_room`, `nr_seed`). If you choose to merge Raag Bhairav (`0`) and Raag Miyan ki Todi (`1`) inside a single compiled Heavy context controlled at runtime via `[r nr_raag @hv_param 0 1 1]`, these are the exact lines required across engine C++ and ZScript:

1. **`nr_score.pd` (Master Patch)**:
   - `#X obj 460 230 r nr_raag @hv_param 0 1 1;` -> `[clip 0 1]` -> `[i]` -> `[change]` -> `[s nr_raag]`
2. **`src/nr_heavy.h`**:
   - Add `std::atomic<int> raag{1};` to the atomic input snapshot struct.
   - Update host declaration: `void NRHeavy_SetInputs(float section, float intensity, float menace, int room, int seed, int raag);`
3. **`src/nr_heavy.cpp`**:
   - In `NRHeavy_SetInputs(...)`: `g_inputs.raag.store(raag, std::memory_order_relaxed);`
   - In the OpenAL stream callback before `hv_processInlineInterleaved(...)`:
     `const int raag = g_inputs.raag.load(std::memory_order_relaxed);`
     `if (raag != g_prev_raag) { hv_sendFloatToReceiver(g_hvContext, HV_NR_SCORE_PARAM_IN_NR_RAAG, (float)raag); g_prev_raag = raag; }`
   - Expose native ZScript binding `DEFINE_ACTION_FUNCTION_NATIVE(DObject, NRHeavy_SetInputs, NRHeavy_SetInputs)` with the 6th integer argument (defaulting to `1` if `nr_score_raag` CVar is `1`).
   - Add `CUSTOM_CVAR(Int, nr_score_raag, 1, CVAR_ARCHIVE | CVAR_GLOBALCONFIG)` (`0` = Bhairav, `1` = Miyan ki Todi, `2` = Seed-parity per run).
4. **`heavy-score.pk3` (`ZSCRIPT` / `driver.zs`)**:
   - Declare native signature: `native static void SetInputs(double section, double intensity, double menace, int room, int seed, int raag = 1);`
   - Resolve per-run or per-stratum Raag in `WorldTick()`:
     `int cvarRaag = CVar.GetCVar('nr_score_raag').GetInt();`
     `int activeRaag = (cvarRaag == 2) ? (runSeed & 1) : cvarRaag;`
     `NRHeavy.SetInputs(sec, intensity, menace, roomFamily, runSeed, activeRaag);`

## 5. Selecting the Score In-Game & Fixing the P42 78-Room Maze Driver Gap

Because `uzdoom-nullrun-claude` links a single compiled Heavy patch (`nr_score`), there are three clean ways to select **Raag Miyan ki Todi** in-game — and any of them should be paired with fixing the P42 `MAP61` 78-room maze stagnation (`section=1, room=0`):

1. **Mode A — Drop-In Replacement (Zero C++ Changes)**:
   - Copy the six `.pd` files into `tools/heavy-score-r1/` / `score-source/` and rebuild. All five `@hv_param` hashes (`HV_NR_SCORE_PARAM_IN_NR_*`) remain identical.
2. **Mode B — Extended Bar-Bank Addressing Inside One Patch (`nr_section >= 7`, Zero C++ Changes)**:
   - Because `nr_section >= 7` addresses bars directly (`NRHeavy.SetInputs` already passes `float section`), a dual-Raag `nr_score.pd` can place **Raag Bhairav** on bars `0..299` and **Raag Miyan ki Todi** on bars `300..599` (`@hv_param 0 599 0`). `NRHeavyDriver` selects Bhairav vs. Todi purely in ZScript (`barOffset = useTodi ? 300.0 : 0.0`) triggered by deeper stratum descent, safe-room audit state, or `(runSeed % 2)` — requiring **zero C++ engine modifications**.
3. **Mode C — Dedicated `nr_raag` Parameter (Section 4 Above)**:
   - Best if you want instant modal morphing inside the *same* bar/movement (for instance, flipping Bhairav's `shuddha Ga/Ma` to Todi's `ati-komal Ga / tivra Ma` the moment *The Provisioner* unfolds or a lockdown triggers).
4. **Fixing `NRHeavyDriver` for the 78-Room `MAP61` Maze (No DSP Change Needed)**:
   - **Room Family (`nr_room = 0..5`)**: Have `tools/levelgen/` emit a lightweight per-run lump (or static ZScript array generated alongside the maze pack) mapping `sector.Index()` -> acoustic family derived from `chunk_library.json` material/template archetype (`0` Concrete Intake/Corridor, `1` Porcelain Sump/Weir, `2` Cast-Iron Pump/Valve Hall, `3` Flooded Tidal Hub/Lightwell, `4` Dry Limestone Spiral Stair, `5` Optional Ward/Mycelium).
   - **Form Section (`nr_section = 0..6`)**: Replace the legacy `MAP61/62/63` level check with a monotonic-plus-event maze progress driver:
     - `0` (**I ALAP**): Spawn / Intake (`< 6` unique rooms visited, zero combat).
     - `1` (**II JOR**): Early exploration (`6..18` unique rooms visited).
     - `2` (**III GAT 1**): Mid-maze traversal (`19..38` rooms visited or first key/fitting acquired).
     - `3` (**IV BREAKDOWN 1 — GUJIRI**): Safe-room / Optional Ward entry, or quiet post-combat decompression window (`> 20 s` at `mood == 0` in mid-game).
     - `4` (**V JHALA**): High-tier encounter / Provisioner pursuit / `> 55%` maze rooms visited with `mood == 2`.
     - `5` (**VI BREAKDOWN 2**): Pre-exit / penultimate valve or seal chamber before final ascent/descent.
     - `6` (**VII SAM**): Final objective unlocked / endgame run (`> 80%` rooms or exit sequence active).
