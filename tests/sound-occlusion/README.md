# Spatial sound occlusion

`snd_occlusion` defaults false. With it off, there are no acoustic floods,
traces, filter allocations or filter updates (only the feature guards). EFX and
`snd_efx` must be available. Music, UI and nonspatial/ATTN_NONE audio bypass it.
`snd_occlusion_strength` defaults .4, clamped 0..1; 1 is stronger transmission loss.
This changes the audible mix only, never LastHeard, noise alerts or gameplay AI.

Enabled: one listener-sector Dijkstra flood every four simulation tics is shared
across voices, bounded at 2048 visits/32768 boundary inspections. Two-sided
boundaries cost .015; a closed aperture adds 1.1, diminishing quadratically to
zero at a 64-unit opening. ML_SOUNDBLOCK adds .75. A per-voice geometry-only trace
adds mild corner loss to indirect open routes. Costs cap at 1.7 before the strength multiplier. Source traces
refresh about every four tics; gain=exp(-cost), gainHF=exp(-3*cost), eased with a
160ms exponential time constant on existing sounds. New sounds start with the
current transmission before playback. Separate direct and wet filters preserve
native underwater direct filtering while preventing reverb from bypassing a
closed door. Filters are destroyed when sources stop or the option is disabled.
`snd_occlusion_debug` logs target/smoothed cost, gains and query microseconds.

This is an approximation: no material thickness, acoustic ray bounce, actor/prop
blocking, portal-space diffraction or retargeting of the perceived source to a
doorway. Different linked portal groups bypass the approximation. Budget-exhausted
or disconnected sectors receive the capped loss. Large sector boundaries and
3D floors are approximated by the graph plus the direct geometry trace.

Generate the integration fixture:

```
python3 tests/sound-occlusion/make_fixture.py /your/private/output
```

Load `acoustics-fixture.pk3` last over the Loop v7 MAP46 package order. It creates
no map/content replacement, but deliberately freezes the listener and suppresses
other AI/music for measurement. `netevent r3_start` runs a 23-second sequence:
closed gate 4601, opening at 6s, open at 10s, then same-room cues from 16s.
Both lane doors start closed. It replays authored v7/search (Armature search
creak/mutter), wp/transit/fire and loop/tick through native positional SFX, plus
seeded broadband probes and a UI sync chirp. This proves acoustic routing, not
unassisted combat, noise-alert semantics or the quality of generative scoring.
Use the private OpenAL wave writer, the playtest sentinel and root GPU flock.

A/B WAVs, 10fps clips, measured spectra, calibrated v2.1 safety, native launcher
checks and GL/Vulkan/DQS regression evidence are recorded under:
`/home/echevarian/dev/shared/codex/engine-combined-r3-20261104/`.
