"""Choose ONE camera by bounded minimax screen/forearm-cut constraints."""
from pathlib import Path
import json,sys,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from scipy.optimize import linprog
from rig import *
O=Path(sys.argv[1]);D=O/'r5b';fits=json.loads((D/'FIT.json').read_text());best=None;records=[]
for hfov in np.arange(54.,70.01,1):
 f=.75/(2*np.tan(np.radians(hfov/2)));fv=f*16/9;A=[];b=[];labels=[]
 def add(v,rhs,label):A.append([*v,-1]);b.append(rhs);labels.append(label)
 def region(p,xlo,xhi,ylo,yhi,label):
  X,Y,Z=p
  for xx,sign in [(xlo,-1),(xhi,1)]:t=(xx-.5)/f;add([sign,-sign*t,0],sign*(t*Y-X),label+' x')
  for yy,sign in [(ylo,-1),(yhi,1)]:t=(yy-.5)/fv;add([0,-sign*t,-sign],sign*(Z+t*Y),label+' y')
  add([0,-1,0],Y-1,label+' near')
 for fit in fits:
  k=fit['weapon'];p=fit['poses']['ready'];B=np.array(p['matrix']);fw=np.array(fit['forward']);rear=np.array(fit['rear'])
  for s,ar in p['arms'].items():
   palm=np.array(ar['palm']);point=palm[:3,3]+palm[:3,:3]@np.array([0,.5,0]);region(point,.08,.92,.10,.90,k+' '+s+' hand')
   E=np.array(ar['forearm'])[:3,3];root=E+np.array([0,0,.5]);t=.52/fv
   if '--screen-only' not in sys.argv:add([0,t,1],-root[2]-t*root[1],k+' '+s+' root')
  if k!='mace':region((B@[*fit.get('receiver_body',(rear+fw*9).tolist()),1])[:3],.58,.70,.65,.78,k+' receiver')
 result=linprog([0,0,0,1],A_ub=A,b_ub=b,bounds=[(-15,5),(0,25),(-5,15),(0,None)],method='highs')
 if result.success:
  slack=float(result.x[3]);r=dict(fov=hfov,offset=result.x[:3].tolist(),constraint_slack_u=slack,violated=[labels[i] for i,d in enumerate(np.array(A)@result.x-np.array(b)) if d>1e-5]);records.append(r)
  if best is None or slack<best['constraint_slack_u']-1e-5:best=r
(D/('CAMERA-SCREEN.json' if '--screen-only' in sys.argv else 'CAMERA-SEARCH.json')).write_text(json.dumps(dict(chosen=best,candidates=records),indent=2));print(best)
