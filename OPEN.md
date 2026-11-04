# OSC round 2 — decisions and handback

The round-1 seven product choices remain implemented: single-client last-sender
recipient; exactly four writable stock cvars; explicit seek; running wall-time
transport seconds; defensive effective tempo 19.4–412 BPM; drop-oldest outbound
queue; session-only, unarchived nr_osc_port.

Round 2 explicitly supersedes the always-running internal clock while port=0.
Disabled clock getters and both shader vectors are zero. Enabling starts a new
internal clock until the external master supplies an anchor. Enabled frames
publish a coherent snapshot shared by ZScript and scene uniforms. These changes
are SPEC-DEVIATIONS entries 13–14 and must be reconciled into v2.1, alongside
entries 1–12. Scripts should test IsRunning / uNrClock.z before using a clock.

The frame scheduler has one cached-bool gate. Simulation event entry points
also use inline checks of that bool; disabled state changes never call the bus,
construct state strings, allocate, touch sockets, or evaluate a clock. Rendering
copies 32 cached bytes into the existing UBO ABI; it does no clock math or cvar
lookups. Map-session bookkeeping remains a rare map-transition operation.

A private distro validation-layer extraction is used only by verification;
no system installation or loader configuration changes are required to play.
Test trace/profile cvars and instrumentation are excluded from the trial binary.

The reference monitor intentionally claims the single recipient and sets the
chosen event mask. To feed Pd simultaneously, use its byte-exact forwarding
option. It neither opens audio devices nor changes any frozen launcher. Human
listening and Josiah's judgment of the trial remain manual follow-ups.
