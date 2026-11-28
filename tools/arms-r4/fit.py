from pathlib import Path
import sys,json,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.optimize import least_squares
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'weapon-rigid'))
from iqm_tools import globals_
from rig import *
O=Path(sys.argv[1]);rows=[]
kinds=sys.argv[2:] or ['mace','model74','ergonomic','original']
rows=[r for r in json.loads((O/'FIT.json').read_text()) if r['weapon'] not in kinds] if (O/'FIT.json').exists() else []
for kind in kinds:
 a=json.loads((O/'input'/(kind+'.json')).read_text());ids={j['name']:i for i,j in enumerate(a['joints'])};f=next(x['first_frame'] for x in a['animations'] if x['name']=='HOLD');g=globals_(a,f);C=np.eye(4)
 if kind!='mace':C[:3,:3]*=8;C[:3,3]=[0,35.2,-15.2]
 gg=C@g;body=ids['Haft_Body' if kind=='mace' else 'Transit_body'];B=gg[body].copy();R=B[:3,:3];R/=np.linalg.norm(R,axis=0);B[:3,:3]=R;inv=np.linalg.inv(B)
 sockets={s:(inv@gg[ids['Att_Foregrip' if s=='L' else 'Att_Grip']])[:3,3] for s in ['L','R']};axes={s:(inv[:3,:3]@gg[ids['NR_GripAxis'+s],:3,0]) for s in ['L','R']};axes={s:v/np.linalg.norm(v) for s,v in axes.items()}
 if kind=='mace':
  shaft=sockets['L']-sockets['R'];shaft/=np.linalg.norm(shaft);sockets['L']=sockets['R']+14.4*shaft;axes={s:shaft for s in ['L','R']}
 # Physical grip axes come from the weapon geometry, not the old IK helper
 # (that helper was overwritten to palm X in r3b and is not a socket normal).
 bg=globals_(a);skin=gg@np.linalg.inv(bg);pp=[];rub=[];pump=[]
 for v in a['vertices']:
  if v['material'] in ['hands','props']:continue
  bi=max(v['weights'],key=lambda w:w[1])[0];pt=(inv@skin[bi]@[*v['position'],1])[:3];pp.append(pt)
  if v['material']=='rubber':rub.append(pt)
  if a['joints'][bi]['name']=='Foregrip_Pump':pump.append(pt)
 pp=np.array(pp);ev,Q=np.linalg.eigh(np.cov(pp.T));forward=Q[:,-1];forward*=1 if forward@(sockets['L']-sockets['R'])>=0 else -1
 up=Q[:,-2];up*=1 if up@(inv[:3,:3]@np.array([0,0,1]))>=0 else -1
 if kind=='model74':axes={'L':np.array([0.,1.,0.]),'R':np.array([0.,-np.sin(np.radians(22)),np.cos(np.radians(22))])}
 if kind=='ergonomic':
  meta=next(x for x in json.loads((O.parent/'mace-r3b/RIG-FIT.json').read_text()) if x['weapon']=='ergonomic')['ergo'];labels=['Att_Grip','Att_Foregrip','Att_Muzzle','Att_Sight'];raw=np.array([meta['raw_sockets'][k] for k in labels]);placed=np.array([(inv@gg[ids[k]])[:3,3] for k in labels]);u,sv,vt=np.linalg.svd((raw-raw.mean(0)).T@(placed-placed.mean(0)));A=vt.T@np.diag([1,1,np.linalg.det(vt.T@u.T)])@u.T
  forward=A[:,0];up=A[:,2];axes={'R':A@np.array([np.sin(.28),0,np.cos(.28)]),'L':A@np.array([-np.sin(.18),0,np.cos(.18)])}
 if kind in ['original','model74']:forward=np.array([0.,1.,0.]);up=np.array([0.,0.,1.])
 centres={s:(np.array([0.,2.5,-3.]) if kind=='model74' and s=='L' else CENTRE) for s in ['L','R']}
 inside=READY['mace' if kind=='mace' else 'gun']
 if kind!='mace':
  yf=np.array([-.2,.94,-.28]);yf/=np.linalg.norm(yf);xf=np.cross(yf,[0,0,1]);xf/=np.linalg.norm(xf);zf=np.cross(xf,yf);bf=forward/np.linalg.norm(forward);bx=np.cross(bf,up);bx/=np.linalg.norm(bx);bz=np.cross(bx,bf);fixed_rotation=np.column_stack([xf,yf,zf])@np.column_stack([bx,bf,bz]).T
 def gun_rotation(yaw,pitch):
  yf=np.array([np.sin(yaw)*np.cos(pitch),np.cos(yaw)*np.cos(pitch),np.sin(pitch)]);xf=np.cross(yf,[0,0,1]);xf/=np.linalg.norm(xf);zf=np.cross(xf,yf);return np.column_stack([xf,yf,zf])@np.column_stack([bx,bf,bz]).T
 def decode(q):
  rot=Rotation.from_rotvec(q[:3]).as_matrix() if kind=='mace' else gun_rotation(q[0],q[1]);pos=q[3:6];angles=dict(L=120.,R=q[13]) if kind=='mace' else inside;arms={s:arm(s,angles[s],*q[6+i*3:9+i*3],centre=centres[s],grasp_axis=1 if kind=='model74' and s=='L' else 0) for i,s in enumerate(['L','R'])};return rot,pos,arms
 def error(q):
  rot,pos,arms=decode(q);out=[]
  for s in ['L','R']:
   out.extend((rot@sockets[s]+pos-arms[s]['centre'])*20)
   # An undirected cylinder axis; the hand may grip from either orientation.
   out.extend(np.cross(rot@axes[s],arms[s]['axis'])*100)
  if kind=='mace':out.append(max(0.,np.linalg.norm(arms['R']['palm'][:3,3]-SHOULDERS['R'])-20.75)*200)
  # Keep hands relaxed; prefer small legal wrist bending rather than moving arms.
  out.extend(q[[7,8,10,11]]*(.02 if kind=='mace' else .002))
  worldforward=rot@((sockets['L']-sockets['R'])/np.linalg.norm(sockets['L']-sockets['R']) if kind=='mace' else forward)
  target=np.array([-.55,.7,.45] if kind=='mace' else [-.3,.9,-.3]);target/=np.linalg.norm(target);out.extend((worldforward-target)*(3 if kind=='mace' else 8))
  if kind!='mace':out.extend((rot@up-np.array([0.,0.,1.]))*8)
  return out
 best=None
 for seed in range(5):
  rng=np.random.default_rng(seed);q=np.zeros(14 if kind=='mace' else 12);
  if kind=='mace':q[12:]=[120,90]
  q[:3]=Rotation.from_matrix(B[:3,:3]).as_rotvec();q[3:6]=[0,25,-10];q[:3]=q[:3] if kind=='mace' else [-.2,-.35,0];q[6:12]=rng.uniform([-80,-60,-20]*2,[80,60,20]*2)
  sol=least_squares(error,q,bounds=(([-7]*3 if kind=='mace' else [-.8,-np.pi/6,-1])+[-100]*3+[-179,-69.5,-24.5]*2+([90,90] if kind=='mace' else []),([7]*3 if kind=='mace' else [.8,-np.pi/12,1])+[100]*3+[179,69.5,24.5]*2+([120,110] if kind=='mace' else [])),max_nfev=500,ftol=1e-10,xtol=1e-10,gtol=1e-10)
  cost=np.linalg.norm(error(sol.x));
  if best is None or cost<best[0]:best=cost,sol.x
  if cost<.1:break
 cost,q=best;
 if kind=='mace':q[12]=120
 rot,pos,arms=decode(q);errs={s:float(np.linalg.norm(rot@sockets[s]+pos-arms[s]['centre'])) for s in ['L','R']};row=dict(weapon=kind,cost=cost,parameters=q.tolist(),body_bind=B.tolist(),hand_centres={s:p.tolist() for s,p in centres.items()},socket_body={s:p.tolist() for s,p in sockets.items()},axis_body={s:p.tolist() for s,p in axes.items()},forward_body=forward.tolist(),up_body=up.tolist(),socket_gap_u=float(np.linalg.norm(sockets['L']-sockets['R'])),inside_angles=(dict(L=float(q[12]),R=float(q[13])) if kind=='mace' else inside),wrist={s:dict(pronation=float(q[6+i*3]),flexion=float(q[7+i*3]),deviation=float(q[8+i*3])) for i,s in enumerate(['L','R'])},fit_errors_u=errs,weapon_matrix=rigid(rot,pos).tolist());rows.append(row);print(row,flush=True);(O/'FIT.json').write_text(json.dumps(rows,indent=2))
