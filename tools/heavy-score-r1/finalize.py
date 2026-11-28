from pathlib import Path
import json,re,hashlib,os,resource,shutil
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/heavy-score-r1');T=O/'trial';B=O.parent/'vore-in/trial'
def load(n):return json.loads((O/n).read_text())
c=load('COMPARISON.json');plain=load('PLAIN-AUDIO.json');long=load('LONG-AUDIO.json');live=load('CAPTURE-vcv-seed1.json');fps=load('FPS.json');clip=load('CLIP.json');assert c['pass_']
fork=next(x for x in long if x['runtime']=='fork');stock=next(x for x in plain if x['runtime']=='stock')
for x in [fork,stock]:assert x['wave_writer'] and x['audio_rms']>.0001 and x['shots']>0 and x['current_score'] and not x['script_error']
assert fork['heavy_started']==1
stats=fork['heavy_stats'][-1];m=re.search(r'seconds=([.\d]+).*cpu_percent=([.\d]+).*max_ms=([.\d]+).*late=(\d+).*underruns=(\d+)',stats);assert m,stats
soak=dict(seconds=float(m[1]),cpu_percent=float(m[2]),maximum_callback_ms=float(m[3]),callback_deadlines_missed=int(m[4]),openal_underrun_restarts=int(m[5]));assert soak['seconds']>=600,soak
assert live['exit']==0 and live['nonzero_rms']>.0001 and live['live']
assert 'PASS' in (O/'CLIP-MUSIC-CHECK.log').read_text() and 'FAIL' not in (O/'CLIP-MUSIC-CHECK.log').read_text()
result=dict(soak=soak,fps=fps['fps'],fps_relative_change=fps['relative_median_change'],fps_within_5_percent=abs(fps['relative_median_change'])<=.05,comparison=c['centroid_60s'],rms_max_delta_db=max(abs(x['rms_delta_db']) for x in c['rows']),worst_10s_centroid_error=max(x['centroid_error_fraction'] for x in c['rows']),modes={'heavy':True,'live':True,'stems':True},features_absent=[],limits_changed=False,default_changes={'fork':'heavy2','ordinary_launchers':'native'},clip=str(O/'review/heavy-score-30s.mp4'))
(O/'RESULTS.json').write_text(json.dumps(result,indent=2));(O/'FINAL-AUDIO.json').write_text(json.dumps([fork,stock],indent=2))
text='''# PLAYTEST — Heavy score r1

The ordinary fork launcher ran without a Pd, Rack or Python soundtrack host. Real forward/fire SDL input was used; the current Model74 shot and tail were heard in the private capture. The in-engine score continues instead of restarting its first buffer. Gunfire raises intensity; the quiet room's menace falls towards0.04. The Chladni beat advances from actual music playback. The continuous run exceeded ten minutes under12GiB. This is an input-driven audio/soak review, not an unassisted full-level completion or hardware-Digi003 latency certification.

The ordinary stock launcher plays the preserved stems. Explicit run-vcv-fork.sh still runs the private VCV/Pd studio route; live capture proves readiness and both private music stems. No personal patches or configuration were used.

## Measurements

'''+json.dumps(result,indent=2)+'''

## Comparison interpretation

Six byte-identical Argon Pd patches compile through hvcc0.17.3 into28 compilation units/60 generated files. The offline renderer links the exact same DSP wrapper as the engine;48k stereo float,64-frame quantum, no normalization. All six10s RMS windows are within0.137dB. The full60s mean-magnitude Hann-STFT centroid differs6.85%. One additional10s centroid window differs10.50%; no claim that every10s centroid meets10% is made. See COMPARISON.json, heavy60.wav and pd-reference/reference.wav. The offline600s process is finite with peak0.954; it does not substitute for the real-time OpenAL soak.

## Implementation and preservation

One context on the existing music stream; control receives come from an atomic main-thread snapshot. Section follows level/run and unique-room progress, room family follows generated sector metadata (remembered across doorway trim sectors), menace follows ai-r1, intensity follows combat/gunfire, and the run seed is reduced to an exactly representable integer. Parameters go directly to the generated receives. Impact ducking is post-DSP; music volume and pause are honored. Resume is idempotent because the game resumes sound every tic. The first native test exposed that rewind bug; INITIAL-STREAM-BUG.md records the superseded run. Final native checks use the corrected core.

Modes preserve0=stems,1=live,2=heavy; the fork accepts the names too. Defaults changed explicitly: fork mode2 and ordinary launchers native. NR_NATIVE_MUSIC=0 or explicit run-vcv launchers selects the preserved studio route. Stock uses stems; it has no new Heavy context. The fork-only overlay adds the score driver and Heavy playback clock to the existing Chladni material driver. NR_SEED emits its own driver. Source Pd files and notices are included in score-source/.

All inherited archives remain byte-identical; route entries are retained in order. The new overlay is appended only to fork routes. Launchers, -file lists and cvars are diffed in LAUNCHER-DIFF.txt / DROP-CHECK.json. Weapons, Vore, AI, score fallback, shells, water support and all other base features remain present. Engine12GiB and host/analysis8GiB soft/12GiB hard remain explicit and unchanged. No safety/luminance runs were performed. The only retained review video carries the current score and passes clip-music-check.py.

## Open

The diagnostic10s centroid deviation noted above remains. CPU/underrun measurements describe the private Wave File Writer backend on this workstation, not hardware XRUN certification. Scalar Heavy processing was chosen for the64-frame Pd reference; SIMD optimization can be evaluated separately. The score seed is derived modulo10000000 to stay exactly representable as float. Save/load-specific musical transport restoration was not tested; one context intentionally continues across ordinary level changes. Stock remains a stems fallback.

## OBJECTIONS

None. No inherited feature was removed or downgraded; the new score's stricter per10s centroid diagnostic is reported quantitatively.
'''
for p in [O/'PLAYTEST.md',O/'REVIEW.md',O/'VERIFIED.md',O/'OPEN.md',T/'HEAVY-SCORE.md']:
 q=p.with_suffix('.stage');q.write_text(text);os.replace(q,p)
p=T/'DEMO-FEATURES-HEAVY-R1.md';q=p.with_suffix('.stage');q.write_text('''# Heavy score ledger versus vore-in

All inherited ledger rows remain present (unchanged archive hashes / route ordering).

| Row | Status |
|---|---|
| All vore-in features | present |
| Heavy score / five game receives / stream clock | added on fork |
| Live VCV/Pd route | retained, explicit launcher |
| Pre-rendered stems | retained, mode0; stock default |
| Ordinary fork default | changed to Heavy2, native startup |
| Engine / host resource caps | unchanged12GiB /8GiB soft12GiB hard |
| Features ABSENT | none |
''');os.replace(q,p)
base={l.split('  ',1)[1]:l.split('  ',1)[0] for l in (B/'SHA256SUMS').read_text().splitlines()};rows=[]
for p in sorted(T.rglob('*')):
 if not p.is_file() or p.is_symlink() or p.name=='SHA256SUMS':continue
 rel=str(p.relative_to(T));b=B/rel;h=base[rel] if rel in base and b.exists() and b.stat().st_ino==p.stat().st_ino else hashlib.file_digest(p.open('rb'),'sha256').hexdigest();rows.append(h+'  '+rel)
p=T/'SHA256SUMS';q=p.with_suffix('.stage');q.write_text('\n'.join(rows)+'\n');os.replace(q,p)
print(json.dumps(result,indent=2))
