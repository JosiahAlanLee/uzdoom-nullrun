"""Rigid-body skinning and constant-offset creature skeleton repair."""
import sys,json,resource,copy
from pathlib import Path
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from iqm_tools import load,globals_
O=Path(sys.argv[1]);rows=json.loads((O/'BEFORE-SKELETON-INVENTORY.json').read_text());report=[]
def skin(a,g,b):
 v=np.array([q['position']+[1] for q in a['vertices']]);out=np.zeros((len(v),3));sk=g@np.linalg.inv(b)
 for i in range(len(a['joints'])):
  pairs=[(vi,w) for vi,q in enumerate(a['vertices']) for bi,w in q['weights'] if bi==i]
  if pairs:
   ix=np.array([q[0] for q in pairs]);w=np.array([q[1] for q in pairs]);out[ix]+=(v[ix]@sk[i].T)[:,:3]*w[:,None]
 return out
for kind,ending in [('occluder','models/loop/occluder/occluder-v2.iqm'),('visitor','models/mobs/visitor/visitor.iqm'),('armature','models/loop/armature/armature-v3-4.iqm')]:
 row=next(x for x in rows if x['model']==ending);a=load(row['file']);old=copy.deepcopy(a);bg=globals_(a)
 mats=[];paths={}
 for i,m in enumerate(a['meshes']):
  name='part'+str(i);mats.append(name);paths[name]=m['material']
  for v in a['vertices'][m['first_vertex']:m['first_vertex']+m['num_vertices']]:v['material']=name
 # Joint-zone width is12percent of nearest incident anatomical segment, capped2u.
 zone={}
 for i,j in enumerate(a['joints']):
  lengths=[np.linalg.norm(bg[k,:3,3]-bg[i,:3,3]) for k,q in enumerate(a['joints']) if q['parent']==i]
  if j['parent']>=0:lengths.append(np.linalg.norm(bg[i,:3,3]-bg[j['parent'],:3,3]))
  zone[i]=max(.25,min(2.,min(lengths or [8])*.12))
 changed=0;kept_blends=0
 for v in a['vertices']:
  if len(v['weights'])<2:continue
  weights=sorted(v['weights'],key=lambda q:-q[1]);b0,b1=weights[0][0],weights[1][0];adj=a['joints'][b0]['parent']==b1 or a['joints'][b1]['parent']==b0;child=b0 if a['joints'][b0]['parent']==b1 else b1
  near=adj and np.linalg.norm(np.array(v['position'])-bg[child,:3,3])<=zone[child]
  if near:
   total=weights[0][1]+weights[1][1];new=[[b0,weights[0][1]/total],[b1,weights[1][1]/total]];kept_blends+=1
  else:new=[[b0,1.]]
  if new!=v['weights']:changed+=1;v['weights']=new
 if kind=='occluder':
  # Body bob travels on the root, never by stretching pelvis/spine/arms.
  oldbg=globals_(old)
  for fi,f in enumerate(a['frames']):
   oldg=globals_(old,fi);rootrot=oldg[0,:3,:3];pelvis=1
   f[0][:3]=(oldg[pelvis,:3,3]-rootrot@np.array(a['joints'][pelvis]['trs'][:3])).tolist()
   for i,j in enumerate(a['joints']):
    if j['parent']>=0:f[i][:3]=j['trs'][:3].copy()
    f[i][7:]=[1.,1.,1.]
  # Preserve each original pose's ground contact through whole-body root translation.
  for fi in range(len(a['frames'])):
   low_old=float(skin(old,globals_(old,fi),oldbg)[:,2].min());low_new=float(skin(a,globals_(a,fi),bg)[:,2].min());a['frames'][fi][0][2]+=low_old-low_new
 a['materials']=mats;a['material_paths']=paths
 (O/(kind+'-combined.json')).write_text(json.dumps(a));report.append(dict(kind=kind,changed_weights=changed,retained_adjacent_joint_blends=kept_blends,joint_zone_widths=zone,constant_local_offsets=kind=='occluder',floor='original pose mesh minimum Z preserved by root motion' if kind=='occluder' else 'original animation unchanged'))
 print(kind,changed,kept_blends,flush=True)
(O/'CREATURE-REPAIRS.json').write_text(json.dumps(report,indent=2))
