"""Reference visible assembly framing, rigid hand rolls, fixed shoulder/limb reach."""
import sys,json,resource
from pathlib import Path
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation
sys.path[:0]=[str(Path(__file__).resolve().parents[1]/'weapon-rigid'),str(Path(__file__).resolve().parent)]
from iqm_tools import globals_
from rig_math import min_flex,normmat
from projection import points
R=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104');O=Path(sys.argv[1]);out=[]
def bbox(v):
 pp=v[:,[0,2]]/v[:,1,None];return (pp.min(0)+pp.max(0))/2
for kind in ['model74']:
 a=json.loads((R/'mace-r3b'/(kind+'-combined.json')).read_text());p=points(a,kind);ids={j['name']:i for i,j in enumerate(a['joints'])};g=globals_(a,next(x['first_frame'] for x in a['animations'] if x['name']=='HOLD'));C=np.eye(4)
 if kind!='mace':C[:3,:3]*=8;C[:3,3]=[0,35.2,-15.2]
 g=np.array([normmat(m) for m in C@g]);refkind='model74' if kind=='ergonomic' else kind;b=json.loads((R/'weapons-r2'/(refkind+'-combined.json')).read_text());bp=points(b,refkind);target={k:bbox(v) for k,v in bp.items()};pivot=g[ids.get('Transit_body',ids.get('Haft_Body',0)),:3,3].copy();indices={k:np.unique(np.round(v,4),axis=0) for k,v in p.items()}
 def residual(x,report=False):
  RR=Rotation.from_rotvec(x[5:8]).as_matrix();slide=g[ids['Foregrip_Pump'],:3,1]*x[8];hs=[];constraints=[];groups={k:(v-pivot)@RR.T+pivot+x[:3] for k,v in indices.items()};errs=[]
  for i,s in enumerate(['L','R']):
   h=g[ids[s+'_palm']].copy();cc=g[ids['NR_GripCentre'+s],:3,3].copy();
   if s=='L':h[:3,3]+=slide;cc+=slide
   q=Rotation.from_rotvec(h[:3,0]*x[3+i]).as_matrix();groups[s]=((indices[s]+(slide if s=='L' else 0)-cc)@q.T+cc-pivot)@RR.T+pivot+x[:3];h[:3,:3]=RR@q@h[:3,:3];h[:3,3]=RR@(cc+q@(h[:3,3]-cc)-pivot)+pivot+x[:3];hs.append(h)
   local=np.linalg.inv(g[ids[s+'_wrist']])@g[ids[s+'_palm']];wr=h[:3,:3]@np.linalg.inv(local[:3,:3]);w=h[:3,3]-wr@local[:3,3];S=g[ids[s+'_shoulder'],:3,3];angle,d=min_flex(S,w,h[:3,1],18,12.9599965858463);constraints.extend([max(0,d-30.92),max(0,5.06-d),max(0,angle-53)*.1])
  pred={k:bbox(v) for k,v in groups.items()}
  for k in ['weapon','L','R']:ee=(pred[k]-target[k])*np.array([.375*1920/1080,.625]);nn=np.linalg.norm(ee);errs.extend(ee*20);errs.append(max(0,nn-.04)*100)
  return (pred,constraints) if report else errs+[v*100 for v in constraints]+list(x[:3]*.0001)+list(x[3:5]*.001)+list(x[5:8]*.005)+[x[8]*.0002]
 best=None
 for z,rx in [(0,0),(5,0),(8,.1),(-2,-.2),(4,.3),(6,-.3),(0,.5),(10,-.5),(2,.15),(12,.2)]:
  fit=least_squares(residual,[0,0,z,0,0,rx,0,0,0],bounds=([-30,-25,-20,-1.5,-1.5,-.7,-.7,-.7,-3],[30,50,25,1.5,1.5,.7,.7,.7,3]),max_nfev=500,ftol=1e-9,diff_step=1e-4)
  if best is None or np.linalg.norm(fit.fun)<np.linalg.norm(best.fun):best=fit
 best.x[2]-=.25 # quarter-unit final framing correction from native pixel masks
 pred,cons=residual(best.x,True);row=dict(weapon=kind,reference=refkind,translation=best.x[:3].tolist(),palm_roll=best.x[3:5].tolist(),rotation=best.x[5:8].tolist(),foregrip_slide_u=float(best.x[8]),empirical_ready_z_correction_u=-.25,pivot=pivot.tolist(),target={k:v.tolist() for k,v in target.items()},predicted={k:v.tolist() for k,v in pred.items()},constraint=cons);out.append(row);print(row,flush=True)
previous=json.loads((O/'FIT.json').read_text());previous=[r for r in previous if r['weapon']!='model74']+out;(O/'FIT.json').write_text(json.dumps(previous,indent=2))
