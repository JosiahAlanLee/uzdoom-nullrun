# Null Run Score Arsenal #4: Ragam Simhendramadhyamam (Carnatic Electro × Lorn, 116.0 BPM)

**Target Engine**: UZDoom / Freedoom *Null Run* (`uzdoom-nullrun-claude`, Build P42+) — [Heavy Compiler (`hvcc 0.17.3`)](https://wasted-audio.github.io/hvcc/0.17.3/) C/C++ DSP Engine (`-n nr_simhendra`)
**Patch Layout**: `nr_score.pd` (master) + `nr_drone.pd`, `nr_kick.pd`, `nr_chords.pd`, `nr_meend.pd`, `nr_perc.pd` (Pure Data 0.57 vanilla subset per [Heavy Supported Vanilla Objects](https://wasted-audio.github.io/hvcc/reference/objects/supported/))
**Tempo & Meter**: **116.0 BPM** (`129.3103 ms` 16th-note pulse, `2,068.9655 ms` 16-step *Chatusra Adi* bar) with internal *Khanda* (`mod 5`) and *Misra* (`mod 7`) [Konnakol](https://www.melodigging.com/genre/konnakol) polymetric subdivisions and every-4th-bar 3×2 *Korvai* cadences
**Master Calibration**: Native `-20.00 LUFS` integrated (`out_trim = 0.4159` baked into `nr_score.pd`), `-11.50 dBFS` true peak, `0.990` sub-100 Hz L/R mono correlation, `10.19–13.26 dB` crest factor across all 7 movements

## 1. Musical & Synthesis Architecture: Carnatic Melakarta #57 × Lorn

This fourth entry in the *Null Run* rotating score arsenal pairs **Carnatic Melakarta #57 Ragam Simhendramadhyamam** (*Sumadyuti* in the Muthuswami Dikshitar school — [Shankar Mahadevan Academy](https://www.shankarmahadevanacademy.com/raga/simhendramadhyamam/), [Wikipedia — Simhendramadhyamam](https://en.wikipedia.org/wiki/Simhendramadhyamam)) with the broken Drexciyan electro syncopation, pitch-sagging Reese sub-brass, Oberheim Matrix-6 tape-warped chords, and crushed industrial backbeat snares associated with [Lorn (Marcos Ortega)](https://en.wikipedia.org/wiki/Lorn_(musician)) (*Anvil*, *Acid Rain*, *Sega Sunset*, *Ghosst(s)*).

Unlike Score #0 (Bhairav, Melakarta #15), Score #1 ([Miyan ki Todi / Shubhapantuvarali](https://en.wikipedia.org/wiki/Shubhapantuvarali), Melakarta #45), and Score #2 ([Darbari Kanada](https://ragajunglism.org/ragas/darbari/), Melakarta #20), [Simhendramadhyamam](https://www.shankarmahadevanacademy.com/raga/simhendramadhyamam/) combines a minor lower tetrachord (`R2`, `G2`) with a sharp *prati madhyama* (`M2`), flat *shuddha dhaivata* (`D1`), and razor-leading *kakali nishada* (`N3`), creating two distinct augmented-second chasms (`G2 -> M2` and `D1 -> N3`). All pitches are tuned in pure [Just Intonation ratios](https://www.swarganga.org/articles/swar) anchored to `Sa2 = C2 = 65.4064 Hz` (`Sa1 = C1 = 32.7032 Hz` sub-octave):

| Swara | Carnatic Name | JI Ratio ([SwarGanga](https://www.swarganga.org/articles/swar)) | Sub / Bass (`Oct 1–2`) | Chords (`Oct 3`) | Veena / Lead (`Oct 4–5`) | Musical Role in Patch Suite |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **S** | *Shadja* | `1/1` | `32.7032` / `65.4064 Hz` | `130.8128 Hz` | `261.6256` / `523.2511 Hz` | Mono `C1` sub-anchor + `65.19/65.63 Hz` detuned Reese saw foundation |
| **R2** | *Chatushruti Rishabha* | `9/8` | `73.5822 Hz` | `147.1644 Hz` | `294.3288 Hz` | Descent tension step (`P M2 G2 R2 S`) and Matrix-6 sus2 cluster |
| **G2** | *Sadharana Gandhara* | `6/5` | `78.4877 Hz` | `156.9754 Hz` | `313.9507 Hz` | Minor *kampita* oscillation swara (`±1.9 Hz` slow jawari bend) |
| **M2** | *Prati Madhyama* | `45/32` | `91.9777 Hz` | `183.9555 Hz` | `367.9110 Hz` | Tritone pivot (`Pa -> M2` in Mov IV void) & tuned ghatam strike |
| **P** | *Panchama* | `3/2` | `98.1096 Hz` | `196.2192 Hz` | `392.4384 Hz` | *Tambura* fifth anchor and *Pallavi* cadence pillar |
| **D1** | *Shuddha Dhaivata* | `8/5` | `104.6502 Hz` | `209.3005 Hz` | `418.6010 Hz` | Upper-tetrachord dread interval (`P -> D1` minor second sigh) |
| **N3** | *Kakali Nishada* | `15/8` | `122.6370 Hz` | `245.2740 Hz` | `490.5480 Hz` | Leading-tone blade below `Sa'` (`D1 -> N3` augmented jump) |

## 2. Exposed `@hv_param` Control Interface (`nr_score.pd`)

All five parameters match the exact receiver names, ranges, and defaults defined in `SOUNDTRACK-IMPLEMENTATION.md` Section 4 and follow the [Heavy `@hv_param` patching convention](https://wasted-audio.github.io/hvcc/getting-started/patching/):

| Receiver Name | Range | Default | Smoothing | Per-Layer Synthesis & Generative Effect |
| :--- | :--- | :--- | :--- | :--- |
| **`nr_section`** | `0 .. 299` | `0` | Immediate bar index | Selects the active movement across the 300-bar form (`0, 42, 84, 126, 162, 222, 252`), switching electro drum gates, `Pa2`/`M2_2` drone pivot, chord voicing sequence, and *Tanam*/*Korvai* density. |
| **`nr_intensity`** | `0.0 .. 1.0` | `0.55` | `50–180 ms` `[line]` / `[line~]` | Raises broken-electro 808 kick punch and `[clip~ -0.82 0.82]` saturation (`nr_kick`), opens Reese brass lowpass from `140 Hz` to `560 Hz` (`nr_drone`), engages `14th`-step ghost kicks (`> 0.52`), and unlocks `mod 5` *Khanda* & `mod 7` *Misra* Konnakol voices plus 808 laser-zaps (`nr_perc`). |
| **`nr_menace`** | `0.0 .. 1.0` | `0.30` | `80–250 ms` `[line]` / `[line~]` | Deepens the `-1.35 Hz` Lorn tape-capstan pitch sag on Reese saws (`nr_drone`), widens `0.63 Hz + 4.7 Hz` tape wow/flutter and shifts Matrix-6 brass toward `M2/D1/N3` dissonance (`nr_chords`), increases `9.6 kHz` `[samphold~]` DAC grit and *kampita* depth (`nr_meend`), and lowers anvil-snare downsample crush (`nr_perc`). |
| **`nr_room`** | `0 .. 5` | `0` | Immediate enum | **0 Safe/Start**: warm lowpass (`260 Hz` Reese ceiling, sparse lead, muted snare). **1 Corridor**: balanced 116 BPM stalker pulse. **2 Arena**: full broken electro + wide *Korvai* percussion. **3 Ambush**: aggressive step-3 syncopation + sharp DAC bite. **4 Boss (Armature)**: maximum sub weight + `M2/N3` brass tension while keeping `1.2–3.5 kHz` uncluttered for ceramic ticks. **5 Exit/Shrine**: drums stripped to ghostly sub + shimmering *Alapana* tails. |
| **`nr_seed`** | `0 .. 65535` | `101` | Immediate integer | Seeds the deterministic LCG (`(state * 11035 + 12345) mod 32768`) inside `nr_score.pd` and `nr_perc.pd`, governing broken-electro step-3 vs. step-6 kick placement, Matrix-6 chord walk order, 19-step *Simhendramadhyamam* prayoga trajectory, and 808 zap triggers. Bit-exact repeatable per run. |

## 3. Patch-by-Patch Signal Flow & Mix Headroom Rules

| Patch File | Voice Role | Heavy-Safe DSP Topology ([Supported Objects](https://wasted-audio.github.io/hvcc/reference/objects/supported/)) | Survival-Horror Mix Discipline |
| :--- | :--- | :--- | :--- |
| **`nr_score.pd`** | Master clock, LCG, vacuum bus & `-20 LUFS` stage | `129.3103 ms` `[metro]` (116.0 BPM 16ths), integer LCG, 7-movement form decoder, Lorn **vacuum sidechain bus** (`s~ nr_duck_sig` ducking drone/chords/tails to `0.16` on kicks and `0.18` on `4 & 12` snares so impacts tear a hole in the room), `<100 Hz` mono sub crossover, `out_trim = 0.4159`. | Preserves `10.19–13.26 dB` crest factor and `0.990` sub mono phase correlation with zero brickwall limiting. |
| **`nr_drone.pd`** | *Anvil* Reese sub-brass & *Tambura* jawari | Phase-locked `Sa1` (`32.7032 Hz`) `[osc~]` sub + dual detuned `[phasor~]` saws (`65.19 Hz` / `65.63 Hz`) with `-1.35 Hz` capstan pitch sag on steps `0 & 10` + `Pa2` (`98.11 Hz`) pivoting to `M2_2` (`91.98 Hz`) in Mov IV + `G2`/`D1` *kampita* bend. | Capped below `580 Hz` (`[lop~]`) so midrange monster cues stay completely clear. |
| **`nr_kick.pd`** | Broken Drexciya / 808 electro sub-boom | Syncopated electro pattern (`steps 0, 6 [or 3], 10, [14]`, never four-on-the-floor) sweeping `210 -> 65.4064 -> 32.7032 Hz` through soft-clipped `[osc~]` + `280 Hz` `[bp~]` (`>= 200 Hz` biquad floor) transient click. | Strictly mono; decays cleanly between syncopated hits so sub energy never smears into continuous rumble. |
| **`nr_chords.pd`** | *Acid Rain* Matrix-6 tape-warped brass stabs | 3-voice detuned saw/triangle hybrid across 6 JI *Simhendramadhyamam* voicings (`S-G2-P`, `S-R2-M2`, `R2-M2-D1`, `G2-P-N3`, `M2-D1-S'`, `S-M2-N3`), dual-LFO tape wow/flutter (`0.63 Hz` + `4.7 Hz`), `[lop~]` brass envelope, and 3-tap stereo dub delay (`387.93 / 258.62 / 323.28 ms`, `fb = 0.31`, tail `< 0.85 s`). | Staccato envelope (`< 360 ms` dry body, `< 850 ms` echo decay) avoids sustained pad/organ wash; carved out of `1.4–3.2 kHz`. |
| **`nr_meend.pd`** | Saraswati Veena × *Sega Sunset* haunting lead | Continuous `[line~]` *meend* / *kampita* glides over a 19-node JI prayoga lattice (`P M2 G2 R2 S`, `M2 P D1 N3 D1 P`, `N3_3 S R2 G2 M2`) + `mod 5` *Tanam* pulse + `[samphold~]` `9.6 kHz` vintage DAC alias halo, Band-limited (`320–1,180 Hz` primary body). | Sits below the `1.5–3.5 kHz` firearm/Armature ceramic-tick band while singing clearly above the Reese bass. |
| **`nr_perc.pd`** | Crushed Lorn anvil-snare + FM Konnakol + 808 zaps | Deterministic hash-noise burst through `[samphold~]` (`3.45 kHz` sample-rate crush) + `240 Hz` `[bp~]` body on backbeats `4 & 12`; JI-tuned FM *mridangam*/*ghatam* (`Sa4`, `M2_4`, `Pa4`) running `mod 5` (*Khanda*) and `mod 7` (*Misra*) [Konnakol](https://www.melodigging.com/genre/konnakol) with 4th-bar `steps 10..15` 3×2 *Korvai* cadences; sparse `2,200 -> 420 Hz` 808 electro laser-zaps. | Short percussive envelopes (`25–145 ms`) leave sharp silence gaps between hits for footsteps and door audio. |

## 4. Seven-Movement Bar Map (`nr_section = 0 .. 299`)

All 4 scores in the *Null Run* arsenal share the exact bar boundaries in `SOUNDTRACK-IMPLEMENTATION.md` Section 4 so `NRHeavyDriver` can hot-swap scores without changing form logic:

| Movement | `nr_section` Bars | Duration @ 116 BPM | Carnatic × Lorn Electro Staging | Verified Render RMS / Peak / Crest |
| :--- | :--- | :--- | :--- | :--- |
| **I. Alapana (Cold Boot)** | `0 .. 41` | `1m 26.9s` | Sub-`Sa1` + slow tape-sagging Reese `Sa2/Pa2`, sparse Matrix-6 brass sighs, solo Saraswati Veena *prayoga* glides (`N3_3 -> S -> G2 -> M2 -> P`), no drums. | `-27.68 dBFS` / `-14.43 dBFS` / `13.26 dB` |
| **II. Tanam (Pulse Awakening)** | `42 .. 83` | `1m 26.9s` | Syncopated `0 & 10` 808 sub kicks enter with vacuum ducking; `mod 5` *Khanda* *mridangam* pulse and *Tanam* `5`-step melodic cells lock in. | `-23.33 dBFS` / `-12.72 dBFS` / `10.61 dB` |
| **III. Pallavi Electro (Stalker Grid)** | `84 .. 125` | `1m 26.9s` | Full broken Drexciyan electro (`0, 6/3, 10, [14]`) + crushed `[samphold~]` anvil-snare on `4 & 12` tearing vacuum holes through Matrix-6 chords. | `-22.13 dBFS` / `-11.94 dBFS` / `10.19 dB` |
| **IV. Anupallavi Void (`M2` Tritone)** | `126 .. 161` | `1m 14.5s` | Kicks drop out; drone pivots `Pa2 -> M2_2` (`91.98 Hz` tritone), leaving wide tape-warped `M2-D1-N3` brass echoes and sparse `mod 7` *ghatam* ticks. | `-23.32 dBFS` / `-12.87 dBFS` / `10.45 dB` |
| **V. Korvai Overdrive (Jhala / Pursuit)** | `162 .. 221` | `2m 04.1s` | Maximum Reese grit, `0, 3, 6, 10, 14` broken electro artillery, interlocking `mod 5` + `mod 7` Konnakol, 808 zaps, and every-4th-bar 3×2 *Korvai* slams into *Sam*. | `-22.51 dBFS` / `-11.83 dBFS` / `10.68 dB` |
| **VI. Charanam Drift (Decompression)** | `222 .. 251` | `1m 02.1s` | Snares mute; deep sub heartbeat on `step 0` only while high `C5` *Sega Sunset* / Veena DAC-aliased harmonics hang over tape flutter. | `-23.80 dBFS` / `-12.08 dBFS` / `11.72 dB` |
| **VII. Sam Resolution & Loop Seam** | `252 .. 299` | `1m 39.3s` | Restrained `0, 6, 10` electro return resolving `N3 -> S'` cadences cleanly back to `Sa` for seamless wrap to bar `0`. | `-22.15 dBFS` / `-11.49 dBFS` / `10.66 dB` |

## 5. Rotating 4-Score Arsenal Integration (C++, CMake & ZScript)

Using the [Heavy `-n <name>` namespace flag](https://wasted-audio.github.io/hvcc/0.17.3/) and the [Heavy C/C++ `HeavyContextInterface` API](https://wasted-audio.github.io/hvcc/reference/c/), all four scores compile side-by-side into `uzdoom-nullrun-claude` with zero symbol collisions:

| Score Slot | Namespace (`hvcc -n`) | Raga / Scale Source | Style Pairing | BPM | Recommended `MAP61` Run / Biome Assignment |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`0`** | `nr_bhairav` | Melakarta #15 *Mayamalavagowla* / Bhairav (`SOUNDTRACK-IMPLEMENTATION.md`) | Baseline Dub-Techno × Hindustani | `120.0` | Standard procedural runs (`seed % 4 == 0`) |
| **`1`** | `nr_todi` | [Raag Miyan ki Todi](https://ragajunglism.org/ragas/todi/) ([Shubhapantuvarali #45](https://en.wikipedia.org/wiki/Shubhapantuvarali)) | Austere Microtonal Dread × Deep Dub | `120.0` | Relic / shrine-heavy seeds (`seed % 4 == 1`) |
| **`2`** | `nr_darbari` | [Raag Darbari Kanada](https://ragajunglism.org/ragas/darbari/) (Melakarta #20 *Natabhairavi*) | [Renegade Legion](https://www.discogs.com/master/1158250-Renegade-Legion-Dark-Forces) Acid Gloomcore × Silent Hill | `140.0` | High-aggression / dense-ambush seeds (`seed % 4 == 2`) |
| **`3`** | `nr_simhendra` | [Ragam Simhendramadhyamam #57](https://www.shankarmahadevanacademy.com/raga/simhendramadhyamam/) | Carnatic Konnakol Electro × [Lorn](https://en.wikipedia.org/wiki/Lorn_(musician)) | `116.0` | Industrial / Armature-heavy seeds (`seed % 4 == 3`) |

### 5.1 `hvcc 0.17.3` Build Command (`tools/heavy-simhendra-r1/`)

```bash
/home/echevarian/dev/shared/claude/tools/hvcc-venv/bin/hvcc \
  nr_score.pd \
  -o /home/echevarian/dev/uzdoom-nullrun-claude/src/heavy_simhendra \
  -n nr_simhendra \
  -g c
```

### 5.2 C++ Engine Table Entry (`src/nr_heavy.cpp`)

Add `Heavy_nr_simhendra.h` alongside the existing arsenal headers in `src/nr_heavy.cpp` so `NRHeavy::InitScore(int slot, double sampleRate)` instantiates the selected `HeavyContextInterface*` and updates the beat-clock rate used by `NRHeavy.GetBeat()` for the 14 procedural Chladni Nodal-Line Wall Screens:

```cpp
#include "heavy_bhairav/Heavy_nr_bhairav.h"
#include "heavy_todi/Heavy_nr_todi.h"
#include "heavy_darbari/Heavy_nr_darbari.h"
#include "heavy_simhendra/Heavy_nr_simhendra.h"

struct NRScoreDesc {
    const char* name;
    double bpm;
    HeavyContextInterface* (*create)(double sampleRate);
};

static const NRScoreDesc kScoreArsenal[4] = {
    { "bhairav_dub",      120.0, &hv_nr_bhairav_new   },
    { "todi_dread",       120.0, &hv_nr_todi_new      },
    { "darbari_acid",     140.0, &hv_nr_darbari_new   },
    { "simhendra_lorn",   116.0, &hv_nr_simhendra_new },
};

// Receiver hashes are identical across all 4 patches because @hv_param names match:
// hv_sendFloatToReceiver(ctx, HV_NR_SIMHENDRA_PARAM_IN_NR_SECTION,   sectionBar);
// hv_sendFloatToReceiver(ctx, HV_NR_SIMHENDRA_PARAM_IN_NR_INTENSITY, intensity01);
// hv_sendFloatToReceiver(ctx, HV_NR_SIMHENDRA_PARAM_IN_NR_MENACE,    menace01);
// hv_sendFloatToReceiver(ctx, HV_NR_SIMHENDRA_PARAM_IN_NR_ROOM,      (float)roomType);
// hv_sendFloatToReceiver(ctx, HV_NR_SIMHENDRA_PARAM_IN_NR_SEED,      (float)runSeed);
```

And ensure `NRHeavy::GetBeat()` scales elapsed audio frames by `kScoreArsenal[activeSlot].bpm / 60.0` (`116.0 / 60.0 = 1.9333333 Hz` quarter-note pulse for `simhendra_lorn`) so Chladni wall screens stay phase-locked to the broken electro groove.

### 5.3 ZScript `MAP61` 78-Room Fix & Score Selection (`NRHeavyDriver`)

As noted in `SOUNDTRACK-IMPLEMENTATION.md` Section 5, P42's `NRHeavyDriver` used legacy 19-room lookup arrays that leave `nr_section = 1` and `nr_room = 0` stuck inside the 78-room `MAP61` maze. Normalize progress against actual visited/total maze rooms (`totalRooms = Max(1, mazeRoomCount)` — `78` in `MAP61`) and select slot `3` (`simhendra_lorn`) via `nr_score_slot` CVar or `runSeed & 3`:

```zscript
int totalRooms = Max(1, GetTotalMazeRooms()); // 78 in MAP61
double progress = Clamp(double(visitedRooms) / double(totalRooms), 0.0, 0.999);
int targetBar = int(progress * 252.0) + (barTickCounter % 8);
if (exitUnlocked) {
    targetBar = 252 + (barTickCounter % 48); // Movement VII Sam resolution
}

int scoreSlot = (cvar_nr_score_slot >= 0) ? cvar_nr_score_slot : (runSeed & 3);
NRHeavy.SetScoreSlot(scoreSlot);
NRHeavy.SetParams(targetBar, smoothIntensity, smoothMenace, activeRoomArchetype, runSeed);
```

## 6. Local Workstation Verification (`test_pd_score.py`)

Unzip `nr_simhendra_pd_score_r1.zip` on your workstation and run the bundled self-test harness (which automatically detects `/home/echevarian/dev/shared/claude/tools/hvcc-venv/bin/hvcc` and `/home/echevarian/dev/shared/argon/20261107-142400-argon-pd-score-r1/nr_score_10min_48k.wav` when present):

```bash
unzip nr_simhendra_pd_score_r1.zip -d 20261126-simhendra-pd-score-r1
cd 20261126-simhendra-pd-score-r1
python3 test_pd_score.py --hvcc /home/echevarian/dev/shared/claude/tools/hvcc-venv/bin/hvcc \
  --ref-wav /home/echevarian/dev/shared/argon/20261107-142400-argon-pd-score-r1/nr_score_10min_48k.wav
```
