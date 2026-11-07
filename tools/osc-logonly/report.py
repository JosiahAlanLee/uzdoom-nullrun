from pathlib import Path
import json,hashlib,os,resource,subprocess
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/demo-v1-7-rc2');T=O/'trial';R=O/'review'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def put(p,s):
 q=p.with_name(p.name+'.stage');q.write_text(s);os.replace(q,p)
a=json.loads((O/'CANDIDATE-LIVE.json').read_text());b=json.loads((O/'BASELINE-LIVE.json').read_text());proof=json.loads((O/'SCREEN-LOG-PROOF.json').read_text());audio=json.loads((O/'PLAIN-AUDIO.json').read_text());installed=json.loads((O/'INSTALL.json').read_text());preserved=json.loads((O/'PRESERVATION.json').read_text())
assert a['binary_sha256']==installed['candidate_sha256']==sha(T/'fork-runtime/uzdoom');assert proof['video_frames_checked']>=1200 and not proof['font_prefix_hits'];assert a['cold_start_screen_osc_lines']==a['all_screen_osc_lines']==0 and a['debug_screen_warnings']>0;assert a['all_log_osc_lines_in_60s']>0
assert len(audio)==2 and all(x['wave_writer'] and x['current_score'] and x['shots'] and x['exit_code']==0 and not x['script_error'] and '12884901888          12884901888' in x['limits'] for x in audio)
assert 'RESULT: PASS' in (R/'clip-music-check.txt').read_text()
lines=['# RC2 timing and diagnostic evidence','', '|Measure|rc1 control|rc2|','|---|---|---|']
for name,old,new in [('60s warning notifications',b['screen_warning_output'],a['screen_warning_output']),('60s log diagnostics',b['log_warnings'],a['all_log_osc_lines_in_60s']),('Launcher to first swap (s)',b['cold_launcher_to_first_swap'],a['cold_launcher_to_first_swap']),('Engine process to first swap (s)',b['cold_engine_to_first_swap'],a['cold_engine_to_first_swap']),('Median FPS',b['fps']['median'],a['fps']['median']),('p05 interval FPS',b['fps']['p05'],a['fps']['p05']),('Minimum1s-average FPS',b['fps']['minimum_one_second'],a['fps']['minimum_one_second']),('Minimum isolated interval FPS',b['fps']['minimum_interval'],a['fps']['minimum_interval'])]:lines.append(f'|{name}|{old:.4f}|{new:.4f}|')
lines+=['','Fresh process/home, same shipped shader-cache seed, default display/cap60 at1920x1080. Cold first-swap observer polls10ms; figures are a paired fresh-launch check, not a statistically powered trial or OS-cache-flushed reboot. FPS uses swap seq_delta/time, with the first2s excluded from steady statistics and56complete one-second bins. Median andp05 remain at the60cap; no regression observed. Isolated minimum improved in this sample and is not attributed solely to this patch. Baseline starts3s after entering the map; the final candidate starts immediately, so its capture includes startup packet-limit diagnostics (logged only).','',
 f"The final60s interval contains{a['all_log_osc_lines_in_60s']} NR_OSC log lines: {a['log_warnings']} rejection/malformed warnings and{a['all_log_osc_lines_in_60s']-a['log_warnings']} packet-limit/backlog warnings. Default notification-output count0, including the complete cold-start prefix. After the clip, debug1 produced{a['debug_screen_warnings']} visible rejection/malformed warnings and the same number in the log.",'',
 f"All{proof['video_frames_checked']} delivered frames had zero native NR_OSC-prefix glyph matches. Baseline/debug-on control correlations: {proof['font_prefix_positive_control_scores']}. These pixel controls supplement the full PrintString/I_PrintStr notification-output stream; generic OCR was unreliable and is not used. The source selects PRINT_LOG, which bypasses I_PrintStr/NotifyStrings while preserving WriteLineToLog.",'',
 f"{proof['counter_status_samples']} wire status snapshots show accepted/rejected counters increasing monotonically: {proof['counter_start']} -> {proof['counter_end']} (accepted,rejected,droppedIn,droppedOut). The controlled30unsupported messages and30malformed packets are rejected before gameplay/clock dispatch. The underlying clock's late/out-of-window diagnostics remain in the log; this is not a clock synchronization repair."]
