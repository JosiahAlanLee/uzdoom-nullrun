from pathlib import Path
import json,shutil,os,hashlib
R=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104');O=R/'demo-v1-7-rc3';T=O/'trial';root=Path(json.loads((O/'CAPTURE.json').read_text())['root']);review=O/'review';review.mkdir(exist_ok=True)
text=(root/'log-proof.txt').read_text()
assert 'VALVE_DAMAGE raw=10 dealt=18 delta=18 valve=0' in text
for s in ['stage=0 actors=0','stage=1 actors=0','stage=2 actors=1','stage=3 actors=1','cue=feel/servo gain=0.8000 playing=1']:assert s in text,s
for label in ['off-idle','off-attack','on-idle','on-attack']:shutil.copyfile(root/(label+'.png'),review/(label+'.png'))
# No video is requested or delivered. Remove only our diagnostic encoded movies.
for p in (O/'tests/mobs/runs').rglob('*.mp4'):p.unlink()
audio=json.loads((O/'PLAIN-AUDIO.json').read_text());assert len(audio)==2
for a in audio:assert a['wave_writer'] and a['current_score'] and a['shots'] and a['audio_rms']>0 and a['exit_code']==0 and not a['script_error']
msg='''# PLAYTEST — Demo v1.7 RC3

The requested valve suppression works in native 1920x1080 GL views from behind: off-idle/off-attack show no valve; on-idle/on-attack restore the closed/open valve. Captures use a private fixed-camera MAP61 diagnostic actor and forced slam animation/window, not an unassisted playthrough. No extra fixture ships in trial.

The rear vulnerable hit with nr_occluder_valve=0 dealt 18 from raw 10; health fell by 18, with no Valve actor. DamageMobj/PictureHit and WeakUntil are unchanged. Servo sound confirmation records feel/servo playing=1 at gain .8 and VALVE_OPEN; it does not require the model. The periodic one-second servo=0 sample is after the short tell finished, not a failed tell.

Both standalone run-fork.sh and run.sh loaded MAP61 with no game helper and private Wave File Writer, current field61 score, a real SDL fire input and audible non-silent SFX/music. Clean SDL closes, exit 0, no ZScript errors. Explicit 12 GiB engine cap unchanged. No engines ran while PLAYTEST-IN-PROGRESS existed; GPU lock held.

Only interstitials.pk3 changes (loop.zs and CVARINFO). This package overrides earlier loop.zs copies. Initial combined.pk3 edit was restored; initial captures showing a valve at 0 are superseded by CAPTURE.json's run. Final fork audio was rerun after the active-package correction; stock audio loaded the corrected package. No runtime rebuild or binary change required.

nr_occluder_valve is new server bool, default false; true restores original cosmetic behavior. Existing actor is destroyed at the next UpdateValve tick when toggled off. Rear weak point, window, head bait, servo/log and damage remain. All models remain packaged. Load order/configs/resources/cvars unchanged apart from this new default and private path rebases. See PACKAGE.patch, PRESERVATION.json, PLAIN-AUDIO.json, CAPTURE.json and review/*.png.

Open: none. OBJECTIONS: none. No Blender renders, safety or luminance analysis, or video deliverable.
'''
for p in [O/'PLAYTEST.md',O/'REVIEW.md',T/'PLAYTEST.md',T/'REVIEW.md']:
 q=p.with_name(p.name+'.stage');q.write_text(msg);os.replace(q,p)
for p in [O/'OPEN.md',T/'OPEN.md']:
 q=p.with_name(p.name+'.stage');q.write_text('Open: none. Inherited RC2 issues remain unchanged. Initial inactive-package diagnostic is superseded; see PLAYTEST.md.\nOBJECTIONS: none.\n');os.replace(q,p)
# Reuse the verified RC2 manifest for unchanged bytes; replace changed/rebased records and append new files.
base=R/'demo-v1-7-rc2/trial';lines=[]
for line in (base/'SHA256SUMS').read_text().splitlines():
 old,rel=line.split('  ',1);p=T/rel
 if p.exists():
  b=base/rel;h=old if p.stat().st_ino==b.stat().st_ino else hashlib.file_digest(p.open('rb'),'sha256').hexdigest();lines.append(h+'  '+rel)
seen={l.split('  ',1)[1] for l in lines}
for p in T.rglob('*'):
 if p.is_file() and not p.is_symlink() and p.name!='SHA256SUMS' and str(p.relative_to(T)) not in seen:lines.append(hashlib.file_digest(p.open('rb'),'sha256').hexdigest()+'  '+str(p.relative_to(T)))
q=T/'SHA256SUMS.stage';q.write_text('\n'.join(sorted(lines))+'\n');os.replace(q,T/'SHA256SUMS')
(review/'SHA256SUMS').write_text(''.join(hashlib.file_digest(p.open('rb'),'sha256').hexdigest()+'  '+p.name+'\n' for p in sorted(review.glob('*.png'))))
print('Final evidence, review stills and manifests prepared')
