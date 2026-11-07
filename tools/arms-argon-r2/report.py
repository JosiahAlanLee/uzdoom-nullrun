"""Report exact integration and native evidence; never repair the assets."""
from pathlib import Path
import hashlib,json,os,resource,struct,subprocess,zipfile
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
from PIL import Image,ImageDraw
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/arms-argon-r2');T=O/'trial';R=O/'review';B=O.parent/'arms-r5/trial';S=Path('/home/echevarian/dev/shared/argon/20261107-025456-argon-arms-repair-r2')
def write(p,s):
 q=p.with_name(p.name+'.stage');q.write_text(s);os.replace(q,p)
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
package=sha(T/'magmace-lit.pk3');cap=json.loads((O/'CAPTURE-stills.json').read_text());run=Path(cap['root']);assert json.loads((run/'build.sha256.json').read_text())['magmace-lit.pk3']==package
assert not any(t in (run/'log-proof.txt').read_text(errors='replace') for t in ['Script error','VM execution aborted','Execution could not continue'])
audio=json.loads((O/'PLAIN-AUDIO.json').read_text());assert len(audio)==2 and all(x['weapon_overlay_sha256']==package and x['current_score'] and x['wave_writer'] and x['shots'] and x['exit_code']==0 for x in audio)
assert all('12884901888          12884901888' in x['limits'] for x in audio)
a=json.loads((O/'ENGINE-MEASURES.json').read_text());ready=[r for r in a['rows'] if r['frame'].endswith('-ready')]
lines=['# Native screen measures versus Argon R2','',
'Native1920x1080, inherited display settings: screenblocks10, fov90, supplied ViewModelFOV70, nr_weapon_placement=true and mod default nr_fixed_arms=true. Only required resolution is overridden in the private config. Pause holds default/no-HUD/background triples at the same game tic, asserted in measure.py. No source asset or pose/transform/state modification.','',
'Coverage is visible weapon+arms. Native masks use no-HUD minus same-tic r_drawplayersprites=false background: max channel difference>12/255, components>=64pixels. This conservative difference mask can miss dark/low-contrast geometry; Argon uses a semantic Z-buffer mask at480x270. Thus these are the same normalized screen quantities but not identical segmentation methods. Native barrel-axis values extrapolate the upper95pixels of silhouette and are a proxy, not a ballistic ray. Stock/end-cap and forearm cut-ring judgments are visual on native samples.','',
'| Weapon | Engine / Argon coverage | Engine / Argon centroid | Engine / Argon top | Stock engine/Argon | Cut ring engine/Argon | Axis x at y=.5 engine proxy/Argon |','|---|---|---|---|---|---|---|']
for r in ready:
 g=r['argon_ready'];k=r['frame'].removesuffix('-ready');axis='N/A' if k=='mace' else f"{r['barrel_axis_x_at_y05_proxy']:.4f} / {g['aim_x_at_y05']:.4f}"
 lines.append(f"|{k}|{r['coverage']*100:.3f}% / {g['coverage']*100:.3f}%|({r['cx']:.4f},{r['cy']:.4f}) / ({g['cx']:.4f},{g['cy']:.4f})|{r['overall_ymin']:.4f} / {g['overall_ymin']:.4f}|{'N/A' if k=='mace' else 'no/no'}|no/no|{axis}|")
