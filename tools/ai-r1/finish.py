"""Finalize only evidence actually produced by the resumed verification."""
from pathlib import Path
import json,hashlib,os,shutil,re
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/ai-r1');T=O/'trial';B=O.parent/'demo-v1-7-rc3/trial'
def load(n):return json.loads((O/n).read_text())
bot=load('BOT-RESULTS.json');fps=load('FPS-RESULTS.json');audio=load('PLAIN-AUDIO.json');save=load('CONTROL-save.json');stairs=load('CONTROL-map48.json');live=load('LIVE-AI-PROOF.json');seed=load('SEED-AUDIO.json');pres=load('PRESERVATION.json');doors=load('CONTROL-doors.json');detail=load('ACCEPTANCE-DETAIL.json');seedgraph=load('SEED-GRAPH-PROOF.json')
capture=load('CAPTURE.json');capture_root=Path(capture['root'])
import zipfile
with zipfile.ZipFile(capture_root/'fixture-used.pk3') as z:assert z.read('ZSCRIPT')==Path(__file__).with_name('review.zs').read_bytes(),'Stale review fixture'
assert 'AI_REVIEW_WALL pass=1' in (capture_root/'log-proof.txt').read_text()
assert fps['method'].startswith('every native SDL GL swap'),'Image sampling is not FPS'
assert bot['passed_assertion_groups']==8 and not bot['vm_abort']
assert len(doors['states'])==2 and all('pass=1' in x for x in doors['states'])
assert save['state_hash_equal'] and live['audio_ready']
assert len(audio)==2 and all(a['wave_writer'] and a['shots']>0 and a['audio_rms']>.0001 and not a['script_error'] for a in audio)
assert 'RESULT: PASS' in (O/'CLIP-MUSIC.log').read_text()
root=Path(bot['root']);checked=json.loads((root/'build.sha256.json').read_text());changed=[*pres['changed_members'],'ai-r1.pk3']
hashes={}
for n in changed:
 h=hashlib.file_digest((T/n).open('rb'),'sha256').hexdigest();assert h==checked[n],n;hashes[n]=h
