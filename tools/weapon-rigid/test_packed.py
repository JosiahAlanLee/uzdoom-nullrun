"""Exercise the engine's exact post-interpolation constraint on shipped packed keys."""
import os,sys,json,struct,subprocess,resource
from pathlib import Path
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from scipy.spatial.transform import Rotation,Slerp
from iqm_tools import load
O=Path(sys.argv[1]);results=[]
for kind in ['mace','original','model74','ergonomic']:
 a=load(O/(kind+'-grip.iqm'));ids={q['name']:i for i,q in enumerate(a['joints'])};f=np.array(a['frames']);samples=[(len(f),len(f),0)];f=np.concatenate([f,np.array([[j['trs'] for j in a['joints']]])],axis=0)
 for anim in a['animations']:
  for k in range(anim['num_frames']):
   i=anim['first_frame']+k;samples.append((i,i,0))
   if k+1<anim['num_frames']:samples.append((i,i+1,.5))
 # Reachable authored holds crossfade to/from every action endpoint.
 hold=next(x['first_frame'] for x in a['animations'] if x['name']=='HOLD')
 for anim in a['animations']:
  for i in [anim['first_frame'],anim['first_frame']+anim['num_frames']-1]:
   for t in [.1,.25,.5,.75,.9]:samples.append((hold,i,t))
 p=O/(kind+'-native-poses.bin')
 with p.open('wb') as out:
  ar=[]
  for side in ['L','R']:ar.extend(ids[x] for x in [side+'_shoulder',side+'_forearm',side+'_wrist',side+'_palm','NR_GripCentre'+side,'Att_Foregrip' if side=='L' else 'Att_Grip','NR_GripAxis'+side,'NR_GripFree'+side])
  out.write(struct.pack('<'+str(19+len(ids))+'i',len(ids),len(samples),ids['NR_WeaponMotion'],*ar,*[q['parent'] for q in a['joints']]))
  for i,j,t in samples:
   v=f[i]*(1-t)+f[j]*t;q=f[i,:,3:7];qq=f[j,:,3:7].copy();qq[(q*qq).sum(1)<0]*=-1;v[:,3:7]=q*(1-t)+qq*t;v[:,3:7]/=np.linalg.norm(v[:,3:7],axis=1)[:,None];out.write(v.astype('<f8').tobytes())
 r=json.loads(subprocess.check_output([str(O/'test-packed-rigs'),str(p)]));r['kind']=kind;r['grip_error_hud_u']=[x*(1 if kind=='mace' else 8) for x in r['grip_error_model']];results.append(r);print(r,flush=True)
 assert max(r['length_fraction'])<.01 and max(r['grip_error_hud_u'])<.02 and max(r['axis_error'])<1e-5 and max(r['wrist_flex_deg'])<=80
(O/'NATIVE-CONSTRAINT-AUDIT.json').write_text(json.dumps(results,indent=2))