lines+=['','All three ready gun axis proxies cross x=.45..55 at y=.5; ready crosshair-box mask count is zero. One Model74 mid-fire mask pixel touches the box edge; no threshold adjustment was made to suppress it. End-on stock means the butt/end cap, matching Argon stock_pixels; visible receiver/woodwork is not an exposed butt cap. No exposed forearm root ring was seen in the12native action samples. This is not an exhaustive per-frame geometry audit.','', '| Action sample | Tic | Coverage | Centroid | Top | Crosshair pixels |','|---|---|---|---|---|---|']
for r in a['rows']:lines.append(f"|{r['frame']}|{r['tic']}|{r['coverage']*100:.3f}%|({r['cx']:.4f},{r['cy']:.4f})|{r['overall_ymin']:.4f}|{r['crosshair_pixels']}|")
lines+=['','All12samples have nonzero coverage; both mace swing samples remain visible. Gun hands are visible in ready poses. Mace right-hand coverage is0in Argon’s own ready raster, and its right hand is not clearly visible in the native ready view; no re-pose attempted. Model74/ergonomic FIRE animations include a pump stroke. Original has no PUMP clip or pump stroke, so its third image is post-shot timing only. Two mace action labels are timed swing samples, not certified exact contact instants.','',
'Reference figures are from frame_report.json, which differs in places from NOTES.md prose (e.g. original aim_x). The JSON values are used without correction. CHANGES.md is absent from the supplied R2 directory. No source skeleton re-audit or authoring is claimed.']
write(O/'MEASUREMENTS.md','\n'.join(lines)+'\n')
sheet=Image.new('RGB',(1920,1440));d=ImageDraw.Draw(sheet)
for i,k in enumerate(['model74','ergonomic','original','mace']):
 for j,phase in enumerate(['ready','mid-fire' if i<3 else 'swing-load','mid-pump' if i<3 else 'swing-contact']):
  im=Image.open(run/(k+'-'+phase+'-default.png'));assert im.size==(1920,1080);im.thumbnail((640,360));sheet.paste(im,(j*640,i*360));d.text((j*640+10,i*360+58),k+' / '+phase,fill='white')
