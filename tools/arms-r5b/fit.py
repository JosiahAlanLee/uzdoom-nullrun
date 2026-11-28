"""Fit physical contacts first; shoulder allowance is bounded, never stretch."""
from pathlib import Path
import json,sys,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
from rig import *
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'weapon-rigid'));from iqm_tools import globals_
O=Path(sys.argv[1]);D=O/'r5b';prior={f['weapon']:f for f in json.loads((D/'FIT.json').read_text())} if (D/'FIT.json').exists() else {};oldfits={f['weapon']:f for f in json.loads((O.parent/'arms-r4/FIT.json').read_text())};rows=[]
for kind in [x for x in sys.argv[2:] if not x.startswith('--')] or ['mace','model74','ergonomic','original']:
 a=json.loads((D/'input'/(kind+'.json')).read_text());ids={j['name']:i for i,j in enumerate(a['joints'])};hold=next(x['first_frame'] for x in a['animations'] if x['name']=='HOLD');C=np.eye(4)
 if kind!='mace':C[:3,:3]*=8;C[:3,3]=[0,35.2,-15.2]
 g=C@globals_(a,hold);bind=globals_(a);body=ids['Haft_Body' if kind=='mace' else 'Transit_body'];W=g[body].copy();W[:3,:3]/=np.linalg.norm(W[:3,:3],axis=0);inv=np.linalg.inv(W);sk=g@np.linalg.inv(bind);pts=[];haft=[]
 for v in a['vertices']:
  if v['material'] in ['hands','props']:continue
  bi=max(v['weights'],key=lambda q:q[1])[0];p=(inv@sk[bi]@[*v['position'],1])[:3];pts.append(p)
  if bi==body:haft.append(p)
 pts=np.array(pts);haft=np.array(haft);sockets={s:(inv@g[ids[n]])[:3,3] for s,n in [('L','Att_Foregrip'),('R','Att_Grip')]};forward=unit(sockets['L']-sockets['R']) if kind=='mace' else np.array(oldfits[kind]['forward_body']);up=np.array(oldfits[kind]['up_body']);length=np.ptp((haft if kind=='mace' else pts)@forward);scale=(26.5 if kind=='mace' else 32)/length;points=pts*scale;shaft=haft*scale;sockets={s:p*scale for s,p in sockets.items()}
 rear=points[(points@forward)<(points@forward).min()+.15].mean(0)
 if kind=='ergonomic':
  band=points[(points@forward)<(points@forward).min()+.5];mid=(band.min(0)+band.max(0))/2;rear=mid+forward*((rear@forward)-(mid@forward))
 axes={s:np.array(oldfits[kind]['axis_body'][s]) for s in ['L','R']}
 if kind=='ergonomic':axes['L']=forward.copy()
 if kind=='model74':sockets['R']+=forward*.35
 if kind=='mace':
  rearshaft=shaft[(shaft@forward)<(shaft@forward).min()+.2].mean(0);sockets={'R':rearshaft+forward*1.,'L':rearshaft+forward*13.5};axes={s:forward for s in ['L','R']}
 # Explicit grip dimensions are normalized around contact cylinders later,
 # leaving the head/receiver meshes at the measured natural length scale.
 receiver_body=np.array(prior.get(kind,{}).get('receiver_body',rear+forward*9))
 row=dict(receiver_body=receiver_body.tolist(),grip_contact_adjustment_u=.35 if kind=='model74' else 0.,weapon=kind,scale=scale,source_length=length,length=length*scale,forward=forward.tolist(),up=up.tolist(),axes={s:p.tolist() for s,p in axes.items()},sockets={s:p.tolist() for s,p in sockets.items()},rear=rear.tolist(),body_bind=W.tolist(),source_transform=C.tolist(),poses=(prior.get(kind,{}).get('poses',{}).copy() if '--high-only' in sys.argv else {}))
 for mode in (['ready'] if kind=='mace' else ['shouldered'] if '--high-only' in sys.argv else ['ready','shouldered']):
  bx=unit(np.cross(forward,up));bz=unit(np.cross(bx,forward));localbasis=np.column_stack([bx,forward,bz])
  def decode(q):
   if kind=='mace':R=Rotation.from_rotvec(q[:3]).as_matrix();pos=q[3:6];offs={s:np.zeros(3) for s in ['L','R']}
   else:
    R=r('z',q[0])@r('x',q[1])@localbasis.T;offs={'L':np.array([q[10],q[11],0.]),'R':np.array([0.,0.,q[12]])};pos=q[3:6] if kind=='original' else S['R']+offs['R']+np.array([0.,q[2],0.])-R@rear
   arms={};diag={}
   for i,s in enumerate(['L','R']):
    target=R@sockets[s]+pos;WR=grip_rotation(R@axes[s]*signs[s],q[6+i*2])@(r('z',90) if kind!='mace' and s=='L' else np.eye(3));arms[s],diag[s]=solve(s,target,WR,q[7+i*2],offs[s])
   return R,pos,arms,diag,offs
  def error(q):
   R,pos,arms,diag,offs=decode(q);out=[]
   for s in ['L','R']:
    d=diag[s];lo,hi=((90,120) if kind=='mace' else ((150,165) if s=='L' else (60,80)))
    out.extend([max(0,lo-d['inside'])*100,max(0,d['inside']-hi)*100,d['reach_error']*50,max(0,abs(d['flex'])-68)*100,max(0,abs(d['deviation'])-24)*100])
    root=project(np.array([arms[s]['forearm'][:3,3]]))[0];palm=project(np.array([arms[s]['palm'][:3,3]]))[0]
    out.extend([max(0,1.04-root[1])*0,max(0,palm[1]-.82)*100,max(0,.25-palm[1])*10,max(0,.06-palm[0])*10,max(0,palm[0]-.94)*10])
    if kind=='mace':out.extend([d['flex']*10,d['deviation']*10])
    elif s=='R':
     upper=arms[s]['forearm'][:3,3]-arms[s]['shoulder'][:3,3];abd=np.degrees(np.arctan2(upper[0],-upper[2]));out.extend([max(0,45-abd)*100,max(0,abd-80)*100])
   if kind=='mace':
    direction=R@forward;out.extend((direction-unit([-.35,.45,.82]))*2)
    head=project(np.array([R@(sockets['L']+forward*10)+pos]))[0];out.extend([max(0,head[1]-.4)*20,max(0,.08-head[1])*20]);out.extend(q[3:6]*.002);out.extend((R@sockets['R']+pos-np.array([7.,12.,-11.5]))*2)
   elif mode=='ready':
    receiver=project(np.array([pos+R@receiver_body]))[0];out.extend([max(0,.58-receiver[0])*100,max(0,receiver[0]-.7)*100,max(0,.65-receiver[1])*100,max(0,receiver[1]-.78)*100])
   if kind!='mace' and mode=='shouldered':out.append(max(0,np.degrees(np.arccos(np.clip((R@forward)[1],-1,1)))-2.9)*100)
   return out
  best=None
  for seed in range(8):
   signs={'L':1 if seed%4<2 else -1,'R':1 if seed%2==0 else -1}
   rng=np.random.default_rng(seed);q=np.zeros(13);q[6:10]=[rng.uniform(-180,180),rng.uniform(-90,90),rng.uniform(-180,180),rng.uniform(-90,90)]
   if kind=='mace':q[:3]=Rotation.align_vectors([unit([-.35,.45,.82])],[forward])[0].as_rotvec();q[3:6]=[3,7,-13];lo=[-6]*3+[-20,-5,-20]+[-360,-180]*2+[-1]*3;hi=[6]*3+[20,25,10]+[360,180]*2+[1]*3
   else:
    q[:3]=[20,-18,.5] if mode=='ready' else [0,0,.5];q[3:6]=[4,8,-8] if kind=='original' else [0,0,0];q[10:13]=[0,0,0] if mode=='ready' else [1.4,2.8,.8]
    lo=([-10,-30,0] if mode=='ready' else [-3,-3,0])+([-30]*3 if kind=='original' else [-1]*3)+[-360,-180]*2+([0,0,0] if mode=='ready' else [0,0,0]);hi=([35,-15,1] if mode=='ready' else [3,3,1])+([30]*3 if kind=='original' else [1]*3)+[360,180]*2+([1e-8]*3 if mode=='ready' else [1.5,3,1])
   if seed==0 and kind in prior and mode in prior[kind]['poses']:
    q=np.array(prior[kind]['poses'][mode]['parameters']);signs=prior[kind]['poses'][mode].get('grip_axis_signs',signs)
   sol=least_squares(error,np.clip(q,np.array(lo)+1e-10,np.array(hi)-1e-10),bounds=(lo,hi),max_nfev=450,ftol=1e-8)
   cost=np.linalg.norm(error(sol.x))
   if best is None or cost<best[0]:best=cost,sol.x,signs.copy()
   if cost<.001:break
  cost,q,signs=best;R,pos,arms,diag,offs=decode(q)
  row['poses'][mode]=dict(cost=cost,grip_axis_signs=signs,parameters=q.tolist(),matrix=rigid(R,pos).tolist(),arms={s:{n:m.tolist() for n,m in ar.items()} for s,ar in arms.items()},diagnostics=diag,shoulder_offsets={s:v.tolist() for s,v in offs.items()})
  print(kind,mode,cost,diag,'shoulders',offs,flush=True)
 rows.append(row);existing=json.loads((D/'FIT.json').read_text()) if (D/'FIT.json').exists() else [];existing=[x for x in existing if x['weapon']!=kind];(D/'FIT.json').write_text(json.dumps(existing+[row],indent=2))
