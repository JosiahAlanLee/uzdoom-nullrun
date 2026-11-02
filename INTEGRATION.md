# Null Run fork integration (2026-11-02)

Local branch `codex/nullrun-integration` combines `codex/depth-postprocess`,
`deepseek/actor-shadow-columns` (including ca3d2f8), and
`codex/living-surfaces`, starting from the local 5.0.3 import on `main`.

## Repairs found during integration

* The OpenGL shadow-map path did not set `ActorCasterCount`; Vulkan's generic
  postprocess path did. Set the native OpenGL uniform as well.
* The original wall-only light selection omits lights in convex rooms that
  have no back-facing one-sided wall in range. When actor shadows are enabled,
  include those lights too, honoring `NoShadowmap`, in both GPU map selection
  and CPU sprite lighting. With the actor cvar off the original selection is
  retained. The one-lamp corridor exposed this: before the repair its stat
  showed one caster but zero shadowmapped lights.
* Do not create/upload the actor buffer for an empty caster list. OpenGL does
  not bind/read it; Vulkan supplies the already existing light buffer as the
  unused descriptor. Count zero prevents shader reads. Disabling does not
  allocate a caster buffer or scan actors; disabling after use retains its
  allocation for reuse but performs no upload.
* Break equal-distance cutoff ties using actor spawn order.
* `FinishUpdate` used `Clock` rather than `Unclock`, yielding nonsensical
  negative shadow upload times. Correct that diagnostic timer.
* Model clips now use inclusive keys and an N/fps loop period, including the
  final-to-loop-key interpolation interval. One key no longer divides by
  zero. Nonpositive rates hold the starting pose. See
  `tests/model-animation/README.md` for the contract and regression command.

Bindings: bones 7, actor columns 8; living surfaces has no SSBO binding.
GLDEFS depth/fog options and the simulationtexture parser occupy separate
branches of the parser. Fog/depth requires an enabled requesting postprocess;
simulation work requires simulationtexture declarations. Actor shadows default
false and additionally require the existing shadow-map option. Nothing is
activated in the cistern package by default.

## Local runtime and evidence

`/home/echevarian/dev/shared/codex/nullrun-fork-integration-20261102/`
contains `runtime-binary/`, private shared libraries, the copied v8 slice in
`candidate-integrated/` with its own `run.sh`, build scripts/logs, raw
screenshots, recordings, input logs and `REVIEW.md` / `PLAYTEST.md`.

The features-off ordinary-input route reaches the outfall exit. Five views
match an unchanged source-built 5.0.3 exactly when material animation time is
controlled in the capture harness. The distributed 5.0.3 binary has small
pixel differences in the slice comparison; a separate actors-off/native-
shadowmaps-on fixture comparison failed because the baselines rendered black.
Those results are not promoted to a full equivalence claim; that distinction is preserved in the reports. GPU shadow
columns render on OpenGL and Vulkan, and the IQM viewer holds a one-key heap.
The evidence report lists test-plan gaps rather than claiming all 15 cases
fully passed. In particular distributed-binary pixel identity and minimum-spec hardware
remain open. A linked-portal-adjacent light/toggle smoke test ran without
portal-demotion warnings or a crash; inherited portal displacement limitations
are not repaired by this branch. Fog and living surfaces retain their existing OpenGL-only limitations.
