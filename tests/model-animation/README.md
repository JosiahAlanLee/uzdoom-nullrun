# Decoupled model loop sampling

`firstFrame`, `lastFrame` and `loopFrame` refer to inclusive native model keys.
A looping N-key clip takes N/fps seconds: the last key interpolates back to
`loopFrame` for one interval. An introductory range runs from `startFrame`
through the last key, then repeats `loopFrame` through the last key.
`startFrame` may be fractional when resuming or changing rate; it does not
restrict the repeating range. One key holds the same pose for every interval.
A non-looping clip clamps at its last key. Zero or negative rates hold
`startFrame`, preserving the existing stopped-rate contract. Times before
`startTic` sample the starting pose; `calcFrames` separately blends the saved
previous pose during a transition.

Do not append a duplicate closing key unless a deliberate hold is desired:
that key now contributes an ordinary interval. Existing assets that included
an extra key to work around the old zero-period bug gain that interval.

Run `python3 tests/model-animation/regression.py`. It compiles the production
sampling functions and native structs, with undefined-behavior and floating
point divide-by-zero sanitizers, then checks frame pairs, fractions, periods,
one key, two identical-pose key indices, introductory/resumed ranges,
non-looping completion, nonpositive rate and transition blending.
