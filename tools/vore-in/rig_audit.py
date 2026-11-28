from pathlib import Path
import json,math,resource,shutil
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/vore-in');A=Path('/home/echevarian/dev/shared/codex/vore-spindle-rig-20261104/r2');a=json.loads((A/'engine-source.json').read_text());by={b['name']:i for i,b in enumerate(a['joints'])};rows=[]
for limb in ['FL','FR','HL','HR']:
 chain=[f'Leg_{limb}_Hip',f'Leg_{limb}_Knee',f'Leg_{limb}_Ankle',f'Foot_{limb}'];err=0;lengths=[]
 for n in chain[1:]:
  i=by[n];rest=math.dist(a['joints'][i]['trs'][:3],[0,0,0]);lengths.append(rest*.32)
  for f in a['frames']:err=max(err,abs(math.dist(f[i][:3],[0,0,0])/rest-1))
 rows.append(dict(limb=limb,max_length_error_fraction=err,lengths_u=lengths,pass_=err<.01))
nonadj=0
for v in a['vertices']:
 ids=[w[0] for w in v['weights'] if w[1]>.001]
 for i,b in enumerate(ids):
  for c in ids[i+1:]:
   if a['joints'][b]['parent']!=c and a['joints'][c]['parent']!=b:nonadj+=1
r=dict(nonadjacent_blended_pairs=nonadj,bones=len(a['joints']),frames=len(a['frames']),rig_scale=.32,height_u=146.854888916*.32,radius_u=32,limbs=rows,accepted_asset_unmodified=True,canon_discrepancy='Accepted r2 asset has four support legs (FL/FR/HL/HR), while NR-091-V describes three limbs. No limb removed or rig reauthored in integration.')
(O/'RIG-AUDIT.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
for n in ['numeric-gate.json','articulation-audit.json','native-cable-audit.json','iqm-audit.json']:shutil.copyfile(A/n,O/('source-'+n))
