# OSC bus and beat clock: disabled after cross-vendor review

The DeepSeek implementation of ENGINE #9/#10 is retained as review material.
It is not compiled, registered with ZScript, called from gameplay, or exposed
through shader uniforms. There is no opt-in cvar in the engine for this feature.
Do not add these files back to a runtime until the failures below are repaired
and the live acceptance tests have passed.

The original submission truncated four existing engine files, duplicated a
cvar definition, and used the wrong FindCVar signature. Those build issues were
repaired in separate commits; the candidate then compiled and linked. Runtime
review still failed:

- Isolated ASan/UBSan probes accepted 4,000 of 20,000 malformed packets.
- The encoder's `iii` reply failed its own decoder; string padding is inconsistent.
- Nonblocking socket setup failures are unchecked, oversized packets are not
  detected, and nonfinite/out-of-range numeric inputs reach unsafe conversions.
- Clock probes showed backward beat motion and compounded correction from
  120 to 400 BPM, contradicting the claimed continuity and 3% correction bound.
- The example handler shadows `level` and applies abrupt light pulses. It has
  no photosensitivity clearance. The Python sender fails during CLI setup.

The final change removes all integration into existing engine source and shader
code. Original TESTS.md, CHECKS.md and protocol docs remain explicitly marked as
unverified review material with known errors. No runtime safety, FPS, pixel
parity, GL/Vulkan startup, audio or Gorgon interoperability claim is made.

Full local evidence, source probes, frame trace, build logs and per-part verdicts:

`/home/echevarian/dev/shared/codex/engine-9-10-event-bus-20261103/`

Start with REVIEW.md and VERIFIED.md there. The submitted protocol is a useful
address-space sketch, not a supported Gorgon wire contract.
