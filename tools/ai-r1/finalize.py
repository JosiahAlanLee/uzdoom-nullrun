from pathlib import Path
import os,json,hashlib,shutil,subprocess
R=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104');O=R/'ai-r1';T=O/'trial';B=R/'demo-v1-7-rc3/trial'
summary='''# AI r1 — candidate built; acceptance interrupted by Josiah's playtest

This trial is available for review. It has NOT passed the full AI acceptance gate. Josiah's live-score playtest marker appeared during the final bot run. Our engine was stopped immediately; queued capture/FPS/audio jobs were canceled. No engine remains scheduled to start after this job. Do not mistake this for a completed playthrough or approved AI build; promotion remains Josiah's decision.

## What changed
Argon's three GPL ZScript modules are integrated with the actual LoopArm, LoopOccluder and TrialVisitor. No Half-Life SDK code was read or copied. Source and reproducible packaging are in tools/ai-r1 on codex/engine-combined-r1. The fork executable is the unchanged RC3 executable.

The sound-event pool uses the generated room/door sidecars on MAP61–63, a room graph for MAP46, and sector graph fallback elsewhere. Room membership uses actual sector ids, including staircase sectors, rather than overlapping bounding boxes; disconnected graph nodes do not leak straight-line sound. Footstep sensing reads velocity/brisk/crouch directly, accepted crouch radius28 (48 behind flag), plus fire, service and mace events. Closed door opening heights attenuate paths. NR_SEED builds have a per-build generated graph via build_ai_graph.py; this isolated Python path rebuilt successfully against the shipped metadata, but a newly generated seed was not launched in this round.

Armature tokens gate existing attack state machines (two, or one below40HP), with flank/exit goals, found/engage/flank/lost cues, cover reactions, shoulder-only ambush posts, and regroup to spawn after losing the trail. Hidden posts require a wall trace plus collision validity. Hunter guidance consumes honest sensor memory and sound positions. New heard positions restart stale searches. Visitor footsteps use a shipped footstep cue and doorway-chain gain; no leash. Occluders seek solid wall posts excluding doorway clearances, use situational attacks and the accepted8.5u/tic barge, headshot feint latch and territory leash. Rear weakpoint is enforced while master-on; the old alternative is retained behind master-off. RC3 valve remains default0. Menace feeds the existing native score at its unchanged meter boundaries; the score bank is untouched. Visitor attack pressure enters menace; sustained high-pressure timer is25s rather than Argon's twice-per-tic counter.

Defaults added: nr_ai_director=1, nr_ai_sound=1, nr_ai_squad=1, nr_ai_ambush=1, nr_ai_occluder=1, nr_ai_visitor=1, nr_ai_menace=1; nr_ai_crouch48=0. Master0 takes the legacy actor paths. Limits unchanged: engine12GiB, analysis/host8GiB soft12GiB hard. AI diagnostics are log-only.

## Verified and limits
The final native run's recorded package hashes match every final changed package (FINAL-SOURCE-VERIFICATION.json). It compiled and rendered at1920x1080. Open-door hearing, at least three search-point visits, closed-door attenuation, quiet rear distance and35tic rear sensing assertions passed before the playtest interruption. Only two BASIC ASSERTION GROUPS completed, not two fully exhaustive BOT-TESTS cases. No full case is advertised as completely verified; strict accepted count0/8.

Earlier native candidates exercised token caps, cover, shoulder ambush setup and Occluder band/feint/leash helpers, but flanker arrival and contact-fairness checks failed, and a long Visitor trace exposed an adaptation bug at the final search index. The final candidate fixes wraparound, extends collision steering to allow backing around blockers, and fixes newly heard trail updates. Those fixes require the remaining complete rerun; earlier passing assertions do not certify the final build. One initial bot fixture spawned inside a solid prop; spawn fixtures now find a collision-valid nearby point. Search fixtures now hide the silent player well away rather than letting the investigator regain sight.

Both ordinary fork and stock launchers passed private Wave File Writer with current field61 music and real-input SFX on an earlier candidate. Final checks remain pending after navigation/search/mood changes; AUDIO.log/PLAIN-AUDIO.json are historical, not final proof. No90s review clip or final FPS gate is delivered. Temporary encoded diagnostic movies were removed; logs and WAVs remain as evidence. No safety/luminance tests were run.

PRESERVATION.json proves original ArmTick byte identity, unchanged creature contact/recovery tables and unchanged reload timing. Every RC3 package entry remains; only selected ZScript lumps change. Runtime, IQMs, arms, maps, screen assets, score bank and config defaults are carried forward. Original order is preserved and ai-r1.pk3 appended. Launcher differences are private path rebases plus per-seed graph generation. No inherited feature removed.

## Open / resume after PLAYTEST-IN-PROGRESS is gone
1. Run tools/ai-r1/test.py to completion; review actual AI_ASSERT lines and BOT-TESTS.md criteria. Latest interrupted evidence: tests/mobs/runs/bot-1794072136695947173. Earlier runs are superseded. Test fixture teleporting the PLAYER is diagnostic only; hunter actors are not teleported in the hunt trace.
2. Resolve/recheck flanker arrival and contact fairness. Check every full criterion, not merely existing assertions: actual doorway traversal and search timeout; lower-health revocation;30 cover repetitions; hidden-post arrival/lure/strike/cooldown; real headshots and rear turning; wall-return rate; ten-minute hunter traversal, breathers, all moods, every three-minute mean. The first-encounter solo helper is supplied by Argon but has not been fully wired/verified as encounter completion; don't claim it.
3. Run capture.py (90s current-score native scripted review), fps.py (three1080p rooms; median>=200/p05>=120), then tools/arms-r4/plain.py OUTPUT fork stock. Run Claude's clip-music-check.py on any delivered clip. Inspect captures; current review script is a controlled demonstration, not an unassisted playthrough.
4. Confirm full live route menace/score integration: native mood is wired; the existing live host still uses its existing compatibility telemetry. Also qualify sector-graph fallback acoustics on MAP48 and new NR_SEED maps. No personal Rack/Pd patches or audio setup were changed.
5. The per-subsystem flags are implemented; only master-off promises exact legacy behavior. Existing committed ambushes can finish after disabling further ambush scheduling. Save-state objects are retained on savegame WorldLoaded; a save/load behavioral round trip is not yet exercised.

No disagreement with the requested direction. OBJECTIONS: none. This is a technical verification gap caused in part by defects fixed during integration and then by the mandatory playtest stop, not a request to remove features.
'''
for p in [O/'PLAYTEST.md',O/'REVIEW.md',O/'OPEN.md',T/'PLAYTEST.md',T/'REVIEW.md',T/'OPEN.md']:
 q=p.with_name(p.name+'.stage');q.write_text(summary);os.replace(q,p)
