# Arms r5 dimensional gate

This job stops at incompatible physical inputs, rather than selecting an
unannounced body proportion or stretching a weapon/arm to make contact.

Run with `OPENBLAS_NUM_THREADS=1`:

1. `python tools/arms-r5/feasibility.py OUTPUT` reads v3 and the v1.6-rc2 weapon
   IQMs; reuses r4's forward-axis convention. It measures body scale factors,
   weapon dimension-factor intersections, and a generous centreline gun-reach
   bound. The assertions verify the reported incompatibilities, not successful
   poses. No source assets are modified or fitted.
2. `python tools/arms-r5/build.py OUTPUT` hardlinks the specified v1.6-rc2 base
   trial and live source, rebases only its own paths by staged replacement,
   verifies unchanged packages/binaries/ini/load lists. It ships no r5 model.
3. `python tools/arms-r4/plain.py OUTPUT` reuses r4's private audio/native input
   launcher smoke. Follow its GPU/playtest/12GiB process guard requirements.
4. `python tools/arms-r5/finish.py OUTPUT` writes explicit incomplete status,
   preserves old notes, appends the feature ledger, refreshes SHA256SUMS.

The required OUTPUT for this job is
`/home/echevarian/dev/shared/codex/nullrun-combined-20261104/arms-r5`.
No render, pose-sheet, clip, frame-angle or screen-framing pass is fabricated.
See OUTPUT/OPEN.md for the measurements requiring a requester decision.
