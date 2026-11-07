"""Independent packed skin check: joint-zone locality and wrist collapse proxy."""
from pathlib import Path
import json,resource,sys
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'weapon-rigid'));from iqm_tools import load,globals_
O=Path(sys.argv[1]);D=O/'r5b';rows=[]
for kind in ['mace','model74','ergonomic','original']:
 a=load(D/(kind+'-grip.iqm'));ids={j['name']:i for i,j in enumerate(a['joints'])};b=globals_(a);inv=np.linalg.inv(b);hi=next(x['first_frame'] for x in a['animations'] if x['name']=='HOLD');h=globals_(a,hi);hand=[]
 for m in a['meshes']:
  if m['name']=='hands':hand.extend(range(m['first_vertex'],m['first_vertex']+m['num_vertices']))
 rec=dict(weapon=kind,helper_bones=[n for n in ids if '_wrist_q' in n],outside_zone_blend_failures=0,max_bridge_distance_u=0.,neutral_hold_max_displacement_u=0.,minimum_joint_radius_ratio=1.,minimum_by_action={})
 for side in ['L','R']:
  wi=ids[side+'_wrist'];selected=[]
  for vi in hand:
   v=a['vertices'][vi];names=[a['joints'][bi]['name'] for bi,w in v['weights']]
   if not all(n.startswith(side+'_') for n in names):continue
   bridge=any('_wrist_q' in n for n in names)
   if not bridge:continue
   dist=float(np.linalg.norm(np.array(v['position'])-b[wi,:3,3]));rec['max_bridge_distance_u']=max(rec['max_bridge_distance_u'],dist)
   bones=[bi for bi,w in v['weights'] if w>.05];nonadjacent=any(a['joints'][x]['parent']!=y and a['joints'][y]['parent']!=x for x in bones for y in bones if x!=y)
   if nonadjacent and dist>1.2+.002:rec['outside_zone_blend_failures']+=1
   if dist>.1:selected.append(vi)
  points=np.array([a['vertices'][i]['position']+[1] for i in selected]);radius=np.linalg.norm(points[:,:3]-b[wi,:3,3],axis=1);groups={}
  for vi,source in enumerate(selected):
   for bi,w in a['vertices'][source]['weights']:groups.setdefault(bi,[]).append((vi,w))
  group=[(bi,np.array([x[0] for x in pairs]),np.array([x[1] for x in pairs])) for bi,pairs in groups.items()]
  def skin(g):
   result=np.zeros((len(points),3));palette=g@inv
   for bi,ix,w in group:result[ix]+=(points[ix]@palette[bi].T)[:,:3]*w[:,None]
   return result
  hold=skin(h);rec['neutral_hold_max_displacement_u']=max(rec['neutral_hold_max_displacement_u'],float(np.linalg.norm(hold-points[:,:3],axis=1).max()))
  for an in a['animations']:
   low=1.
   for fi in range(an['first_frame'],an['first_frame']+an['num_frames']):
    g=globals_(a,fi);posed=skin(g);ratio=float((np.linalg.norm(posed-g[wi,:3,3],axis=1)/radius).min());low=min(low,ratio)
   rec['minimum_by_action'][an['name']+'/'+side]=low;rec['minimum_joint_radius_ratio']=min(rec['minimum_joint_radius_ratio'],low)
 rows.append(rec);print(rec,flush=True)
(D/'SKIN-QC.json').write_text(json.dumps(rows,indent=2));assert not any(r['outside_zone_blend_failures'] for r in rows);assert all(r['neutral_hold_max_displacement_u']<.002 and r['minimum_joint_radius_ratio']>.75 for r in rows)
