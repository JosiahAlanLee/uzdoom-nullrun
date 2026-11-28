# Design & Integration Notes — Raag Miyan ki Todi Score (`20261126-todi-pd-score-r1`)

## 1. Why Raag Miyan ki Todi (`S r g M# P d N S'`)?

The P42 score uses **Raag Bhairav** (`1/1, 16/15, 5/4, 4/3, 3/2, 8/5, 15/8`), whose bright *shuddha Ga* (`5/4` major third) and stable *shuddha Ma* (`4/3` perfect fourth) give its dub chords a regal, consonant core.

**Raag Miyan ki Todi** ([Rāga Junglism — Raag Todi](https://ragajunglism.org/ragas/todi/), pitch-class equivalent to Carnatic Melakarta #45 [Shubhapantuvarali](https://en.wikipedia.org/wiki/Shubhapantuvarali)) replaces both central pillars while keeping the `Sa–Pa` (`65.41 Hz` / `98.11 Hz`) sub-techno foundation intact:

- **Ati-komal Re (`256/243`), ati-komal Ga (`32/27`), and ati-komal Dha (`128/81`)** ([SwarGanga — Swar Ratios](https://www.swarganga.org/articles/swar)) form an internally pure Just Intonation lattice (`d / r = 3:2` exact fifth, `d / g = 4:3` exact fourth) displaced downward against `Sa` and `Pa`.
- **Tivra Ma (`45/32`)** introduces a sharp-fourth tritone against `Sa`, opening two 296-cent augmented-second chasms (`g -> M#` and `d -> N`) flanked by semitone clusters (`S–r`, `M#–P–d`, `N–S'`).
- **Gujiri Breakdown Pivot (Movement IV, bars `126..161`)**: Traditional Todi *aroha* skips `Pa` (`S r g M# d N S'`), touching `Pa` only in oblique descent. In Movement IV, `nr_drone`, `nr_chords`, and `nr_meend` suppress `Pa` altogether, shifting String 1 of the tambura to `tivra Ma1` (`91.98 Hz`) so *Gujiri Todi* emerges naturally during quiet maze exploration.
- **Misra & Khanda Chapu Polymeter in `nr_perc.pd`**: `E(5,16)` and `E(9,16)` Euclidean FM valve triggers are cross-accented by deterministic `mod 7` (*Misra Chapu*, `3+2+2`) and `mod 5` (*Khanda Chapu*, `2+3`) step cycles, keeping all transients `< 55 ms` and leaving the `1.2–3.5 kHz` band open so mob tells, doors, shots, and the Armature's ceramic tick remain unmistakable.
- **Tight Dub Chords (`< 1.0 s` tail)**: `nr_chords.pd` voices six non-triadic quartal/tritone clusters with `4 ms` attack, `115 ms` stab decay, and `0.36` feedback on `375 / 250 / 312.5 ms` stereo taps — crisp Basic Channel / *Half-Life* metallic space that never blurs into organ sustain.

## 2. A/B Clip Map (`nr_ab_bhairav_vs_todi_48k.wav`)

Note on provenance: because `/home/echevarian/dev/shared/argon/20261107-142400-argon-pd-score-r1/nr_score_10min_48k.wav` was not uploaded to the sandbox session, Segment A in `nr_ab_bhairav_vs_todi_48k.wav` is a loudness-matched `48 kHz` Raag Bhairav reference proxy synthesized from the P42 Bhairav specification (`1/1, 16/15, 5/4, 4/3, 3/2, 8/5, 15/8`), while Segment B is rendered directly from the compiled Todi `.pd` patches. Run `python3 test_pd_score.py --local-ab` on your workstation to splice directly against `nr_score_10min_48k.wav`.

- `0:00.0 – 0:08.0`: Movement I (**ALAP**) — Raag Bhairav (`Ga = 5/4`, `Ma = 4/3`)
- `0:08.2 – 0:16.2`: Movement I (**ALAP**) — **Raag Miyan ki Todi** (*ati-komal* `g`/`d` *andolan* + jawari)
- `0:17.0 – 0:25.0`: Movement III (**GAT 1**) — Raag Bhairav dub chords + lead
- `0:25.2 – 0:33.2`: Movement III (**GAT 1**) — **Raag Miyan ki Todi** tritone/quartal dub chords + `r–g–r–S` acid-sarangi
- `0:34.0 – 0:42.0`: Movement V (**JHALA**) — Raag Bhairav climax
- `0:42.2 – 0:50.2`: Movement V (**JHALA**) — **Raag Miyan ki Todi** fast 16th `Sa4`/`Sa5` *chikari* + Chapu/Euclidean drive

## 3. One-Command Local `hvcc` Compile & Verification

```bash
# 1. Run allowlist, port-type, and hvcc 0.17.3 compile check:
/home/echevarian/dev/shared/claude/tools/hvcc-venv/bin/python test_pd_score.py

# 2. Or invoke hvcc directly:
/home/echevarian/dev/shared/claude/tools/hvcc-venv/bin/hvcc nr_score.pd -o /tmp/nr_todi_hv -n nr_score
```
