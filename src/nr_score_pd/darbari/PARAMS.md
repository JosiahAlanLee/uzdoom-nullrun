# `PARAMS.md` — Null Run Raag Darbari Kanada Score (`20261126-darbari-pd-score-r1`)

Parameter, tuning, *Silent Hill* × 140 BPM gloomcore dynamic-layering, and multi-score rotating-arsenal reference for the six-patch Pure Data 0.57 / Heavy (`hvcc 0.17.3`) nocturnal score in **Raag Darbari Kanada** ([Rāga Junglism — Raag Darbari](https://ragajunglism.org/ragas/darbari/)).

Built to pair 140 BPM Frankfurt gloomcore ([Renegade Legion — *Dark Forces* / *Torsion*, DE 2045](https://www.discogs.com/master/1158250-Renegade-Legion-Dark-Forces); [Energy Flash Gloomcore Notes](http://energyflashbysimonreynolds.blogspot.com/2015/04/)) with Akira Yamaoka-style Fog-to-Otherworld generative survival-horror layering ([Unbound Acoustics — *Silent Hill* Sound Design](https://img-journal.unibo.it/article/download/21426/22095)), strictly within the [Heavy Compiler Collection Supported Objects](https://wasted-audio.github.io/hvcc/reference/objects/supported/) and [Heavy Patching Guide](https://wasted-audio.github.io/hvcc/getting-started/patching/) allowlist (`0` occurrences of `expr~`, `vcf~`, `delread4~`, `vline~`, `clone`, arrays/tables, `makefilename`, `noise~`, or `random`).

## 1. Nocturnal Just Intonation Tuning (`Sa = C2 = 65.4064 Hz`, Mandra `Sa1 = 32.7032 Hz`)

**Raag Darbari Kanada** (*Ratri* / late-night *Asavari*-thaat flagship, [Rāga Junglism — Raag Darbari](https://ragajunglism.org/ragas/darbari/)) tilts heavily into *mandra saptak* (the lower octave below `Sa`) and balances two congruent 90.2-cent (*limma*, `256/243`) microtonal oscillations — `Re–ga` in the lower tetrachord and `Pa–dha` in the upper tetrachord ([SwarGanga — Swar & Natural Ratios](https://www.swarganga.org/articles/swar)):

| Swara | Ratio | Decimal | Cents | Base Hz (`Sa2`) | Mandra Hz (`Oct -1`) | Role in 140 BPM Gloomcore × *Silent Hill* |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Sa (`S`)** | `1/1` | `1.000000` | `0.0` | `65.4064` | `32.7032` | Bowed boiler-plate tonic & 140 BPM stomp-kick sub lock |
| **shuddha Re (`R`)** | `9/8` | `1.125000` | `203.9` | `73.5822` | `36.7911` | Grave whole-tone anchor of the `(m) g m R` *Kanhra* turn |
| **ati-komal Ga (`g`)** | `32/27` | `1.185185` | `294.1` | `77.5187` | `38.7594` | Suppressed *ati-komal* minor 3rd (`256/243` above `R`); heavy horizontal *andolan* |
| **shuddha Ma (`m`)** | `4/3` | `1.333333` | `498.0` | `87.2085` | `43.6043` | Upper neighbor casting downward *meend* into `g`; kick sub-tail settle (`43.60 Hz`) |
| **Pa (`P`)** | `3/2` | `1.500000` | `702.0` | `98.1096` | `49.0548` | Iron fifth anchor; target of `(n) d n P` |
| **ati-komal Dha (`d`)** | `128/81` | `1.580247` | `792.2` | `103.3582` | `51.6791` | **Vadi** (`4:3` above `g`, `256/243` above `P`); slow girder-groan *andolan* |
| **komal Ni (`n`)** | `16/9` | `1.777778` | `996.1` | `116.2780` | `58.1390` | Nocturnal 7th enclosing `Sa` (`n. S R`); Mandra drone string in Fog movements |
| **kakali Ni (`N`, `menace > 0.78`)** | `15/8` | `1.875000` | `1088.3` | `122.6370` | `61.3185` | *Otherworld* leading-tone inflection unlocked only at extreme menace |

## 2. Exported Heavy Inputs (`@hv_param` in `nr_score.pd`) & Fog-to-Otherworld Layering

Clock runs at **140.0 BPM** (`[metro 107.1429]` sixteenth notes; `1.7143 s` per bar; `514.3 s` / `8m 34s` across 300 bars). `NRHeavy.GetBeat()` tracks the OpenAL sample frame count in engine C++; see Section 4 for syncing Chladni screens when rotating between 120 BPM and 140 BPM scores.

| Receive | `@hv_param` Range | Default | Master (`nr_score`) | `nr_drone` (Bowed Iron Tambura) | `nr_kick` (140 BPM Gloomcore Stomp) | `nr_chords` (Detuned Wire / Minor-9th Stabs) | `nr_meend` (Weeping 303 / Vichitra-Veena) | `nr_perc` (Sheet-Metal Comb / SH Radio Static / Clatter) |
| :--- | :---: | :---: | :--- | :--- | :--- | :--- | :--- | :--- |
| `nr_section` | `0 .. 299` | `0` | `0..6.999` scrubs Movements I–VII; `>= 7` jumps to `floor(nr_section)` when `>= 1.5` bars away | String 1 holds Mandra `ni1` (`58.14 Hz`) in Fog/Breakdown movements (`0,1,3,5,6`) and drops to `Pa1` (`49.05 Hz`) in `GAT1` & `JHALA`; foregrounded (`0.62`) in Alap | Silent in Mov I (unless `menace > 0.60`); lurching heartbeat in Mov II; twin lub-dub heartbeat (`steps 0, 3`) in Mov IV/VI; 140 BPM 4/4 stomp in Mov III/V/VII | Broken *Silent Hill* wire arpeggios (`steps 0, 6, 11` / `9`) in Mov I/IV/VI; lurching 3-stab Jor in Mov II; off-beat 140 BPM gloom stabs (`2, 6, 11, 14`) in Mov III/V/VII | Sparse `390 ms` *vichitra-veena* sighs in Mov I/IV/VI; syncopated crawl in Mov II; weeping 16th 303 sequence in Mov III/VII; **octave-leaping `Sa2/Sa4` acid ratchets** in Mov V (*Torsion* Jhala) | Mutes alloy hats in Mov I/IV/VI; sparse grate groans in Mov I (`menace > 0.45`); full 16th threshing-machine clatter + FM pipe slams in Mov V |
| `nr_intensity` | `0 .. 1` | `0.55` | Broadcasts clamped `nr_int` | Adds `+0.22` bowed-plate wavefolder drive | **Fog-to-Otherworld wall filter**: `< 0.32` thins kick to half-time (`0, 8`) and muffles `[lop~]` down to `92 Hz` (distant room thud); `>= 0.50` opens `[lop~]` up to `327 Hz` Frankfurt stomp, boosts `214.3 ms` 8th rumble, and adds *Torsion* double-stomps (`step 14` `> 0.68`, `step 11` `> 0.80`) | Adds syncopated stabs on `step 6` (`> 0.40`) and `step 14` (`> 0.62`), scales velocity, and opens formant `[bp~]` pair (`+440 / +680 Hz`) | Scales 303 velocity, adds `step 15` pickup (`> 0.52`), and sweeps resonant `Q = 4.4` acid `[bp~]` (`+920 Hz`) | Switches sheet-metal clang pattern from **`E(5,16)` to `E(9,16)`** above `0.65`; enables `mod 5` 16th alloy clatter above `0.48` |
| `nr_menace` | `0 .. 1` | `0.30` | Broadcasts clamped `nr_men` | Widens `Re–ga` (`151.1 Hz`) and `Pa–dha` (`201.5 Hz`) *andolan* (`±1.80 Hz` to `±5.60 Hz`) and drives iron-plate wavefolder (`0.48..1.63`) | Increases pre-clip overdrive (`1.75..3.20`), unlocks seeded ghost kicks (`> 0.52`), and triggers bar-0 boiler thuds in Alap (`> 0.60`) | Drops `[samphold~]` sampler clock from `14.0 kHz` (clean wire) down to **`5.2 kHz`** (lo-fi 90s sampler grit) and drives wavefolder (`0.55..1.50`) | Widens `3.8 Hz` *Kanhra* gamak (`0.55..2.90 Hz`), drives 303 folder (`1.35..3.30`), and **unlocks *kakali Ni* (`15/8 = 245.27 Hz`)** above `0.78` | **Transdiegetic *Silent Hill* radio-static tell**: ramps `[samphold~]` static/steam density from `2/31` steps (`0.16` gain) to `14/31` steps (`0.60` gain), high-passed `> 3.9 kHz` |
| `nr_room` | `0 .. 5` | `0` | Quantizes integer `nr_rm` (`0..5`) | Shifts dual iron-hull `[bp~]` resonances (`290..765 Hz` L, `410..985 Hz` R) | Unchanged (mono sub lock `< 110 Hz`) | Shifts `[bp~]` formants (`+125 / +195 Hz` per room) and damps 140 BPM 3-tap BBD `[lop~]` (`2150 Hz` wet -> `1100 Hz` dry/ward) | Shifts acid formant `[bp~]` (`+130 Hz` per room) | Shifts `[samphold~]` static clock rate (`-180 Hz` per room) |
| `nr_seed` | `0 .. 65535` | `101` | Quantizes integer `nr_sd` | Deterministic phase lock | Rotates ghost-kick step (`((seed % 5) * 2 + 3) % 16`) | Rotates 6 Darbari gloom/wire voicings (`(bar/2 + step/4 + seed) % 6`) | Offsets 19-step Darbari `gmR`/`dnP` table (`(bar*5 + step + seed) % 19`) | Rotates `E(5,16)`/`E(9,16)` steps, `mod 7` lurch accents, `mod 5` clatter, and `mod 31` static hash |

## 3. Seven-Movement 300-Bar Form (`140.0 BPM`)

| `nr_mov` | Movement | Bar Range | Time (`140 BPM`) | Character |
| :---: | :--- | :---: | :---: | :--- |
| `0` | **I. ALAP — Fog Cistern** | `0 .. 41` | `0:00 – 1:12` | Bowed iron `Sa1/Ni1` drone, `Re–ga`/`Pa–dha` groan, sparse detuned wire plucks, distant radio ticks |
| `1` | **II. JOR — Boiler Lurch** | `42 .. 83` | `1:12 – 2:24` | Muffled behind-the-wall heartbeat, `13.7 ms` comb grate clangs, brooding `n. S R g~R` crawl |
| `2` | **III. GAT 1 — Weeping Waste** | `84 .. 125` | `2:24 – 3:36` | Full 140 BPM Frankfurt gloomcore stomp, `[samphold~]` minor-9th stabs, weeping `Q = 4.4` 303 Darbari lead |
| `3` | **IV. BREAKDOWN 1 — Radio Silence** | `126 .. 161` | `3:36 – 4:38` | *Silent Hill* safe-room / fog-corridor drop: twin lub-dub heartbeat, wire arpeggios, menace static |
| `4` | **V. JHALA — Otherworld Torsion** | `162 .. 221` | `4:38 – 6:21` | Maximum 140 BPM *Torsion* double-stomp, `E(9,16)` pipe slams, threshing hats, `Sa2/Sa4` acid ratchets |
| `5` | **VI. BREAKDOWN 2 — Rusted Girder** | `222 .. 251` | `6:21 – 7:12` | Post-pursuit decay: wide *Kanhra* *andolan*, naked weeping *mandra* descent (`n. -> d.`) |
| `6` | **VII. SAM — Dark Forces** | `252 .. 299` | `7:12 – 8:34` | Full convergent gloomcore + industrial groove resolving onto *Sam* `Sa` |

## 4. Hosting a Rotating Arsenal of Scores in `uzdoom-nullrun-claude`

Because `hvcc` supports patch namespacing via `-n <name>` ([Heavy CLI Reference](https://wasted-audio.github.io/hvcc/0.17.3/)) and every compiled patch inherits from `HeavyContextInterface` ([Heavy C API](https://wasted-audio.github.io/hvcc/reference/c/)), you do **not** need to limit the engine binary to a single Raag. You can link all three scores (**Bhairav** 120 BPM, **Miyan ki Todi** 120 BPM, **Darbari Kanada** 140 BPM) simultaneously at negligible binary cost (~150 KB per score, zero idle CPU for inactive scores):

1. **CMake / `tools/heavy-score-r1/compile.py` (Multi-Namespace `hvcc` Generation)**:
   - Compile each score folder with its own `-n` namespace:
     - `hvcc bhairav/nr_score.pd -o gen/bhairav -n nr_bhairav`
     - `hvcc todi/nr_score.pd    -o gen/todi    -n nr_todi`
     - `hvcc darbari/nr_score.pd -o gen/darbari -n nr_darbari`
   - Compile the shared Heavy C/C++ runtime files (`HvHeavy.cpp`, `HvControl*.c`, `HvSignal*.c`, `HvMessage*.c`) **once** from `gen/bhairav/c/`, and compile only `Heavy_nr_bhairav.cpp`, `Heavy_nr_todi.cpp`, and `Heavy_nr_darbari.cpp` alongside them.
   - Note that because every score declares the exact same receiver names (`nr_section`, `nr_intensity`, `nr_menace`, `nr_room`, `nr_seed`), `hv_stringToHash("nr_section")` produces the **exact same `hv_uint32_t` receiver hash** across every score in the arsenal!

2. **Exact C++ Additions in `src/nr_heavy.h` & `src/nr_heavy.cpp`**:
   - Include the three headers:
     `#include "Heavy_nr_bhairav.h"`
     `#include "Heavy_nr_todi.h"`
     `#include "Heavy_nr_darbari.h"`
   - Add score-table metadata (including per-score BPM so `NRHeavy.GetBeat()` stays beat-accurate for Chladni wall screens at both `120.0` and `140.0` BPM!):
     `struct NRScoreDesc { const char* name; double bpm; HeavyContextInterface* (*create)(double); };`
     `static const NRScoreDesc kArsenal[] = {`
     `    {"bhairav", 120.0, [](double sr){ return (HeavyContextInterface*)hv_nr_bhairav_new(sr); }},`
     `    {"todi",    120.0, [](double sr){ return (HeavyContextInterface*)hv_nr_todi_new(sr);    }},`
     `    {"darbari", 140.0, [](double sr){ return (HeavyContextInterface*)hv_nr_darbari_new(sr); }},`
     `};`
   - Add CVar `CUSTOM_CVAR(Int, nr_score_select, -1, CVAR_ARCHIVE)` (`-1` = deterministic rotation via `seed % 3` per run; `0` = Bhairav; `1` = Todi; `2` = Darbari Gloomcore) and swap `g_hvContext` cleanly on run start (or stratum descent) inside the audio mutex, computing `NRHeavy_GetBeat()` as `(double)g_framesRendered * (kArsenal[g_activeScore].bpm / (60.0 * 48000.0))`.

3. **Exact ZScript Lines in `heavy-score.pk3` (`NRHeavyDriver`)**:
   - No change required to `NRHeavy.SetInputs(section, intensity, menace, room, seed)` if `nr_heavy.cpp` selects `kArsenal[(nr_score_select >= 0) ? nr_score_select : (seed % 3)]` automatically whenever `seed` changes at run initialization!
   - Optional explicit ZScript selector if switching scores per stratum (e.g., Bhairav in upper daylight shaft, Todi in caustic porcelain sumps, Darbari 140 BPM gloomcore in deep subterranean valve halls / endgame Tower):
     - C++ native export: `DEFINE_ACTION_FUNCTION_NATIVE(DObject, NRHeavy_SetScore, NRHeavy_SetScore)` (`void NRHeavy_SetScore(int index)` storing `std::atomic<int> requested_score`).
     - ZScript `NRHeavy` class: `native static void SetScore(int scoreIndex);`
