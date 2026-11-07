from pathlib import Path
import json,hashlib,os,subprocess,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/vore-in');T=O/'trial';B=O.parent/'demo-v1-8-rc1/trial';r=json.loads((O/'RESULTS.json').read_text());rig=json.loads((O/'RIG-AUDIT.json').read_text());audio=json.loads((O/'PLAIN-AUDIO.json').read_text());assert len(audio)==2 and all(x['wave_writer'] and x['audio_rms']>.0001 and x['shots']>0 and not x['script_error'] for x in audio)
assert all(len(r['review-'+str(m)]['spawns'])==2 and r['review-'+str(m)]['all_tells_fair'] for m in [61,62,63])
assert len(r['review-46']['spawns'])>=1 and r['review-46']['all_tells_fair']
assert r['projectile-70']['outrun'] and r['projectile-70']['corner'] and len(r['fps'])==4 and all(x['gate'] for x in r['fps'])
text='''# Vore Spindle integration

## PLAYTEST

Controlled native player-eye encounters and ordinary-launcher movement/fire checks are documented below. These are not a claim of an unassisted full-level completion. The candidate remains available for Josiah's review.

Base: demo-v1-8-rc1/trial. All inherited game packages, creatures, attack timing tables, weapons, score, shell geometry and routes are preserved. The new Spindle package is appended. The fork uses the completed environment engine lineage; unrelated environment overlays are not added to this base.

## Behaviour

Default nr_vore_spindle=1, nr_vore_spindle_count=2 (effective 0..2; initial map placement). It holds its bank/island station. Existing AI director perception, acoustic portal paths and menace/breather admission are used with territorial hearing; no pursuit. Sound can turn it to a last-known position; launch requires current sight within64..448u. The accepted ribs-open launch animation gives50tics (1.429s) before the release,62tics (1.771s) remaining animation/recovery,then105tics cooldown. It does not alter Armature, Visitor or Occluder timing.

The spore travels2.4u/tic for105tics maximum (252u horizontal, at most263u in3D), turns at most1degree/tic for53tics, within±25degrees of its committed heading, and cannot steer without sight. Real world collision stops it.24 fixed direct damage; no splash or navigation around corners. Tell/launch reuse the inherited coil/plate recordings. Launch sound's1200u attenuation range and900u acoustic event exceed the spore's range.

The full r2 mesh is uniformly scaled0.32: standing model46.994u, actor48u high/radius32, native player60u (canonical reference56u). Materials and all99 bones/1186frames are unchanged. Perception currently reuses the territorial/Occluder profile of the existing director. All four support chains stay within0.00012% length error; no nonadjacent bone blend pairs. Clay sheet rendered on the Mac (METAL),30poses across10animations. Source articulation/cable audits accompany the new limb audit.

## Results

'''
text+='```json\n'+json.dumps(r,indent=2)+'\n```\n'
text+='''
## Evidence

review/: native1920x1080 idle, tell, launch/recovery stills. CLAY-POSE-SHEET.jpg: all animation families. COMPILE-FINAL.log: fork/stock ZScript checks. PLAIN-AUDIO.json / AUDIO.log: private Wave File Writer, music and real shot/movement on both ordinary launchers, under12GiB. ASSET-PROVENANCE.json: accepted mesh/texture identity. DROP-CHECK.json and LAUNCHER-DIFF.txt: inherited archives identical and ordered routes retained. SEED7.log: actual NR_SEED generator and placement hook. No safety/luminance runs or retained videos were requested or made.

## Open

The accepted rig has four support legs; lore describes three. Integration preserves the accepted asset rather than deleting a leg. Spawns are on existing dry room-floor banks; this change adds no island mesh or water geometry. MAP48's Descent receives no new station: requested generated sump/weir rooms and MAP46 water banks are targeted. All r2 clips are retained, but this territorial adapter plays idle, launch and collapse; it does not walk/climb off the bank. No new Armature-control mechanic was introduced. The second MAP46 station remains collision-blocked and is rejected; the Loop therefore has one resident, within the requested one-or-two initial count. Initial failed north-bank placement captures remain in evidence/loop-placement-failure; MAP46-POSITION-FIX.json records the two literal placement corrections. Generated-map scripts, model bindings and combat behavior were unchanged by that correction, so earlier generated-room timing/FPS evidence remains applicable. PRE-LAUNCH-PACKAGE-UPDATE.json records the earlier disable-memory cleanup before the first native engine started, while it was blocked on GPU flock. The accepted collapse clip is retained; death rendering was not separately exercised here. No full unassisted exit run is claimed.

## OBJECTIONS

Canon mismatch: four support legs in the accepted r2 asset versus three in NR-091-V. No inherited feature removed or disabled.
'''
for p in [O/'REVIEW.md',O/'OPEN.md',O/'VERIFIED.md',T/'VORE-SPINDLE.md']:
 q=p.with_suffix('.stage');q.write_text(text);os.replace(q,p)
ledger='''# Vore Spindle feature additions

All DEMO-FEATURES-V18-RC1 rows remain present. No inherited PK3 content changes.

| Feature | Status |
|---|---|
| Inherited v1.8 rc1 features | present, unchanged archives/routes |
| Rigged Spindle on generated sump/weir stations and Loop water banks | added |
| Territorial AI / visible launch tell / bounded spore | added |
| nr_vore_spindle / nr_vore_spindle_count | defaults1 /2; maximum2 per map |
| Engine address-space cap | unchanged12GiB |
| Features ABSENT versus base | none |
'''
p=T/'DEMO-FEATURES-VORE.md';q=p.with_suffix('.stage');q.write_text(ledger);os.replace(q,p)
base={l.split('  ',1)[1]:l.split('  ',1)[0] for l in (B/'SHA256SUMS').read_text().splitlines()};sums=[]
for p in sorted(T.rglob('*')):
 if not p.is_file() or p.is_symlink() or p.name=='SHA256SUMS':continue
 rel=str(p.relative_to(T));b=B/rel;h=base[rel] if rel in base and b.exists() and p.stat().st_ino==b.stat().st_ino else hashlib.file_digest(p.open('rb'),'sha256').hexdigest();sums.append(h+'  '+rel)
p=T/'SHA256SUMS';q=p.with_suffix('.stage');q.write_text('\n'.join(sums)+'\n');os.replace(q,p)
print(text)
