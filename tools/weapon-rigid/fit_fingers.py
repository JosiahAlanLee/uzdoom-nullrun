"""Open GRIP at phalange joints, retaining all bone lengths and mesh volumes."""
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.optimize import least_squares
from rig_math import rigid

def fit(a,bg,hold,side,centre,radius,worldverts,keep_index=False):
 ids={j['name']:i for i,j in enumerate(a['joints'])};palm=ids[side+'_palm'];ip=np.linalg.inv(hold[palm]);corrections={};report=[]
 for digit in range(5):
  if keep_index and digit==0:continue
  chain=[ids[f'{side}_d{digit}_{i}'] for i in range(3)];local=[];vl=[];bone=[]
  for bi in chain:
   par=a['joints'][bi]['parent'];local.append(np.linalg.inv(hold[par])@hold[bi])
  for vi,v in enumerate(a['vertices']):
   bi=v['weights'][0][0]
   if bi in chain:vl.append((np.linalg.inv(bg[bi])@[*worldverts[vi],1])[:3]);bone.append(chain.index(bi))
  vl=np.array(vl);bone=np.array(bone)
  def evaluate(x):
   gg=[];parent=np.eye(4)
   for k,m in enumerate(local):
    delta=Rotation.from_euler('xz',[x[k],x[3] if k==0 else 0],degrees=True).as_matrix();g=parent@rigid(m[:3,:3]@delta,m[:3,3]);gg.append(g);parent=g
   pts=np.zeros_like(vl)
   for k,g in enumerate(gg):
    mask=bone==k;pts[mask]=(np.c_[vl[mask],np.ones(sum(mask))]@g.T)[:,:3]
   return pts
  def residual(x):
   pts=evaluate(x);rr=np.linalg.norm(pts[:,1:]-centre[1:],axis=1);return np.r_[np.maximum(0,radius+.055-rr)*30,x*.001]
  before=np.linalg.norm(evaluate(np.zeros(4))[:,1:]-centre[1:],axis=1).min();sol=least_squares(residual,np.zeros(4),bounds=([-38]*3+[-16],[38]*3+[16]),max_nfev=100,ftol=1e-8)
  pts=evaluate(sol.x);after=np.linalg.norm(pts[:,1:]-centre[1:],axis=1).min()
  for k,bi in enumerate(chain):corrections[bi]=Rotation.from_euler('xz',[sol.x[k],sol.x[3] if k==0 else 0],degrees=True).as_matrix()
  report.append(dict(side=side,digit=digit,before_radius=float(before),after_radius=float(after),shaft_radius=float(radius),delta_degrees=sol.x.tolist(),pad=.055,fit_version=3))
 return corrections,report