sheet.save(R/'action-contact-sheet.png')
v=next((O/'tests/mobs/runs').glob('argon-video-*'));assert '*** Fatal Error ***' in (v/'engine.log').read_text();frame=(v/'frame').read_bytes();w,h=struct.unpack_from('<II',frame,4);Image.frombytes('RGBA',(w,h),frame[64:64+w*h*4]).transpose(Image.Transpose.FLIP_TOP_BOTTOM).save(R/'video-startup-last-frame.png')
play='''# Playtest — Argon R2 arms integrate and render; video capture failed

The native still session shows visible gun hands and rising barrels on Model74 and ergonomic Transit; original Transit is visible in its supplied side-handle hold. The mace remains visible at ready and both captured swing instants, unlike R1's empty swing images. No exposed stock butt cap or forearm root ring was seen in these12samples. The supplied mace ready pose still hides its right hand (Argon’s raster likewise reports0right-hand coverage); this is disclosed, not re-authored. The hands/materials remain Argon’s supplied geometry with inherited game skins.

The subsequent video session hit *** Fatal Error *** before its first gameplay frame, after map initialization/tic0. The error supplied no stack. The same byte-identical package compiled and rendered the complete still session, and both ordinary fork and stock launcher audio/movement/fire checks passed. Therefore the fatal cannot be attributed to Argon’s files from this evidence. It resembles the earlier R1 pre-first-frame failure, but the cause remains unisolated. In accordance with the instruction to stop on an engine failure, no retry, asset repair or further capture launch was made. The requested20sMP4 was not produced; clip-music-check.py was not run without a video. See VIDEO.log, the failed run’s engine.log/log-proof.txt/process.json and review/video-startup-last-frame.png (the last startup image, not a captured gameplay crash frame).

## What changed

Started from arms-r5/trial, hardlinked. Six archive members were installed byte-for-byte from Argon20261107-025456: four rigid IQMs, MODELDEF and weapon.zs. Only five differ from the base (MODELDEF was already identical). Every other archive member, all cvars/routes (sprite fallback, hook, nr_fixed_arms0 and nr_transit_model1/2/3), load lists, INIs, score, creatures and binaries remain. No new engine build. Private copied live support and absolute launcher/support paths point into this output; no sessions write into arms-r5. Staged rename detaches replaced hardlinks. No authored pose, fit, skin, model transform or state-table repair was made.

## Verification

verify.py passed exact bytes, allowed replacement scope, INIs, launcher/load-order preservation and base package/bank hardlinks. Native1080stills use the inherited default display apart from required resolution, in a private fixed MAP61 fixture granting/selecting weapons and removing enemies only for capture. Each default/no-HUD/background triple shares one paused game tic. No-HUD hides2D drawing while preserving models. Delivered24default/no-HUD images plus12masks and ready/action contact sheets. MEASUREMENTS.md compares normalized native measures with Argon’s frame_report.json. Silhouette axis extrapolation is not a ballistic-ray test; coverage segmentation differs from the raster’s semantic mask.

Both ordinary launchers used native NR_NATIVE_MUSIC=1 route, no gameplay helper/extra INI: private Wave File Writer captured non-silent current field61 score and a gunshot/SFX, with AS soft/hard12GiB and clean SDL close. Live Rack/Pd host is retained but not exercised. Real audio endpoints blocked; no personal audio configuration touched. All engine runs honor PLAYTEST-IN-PROGRESS and GPU-HEAVY.lock. Analysis8GiB/engine12GiB caps remain. No safety/luminance analysis and no new Blender render.

## Limits

Original lacks PUMP geometry/stroke, so its third image is only a post-shot sample. Model74/ergonomic FIRE clips contain a pump segment. Mace sample names do not certify exact contact timing. The still session is not an unassisted full-map playthrough or an exhaustive skeleton/action audit. No video/current-score clip gate completion is claimed. CHANGES.md was absent; NOTES.md and frame_report.json supplied the comparisons. Candidate is available; Josiah decides promotion.
'''
open_text='''# Open

- Video session fatal before first gameplay frame; no stack/root cause. Same package passed stills and both ordinary launchers. Further attempts stopped;20sMP4 and official music gate remain incomplete.
- Argon/Josiah should review ready/action sheets. Mace ready right hand is not clearly visible (also0coverage in Argon raster), though weapon stays in both captured swings. No re-pose attempted.
- Original has no pump stroke. Native third sample is post-shot, not proof of pumping.
- Model74 mid-fire has1difference-mask pixel touching the crosshair box; report retained without threshold tuning.
- Metrics are conservative image-difference masks and silhouette-axis proxies, not semantic masks/ballistic rays. No full-frame skeleton/skin audit.
- Source CHANGES.md missing; some NOTES prose differs from frame_report.json. JSON used as numerical reference.
- No live Rack/Pd run or unassisted full exit playthrough.

## OBJECTIONS

None to integration scope. Assets are preserved exactly; failures/limits are returned for Argon/Josiah rather than repaired.
'''
write(O/'PLAYTEST.md',play);write(O/'OPEN.md',open_text);write(O/'REVIEW.md','Read PLAYTEST.md first: stills render successfully; video startup failed and further capture attempts stopped.\n\nreview/ready-contact-sheet.png; action-contact-sheet.png; stills/*-default.png and *-nohud.png; video-startup-last-frame.png. MEASUREMENTS.md and ENGINE-MEASURES.json compare native and Argon figures. No20sMP4.\n')
for n in ['PLAYTEST.md','OPEN.md','REVIEW.md']:write(T/n,(O/n).read_text()+'\nEvidence: '+str(O)+'\n')
write(T/'DEMO-FEATURES-ARMS-ARGON-R2.md','All arms-r5/v1.6 ledger rows and routes retained; features ABSENT: none. Six exact ArgonR2members installed, five differing; no other package members changed. Supplied weapon.zs recoil/state changes retained exactly; no cvar/resource-limit default changed. No asset repair. Native stills render; video startup fatal remains open.\n')
write(O/'ARTIFACTS.json',json.dumps(dict(source=str(S),package_sha256=package,integration=json.loads((O/'INTEGRATION.json').read_text()),stills_root=str(run),failed_video_root=str(v),binaries={n:sha(T/n) for n in ['fork-runtime/uzdoom','runtime-binary/uzdoom']},clip_delivered=False,clip_gate_run=False,defaults_changed=False),indent=2))
print('Report written: partial; no retry/repair; exact sources retained')
