Explicit engine address-space limit: 12 GiB soft and hard, authorized by Josiah 2026-11-05. The live supervisor retains its existing 8 GiB soft limit. Plain launchers set `ulimit -v 12582912` immediately before engine exec; their Python helper subshells retain 8 GiB. No engine child uses RLIM_INFINITY.

`apply.py` updates an artifact's live/chain.py and trial/run{,-fork}.sh using staged replacements and preserves executable modes. It does not clone artifacts or alter assets, cvars, guards, load orders or the host limit. Current artifacts: shared/codex/nullrun-combined-20261104/shells-r2-1 and magmace-lit-r1. The original shells-r2 stays unchanged as the base.

The earlier Chladni assembly patch lifted the game child's cap to unlimited. That was a resource-limit change and was not properly surfaced in its required handoff/playtest/open reports. This patch replaces that behavior with the explicit authorized limit. Future changes to resource limits, guards or defaults must appear in the first report line.

Measurement and launcher evidence are in shells-r2-1/CAP-RESULTS.json and cap-results/, including actual /proc limits, kernel VmPeak/VmHWM, native tics, commands and mapping snapshots. Measurements distinguish virtual address reservations from resident memory. No safety or luminance checks are part of this correction.
