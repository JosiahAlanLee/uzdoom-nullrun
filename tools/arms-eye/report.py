from pathlib import Path
import os,json,hashlib,zipfile,resource,subprocess
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
from PIL import Image,ImageDraw
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/arms-eye');T=O/'trial';B=O.parent/'arms-argon-r2/trial';R=O/'review'
def put(p,s):
 q=p.with_name(p.name+'.stage');q.write_text(s);os.replace(q,p)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
with zipfile.ZipFile(B/'magmace-lit.pk3') as a,zipfile.ZipFile(T/'magmace-lit.pk3') as b:
 assert a.namelist()==b.namelist();assert [n for n in a.namelist() if a.read(n)!=b.read(n)]==['MODELDEF'];assert b.read('MODELDEF').replace(b'Offset 0 -16 -3',b'Offset 0 0 0')==a.read('MODELDEF')
for n in ['fork.ini','player.ini','load-order.json']:assert (T/n).read_bytes()==(B/n).read_bytes()
for p in B.glob('*.pk3'):
 if p.name!='magmace-lit.pk3':assert os.path.samefile(p,T/p.name)
for p in B.glob('*.sh'):assert (T/p.name).read_text().replace(str(O),str(B.parent))==p.read_text()
package=sha(T/'magmace-lit.pk3');aud=json.loads((O/'PLAIN-AUDIO.json').read_text());assert len(aud)==2
assert all(x['weapon_overlay_sha256']==package and x['wave_writer'] and x['current_score'] and x['shots'] and x['exit_code']==0 and not x['script_error'] and '12884901888          12884901888' in x['limits'] for x in aud)
for mode in ['stills','video']:
 c=json.loads((O/('CAPTURE-'+mode+'.json')).read_text());run=Path(c['root']);assert json.loads((run/'build.sha256.json').read_text())['magmace-lit.pk3']==package;assert not any(w in (run/'log-proof.txt').read_text(errors='replace') for w in ['Script error','VM execution aborted','*** Fatal Error ***'])
assert 'RESULT: PASS' in (R/'clip-music-check.txt').read_text()
v=json.loads((R/'movie-probe.json').read_text());stream=next(x for x in v['streams'] if x['codec_type']=='video');assert (stream['width'],stream['height'])==(1920,1080);assert abs(float(v['format']['duration'])-20)<.15
rows=json.loads((O/'ENGINE-MEASURES.json').read_text())['rows'];assert len(rows)==9
lines=['# Native screen measures beside Claude\'s eye+3/forward16 renders','',
'Both hands and stock bodies are visible on each gun. No end-on butt cap is visible. Ready framing matches: top edges agree within1pixel, and centroid differences are at most1.22%of frame width/0.48%of height. This is a framing comparison, not a lighting/material or identical animation-phase claim.','',
'Native masks: HUD-hidden minus same-tic r_drawplayersprites=false background, max-channel delta>12/255, components>=64pixels. Reference masks: distance>5/255 from uniform background, same component cutoff. Lighting-sensitive segmentation is conservative; these are normalized silhouette measures, not semantic mesh-ID masks or photosensitivity checks.','',
'| Gun / action | Native coverage | Claude coverage | Native centroid | Claude centroid | Native top | Claude top | Action-specific reference |','|---|---|---|---|---|---|---|---|']
for r in rows:
 a=r['engine'];g=r['reference'];lines.append(f"|{r['frame']}|{a['coverage']*100:.3f}%|{g['coverage']*100:.3f}%|({a['cx']:.4f},{a['cy']:.4f})|({g['cx']:.4f},{g['cy']:.4f})|{a['top']:.4f}|{g['top']:.4f}|{'yes' if r['reference_action_matches'] else 'no: ready reference supplied'}|")
lines+=['','Claude’s pick includes Model74 ready/fire/pump references and only ready references for ergonomic/original. Their other panels are explicitly compared to the ready image. Original has no PUMP animation/stroke: its third capture is the inherited post-shot timing window. Native timed fire/pump samples are not guaranteed to be the exact frame selected for Blender. Every default/no-HUD/background triple has the same paused game tic.','',
'All three guns: matches Claude ready framing YES; hands both visible YES; stock BODY visible YES; end-on BUTT CAP visible NO. Native/default and no-HUD originals are1920x1080; side-by-side panels are resized review layouts.']
put(O/'MEASUREMENTS.md','\n'.join(lines)+'\n')
meta=json.loads((O/'CAPTURE-stills.json').read_text());run=Path(meta['root']);sheet=Image.new('RGB',(1920,1080));d=ImageDraw.Draw(sheet)
for i,k in enumerate(['model74','ergonomic','original']):
 for j,phase in enumerate(['ready','mid-fire','mid-pump']):
  im=Image.open(run/(k+'-'+phase+'-default.png'));assert im.size==(1920,1080);im.thumbnail((640,360));sheet.paste(im,(j*640,i*360));d.text((j*640+10,i*360+58),k+' / '+phase,fill='white')
