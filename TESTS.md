> REVIEW STATUS (2026-11-03): DISABLED. The submitted implementation failed
> cross-vendor safety review. These original procedures/contracts are retained
> as review material, contain known errors, and are not runnable acceptance
> instructions. No NR OSC/clock sources, hooks, native declarations or shader
> uniform are registered in the engine. See ENGINE-9-10-REVIEW.md.

# NR OSC event bus + beat clock: tests

DeepSeek wrote this branch without running anything (house rule). Codex: build
and run the procedure below; expected outputs are given for every step.

## 0. Build

    cd ~/dev/uzdoom-nullrun-deepseek
    cmake -B build -DCMAKE_BUILD_TYPE=RelWithDebInfo
    cmake --build build -j

Expected: no new warnings or errors. The two new translation units are
`src/nr_osc.cpp` and `src/nr_clock.cpp`; the ZScript engine scripts must
compile at startup (`nr_osc.zs` defines the native structs NRClock / NR_OSC).

## 1. Unit-level checks (no game needed)

### 1a. Engine starts with the feature off (default)

    ./build/uzdoom -iwad doom2.wad -norun -noautoload

Expected: clean startup, no `NR_OSC:` prints, no script errors about
NRClock/NR_OSC. `-norun` quits before the title loop.

### 1b. Python sender packs valid OSC (self-check)

    python3 docs/nr_osc_sender.py --listen 23459 &
    python3 docs/nr_osc_sender.py --port 23459 --event flashlight 1 200 0
    python3 docs/nr_osc_sender.py --port 23459 --clock tempo 120
    kill %1

Expected on the listener:

    /nr/event/flashlight iii [1, 200, 0]
    /nr/clock/tempo f [120.0]

## 2. In-game outbound tests

Start the game with the bus on and a bitmask that enables everything:

    ./build/uzdoom -iwad doom2.wad +nr_osc_port 23456 +nr_osc_events 63 \
        +nr_osc_debug 1 +map map01

Run the listener FIRST, and because the engine only replies to a sender it
has heard from, send one ping before doing anything:

    python3 docs/nr_osc_sender.py --listen 23456
    # other terminal:
    python3 docs/nr_osc_sender.py --port 23456 --event ping

### 2a. Map load event

Restart the map (console: `map map01`).

Expected: `/nr/game/map_load s ['MAP01']`.

### 2b. Kill event

Console: `summon zombieman`, then shoot it (or `mdk`).

Expected: `/nr/game/kill si ['ZombieMan', <tid>]` (class name may differ per
game; the point is the address and the si types).

### 2c. Player damage event

Console: `damage 5`.

Expected: `/nr/game/player_damage iis [0, 5, '...']`.

### 2d. Player died event

Console: `kill`.

Expected: `/nr/game/player_died i [0]`.

### 2e. Room enter event

Walk across the map into a different sector.

Expected: one `/nr/game/room_enter ii [0, <sectorindex>]` per sector change,
none while standing still (deduped per player per sector).

### 2f. State change event

Console: `summon zombieman` and watch it walk (or `mdk` it).

Expected: `/nr/game/state sis ['ZombieMan', <tid>, '<ClassName>.<statenum>']`
lines. This is chatty by design (bit 8); drop it with `nr_osc_events 55`.

## 3. In-game inbound tests (game takes commands)

### 3a. Event dispatch into ZScript

Load the example handler (docs/nr_osc_example.zs inside a mod, registered in
MAPINFO) and send:

    python3 docs/nr_osc_sender.py --port 23456 --event clock_now

Expected on the listener: `/nr/script/clock_report iii [<bar>, <barbeat*1000>,
<tempo>]` and the bar advances between calls.

### 3b. Cvar whitelist

    python3 docs/nr_osc_sender.py --port 23456 --cvar sv_gravity 600

Expected: `sv_gravity` reads 600 afterwards (it is marked OSC-writable on
this branch). Unmarked cvar: `--cvar god 1` is REJECTED - the console prints
"cvar is not OSC-writable" and god mode stays off.

### 3c. Beat clock follows the external transport

    python3 docs/nr_osc_sender.py --port 23456 --clock tempo 120
    python3 docs/nr_osc_sender.py --port 23456 --clock-beats 10 0.5
    # while that runs, a few times:
    python3 docs/nr_osc_sender.py --port 23456 --event clock_now

Expected: reported tempo 120 (+/- a few BPM while the PLL settles);
barbeat*1000 advances ~500 per beat. After the beats stop, for 2 s the clock
still runs at 120 (external holdover); after 2 s of silence it keeps running
at the internal cvar tempo (nr_clock_tempo, default 120) - never frozen,
never jumping backwards.

### 3d. Transport stop/start

    python3 docs/nr_osc_sender.py --port 23456 --clock transport stop
    # two clock_now queries: identical bar/barbeat
    python3 docs/nr_osc_sender.py --port 23456 --clock transport start
    # clock_now advances again

Expected: while stopped the clock is frozen; after start it resumes from the
frozen value with no jump.

## 4. Shader uniform

With the GL renderer, load any map. The main scene shaders get a `uNrClock`
vec4 in the ViewpointUBO: (phase within beat, beat in bar, bar, tempo). A
quick visual check: temporarily add `ProcessLight` returning a colour
derived from `uNrClock.x` in a test shader (GLDEFS hardware shader) - the
screen must pulse smoothly at the tempo, four pulses per bar at the default
beatsperbar, on GL and on Vulkan. With the bus off, the values are those of
the internal clock and rendering is otherwise unchanged.

## 5. Bounds and robustness (negative cases, see CHECKS.md)

Run the CHECKS.md cases; the game must never crash, hang or VM-abort.
Expected console warnings (throttled to 1/s):

    NR_OSC: rejected /nr/cvar message: cvar is not OSC-writable
    NR_OSC: rejected message: address outside the whitelisted /nr space
    NR_OSC: dropped malformed OSC packet