ledger='''# AI r1 feature ledger versus demo v1.7 RC3

All inherited ledger rows remain present. See PRESERVATION.json for exact changed members and timing checks.

| Row | Status | Evidence |
|---|---|---|
| RC3 runtime / all packages / all weapon routes / valve flag | present | carried forward; runtime and models unchanged |
| Arms, creatures, score bank, shells/screens, maps, reload rhythm | present | same resources; ArmTick and reload comparisons pass |
| Portal sound pool / persistence / pack tokens / ambush / menace | added, acceptance pending | ai-r1.pk3 and Loop hooks; PLAYTEST.md |
| Default nr_ai_director and subsystem flags | changed by brief | default1; master0 legacy paths |
| Crouch radius | accepted28u; original48 behind flag | nr_ai_crouch48 default0 |
| Occluder rear/territory | changed by brief | rear while AI-on; old alternative master-off |
| Resource limits | unchanged |12GiB engine |
| Features ABSENT versus RC3 | none | no entries removed |
'''
(T/'DEMO-FEATURES-AI-R1.md').write_text(ledger)
# Preserve only logs/stills/audio; no truncated diagnostic video is delivered.
for p in (O/'tests/mobs/runs').rglob('*.mp4'):p.unlink()
# Move only newly created launcher sessions out of the deliverable, never inherited sessions.
for p in T.glob('session-*'):
 if p.is_dir() and not (B/p.name).exists():
  dest=O/'evidence/trial-sessions'/p.name;dest.parent.mkdir(parents=True,exist_ok=True);shutil.move(str(p),dest)
base={l.split('  ',1)[1]:l.split('  ',1)[0] for l in (B/'SHA256SUMS').read_text().splitlines()}
lines=[]
for p in sorted(T.rglob('*')):
 if not p.is_file() or p.is_symlink() or p.name=='SHA256SUMS':continue
 rel=str(p.relative_to(T));b=B/rel
 h=base[rel] if rel in base and b.exists() and p.stat().st_ino==b.stat().st_ino else hashlib.file_digest(p.open('rb'),'sha256').hexdigest();lines.append(h+'  '+rel)
q=T/'SHA256SUMS.stage';q.write_text('\n'.join(lines)+'\n');os.replace(q,T/'SHA256SUMS')
(O/'STATUS.json').write_text(json.dumps(dict(outcome='partial',candidate_available=True,full_acceptance_passed=False,full_bot_passes=0,total=8,basic_assertion_groups=[1,2],fps_pending=True,audio_final_pending=True,review_clip_delivered=False,features_absent=[],stop_reason='Josiah PLAYTEST-IN-PROGRESS appeared; own engine stopped, queued jobs canceled'),indent=2))
print('Partial candidate documented and packaged; no engine launches')
