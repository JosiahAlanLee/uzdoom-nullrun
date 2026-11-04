> REVIEW STATUS (2026-11-03): DISABLED. The submitted implementation failed
> cross-vendor safety review. These original procedures/contracts are retained
> as review material, contain known errors, and are not runnable acceptance
> instructions. No NR OSC/clock sources, hooks, native declarations or shader
> uniform are registered in the engine. See ENGINE-9-10-REVIEW.md.

# NR OSC event bus and beat clock

The Null Run fork embeds a small OSC (Open Sound Control) server and client
over UDP on loopback, plus a beat/transport clock that follows an external
clock. This is the engine-side half of ENGINE-WISHLIST items 9 and 10: the
tracker (Gorgon) is the clock master; the engine follows it and reports game
events back, replacing stdout scraping.

## Configuration (cvars)

| cvar              | default | meaning                                                       |
|-------------------|---------|---------------------------------------------------------------|
| `nr_osc_port`     | 0       | UDP port the engine listens on, bound to **127.0.0.1 only**. 0 = off. |
| `nr_osc_send_port`| 0       | Fixed port to send events to. 0 = reply to the most recent sender. |
| `nr_osc_events`   | 0       | Bitmask of outbound game events (see below).                  |
| `nr_osc_debug`    | false   | Log every packet in and out.                                  |
| `nr_clock_tempo`  | 120.0   | Internal-clock tempo in BPM (20..400).                        |
| `nr_clock_beatsperbar` | 4  | Beats per bar (1..64).                                        |
| `nr_clock_running`| true    | Internal transport running/stopped.                           |

With `nr_osc_port = 0` the feature is completely off: no socket exists and
every emit and hook is a no-op. There is no behaviour change to GL or Vulkan
when the bus is off.

## Wire format

OSC 1.0 over UDP, one message per datagram (bundles are rejected), argument
types `i` (int32), `f` (float32) and `s` (string) only. Packets are capped
at 2048 bytes, 8 arguments per message, 64 packets and 32 dispatched events
per frame; anything beyond the caps is dropped and reported (throttled to
once per second). Malformed packets are dropped. There is no allocation in
the render path; inbound processing happens once per frame in the main loop.

Outbound events are sent to the address of the most recent inbound packet
(reply-to-sender), so Gorgon must send at least one message (for example a
clock beat) before it receives anything. With `nr_osc_send_port` set, events
go to that loopback port instead.

## Inbound address space (whitelisted; everything else is rejected)

No console commands can ever come from the network.

### `/nr/cvar/<name>`  (i | f | s)

Sets a cvar. The cvar must exist and be marked OSC-writable (the internal
`CVAR_NROSC` flag, set on a cvar at its declaration in C++). Unmarked,
write-protected (`CVAR_NOSET`) and cheat-gated cvars are rejected. Example:

    /nr/cvar/sv_gravity f 800

### `/nr/event/<name>`  (iii; floats are rounded, strings ignored)

Dispatched to every registered `StaticEventHandler` as
`NetworkProcess(ConsoleEvent e)` with `e.Name = name` and `e.Args[0..2]` set
from the first three numeric arguments. This is the same path as
`EventHandler.SendNetworkEvent`, so mod code that handles `netevent` works
unchanged. Only delivered while a level is running. Example:

    /nr/event/flashlight i 1 i 200 i 0

### `/nr/clock/<sub>` — beat/transport clock feeds

| address                | args | meaning                                            |
|------------------------|------|----------------------------------------------------|
| `/nr/clock/tempo`      | f    | tempo in BPM (adopts external clock)               |
| `/nr/clock/phase`      | f    | 0..1 phase within the current beat                 |
| `/nr/clock/beat`       | f    | absolute beat index                                |
| `/nr/clock/bar`        | i    | 1-based bar (re-syncs the bar, keeps bar phase)    |
| `/nr/clock/transport`  | i or s | 1/0 or "start"/"stop"                            |
| `/nr/clock/beatsperbar`| i    | beats per bar (1..64)                              |

The clock is integrated from wall time between messages, so every read is
interpolated at render rate. Incoming beat messages re-anchor the phase to
the message (the external clock is authoritative) and then drain any residual
phase error by bending the tempo up to 3% (a PLL): there are no jumps, only
smooth drift correction. The measured tempo is low-passed for jitter. If no
external message arrives for 2 seconds, the clock falls back to the internal
tempo (`nr_clock_tempo`); the internal clock runs at the cvar tempo whenever
no external clock is active. `transport stop` freezes the beat; `start`
resumes it.

## Outbound game events

Enabled bit by bit with `nr_osc_events` (default 0 = none):

| bit | address                  | args                          | when                          |
|-----|--------------------------|-------------------------------|-------------------------------|
| 1   | `/nr/game/map_load`      | s: mapname                    | after a level finishes loading |
| 2   | `/nr/game/kill`          | s: classname, i: tid          | a non-player actor dies       |
| 4   | `/nr/game/player_damage` | i: playernum, i: damage, s: damagetype | a player takes damage |
| 8   | `/nr/game/state`         | s: classname, i: tid, s: statename | an actor changes state (chatty: for debugging) |
| 16  | `/nr/game/room_enter`    | i: playernum, i: sectorindex  | a player enters a sector      |
| 32  | `/nr/game/player_died`   | i: playernum                  | a player dies                 |

Only events in the active level (`primaryLevel`) are sent; hub sublevels are
ignored. Outbound messages are capped at 256 per frame.

## ZScript interface

`NR_OSC.SendEvent(name, a1, a2, a3)` sends `/nr/script/<name> iii` (not
masked by `nr_osc_events`). `NRClock` exposes the clock:

    double beat  = NRClock.GetBeat();          // continuous beat index
    double phase = NRClock.GetPhase();         // 0..1 within the beat
    double bb    = NRClock.GetBarBeat();       // beat within the bar
    int    bar   = NRClock.GetBar();           // 1-based
    double tempo = NRClock.GetTempo();         // effective BPM
    bool   ext   = NRClock.IsExternal();       // following an external clock?

## Shaders

The main scene shaders receive a `uNrClock` vec4 in the ViewpointUBO:
`(phase within beat, beat within bar, bar, tempo)`. Lights, fog or living
surfaces can lock to the bar, for example

    float pulse = fract(uNrClock.x + uNrClock.y / 4.0); // per-bar sweep

It is declared for the OpenGL and Vulkan main shaders; GLES2 and software
renderers do not read it. With the bus off the values are simply those of
the internal clock and nothing changes visually.

## Example

See `docs/nr_osc_sender.py` (a stdlib-only Python OSC client/listener) and
`docs/nr_osc_example.zs` (an example StaticEventHandler). TESTS.md and
CHECKS.md contain the build-and-test procedure.
