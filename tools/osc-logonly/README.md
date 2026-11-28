# RC2: OSC packet diagnostics go to the log

nr_osc_debug already exists as an archived Bool defaultfalse. Reuse it, do not
register a duplicate. Seven Printf sites choose PRINT_LOG by default and the
original PRINT_HIGH when debug1: rejection, malformed packet, inbound/outbound
rate limits (two outbound sites), queue overflow and per-frame backlog cap.
The first two sites alone left rate/backlog text at cold start, so the same
packet-diagnostic routing covers those sites too. Counters, strings, throttles,
queue/clock/packet handling and limits are byte-for-byte source-identical after
removing the print-level arguments. Socket-failure errors remain unchanged.

Runtime is rebuilt from the exact rc1 engine revision c56b77d plus OSC-LOG.patch
in output/engine-src, with explicit12GiB AS build/game caps. Only the executable
is installed; old resources/libraries remain byte-identical. Primary engine
branch carries the same forward fix. No water or other later runtime changes
are introduced to rc2. Needed libraries unchanged; RPATH is $ORIGIN/lib.

prepare.py hardlinks rc1 trial/live and rebases private launcher/support paths.
install.py stages only the executable. verify.py checks exact source scope,
resources, packages, bank, INIs and load lists. No con_notifytime/notifylines
suppression or bus disable is used.

live_capture.py baseline/candidate uses run-vcv-fork.sh exactly as rc1's route,
owned Rack/Pd support and an observation-only fixture. Title->MAP46 uses ordinary
Enter input, then60s in the initial room. Controlled unsupported-address and
malformed packets cannot affect gameplay/clock. Debug1 is tested after the
60sclip. Native12GiB and host8GiB remain; GPU flock/player marker honored.
First swap is observed during fresh process startup, with the shipped seeded
shader cache; this is not an OS-cache-flushed reboot measurement.

review.py checks all delivered frames for the native NR_OSC prefix glyph with
baseline/debug-on positive controls. Generic OCR was unreliable for the pixel
font and is not evidence. Full notification-output counts plus the PRINT_LOG
console implementation prove routing; wire status proves counters continue.
FPS comes from actual swap timestamps, including seq_delta, at the default60cap;
minimum1s-average and isolated interval minimum are reported separately.
Native fork/stock Wave Writer checks use ../arms-r4/plain.py. Live audio follows
rc1's own JACK/Rack/Pd mix and unchanged Digi003 endpoint; no personal patches,
volume or audio configuration is changed. Official music check gates the clip.