sheet.save(R/'action-contact-sheet.png')
text='''# Playtest — eye-height offset works and matches the requested framing

All three guns now sit farther forward and lower as in Claude’s pick renders. The two hands and more of the stock bodies are visible; the weapon no longer fills the near camera in the same way. Model74 and ergonomic present a rising barrel; original keeps its supplied side-handle hold. The ready-view top edges match Claude’s images within1pixel. Native materials/lighting differ from Blender because no texture or lighting change was authorized. The mace is untouched by byte-level proof, not a newly re-posed version.

This is a fixed MAP61 review session, not an unassisted full exit playthrough. The private fixture grants/selects the guns, holds the review location and removes enemies only for captures. Ordinary launcher smoke checks use real movement/fire input without that fixture. Candidate is available; Josiah decides whether he likes the new hold.

## Exactly one shipped change

Base: arms-argon-r2/trial, hardlinked. Only MODELDEF inside magmace-lit.pk3 differs: the three gun definitions share Offset0 -16 -3 instead of0 0 0. All IQMs, weapon.zs, animation/state timing, recoil, skins, cvars, FOV, mace definition, game packages, score, engine binaries and routes remain unchanged. Support/launcher absolute paths are rebased into this trial’s private hardlinked live support. No dropped or disabled feature. Staged rename detaches the overlay; base packages and bank remain hardlinks.

RenderHUDModel in src/r_data/models.cpp applies scale(xscale,zscale,yscale/fovscale), then translation(xoffset/xscale,zoffset/zscale,yoffset/yscale), before the90deg/-AngleOffset rotations. Scale1 -1 1 and AngleOffset90 make the rotations cancel. Offset0 -16 -3 is camera(0,-3,-16/fovscale), matching +16forward/-3up in the70deg HUD camera. It is a rigid translation of the entire posed rig, not a bone/hand/weapon fit or pitch change. Actual player/world eye height is unchanged. This is the only new default placement; cvar defaults, resource limits and guard settings are unchanged.

## Evidence and checks

18native1080p stills (three actions per gun, default display and HUD-hidden), nine same-tic background masks, nine side-by-side Claude panels, ready and action sheets. Inherited display settings are used except required1920x1080 resolution. Pose pairs are paused at exactly the same game tic; no-HUD hides2D while retaining models, and the background also hides player models. No game-clock override. MEASUREMENTS.md gives coverage/centroid/top for all9samples; ENGINE-MEASURES.json records source paths. Stock bodies are visible, butt endcaps are not. Original’s third image is post-shot, since no pump clip exists.

The20s1920x1080 clip review/arms-eye-current-score-20s.mp4 carries the unchanged current field61 score and gun sounds. Official clip-music-check.py PASS,3windows and0retired-bank matches. Movie dimensions/duration and source overlay hash were checked. No safety/luminance checks were run. No new Blender render or engine build.

Both ordinary native fork and stock launcher checks passed: Wave File Writer, non-silent current score plus shot/SFX, clean SDL close, AS soft/hard12GiB. NR_NATIVE_MUSIC=1 standalone route was exercised; live Rack/Pd support is retained but not started. Physical audio endpoints blocked; no personal patches/config touched. Analysis8GiB/engine12GiB caps remain. GPU-HEAVY.lock and PLAYTEST-IN-PROGRESS are honored.

The previous job’s private video startup fatal was not reproduced here. The review fixture now waits35tics before inventory/selection work instead of forcing ready-weapon/psprite pointers during WorldLoaded. This only changes the private capture helper and is not a demonstrated root-cause fix; trial gameplay is unchanged.

## Open

- Josiah’s visual verdict on the new eye/stock placement; no additional fitting was attempted.
- Matching is camera/framing, not Blender material/exposure equivalence or exact fire/pump frame synchronization.
- Original still has no pump stroke. Ergonomic/original phase-specific reference renders were not supplied.
- No full playthrough, skeleton re-audit, live host test or new crash diagnosis.

## OBJECTIONS

None.
'''
put(O/'PLAYTEST.md',text);put(O/'OPEN.md',text[text.index('## Open'):]);put(O/'REVIEW.md','Read PLAYTEST.md first. The requested rigid offset works in native captures.\n\nreview/ready-native-vs-claude.png; action-contact-sheet.png; *-vs-claude.png; stills/*-default.png and *-nohud.png; arms-eye-current-score-20s.mp4; clip-music-check.txt. MEASUREMENTS.md gives all native/reference screen figures.\n')
for n in ['PLAYTEST.md','OPEN.md','REVIEW.md']:put(T/n,(O/n).read_text()+'\nFull evidence: '+str(O)+'\n')
put(T/'DEMO-FEATURES-ARMS-EYE.md','All arms-argon-r2 ledger rows and routes retained; ABSENT:none. Only MODELDEF three gun offsets changed to0 -16 -3, equivalent +16forward/-3up HUD camera units. Mace, IQMs, weapon.zs, cvars, FOV and limits unchanged. Stock bodies now visible as in requested reference. Native stills/20sclip/audio checks passed; see PLAYTEST.md.\n')
put(O/'ARTIFACTS.json',json.dumps(dict(package_sha256=package,changed_members=['MODELDEF'],all_iqms_weapon_zs_mace_unchanged=True,clip_sha256=sha(R/'arms-eye-current-score-20s.mp4'),integration=json.loads((O/'INTEGRATION.json').read_text()),source_branch='codex/engine-combined-r1',binaries={n:sha(T/n) for n in ['fork-runtime/uzdoom','runtime-binary/uzdoom']}),indent=2))
print('PASS exact scoped offset, native stills/video/current-score gate and both audio checks')
