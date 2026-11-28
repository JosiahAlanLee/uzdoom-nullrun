import sys,json,resource
from pathlib import Path
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'weapon-rigid'));from iqm_tools import globals_
def points(a,kind):
 g=globals_(a,next(x['first_frame'] for x in a['animations'] if x['name']=='HOLD'));bg=globals_(a);skin=g@np.linalg.inv(bg);groups={};C=np.eye(4)
 if kind!='mace':C[:3,:3]*=8;C[:3,3]=[0,35.2,-15.2]
 for v in a['vertices']:
  b=max(v['weights'],key=lambda x:x[1])[0];name=a['joints'][b]['name'];
  if name in ['Service_shell','Repair_tin']:continue
  label='weapon' if v['material'] not in ['hands','props'] else 'L' if name.startswith('L_') and name.split('_')[1] not in ['shoulder','forearm'] else 'R' if name.startswith('R_') and name.split('_')[1] not in ['shoulder','forearm'] else None
  if label:
   p=sum((skin[bi]@[*v['position'],1]*w for bi,w in v['weights']),np.zeros(4));groups.setdefault(label,[]).append((C@p)[:3])
 return {k:np.array(v) for k,v in groups.items()}
if __name__=='__main__':
 R=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104')
 for job in ['weapons-r2','mace-r3c']:
  for kind in ['mace','original','model74','ergonomic']:
   f=R/job/(kind+'-combined.json')
   if not f.exists():continue
   p=points(json.loads(f.read_text()),kind)
   print(job,kind,{k:np.round(( (v[:,[0,2]]/v[:,1,None]).min(0)+(v[:,[0,2]]/v[:,1,None]).max(0))/2,4).tolist() for k,v in p.items()})