put(O/'MEASUREMENTS.md','\n'.join(lines)+'\n')
play='''# Playtest — OSC diagnostic text no longer covers play

The live-score title->MAP46 route starts normally. The60sinitial-room recording shows the play view and normal HUD without NR_OSC overlays, while the file log retains119diagnostic lines. Clock packets continue flowing; accepted/rejected counters advance. Enabling nr_osc_debug1 after the clip restores visible warnings. This is an ordinary-input start and idle-room verification, not a completed demo playthrough or a new demo-gate approval.

## Change and scope

nr_osc_debug already existed and defaults0; it is reused. Seven packet-diagnostic Printf calls now choose PRINT_LOG by default and the original PRINT_HIGH when debug1. Initial two-site testing exposed cold-start inbound/outbound/backlog notices, so those packet-diagnostic sites use the same routing as rejection/malformed messages. Message strings, counters, throttles, packet/queue/clock handling and all limits remain unchanged; verify.py reverses the print arguments and proves the rest of nr_bus.cpp equals rc1. Socket-failure errors remain unchanged. No con_notifytime/notifylines setting is hidden or reduced.

The shipped rc1 binary was c56b77d. RC2 is rebuilt from that exact revision plus OSC-LOG.patch in engine-src. Only trial/fork-runtime/uzdoom is replaced, staged after checking link count, with unchanged NEEDED libraries and RPATH$ORIGIN/lib. All runtime PK3s/libraries, game overlays, bank, INIs, load order, models/arms, score, maps and features remain hardlinked/byte-identical. Launcher/support paths are rebased into this own output. The engine branch also carries the forward logging fix; later water engine work is not imported into this candidate.

## Validation

Release build and final rebuild passed under explicit12GiB AS. The live route is run-vcv-fork.sh, inherited from rc1, with its own Rack/Pd support and observer-only fixture. Captures use1920x1080 and the default60FPS cap; no bus disable or notification suppression is applied. The normal display/HUD is preserved. Probes deliberately exercise both warning paths without changing gameplay. Live startup/child limits and command lines are recorded. All GPU work honors PLAYTEST-IN-PROGRESS and GPU-HEAVY.lock; host8GiB/game12GiB caps are unchanged. The unchanged rc1 audio graph connects only owned JACK clients to its existing Digi003 endpoint; no personal patch/settings/volume changes.

review/rc2-live-score-60s.mp4 is the current-score60sclip, official clip-music-check.py PASS (7windows,0retired matches). Both ordinary native fork and stock launchers pass isolated Wave File Writer checks, non-silent current music plus shot/SFX, clean SDL close, and12GiB limits. These native audio checks are separate from the real live JACK route. No safety/luminance analysis or new Blender render.

MEASUREMENTS.md records the rc1/rc2 cold and FPS comparison, all-frame glyph controls and monotonic wire counters. Baseline fresh-launch time8.75s->RC28.65s; steady median60.00FPS both; minimum1s-average59.25->60.00. These paired observations show no regression within the observed noise; no formal multi-run confidence interval is claimed.

## Open

- Clock late/out-of-window events continue and are retained in the log; synchronization behavior was deliberately unchanged.
- No full demo playthrough/win claim. Josiah/Claude still choose promotion.
- Preliminary two/six-site variants are superseded; use the final CANDIDATE-LIVE.json and binary hash in ARTIFACTS.json.
- Actual socket-failure errors retain their original visibility; the new routing covers packet diagnostic noise.

## OBJECTIONS

None.
'''
put(O/'PLAYTEST.md',play);put(O/'OPEN.md',play[play.index('## Open'):]);put(O/'REVIEW.md','Read PLAYTEST.md first. Packet diagnostic overlays are gone; logs/counters remain.\n\nreview/rc2-live-score-60s.mp4; rc1-default.png; rc2-default.png; rc2-debug1.png; clip-music-check.txt. MEASUREMENTS.md and SCREEN-LOG-PROOF.json give the counts and timing scope.\n')
for n in ['PLAYTEST.md','OPEN.md','REVIEW.md']:put(T/n,(O/n).read_text()+'\nEvidence: '+str(O)+'\n')
put(T/'DEMO-FEATURES-V17-RC2.md','All rc1/v1.7ledger features, launch routes, cvars, score, maps, models, packages and runtime resources retained. ABSENT:none. Only fork executable changed: packet diagnostics log-only by default, existing nr_osc_debug1 restores notifications. Default debug0 and all resource/notification settings unchanged. Details ../PLAYTEST.md.\n')
put(O/'ARTIFACTS.json',json.dumps(dict(runtime_base='c56b77d',install=installed,preservation=preserved,clip_sha256=sha(R/'rc2-live-score-60s.mp4'),source_patch_sha256=sha(O/'OSC-LOG.patch'),source_nr_bus_sha256=sha(O/'engine-src/src/nr_bus.cpp'),default_debug=0,defaults_changed=False),indent=2))
print('PASS final report:0screen,119logs, debug1visible; resources preserved; audio/media passed')
