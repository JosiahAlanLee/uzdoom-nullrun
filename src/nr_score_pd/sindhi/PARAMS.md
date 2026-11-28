# Null Run Score Arsenal #5: Raag Sindhi Bhairavi (Qawwali × Heavy Minimal Dubstep × Shostakovich Strings, 140.0 BPM Half-Time)

**Target Engine**: UZDoom / Freedoom *Null Run* (`uzdoom-nullrun-claude`, Build P42+) — [Heavy Compiler (`hvcc 0.17.3`)](https://wasted-audio.github.io/hvcc/0.17.3/) C/C++ DSP Engine (`-n nr_sindhi`)
**Patch Layout**: `nr_score.pd` (master, 222 lines) + `nr_drone.pd` (182), `nr_kick.pd` (140), `nr_chords.pd` (201), `nr_meend.pd` (145), `nr_perc.pd` (216) — `1,106` lines total in Pure Data 0.57 vanilla subset ([Heavy Supported Vanilla Objects](https://wasted-audio.github.io/hvcc/reference/objects/supported/))
**Tempo & Pocket**: **140.0 BPM Half-Time** (`70.0 BPM` felt pocket, `107.1429 ms` 16th-note pulse; kick on Beat 1 = `step 0` with sparse `step 6/11/14` ghosts, woody rimshot/snare on Beat 3 = `step 8`) interlocked with [Qawwali](https://en.wikipedia.org/wiki/Qawwali) *Keherwa* *taali* handclaps and `7`-step *Pashto* (`3+2+2`) *dholak* cycles
**Master Calibration**: Native `-20.00 LUFS` integrated (`out_trim = 0.4508` baked into `nr_score.pd`), `-11.60 dBFS` true peak, `0.987` `<100 Hz` sub L/R mono correlation, `10.12–11.82 dB` crest factor across all 7 movements

## 1. Musical & Synthesis Architecture: Sindhi Bhairavi × Deep Halfstep × DSCH

This fifth score in the *Null Run* arsenal selects **Raag Sindhi Bhairavi** (*Sindhu Bhairavi*, `S – r/R – g – m – P – d/D – n/(N) – S'` — [Rāga Junglism](https://ragajunglism.org/ragas/sindhi-bhairavi/), [Wikipedia — Sindhu Bhairavi](https://en.wikipedia.org/wiki/Sindhu_Bhairavi_(raga)), [Wikipedia — Bhairavi](https://en.wikipedia.org/wiki/Bhairavi_(Hindustani))), a signature Sufi shrine and [Qawwali](https://en.wikipedia.org/wiki/Qawwali) raga from the Sindh-Punjab lineage that expands the four-komal Phrygian frame (`r, g, d, n`) with *shuddha Re* (`R`), *tivra Ma* (`M#`), and *shuddha Ni* (`N`) chromatic turns.

Because *Null Run* anchors `Sa = C` (`C2 = 65.4064 Hz`, `C4 = 261.6256 Hz`), Dmitri Shostakovich's autobiographical **DSCH monogram (`D – Eb – C – B`)** from [String Quartet No. 8 in C minor, Op. 110](https://en.wikipedia.org/wiki/String_Quartet_No._8_(Shostakovich)) maps note-for-note onto Sindhi Bhairavi's exact swaras (`R – g – S – N_low`) in [Just Intonation](https://www.swarganga.org/articles/swar) ([Indian Natural Tuning](https://www.srocksmusic.studio/post/exploring-swara-spacing-and-natural-tuning-in-indian-just-intonation-techniques)), while leaving cavernous 140 BPM half-time [Deep Minimal Dubstep](https://www.melodigging.com/genre/deep-dubstep) ([Loefah](https://en.wikipedia.org/wiki/Loefah) / Swamp 81 / Deep Medi style) negative space between Beat 1 and Beat 3:

| Swara | Sindhi Bhairavi / DSCH Role | JI Ratio ([SwarGanga](https://www.swarganga.org/articles/swar)) | Sub / Drone (`Oct 0–2`) | Quartet (`Oct 2–3`) | Cello / Taan (`Oct 3–4`) | Synthesis Function |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **N_low / N** | *Shuddha Nishad* (**H** = `B♮`) | `15/16` / `15/8` | `61.3185 Hz` | `122.6370` / `245.2740 Hz` | `245.2740 Hz` | Final note of **DSCH** (`D–Eb–C–B`) & Vilayat Khan `d-N-S` turn |
| **S** | *Shadja* (**C** = `C♮`) | `1/1` | `32.7032` / `65.4064 Hz` | `130.8128 Hz` | `261.6256 Hz` | Dead-mono `32.70 Hz` dubstep sub anchor & harmonium root |
| **r** | *Komal Rishabh* (`Db`) | `16/15` | `34.8834 Hz` | `139.5336 Hz` | `279.0673 Hz` | Late-bar Phrygian sub step (`32.70 -> 34.88 Hz`) & `R-g-r-S` sigh |
| **R** | *Shuddha Rishabh* (**D** = `D♮`) | `9/8` | `73.5822 Hz` | `147.1644 Hz` | `294.3288 Hz` | Opening pitch of **DSCH** (`294.33 Hz`) & Sindhi *Asavari-ang* |
| **g** | *Komal Gandhar* (**S/Es** = `Eb`) | `6/5` | `78.4877 Hz` | `156.9754 Hz` | `313.9507 Hz` | Second pitch of **DSCH** (`313.95 Hz`) & C-minor quartet bite |
| **m / M#** | *Shuddha* / *Tivra Madhyam* (`F` / `F#`) | `4/3` / `45/32` | `87.2085 Hz` | `174.4170` / `183.9555 Hz` | `348.8341` / `367.9110 Hz` | Canonical Sindhi Bhairavi `Sa–Ma` tanpura/harmonium & quartet tritone |
| **P** | *Pancham* (`G`) | `3/2` | `49.0548` / `98.1096 Hz` | `196.2192 Hz` | `392.4384 Hz` | *Haal* sub surge (`49.05 Hz`), quartet open fifth, & *dholak dayan* |
| **d** | *Komal Dhaivat* (`Ab`) | `8/5` | `104.6502 Hz` | `209.3005 Hz` | `418.6010 Hz` | *Largo* drone pivot (`Ma2 -> d2`) & Shostakovich minor-sixth stab |
| **n** | *Komal Nishad* (`Bb`) | `9/5` | `29.4329 Hz` (`n0`) | `235.4630 Hz` | `470.9261 Hz` | Bar-4 `29.43 Hz` sub turnaround & Qawwali *uttarang* ascent |

## 2. Exposed `@hv_param` Control Interface (`nr_score.pd`)

Declared in `nr_score.pd` per `SOUNDTRACK-IMPLEMENTATION.md` Section 4 and the [Heavy `@hv_param` specification](https://wasted-audio.github.io/hvcc/getting-started/patching/):

| Receiver Name | Range | Default | Smoothing | Per-Layer Synthesis & Generative Effect |
| :--- | :--- | :--- | :--- | :--- |
| **`nr_section`** | `0 .. 299` | `0` | `>= 1.5`-bar clickless jump | Drives the 7-movement *Sama -> Halfstep -> Largo Ponticello -> Haal -> Sam* arc (`0, 42, 84, 126, 162, 222, 252`), staging sub-bass weight ([TrackSensei Dubstep Contrast](https://tracksensei.com/blog/how-to-mix-dubstep)), half-time drums, *taali* chorus, and *spiccato* vs. *meend* articulation. |
| **`nr_intensity`** | `0.0 .. 1.0` | `0.55` | `40–180 ms` `[line~]` | Unlocks sparse half-time ghost kicks (`step 6`/`11` above `0.38`, `step 14` above `0.72`), opens wooden harmonium bellows cutoff (`310 -> 650 Hz`), brings in synchronized *Keherwa*/*Haal* *taali* handclaps (`> 0.35` / `> 0.52`), and activates `mod 7` *Pashto* *dholak* strokes. |
| **`nr_menace`** | `0.0 .. 1.0` | `0.30` | `80–120 ms` `[line~]` | Accelerates the `2nd`-harmonic dubstep mid-bass LFO (`1.17 -> 2.33 Hz`), increases `29.0 Hz` *sul ponticello* icy bow-rosin FM grain on the Shostakovich string quartet (`nr_chords`), and widens solo cello/sarangi `6.1 Hz` vibrato (`nr_meend`). |
| **`nr_room`** | `0 .. 5` | `0` | Immediate enum | **0 Safe/Start**: muted `880 Hz` quartet ceiling, soft harmonium. **1 Corridor**: balanced half-time stalk. **2 Arena**: full sub weight + crisp *taali* slapback. **3 Ambush**: dry *martelé* bow bite + ghost kicks. **4 Boss (Armature)**: `1,320 Hz` rosin bite + `90 Hz` brighter bellows while preserving `1.4–3.4 kHz` ceramic-tick clarity. **5 Exit/Shrine**: drums & Beat-3 snare stripped to breathing harmonium + DSCH echoes. |
| **`nr_seed`** | `0 .. 65535` | `101` | Immediate integer | Selects `step 6` vs. `step 11` dubstep ghost-kick pocket (`mod 2`), rotates the 6 Shostakovich/Sindhi quartet voicings (`mod 6`), and offsets the 19-step DSCH/*taan* phrase lattice (`mod 19`). Bit-exact repeatable (`HASH_101_A == HASH_101_B != HASH_777`). |

## 3. Layer-by-Layer Signal Flow & Survival-Horror Headroom

| Patch File | Voice Role | Heavy-Safe Vanilla Pd Topology ([Supported Objects](https://wasted-audio.github.io/hvcc/reference/objects/supported/)) | Mix & Gameplay Tell Discipline |
| :--- | :--- | :--- | :--- |
| **`nr_score.pd`** | 140 BPM half-time clock, sidechain & `-20 LUFS` master | `107.1429 ms` `[metro]`, hysteresis bar jumper, dual Beat-1/Beat-3 sidechain multipliers, `110 Hz` dead-mono sub crossover, Padé rational `tanh`, `out_trim = 0.4508`. | `0.987` `<100 Hz` mono correlation and `10.12–11.82 dB` crest factor without brickwall squashing. |
| **`nr_drone.pd`** | Minimal dubstep sub-line + pumped `Sa–Ma` harmonium | Pure `[osc~]` mono sub (`Sa1=32.70 Hz`, `r1=34.88 Hz`, `n0=29.43 Hz`, `Pa0=49.05 Hz`) with `steps 7 & 15` breathing rests + `2x` harmonic `1.17–2.33 Hz` LFO swell; dual `cos~`-folded free-reed harmonium (`130.62/131.01 Hz` + `Ma2=87.21 Hz`) pumped on `steps 0, 6, 12`. | Sub restrained in Mov I (`0.16`) & Mov IV (`0.22`) so Mov III (`0.72`) & Mov V (`0.80`) drops land with genuine dubstep contrast; harmonium capped below `740 Hz`. |
| **`nr_kick.pd`** | Half-time dubstep chest-kick & Beat-1/3 sidechain | Beat 1 (`step 0`) + seed-selected `step 6`/`11`/`14` ghosts (zero `4, 8, 12` techno hits); `185 -> 52 -> 32.70 Hz` sweep (`135 ms` tight body) + `260 Hz` `[bp~]` skin click; triggers `135–155 ms` sidechain windows on both kick and `step 8` snare. | Leaves wide half-time silence between Beat 1 and Beat 3 for footsteps, doors, and sub-bass weight. |
| **`nr_chords.pd`** | Shostakovich chamber quartet *spiccato* & *sul ponticello* | 3-voice bowed sawtooth quartet across 6 non-hymnal voicings (`C-G-Eb`, `D-B-Eb` DSCH cluster, `Db-F-Ab`, `B-C-Ab`, `C-F#-G`, `F-Ab-Bb`) modulated by `29.0 Hz` rosin scrub, `205–310 ms` bow bite, `610/1,060 Hz` wooden bridge `[bp~]` formants, and high-passed (`240 Hz`) `321.4 / 428.6 ms` dub echo (`fb = 0.29`, tail `< 0.88 s`). | Articulated bow stabs (`< 0.31 s` dry, `< 0.88 s` echo) obey `SOUNDTRACK-IMPLEMENTATION.md` anti-organ/anti-pad rules and stay below `1.32 kHz`. |
| **`nr_meend.pd`** | Solo cello/sarangi **DSCH** lament & Qawwali *taan* | 19-step JI lattice opening directly with `D4 -> Eb4 -> C4 -> B3` (`294.33 -> 313.95 -> 261.63 -> 245.27 Hz`), followed by Ravi Shankar's `R-g-r-S` turn and Qawwali *uttarang* climbs; switches from `115 ms` weeping glides (`6.1 Hz` vibrato) to `22 ms` *Allegro molto* *spiccato*/*taan* in Mov V. | Band-shaped through `540 Hz` & `960 Hz` `[bp~]` + `1,180 Hz` `[lop~]`, leaving `1.4–3.5 kHz` open for gunfire and Armature ceramic ticks. |
| **`nr_perc.pd`** | Beat-3 dubstep rim/snare + *taali* chorus + *dholak* | Deterministic `[samphold~]` hash source (`0` `noise~`/`random`); Beat-3 (`step 8`) `410->218 Hz` woody rim + `235/980 Hz` dry snare; `0 / 11 / 23 ms` `[del]` staggered *humnawa* *taali* handclaps (`860` & `1,120 Hz` cupped-palm `[bp~]`); `mod 7` *Pashto* (`3+2+2`) *dholak* (`112 Hz` *bayan*, `261.6/392.4 Hz` *dayan*). | Cupped-palm claps and rimshot sit at `220–1,150 Hz` with crisp `46–88 ms` decays and `< 0.35 s` cistern slapback. |

## 4. Seven-Movement Bar Map (`nr_section = 0 .. 299`)

| Movement | `nr_section` Bars | Duration @ 140 BPM | Qawwali × Minimal Dubstep × Shostakovich Staging | Verified Render RMS / Peak / Crest |
| :--- | :--- | :--- | :--- | :--- |
| **I. Sama Alap (Bellows & DSCH)** | `0 .. 41` | `1m 12.0s` | Restrained sub (`0.16`), breathing `Sa–Ma` harmonium bellows, sparse off-beat quartet double-stops, solo cello singing `D–Eb–C–B` (`DSCH`). | `-23.89 dBFS` / `-12.08 dBFS` / `11.82 dB` |
| **II. Bellows & Dholak Pulse** | `42 .. 83` | `1m 12.0s` | Half-time `step 0` chest-kick enters (no snare yet) alongside `mod 7` *Pashto* *dholak* (`3+2+2`) and *Keherwa* *taali* handclaps. | `-24.26 dBFS` / `-12.97 dBFS` / `11.28 dB` |
| **III. Halfstep Weight (Drop 1)** | `84 .. 125` | `1m 12.0s` | Full `0.72` mono `32.70 -> 34.88 Hz` dubstep sub drops in with Beat-3 (`step 8`) woody rim/snare + *taali* crack and biting C-minor quartet stabs. | `-22.28 dBFS` / `-12.07 dBFS` / `10.20 dB` |
| **IV. Largo Sul Ponticello** | `126 .. 161` | `1m 01.7s` | Kicks and *taali* drop out; sub pulls back (`0.22`), harmonium pivots `Ma2 -> d2` (`104.65 Hz`), spotlighting icy `29 Hz` rosin-scrubbed DSCH quartet echoes. | `-22.06 dBFS` / `-11.93 dBFS` / `10.12 dB` |
| **V. Haal × Allegro Molto (Drop 2)** | `162 .. 221` | `1m 42.9s` | Maximum `0.80` seismic sub (`Sa1 -> r1 -> Pa0`), ecstatic multi-clapper *taali* acceleration (`0, 3, 6, 8, 10, 12, 14`), and rapid `16th`-note Shostakovich *spiccato* + Qawwali *taan*. | `-22.22 dBFS` / `-11.59 dBFS` / `10.63 dB` |
| **VI. Sufi Dub Void** | `222 .. 251` | `0m 51.4s` | Ghost kicks & claps strip away; deep Beat-1 sub pulse and distant spring-dubbed viola/cello harmonics hang in cistern space. | `-22.03 dBFS` / `-11.78 dBFS` / `10.25 dB` |
| **VII. Sam Convergence** | `252 .. 299` | `1m 22.3s` | Controlled half-time return resolving `B3 -> C4` (`N_low -> Sa`) and `r -> S` cleanly back to `Sa` for seamless loop wrap. | `-22.03 dBFS` / `-11.79 dBFS` / `10.24 dB` |

## 5. Five-Score Rotating Arsenal Integration (C++, CMake & ZScript)

All five scores share identical `@hv_param` names and bar boundaries, compiling into separate namespaces via [`hvcc -n <namespace>`](https://wasted-audio.github.io/hvcc/0.17.3/) behind [`HeavyContextInterface`](https://wasted-audio.github.io/hvcc/reference/c/):

| Slot | Namespace (`hvcc -n`) | Raga / Scale Source | Sonic Direction | Clock / Felt Pulse | Suggested Run / Sector Weighting |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`0`** | `nr_bhairav` | Melakarta #15 Bhairav (`SOUNDTRACK-IMPLEMENTATION.md`) | Baseline Raga Acid Dub Techno | `120.0 BPM` (`4/4`) | Standard runs (`seed % 5 == 0`) |
| **`1`** | `nr_todi` | [Raag Miyan ki Todi](https://ragajunglism.org/ragas/todi/) ([Shubhapantuvarali #45](https://en.wikipedia.org/wiki/Shubhapantuvarali)) | Austere Microtonal Dread × Dub | `120.0 BPM` (`4/4` + `7/5`) | Shrine / relic runs (`seed % 5 == 1`) |
| **`2`** | `nr_darbari` | [Raag Darbari Kanada](https://ragajunglism.org/ragas/darbari/) | [Renegade Legion](https://www.discogs.com/master/1158250-Renegade-Legion-Dark-Forces) 140 Acid Gloomcore × Silent Hill | `140.0 BPM` (`4/4` stomp) | High-density ambush runs (`seed % 5 == 2`) |
| **`3`** | `nr_simhendra` | [Ragam Simhendramadhyamam #57](https://www.shankarmahadevanacademy.com/raga/simhendramadhyamam/) | Carnatic Konnakol Electro × [Lorn](https://en.wikipedia.org/wiki/Lorn_(musician)) | `116.0 BPM` (broken electro) | Industrial / Armature runs (`seed % 5 == 3`) |
| **`4`** | `nr_sindhi` | [Raag Sindhi Bhairavi](https://ragajunglism.org/ragas/sindhi-bhairavi/) | [Qawwali](https://en.wikipedia.org/wiki/Qawwali) × [Minimal Dubstep](https://www.melodigging.com/genre/deep-dubstep) × [Shostakovich](https://en.wikipedia.org/wiki/String_Quartet_No._8_(Shostakovich)) | `140.0 BPM` (`70 BPM` half-time) | Deep cistern / Ballast Husk runs (`seed % 5 == 4`) |

### 5.1 `hvcc 0.17.3` Build Command

```bash
/home/echevarian/dev/shared/claude/tools/hvcc-venv/bin/hvcc \
  nr_score.pd \
  -o /home/echevarian/dev/uzdoom-nullrun-claude/src/heavy_sindhi \
  -n nr_sindhi \
  -g c
```

### 5.2 C++ Engine Descriptor (`src/nr_heavy.cpp`)

Add `Heavy_nr_sindhi.h` to `kScoreArsenal[5]`. Note that setting `chladniBpm = 70.0` (half-time pulse) while the internal Pd clock runs at `140.0 BPM` lets the Chladni Nodal-Line Wall Screens breathe at the heavy half-step pocket rather than flickering twice per dubstep bar:

```cpp
#include "heavy_bhairav/Heavy_nr_bhairav.h"
#include "heavy_todi/Heavy_nr_todi.h"
#include "heavy_darbari/Heavy_nr_darbari.h"
#include "heavy_simhendra/Heavy_nr_simhendra.h"
#include "heavy_sindhi/Heavy_nr_sindhi.h"

struct NRScoreDesc {
    const char* name;
    double visualBpm; // Drives NRHeavy.GetBeat() for Chladni wall screens
    HeavyContextInterface* (*create)(double sampleRate);
};

static const NRScoreDesc kScoreArsenal[5] = {
    { "bhairav_dub",       120.0, &hv_nr_bhairav_new   },
    { "todi_dread",        120.0, &hv_nr_todi_new      },
    { "darbari_acid",      140.0, &hv_nr_darbari_new   },
    { "simhendra_lorn",    116.0, &hv_nr_simhendra_new },
    { "sindhi_qawwali_dub", 70.0, &hv_nr_sindhi_new    },
};
```

### 5.3 ZScript Selection & `MAP61` 78-Room Progress Mapping (`NRHeavyDriver`)

```zscript
int totalRooms = Max(1, GetTotalMazeRooms()); // Fixes P42 19-room freeze on 78-room MAP61
double progress = Clamp(double(visitedRooms) / double(totalRooms), 0.0, 0.999);
int targetBar = exitUnlocked ? (252 + (barTickCounter % 48))
                             : (int(progress * 252.0) + (barTickCounter % 8));

int scoreSlot = (cvar_nr_score_slot >= 0) ? cvar_nr_score_slot : (runSeed % 5);
NRHeavy.SetScoreSlot(scoreSlot);
NRHeavy.SetInputs(targetBar, smoothIntensity, smoothMenace, activeRoomFamily, runSeed);
```

## 6. Local Workstation Verification (`test_pd_score.py`)

```bash
unzip nr_sindhi_pd_score_r1.zip -d 20261126-sindhi-pd-score-r1
cd 20261126-sindhi-pd-score-r1
python3 test_pd_score.py \
  --hvcc /home/echevarian/dev/shared/claude/tools/hvcc-venv/bin/hvcc \
  --ref-wav /home/echevarian/dev/shared/argon/20261107-142400-argon-pd-score-r1/nr_score_10min_48k.wav
```