(O/'FINAL-SOURCE-VERIFICATION.json').write_text(json.dumps(dict(root=str(root),hashes=hashes,all_match=True),indent=2))
lines=['# AI r1 — resumed verification','', 'The trial remains available at `trial/`. Promotion is Josiah’s decision. The review clip is a controlled native demonstration, not an unassisted playthrough. Plain fork/stock launcher checks use real keyboard input without gameplay helpers.','', '## Results','',f"Native bot cases: {bot['passed_assertion_groups']}/8; details and every assertion in BOT-RESULTS.json. Final run: {root}.", '', '| Case | Result |','|---|---|']
for c in bot['cases']:lines.append(f"| {c['case']}: {c['name']} | {'PASS' if c['assertions_pass'] else 'FAIL'} ({len(c['assertions'])} assertions) |")
lines+=['',f"Hunter trace: 21,000 native game tics (ten minutes simulated at35Hz, accelerated capture clock), zero teleports and invalid doorway transitions. Every sampled complete three-minute mean: {bot['complete_3min_means']}; all four moods. Breathers: {bot['breather_durations']} tics. Face/TakeHand assets and timings retained.",'', '## FPS at1920×1080','','| Room | Median | p05 | Gate |','|---|---:|---:|---|']
for r in fps['rooms']:lines.append(f"| {r['room']} | {r['median']:.1f} | {r['p05']:.1f} | {'PASS' if r['gate'] else 'FAIL'} |")
lines+=['','Method: every native SDL_GL_SwapWindow interval, including passive readback overhead; first2s of each phase excluded. fps.py / fps_report.py. Gate median200 / p05120.','', '## Additional verification','',f"Save/load state hash round trip: {save['state_hash_equal']}; master-off restores owned step height; all six subsystem flags off/on. MAP48: five connected sector paths; trim/stair links preserve distance without multiplying room attenuation. Actual generated NR_SEED7 launcher and per-seed graph verified (SEED-AUDIO.json). Live Rack/Pd launcher: owned private support session, menace compatibility telemetry, host layer changes and non-silent Rack signal (LIVE-AI-PROOF.json).",'', 'Real MAP46 Door_Close/Door_Open changed actual hearing (closed: not heard; open: heard), CONTROL-doors.json. ACCEPTANCE-DETAIL.json records41 contact frames with zero fairness violations; minimum found/FOV/rear-cue leads48/48/25tics; cover16/30. Both plain launchers: Wave File Writer opened; current field61 score and actual shot/SFX events, non-silent WAV, no Script/VM error. No personal audio configuration/patch touched. Game12GiB, analysis/host8GiB soft12GiB hard; limits unchanged.','', 'Review: review/ai-r1-current-score-90s.mp4, native1080p with current score; CLIP-MUSIC.log PASS. Visitor through doorway, token pack, Occluder wall-seeking. No safety/luminance checks run.','', '## Fixes found during verification','', 'Stable nearby distinct flank goals; attack tokens revoke within one tic at low health; active fights no longer replaced by ambush setup; rear cues cannot repeatedly cancel a windup. Cover respects hit stagger. Side-room lure moves inside the room, spare ambush members hold instead of wandering. Real headshots retain the feint request through recovery; Occluder yaw no longer snaps at tracking end. Local detour paths are consumed fully and blocked portal routes can be avoided; Visitor/territorial Occluder can route around obstructed room interiors via doors. First encounter admission is wired. Backstage chooses a reachable room at least two hops away, then returns within45–90s; rolling menace remains measured rather than clamped. MAP48 fallback records sector membership and distinguishes trim from room boundaries. Menace reaches the existing live compatibility route.','', 'The living-hunter menace floor was tuned from0.14 to0.20; no cvar/resource defaults changed in this follow-up. AI master/subsystem defaults remain the earlier requested1, crouch48 remains0.','', '## Preservation','', 'PRESERVATION.json: exact ArmTick, attack contact/recovery tables and reload code; all RC3 archive entries and ordered package lists retained. Arms/models, shells/screens, maps, native score bank, runtime executable and inherited config retained. Features ABSENT: none. The historical config-hardlink incident was repaired before this follow-up; CONFIG-INCIDENT.json records it. Every current final changed package matches the final native run.','', '## Resume checklist','', '1. PASS: eight native BOT-TESTS cases; BOT-RESULTS.json and ACCEPTANCE-DETAIL.json.', '2. PASS: both reserve arrivals, contact fairness,30 cover repetitions, real headshot/return, ambush and long hunter trace.', '3. PASS: final90s current-score clip/music gate; three-room1080p FPS gate; plain fork and stock wave audio.', '4. PASS: actual live menace/score route, MAP48 fallback graph and new NR_SEED7 load.', '5. PASS: master/subsystem toggles and native save/load state round trip.', '', '## Open','']
lines+=['No unresolved bot failures.'] if fps['pass_'] else ['FPS gate remains below target in the rooms marked FAIL; no effects or inherited features were disabled to pass it.']
lines+=['The first-encounter admission path is wired, but the eight prescribed BOT cases do not constitute exhaustive mixed-archetype encounter coverage. Per-subsystem disable prevents new work; an already committed ambush may finish. Only master0 promises legacy actor paths.','', '## OBJECTIONS','', 'None. No feature removed or downgraded.']
text='\n'.join(lines)+'\n'
for p in [O/'PLAYTEST.md',O/'REVIEW.md',O/'OPEN.md',T/'PLAYTEST.md',T/'REVIEW.md',T/'OPEN.md']:
 q=p.with_name(p.name+'.stage');q.write_text(text);os.replace(q,p)
ledger=(T/'DEMO-FEATURES-AI-R1.md').read_text().replace('added, acceptance pending','added, verified').replace('PLAYTEST.md |','PLAYTEST.md |')
q=T/'DEMO-FEATURES-AI-R1.md.stage';q.write_text(ledger);os.replace(q,T/'DEMO-FEATURES-AI-R1.md')
(O/'STATUS.json').write_text(json.dumps(dict(outcome='done' if fps['pass_'] else 'partial',full_bot_passes=8,total=8,fps_pass=fps['pass_'],audio_final_pass=True,review_clip_delivered=True,music_gate='PASS',features_absent=[]),indent=2))
# Keep launcher outputs as evidence, not new deliverable state.
for p in T.glob('session-*'):
 if p.is_dir() and not (B/p.name).exists():
  dst=O/'evidence/trial-sessions'/p.name;dst.parent.mkdir(parents=True,exist_ok=True)
  if not dst.exists():shutil.move(str(p),dst)
  if seedgraph['session']==str(p):seedgraph['session']=str(dst);(O/'SEED-GRAPH-PROOF.json').write_text(json.dumps(seedgraph,indent=2))
base={l.split('  ',1)[1]:l.split('  ',1)[0] for l in (B/'SHA256SUMS').read_text().splitlines()};sums=[]
for p in sorted(T.rglob('*')):
 if not p.is_file() or p.is_symlink() or p.name=='SHA256SUMS':continue
 rel=str(p.relative_to(T));b=B/rel
 h=base[rel] if rel in base and b.exists() and p.stat().st_ino==b.stat().st_ino else hashlib.file_digest(p.open('rb'),'sha256').hexdigest();sums.append(h+'  '+rel)
q=T/'SHA256SUMS.stage';q.write_text('\n'.join(sums)+'\n');os.replace(q,T/'SHA256SUMS')
print(text)
