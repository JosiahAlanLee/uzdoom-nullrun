# Design & Arsenal Notes — Raag Darbari Kanada (`20261126-darbari-pd-score-r1`)

## 1. Concept: 140 BPM Renegade Legion Gloomcore × *Silent Hill* Generative Layering

- **Nocturnal Raag Choice — Raag Darbari Kanada (`S R g m P d n S'`)**:
  Known across Hindustani performance as the definitive late-night (*Ratri*) raga of grave weight ([Rāga Junglism — Raag Darbari](https://ragajunglism.org/ragas/darbari/)), Darbari tilts downward into *mandra saptak* (`Sa1 = 32.70 Hz`, `komal Ni1 = 58.14 Hz`) and centers on two congruent 90.2-cent (`256/243`) oscillations: `(m) g m R` (`147.16 <-> 155.04 Hz`) and `(n) d n P` (`196.22 <-> 206.72 Hz`). Unlike Bhairav (`Ga = 5/4`) or Todi (`tivra Ma = 45/32`), Darbari's natural-minor skeleton sagged by *ati-komal* `g` (`32/27`) and `d` (`128/81`) ([SwarGanga — Swar Ratios](https://www.swarganga.org/articles/swar)) maps directly onto 1995–96 Frankfurt gloomcore ([Renegade Legion — *Dark Forces* / *Torsion*, Dance Ecstasy 2001](https://www.discogs.com/master/1158250-Renegade-Legion-Dark-Forces)) while giving its TB-303 glides a vocalic weeping pull.
- **Fog World <-> Otherworld Generative Layering ([Unbound Acoustics — *Silent Hill*](https://img-journal.unibo.it/article/download/21426/22095))**:
  Rather than treating `nr_intensity` and `nr_menace` as simple volume faders, every layer morphs acoustic state:
  - **Idle / Stealth (`nr_intensity < 0.32`, low `nr_menace`)**: `nr_kick` drops to half-time and closes `[lop~]` down to `92 Hz` like a boiler pounding behind thick concrete; `nr_chords` plays clean (`14 kHz` `[samphold~]`) detuned wire plucks; `nr_drone` groans slowly on `Sa1/Ni1` and `Re–ga`/`Pa–dha`.
  - **Pursuit / Combat (`nr_intensity >= 0.65`, high `nr_menace`)**: `nr_kick` opens `[lop~]` to `327 Hz` with heavy overdrive, `214.3 ms` warehouse rumble, and `step 14/11` *Torsion* double-stomps; `nr_chords` crushes down to `5.2 kHz` 90s sampler grit; `nr_meend` drives a `Q = 4.4` weeping 303 sequence and unlocks *kakali Ni* (`15/8 = 245.27 Hz`) above `menace = 0.78`; `nr_perc` ramps deterministic `[samphold~]` radio-static/steam scrapes (`> 3.9 kHz`) alongside `13.7 ms` comb-resonated sheet-metal slams and `140 BPM` threshing-machine alloy clatter ([Energy Flash Gloomcore Archive](http://energyflashbysimonreynolds.blogspot.com/2015/04/)).

## 2. Three-Pair A/B Clip Guide (`nr_ab_darbari_gloomcore_48k.wav`)

- **Pair 1 (`0:00.0 – 0:16.2`) — Arsenal Contrast**:
  - `0:00.0 – 0:08.0`: P42 Raag Bhairav proxy (`120 BPM`, `Ga = 5/4` dub-acid)
  - `0:08.2 – 0:16.2`: **Raag Darbari Kanada** (`140 BPM`, *Weeping Waste* Gat 1)
- **Pair 2 (`0:17.0 – 0:33.2`) — Real-Time *Silent Hill* Layering Inside Identical Section (`GAT 1`)**:
  - `0:17.0 – 0:25.0`: **Fog Stealth** (`intensity = 0.20, menace = 0.22, room = 0`) — behind-the-wall `92 Hz` thud + misty wire plucks
  - `0:25.2 – 0:33.2`: **Otherworld Stomp** (`intensity = 0.96, menace = 0.90, room = 2`) — full 140 BPM gloomcore stomp + weeping 303 + sheet-metal clangs & static
- **Pair 3 (`0:34.0 – 0:50.2`) — Morning vs. Midnight Climax**:
  - `0:34.0 – 0:42.0`: Morning **Raag Miyan ki Todi** Jhala (`120 BPM`)
  - `0:42.2 – 0:50.2`: Midnight **Raag Darbari Kanada** *Torsion* Jhala (`140 BPM` octave-jumping `Sa2/Sa4` acid + clatter)

## 3. Workstation `hvcc` Namespace Compile Command

```bash
/home/echevarian/dev/shared/claude/tools/hvcc-venv/bin/python test_pd_score.py
# Or build directly with namespace `nr_darbari` for the multi-score arsenal:
/home/echevarian/dev/shared/claude/tools/hvcc-venv/bin/hvcc nr_score.pd -o /tmp/nr_darbari_hv -n nr_darbari
```
