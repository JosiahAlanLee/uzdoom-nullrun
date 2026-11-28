# OSC event bus and beat clock (protocol 2)

The bus defaults OFF (`nr_osc_port 0`, not archived). Enable it explicitly on a
free session port. It binds 127.0.0.1; `nr_osc_bind_any` is a warned escape hatch.
There is one recipient, updated only by accepted packets. A client must keep its
sending socket open to receive replies. `nr_osc_send_port` overrides the recipient
with a fixed loopback destination; it does not require a handshake first.

Send `/nr/hello` with no arguments. Expect `/nr/hello_ack iis` (version, run ID,
engine version) and `/nr/game/map_load sii` (map, run ID, session) in a level.
Enable the desired gameplay bits with `/nr/cvar/nr_osc_events i 63`.
`tests/osc/client.py` is a stdlib example using one ephemeral socket.

Only `nr_osc_events`, `nr_clock_tempo`, `nr_clock_beatsperbar` and
`nr_clock_running` are writable over OSC. C++ mods may flag further cvars
`CVAR_NROSC`; type matching, NOSET and CHEAT gates still apply. No receive path
executes console command text. Network events call mod `NetworkProcess` handlers
with integer args, `IsManual=false` and the console player. Handlers are not
sandboxed: the bus limits their call frequency, not their execution cost or effects.

Clock session: hello, optional beatsperbar/tempo, seek/beat, transport start,
periodic beat/phase anchors less than 2 seconds apart, transport stop keepalives,
unsubscribe. Absolute beats are zero based; bars are one based. Ordinary anchors
correct drift through bounded tempo bend; explicit seek/bar starts a new run and
may reposition. Transport seconds measure running wall time since the run anchor.

Two viewpoint vec4s expose (phase, barBeat, bar, effective BPM) and
(beatsPerBar, running, external, 0). Two-dimensional passes see zeros. With the bus off both vectors and all native clock getters are zero; the
clock performs no frame work. While enabled, getters and scene vectors share
one published frame snapshot. No existing shader uses these new inputs.

Outbound gameplay mask: 1 map_load `sii` (map/run/session), 2 kill `si`
(class/tid), 4 player_damage `iisi` (player/damage/type/health), 8 state `sis`
(class/tid/state), 16 room_enter `ii` (player/sector), 32 player_died `i`.
ZScript `NR_OSC.SendEvent(name,a,b,c)` sends `/nr/script/<name> iii` independently
of that mask. Untagged actor IDs are zero and are not stable unique identities.
Queue overflow discards the oldest state report. UDP delivery is not reliable.

`/nr/status` returns `iiiiiiiff`: accepted, rejected, droppedIn, droppedOut,
queue occupancy, kernel pending-byte peak, flags, beat, tempo. Flags are running,
external, enabled, recipient at bits 0..3. Status resets the pending-byte peak.
See SPEC-DEVIATIONS.md for corrections to the v2 normative source.

## Complete Gorgon wire contract (spec v2 §12)


This table is the wire contract for Josiah's tracker. G = Gorgon → engine,
E = engine → Gorgon. "Rate" is the engine's per-address wall-time limit (§10.2);
there are no other delivery guarantees (UDP: loss and reordering are possible —
the clock tolerates both, §8).

| dir | address | typetag | arguments (units, ranges) | when / rate |
|---|---|---|---|---|
| G | `/nr/hello` | (none) | — | handshake; E replies `hello_ack` + (if in level) `map_load`. Registers G as recipient. |
| G | `/nr/subscribe` | (none) | — | claim recipient (explicit). |
| G | `/nr/unsubscribe` | (none) | — | release recipient; E stops sending. |
| G | `/nr/status` | (none) | — | query; E replies `/nr/status`. |
| G | `/nr/cvar/<name>` | `i` or `f` or `s` | exactly 1 arg; cvar must be OSC-writable (§7) | sets a whitelisted cvar. |
| G | `/nr/event/<name>` | 0..3 × `i` | int32 ×3 (zero-filled) | dispatched to mods' `NetworkProcess`, in level only. |
| G | `/nr/clock/tempo` | `f` | BPM, 20..400 | authoritative tempo; beat continuous; resets drift bend. |
| G | `/nr/clock/beat` | `f` | absolute beat, 0 ≤ b < 2^24 | drift-correction anchor (±0.5-beat window; never moves the beat backwards). |
| G | `/nr/clock/phase` | `f` | phase within beat, [0,1) | like `beat`, attached to G's beat counter. |
| G | `/nr/clock/seek` | `f` | absolute beat, 0 ≤ b < 2^24 | explicit reposition (new run). |
| G | `/nr/clock/bar` | `i` | 1-based bar, 1..2^24 | re-sync bar, keeps beat-within-bar (repositions). |
| G | `/nr/clock/transport` | `i` or `s` | `i`: 0/1; `s`: `"start"`/`"stop"` | start/stop; refreshes clock liveness even when unchanged. |
| G | `/nr/clock/beatsperbar` | `i` | 1..64 | bar length; no repositioning, not a liveness signal. |
| E | `/nr/hello_ack` | `iis` | protocol version (2), run id, engine string | reply to `hello`; ≤ 16/s |
| E | `/nr/status` | `iiiiiiiff` | accepted, rejected, droppedIn, droppedOut, queueOcc, peakKernel, stateflags, beat, tempo | reply to `status`; ≤ 16/s |
| E | `/nr/game/map_load` | `sii` | map name, run id, session | on `WorldLoaded` (also re-sent with `hello_ack`); ≤ 4/s |
| E | `/nr/game/kill` | `si` | class name, tid (0 = untagged) | non-player actor dies; ≤ 64/s |
| E | `/nr/game/player_damage` | `iisi` | player (0-based), damage HP, damage type, health after | player takes damage; ≤ 100/s |
| E | `/nr/game/player_died` | `i` | player (0-based) | player dies; ≤ 64/s |
| E | `/nr/game/state` | `sis` | class, tid, state name | actor state change; ≤ 60/s |
| E | `/nr/game/room_enter` | `ii` | player, sector index | player's sector changes; ≤ 50/s |
| E | `/nr/script/<name>` | `iii` | script-sent ints | `NR_OSC.SendEvent`; ≤ 128/s |

Protocol version: 2. Capabilities implied by the address space: single-client,
no bundles, no blobs, no timetags, no pattern matching, plain UDP on
127.0.0.1:`nr_osc_port`; the tracker must resend clock anchors periodically
(the engine re-syncs from any accepted anchor, §8).

Recommended Gorgon session order: `hello` → (optional `beatsperbar`, `tempo`)
→ `beat`/`seek` to establish the run → `transport start` → `beat`/`phase`
anchors every beat or two (keepalive cadence < 2 s) → `transport stop` when
pausing (repeat it as keepalive if the pause is long) → `unsubscribe` at exit.

On Linux UDP, `peakKernel` uses the spec's FIONREAD query, which observes the
next datagram size rather than aggregate queued payload bytes. Interpret it as
head-datagram high-water, not a total queue-memory measurement.
