# Switchable player lamp (fog round 3)

Base: fog round 2 `5a44746`; the requested DQS/rim round-2 branch was absent
at the start. Package the overlay with `make_fixture.py BASE_LOOP_LOGIC OUTPUT`.
It contains the stock-compatible lamp actor/controller, CVARINFO, an Options
submenu and a single patched `weapon.zs` include from the supplied loop build.
That include adds the same 0–18 pixel fatigue drop consumed by the gun mount;
all original Transit actions, ammo, firing and service behavior remain.

`nr_lamp_mode`: 1 Transit pilot (default), 2 head lamp, 0 none. Changes take
effect live, retaining the same actor. Pilot requires the Transit; head works
with any weapon. `nr_lamp_radius` defaults to 256 map units and is clamped to
96–320. Warm RGB (32,23,14), attenuated broad spotlight, inner 35°, outer 105°.
It is deliberately weak relative to existing room lamps. A 50-tic gain ramp
softens on/off/death. Head ignores gun weight drift/recoil offsets, while the
pilot consumes muzzle animation, weapon bob/lowering and physical fatigue.
Both mounts smooth camera/impact motion; the lag is an intentional feel cost.

Four cascaded 0.75 Hz one-pole filters smooth carrier-relative mount position and world orientation at
35 Hz. Angle stages wrap across ±180° and limit their first-stage slew to
60°/s. Gain fades if the lagged source trails farther than 64 units, rather
than snapping it to the player. There is no reset at room/sector boundaries.
This filter attenuates higher frequencies; it is **not** a brick-wall promise
that arbitrary inputs have exactly zero energy above 2 Hz. Maximum fatigue
contains 3.597222 Hz yaw and 2.819444 Hz pitch; verify.py independently measures
-54.60 / -46.83 dB amplitude transfer. Native captures and fitted traces are
required evidence in addition to those numbers.

The engine recognizes only a standalone `NRPlayerLamp` whose `master` is the
active camera actor. It reserves FogPositions/FogColors slot 4 outside the
four room-ranked/faded slots. The fifth slot supplies a fifth six-face IQM
atlas row, surface shadow uniforms, actor-column replacement and fog cone/
visibility sampling. Dark/disabled lamp colors omit atlas drawing. Unrelated
owned lights and spotlights remain excluded from room ranking. Stock loads
only the lamp overlay, retaining a regular dynamic light and native plain fog.
OpenGL model shadows remain opt-in; no Vulkan/GLES implementation is implied.

Geometry matters: a light at the eye cannot project a wholly rear occluder
onto a wholly forward wall. The side approach and turn toward a rear shadow
must be evaluated separately from that impossible arrangement. A visible
shadow is not automatically proof that the body was still invisible.

The trial uses `load-order.json` directly in run-fork.sh, including BOTH
anti-shafts.pk3 and player-lamp.pk3. run.sh reads load-order-stock.json, omitting
the fork-only fog shader and including the stock-compatible lamp. Do not build
a fork play copy from a stock manifest. Round 1's missing-overlay play copy is
not evidence of Josiah's reaction to the anti-shafts shader.

Detailed measured results, review footage and remaining acceptance items:
`/home/echevarian/dev/shared/codex/fog-round3-20261103/VERIFIED.md`.

The final mount filter operates on target minus player.Pos, then adds current
player.Pos back. It filters gun/head jitter without leaving the source behind
a running carrier. Initial absolute-world captures are superseded for lamp-on
behavior; baseline and none are unaffected. New acceptance names start final-.
Independent constant-motion tests keep the authored offset exactly, while the
old filter trails over100 units at4 units/tic. Gross carrier translation is
not band-limited: the frequency guarantee concerns mount tremor, and finite
captures cannot certify arbitrary camera cuts.

The final pilot emitter is clamped to2 units before an opaque wall by a short
eye-to-mount trace (ignoring actors). A 25.6-unit muzzle can otherwise extend
beyond the player collision radius and leak into a neighboring room. The
accepted pilot sweep is verified-pilot-sweep; final-pilot-sweep predates this
guard. Head at rest is co-located with the eye and requires no trace.
