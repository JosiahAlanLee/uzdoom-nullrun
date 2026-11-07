"""Fit full swing orientation/phase to legal contact positions; never shrink it."""
from pathlib import Path
import sys,json,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from scipy.optimize import least_squares
from rig import *
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'weapon-rigid'));from iqm_tools import globals_
from rig_math import trs
O=Path(sys.argv[1]);D=O/'r5b';a=json.loads((D/'mace-combined.json').read_text());ids={j['name']:i for i,j in enumerate(a['joints'])};bg=globals_(a);inv=np.linalg.inv(bg);fit=next(f for f in json.loads((D/'FIT.json').read_text()) if f['weapon']=='mace');forward=np.array(fit['forward']);roots={}
for s in ['L','R']:
 bi=ids[s+'_forearm'];ps=np.array([(inv[bi]@[*v['position'],1])[:3] for v in a['vertices'] if max(v['weights'],key=lambda x:x[1])[0]==bi]);roots[s]=ps[ps[:,1]<ps[:,1].min()+.25]
def margin(side,ar):
 ps=roots[side]@ar['forearm'][:3,:3].T+ar['forearm'][:3,3];vis=ps[(ps+OFFSET)[:,1]>.05];return float((project(vis)[:,1]-1).min()*1080) if len(vis) else 1e6
records=[]
for an in a['animations']:
 if not an['name'].startswith('BAT_'):continue
 prev=None
 for k in range(an['num_frames']):
  fi=an['first_frame']+k;g=globals_(a,fi);B=g[ids['AR4_WeaponMotion']].copy();B[:3,3]-=OFFSET;R=B[:3,:3];axis=R@forward;targets={s:g[ids['Att_Foregrip' if s=='L' else 'Att_Grip'],:3,3]-OFFSET for s in ['L','R']};gap=targets['L']-targets['R'];grip0=targets['R'];bad=False
  for s in ['L','R']:
   ar={'forearm':g[ids[s+'_forearm']].copy()};ar['forearm'][:3,3]-=OFFSET;wr=g[ids[s+'_wrist']];actual=wr[:3,3]-OFFSET+wr[:3,:3]@(PALM+CENTRE)
   if margin(s,ar)<8 or np.linalg.norm(actual-targets[s])>.025:bad=True
  # Also fit one neighboring frame on each side to avoid isolated repairs.
  if not bad and prev is None:continue
  def decode(q):
   result={};diag={}
   for i,s in enumerate(['L','R']):
    target=q[:3]+(gap if s=='L' else 0);WR=grip_rotation(axis*signs[s],q[3+2*i]);result[s],diag[s]=solve(s,target,WR,q[4+2*i]);diag[s]['margin']=margin(s,result[s])
   return result,diag
  def residual(q):
   arms,di=decode(q);out=[]
   for s in ['L','R']:
    d=di[s];out.extend([max(0,abs(d['flex'])-69.4)*30,max(0,abs(d['deviation'])-24.4)*30,d['reach_error']*200,max(0,14-d['margin'])*2])
   out.extend((q[:3]-grip0)*.03)
   return out
  best=None
  for seed in range(4):
   signs={'L':1 if seed<2 else -1,'R':1 if seed%2==0 else -1};q=np.r_[grip0+np.array([0,0,-1]),[0,0,0,0]]
   if prev is not None:q=np.r_[grip0+(prev[:3]-lastgrip),prev[3:]]
   if seed:q[3:]=[90*(seed-2),-45,90*(seed-1),45]
   sol=least_squares(residual,q,max_nfev=160,ftol=1e-7);cost=np.linalg.norm(residual(sol.x));arms,di=decode(sol.x);violation=max([max(0,abs(d['flex'])-69.5,abs(d['deviation'])-24.5,8-d['margin'],d['reach_error']*100) for d in di.values()])
   if best is None or violation<best[0]:best=violation,cost,sol.x,arms,di,signs.copy()
   if violation<1e-6:break
  violation,cost,q,arms,di,signs=best
  if violation<.002:
   move=q[:3]-grip0;newB=B.copy();newB[:3,3]+=move
   updates={ids['AR4_WeaponMotion']:newB}
   for s in ['L','R']:
    # Encode pronation on forearm, keeping wrist flex/deviation anatomical.
    ar=arms[s];d=di[s];fr=ar['forearm'][:3,:3]@r('y',d['pronation']);ar['forearm'][:3,:3]=fr
    for name,m in ar.items():updates[ids[s+'_'+name]]=m
   for bi,m in updates.items():m=m.copy();m[:3,3]+=OFFSET;updates[bi]=m
   # Existing weapon mechanical bones are children of the driver; their local
   # transforms remain unchanged. Contact socket children move with the haft.
   for bi,m in sorted(updates.items()):
    parent=a['joints'][bi]['parent'];par=updates.get(parent,g[parent]);ff=trs(np.linalg.inv(par)@m)
    if a['joints'][bi]['name'].startswith(('L_','R_')) and not a['joints'][bi]['name'].endswith('_shoulder'):ff[:3]=a['joints'][bi]['trs'][:3]
    ff[7:]=[1,1,1];a['frames'][fi][bi]=ff
   prev=q;lastgrip=grip0
  records.append(dict(action=an['name'],frame=k,applied=bool(violation<.002),violation=float(violation),translation=(q[:3]-grip0).tolist(),diagnostics=di))
 print(an['name'],'frames',len(records),'remaining',sum(not x['applied'] for x in records),flush=True)
p=D/'mace-combined.json';q=p.with_suffix('.stage');q.write_text(json.dumps(a));q.replace(p);(D/'TRAJECTORY-FIT.json').write_text(json.dumps(records,indent=2))
