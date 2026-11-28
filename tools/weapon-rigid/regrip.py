"""Exact triangle/cylinder clearance, solved with joint rotations and rigid rebinds."""
import os,sys,json,copy,resource
from pathlib import Path
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.optimize import least_squares
from iqm_tools import globals_,matrix
from rig_math import trs,rigid
O=Path(sys.argv[1]);reports=[];before=O/'pre-triangle-grip';before.mkdir(exist_ok=True)
for kind in (sys.argv[2:] or ['mace','original','model74','ergonomic']):
 p=O/(kind+'-combined.json');a=json.loads(p.read_text());(before/p.name).write_text(json.dumps(a));ids={j['name']:i for i,j in enumerate(a['joints'])};bg=globals_(a);hold=next(x['first_frame'] for x in a['animations'] if x['name']=='HOLD');g=globals_(a,hold);deltas={};scale=1 if kind=='mace' else 8
 for side in ['L','R']:
  pi=ids[side+'_palm'];c=(np.linalg.inv(g[pi])@g[ids['NR_GripCentre'+side]])[:3,3];c*=scale
  # Shaft is exactly the palm's X axis after the native constraint.
  radius=next(r for r in json.loads((O/'RIG-FIT.json').read_text()) if r['weapon']==kind)['radii'][side]
  for digit in range(5):
   if kind!='mace' and side=='R' and digit==0:continue
   chain=[ids[f'{side}_d{digit}_{i}'] for i in range(3)];local=[np.linalg.inv(g[a['joints'][bi]['parent']])@g[bi] for bi in chain];vv=[];bones=[];vi_map={}
   for vi,v in enumerate(a['vertices']):
    bi=v['weights'][0][0]
    if bi in chain:vi_map[vi]=len(vv);vv.append((np.linalg.inv(bg[bi])@[*v['position'],1])[:3]);bones.append(chain.index(bi))
   vv=np.array(vv);bones=np.array(bones);tri=np.array([[vi_map[i] for i in t] for t in a['triangles'] if all(i in vi_map for i in t)])
   def points(x):
    out=np.zeros_like(vv);parent=np.eye(4)
    for k,m in enumerate(local):
     rot=Rotation.from_euler('xz',[x[k],x[3] if k==0 else 0],degrees=True).as_matrix();parent=parent@rigid(m[:3,:3]@rot,m[:3,3]);mask=bones==k;out[mask]=(np.c_[vv[mask],np.ones(sum(mask))]@parent.T)[:,:3]
    return out*scale
   def clearance(x):
    q=points(x)[:,1:]-c[1:];tt=q[tri];nxt=np.roll(tt,-1,axis=1);edge=nxt-tt;u=np.clip(-(tt*edge).sum(2)/np.maximum(1e-20,(edge*edge).sum(2)),0,1);dist=np.linalg.norm(tt+u[:,:,None]*edge,axis=2).min(1);cross=tt[:,:,0]*nxt[:,:,1]-tt[:,:,1]*nxt[:,:,0];area=(cross.sum(1));inside=((cross>=-1e-12).all(1)|(cross<=1e-12).all(1))&(abs(area)>1e-12);dist[inside]=0;return dist
   def residual(x):return np.r_[np.maximum(0,radius+.035-clearance(x))*50,x*.0001]
   initial=float(clearance(np.zeros(4)).min()-radius);sol=least_squares(residual,np.zeros(4),bounds=([-60]*3+[-20],[60]*3+[20]),max_nfev=180,ftol=1e-9,xtol=1e-9)
   final=float(clearance(sol.x).min()-radius)
   reports.append(dict(kind=kind,side=side,digit=digit,before_clearance_u=initial,after_clearance_u=final,rotation_degrees=sol.x.tolist()))
   print(reports[-1],flush=True)
   if final<-.001:raise ValueError('Triangle collision remains')
   for k,bi in enumerate(chain):deltas[bi]=Rotation.from_euler('xz',[sol.x[k],sol.x[3] if k==0 else 0],degrees=True).as_matrix()
 # Rebind each rigid piece, preserving all bone-local vertex positions and normals.
 oldbg=bg.copy()
 for bi,D in deltas.items():
  m=matrix(a['joints'][bi]['trs']);m[:3,:3]=m[:3,:3]@D;a['joints'][bi]['trs']=trs(m)
 newbg=globals_(a)
 for v in a['vertices']:
  bi=v['weights'][0][0];m=newbg[bi]@np.linalg.inv(oldbg[bi]);v['position']=(m@[*v['position'],1])[:3].tolist();n=m[:3,:3]@v['normal'];v['normal']=(n/np.linalg.norm(n)).tolist()
 for anim in a['animations']:
  if kind!='mace' and anim['name'] in ['GRAB','REPAIR','SERVICE']:continue
  for fi in range(anim['first_frame'],anim['first_frame']+anim['num_frames']):
   for bi,D in deltas.items():
    m=matrix(a['frames'][fi][bi]);m[:3,:3]=m[:3,:3]@D;a['frames'][fi][bi]=trs(m)
 tmp=p.with_suffix('.stage');tmp.write_text(json.dumps(a));os.replace(tmp,p)
previous=json.loads((O/'TRIANGLE-GRIP-FIT.json').read_text()) if (O/'TRIANGLE-GRIP-FIT.json').exists() else []
updated={r['kind'] for r in reports};reports=[r for r in previous if r['kind'] not in updated]+reports;(O/'TRIANGLE-GRIP-FIT.json').write_text(json.dumps(reports,indent=2))
