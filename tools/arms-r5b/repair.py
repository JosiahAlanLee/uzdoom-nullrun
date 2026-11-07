"""Find legal wrist-roll/elbow-pole branches at fixed physical contacts."""
from pathlib import Path
import json,sys,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from scipy.optimize import least_squares
from rig import *
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'weapon-rigid'));from iqm_tools import globals_
from rig_math import trs
O=Path(sys.argv[1]);D=O/'r5b';a=json.loads((D/'mace-combined.json').read_text());ids={j['name']:i for i,j in enumerate(a['joints'])};bind=globals_(a);roots={};fit=next(x for x in json.loads((D/'FIT.json').read_text()) if x['weapon']=='mace');axisbody=np.array(fit['forward']);inv=np.linalg.inv(bind)
for s in ['L','R']:
 bi=ids[s+'_forearm'];pp=np.array([(inv[bi]@[*v['position'],1])[:3] for v in a['vertices'] if max(v['weights'],key=lambda w:w[1])[0]==bi]);roots[s]=pp[pp[:,1]<pp[:,1].min()+.25]
def margin(side,ar):
 ps=roots[side]@ar['forearm'][:3,:3].T+ar['forearm'][:3,3];ps=ps[(ps+OFFSET)[:,1]>.05];return float((project(ps)[:,1]-1).min()*1080) if len(ps) else 1e6
records=[]
for an in a['animations']:
 if not an['name'].startswith('BAT_'):continue
 for k in range(an['num_frames']):
  fi=an['first_frame']+k;g=globals_(a,fi)
  for s in ['L','R']:
   E=g[ids[s+'_forearm']].copy();E[:3,3]-=OFFSET;wr=g[ids[s+'_wrist']].copy();wr[:3,3]-=OFFSET;current=margin(s,{'forearm':E});target=g[ids['Att_Foregrip' if s=='L' else 'Att_Grip'],:3,3]-OFFSET;grip=wr[:3,3]+wr[:3,:3]@(PALM+CENTRE);error=np.linalg.norm(target-grip)
   if current>=8 and error<.025:continue
   axis=g[ids['AR4_WeaponMotion'],:3,:3]@axisbody
   best=None
   for sign in [1,-1]:
    def result(q):
     WR=grip_rotation(axis*sign,q[0]);ar,di=solve(s,target,WR,q[1]);mm=margin(s,ar);return ar,di,mm
    def residual(q):
     ar,di,mm=result(q);return [max(0,abs(di['flex'])-69.5)*5,max(0,abs(di['deviation'])-24.5)*10,di['reach_error']*20,max(0,12-mm)*.1]
    candidates=[]
    for roll in range(-180,180,60):
     for pole in range(-180,180,60):
      q=np.array([roll,pole],float);candidates.append((np.linalg.norm(residual(q)),q))
    for _,q in sorted(candidates,key=lambda x:x[0])[:3]:
     sol=least_squares(residual,q,max_nfev=100);cost=np.linalg.norm(residual(sol.x));ar,di,mm=result(sol.x)
     if best is None or cost<best[0]:best=cost,ar,di,mm,sign,sol.x
     if cost<1e-5:break
    if best[0]<1e-5:break
   cost,ar,di,mm,sign,q=best
   if cost<.001:
    updates={ids[s+'_'+n]:v.copy() for n,v in ar.items()}
    for m in updates.values():m[:3,3]+=OFFSET
    for bi,m in sorted(updates.items()):
     parent=a['joints'][bi]['parent'];par=updates.get(parent,g[parent]);ff=trs(np.linalg.inv(par)@m)
     if not a['joints'][bi]['name'].endswith('_shoulder'):ff[:3]=a['joints'][bi]['trs'][:3]
     ff[7:]=[1,1,1];a['frames'][fi][bi]=ff
   records.append(dict(action=an['name'],frame=k,side=s,cost=float(cost),before_root=float(current),after_root=float(mm),applied=bool(cost<.001),diagnostic=di))
 print(an['name'],'processed',len(records),flush=True)
p=D/'mace-combined.json';stage=p.with_suffix('.stage');stage.write_text(json.dumps(a));stage.replace(p);(D/'MACE-BRANCH-REPAIR.json').write_text(json.dumps(records,indent=2));print('repaired',sum(r['applied'] for r in records),'unresolved',sum(not r['applied'] for r in records),flush=True)
