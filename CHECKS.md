> REVIEW STATUS (2026-11-03): DISABLED. The submitted implementation failed
> cross-vendor safety review. These original procedures/contracts are retained
> as review material, contain known errors, and are not runnable acceptance
> instructions. No NR OSC/clock sources, hooks, native declarations or shader
> uniform are registered in the engine. See ENGINE-9-10-REVIEW.md.

# NR OSC event bus + beat clock: verification and negative cases

Commands for Codex (DeepSeek cannot run anything). Run after the TESTS.md
procedure. `game` below means `./build/uzdoom -iwad doom2.wad
+nr_osc_port 23456 +map map01` (add +nr_osc_debug 1 to watch the bus).

## 1. Security / whitelist (each must be REJECTED, game unaffected)

    python3 docs/nr_osc_sender.py --port 23456 --cvar god 1
        -> "rejected /nr/cvar message: cvar is not OSC-writable", god stays off

    python3 docs/nr_osc_sender.py --port 23456 --cvar sv_cheats 1
        -> rejected (CVAR_CHEAT semantics via CmdSet: no effect without cheats)

    # addresses outside the whitelist: use the malformed batch
    python3 docs/nr_osc_sender.py --port 23456 --malformed
        -> "rejected message: address outside the whitelisted /nr space"
           and/or "dropped malformed OSC packet" lines, no state change

There is no address that maps to console commands; sending
`/nr/event/say i 1` etc. only reaches NetworkProcess handlers, never the
console. Confirm no `say` output appears.

## 2. Boundedness (no crash, no hang, no unbounded memory)

    python3 docs/nr_osc_sender.py --port 23456 --flood 20000

Expected: the game absorbs the flood; fps may dip briefly; console shows the
per-frame cap warning at most once per second; afterwards the bus still
answers `--event ping` normally.

    # oversized datagram
    python3 -c "import socket; s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);
    s.sendto(b'/'+b'x'*70000, ('127.0.0.1',23456))"

Expected: "dropped malformed OSC packet" (datagram truncated to the buffer,
still bounded - the parser never sees more than 2048 bytes).

## 3. Port conflicts (never blocks launch; TESTS.md 1a covers the off case)

    game +nr_osc_port 23456   # terminal A
    game +nr_osc_port 23456   # terminal B, same port

Expected: the second instance prints
"could not bind 127.0.0.1 OSC port (in use?); OSC bus disabled" and runs
normally otherwise (this is the fixed-port clash that motivated item 9).

## 4. Cvar bounds

    game +nr_osc_port 99999

Expected: "nr_osc_port must be 0..65535", bus stays off.
`nr_clock_beatsperbar 0` from the console is clamped to 1 by
NRClock::SetBeatsPerBar when set over OSC; the cvar itself accepts 0 but
GetBeatsPerBar() clamps. `--clock beatsperbar 0` must not divide by zero or
NaN any shader value (bar = floor(beat/max(1,n))+1).

## 5. Determinism / feature off

Render 5 views of map01 with `nr_osc_port 0` (default) and compare against
the same build without this branch: pixel-identical (the only new render
work is one vec4 written into the viewpoint UBO). Also verify Vulkan starts
and renders the same way.

## 6. Beat clock edge cases

- `--clock phase` values outside 0..1 are rejected (warning, no state change).
- `--clock tempo 9999` is clamped to 400 BPM; `--clock tempo -5` rejected.
- `--clock bar 3` while running: bar reads 3 afterwards, beat phase within
  the bar is preserved, barbeat continues from where it was in the bar.
- Send beats with jitter (intervals 0.45/0.55 s alternating for 20 beats):
  the reported tempo converges to ~120 and barbeat stays monotonic.

## 7. Cleanup

Nothing to clean: with nr_osc_port 0 no socket exists and no thread runs
(everything is polled on the main thread). SIGINT/SIGKILL of the game leaves
no orphans (UDP sockets die with the process).
