# OSC v2 deviations and engine API corrections

Normative input: shared/deepseek/nullrun-osc-spec-v2-20261104/SPEC-OSC-EVENT-BUS-v2.md.
No v1 source was copied.

1. **§2.5 E9/E21/E24:** the literal hex is not canonical OSC. E9 has 15
   address bytes, missing one zero; E21 has 25, one zero too many; E24 has
   21, one zero too many. Corrected lengths are 24, 52, 32. Tests preserve
   the original arrays and require their rejection, and test corrected arrays
   byte for byte. It is impossible to accept the literal examples while enforcing
   R2/R10. Some other printed total lengths also differ from their hex; hex wins.
2. **§8.2–8.3 rebase order:** take the old beat/seconds snapshot before changing
   nominal rate, bend, or running. The prose/pseudocode reverses this order in
   several places and jumps. Numeric vectors take precedence (§15); all 22 pass.
3. **§8.1/8.2 stopped client timeline:** freeze the reconstructed client counter
   while stopped; preserve its current value when transport refreshes lastExtMs.
   Otherwise keepalives change the inferred absolute phase. V0–V21 are unchanged.
4. **§8.4 I5 / §6.2 counter representation:** feeds bound anchors, but the internal clock can run indefinitely
   beyond 2^24. GetBar saturates at INT_MAX before integer narrowing. Continuous
   beat remains a double and does not wrap or silently start a new run. Wire
   counters likewise saturate at INT_MAX; internal counters remain uint64_t.
5. **§1 source organization / §13 harness:** parser and clock arithmetic stay in
   nr_osc.cpp/nr_clock.cpp, independently compilable without engine mocks. Engine
   cvars, sockets, hooks and VM registration live in nr_bus.cpp/h. This tests the
   actual core under sanitizers without reproducing engine APIs in fragile stubs.
6. **§4.5 shutdown:** call idempotent teardown from D_Cleanup as well as after
   D_DoomLoop; normal quit does not return from that infinite loop. This prevents
   teardown relying on an unreachable post-loop path.
7. **§5.2/10.3:** map session bookkeeping and cache resets run even while off, so
   hello can report the true map session after late opt-in. They allocate nothing.
   Room lookup, state-name construction and serialization are gated while off.
8. **§6.2 I_MSTime:** this engine uses I_msTimeF; run ID is sampled once on first
   successful socket setup, not through the nonexistent I_MSTime spelling.
9. **§13 T8:** status after unsubscribe is itself an accepted message and thus
   claims a recipient under §6.3. It replies. Suppressing that reply would violate
   the explicit last-accepted-sender rule. No unsolicited events go to an
   unsubscribed sender before a new accepted message.
10. **§3.3/T11:** a 2048-byte canonical beat message does not exist (it is 24
    bytes); the oversize negative control is a valid 24-byte prefix followed by
    padding up to 4096. MSG_TRUNC rejects the full datagram before parsing.
11. **§13 harness integration:** tests use private ephemeral ports throughout,
    replacing the example T7 fixed port 17777. The parser unit test additionally
    exercises all 25 oversize corpus packets directly; live tests independently
    exercise UDP truncation detection. No engine uses a fixed test port.
12. **§5.3 kernel instrumentation semantics:** the specified FIONREAD query on
    Linux UDP returns the next datagram's payload size, not aggregate queue bytes.
    `peakKernel` follows that specified query and is therefore a high-water mark
    of the head datagram size observed at poll start. It must not be presented
    as total kernel queue occupancy. Aggregate socket memory is not exported by
    this protocol; bounded drains, drop counters and process RSS are independent
    evidence. A future protocol revision can name/export aggregate queue memory.

## Round 2 — authoritative off-path and frame-coherence changes

13. **§1, §8.3, §9.3 (round-2 instruction supersedes v2):** port 0 now disables
    the clock as well as UDP. A cached bool gates the frame service; disabled
    frames do no OSC clock tick, cvar synchronization, socket work or allocation.
    Actor/player hooks use inline cached-bool gates before constructing anything.
    The viewpoint copies a zero snapshot, rather than evaluating a clock. Map
    session bookkeeping remains a rare map-transition operation (item 7), not
    frame work. Disabling explicitly clears the clock/snapshot; re-enabling starts
    a fresh internal clock until an external anchor is supplied. Off getters and
    both uniforms return zeros, including running=false and beatsPerBar=0.
14. **§8.6, §9.3:** while enabled, publish one coherent snapshot after the frame
    poll. ZScript getters and every scene viewpoint consume that same snapshot.
    They do not sample wall time independently during one frame. This both removes
    repeated render-loop fmod/floor/time work and permits bit-exact CPU/GPU
    comparison at the same simulation tic. 2D viewpoint values remain zero.

## Lane C4 — Budgeted hardware texture eviction (`nr_tex_budget_mb`)

15. **Upstream per-level precache philosophy vs single-map budgeted LRU:** upstream
    GZDoom/UZDoom only reaps unused GPU textures at level transitions via
    `hw_PrecacheTexture` / `CleanUnused`. Null Run runs as a single continuous map
    with no level transitions, so GPU texture residency otherwise grows monotonically.
    Lane C4 adds opt-in budgeted LRU texture eviction (`nr_tex_budget_mb`, default `0`
    = disabled; every hook is an inline boolean/null check while off) with age gating
    (`nr_tex_evict_secs`, default `30`), 80% hysteresis, Tier-1 unshared-layer unit
    eviction, and 2-ring proximity prefetch (`nr_tex_upload_mb`, default `32`). Enabling
    `nr_tex_budget_mb > 0` automatically forces `gl_precache = false` so level precache
    does not fight the budget. Visible on-demand uploads are never deferred in v1.
