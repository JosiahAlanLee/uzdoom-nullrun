"""Measure the closed v3 grasp with triangle-to-cylinder-axis clearance."""
from pathlib import Path
import json,sys,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from rig import *
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'weapon-rigid'));from iqm_tools import globals_,matrix
from rig_math import trs
O=Path(sys.argv[1]);D=O/'r5b';a=json.loads((D/'input/v3.json').read_text())
for i,j in enumerate(a['joints']):
 if j['name'].startswith(('L_d','R_d')) and '_d4_' not in j['name']:
  m=matrix(a['frames'][2][i]);m[:3,:3]=m[:3,:3]@r('x',10);a['frames'][2][i]=trs(m)
b=globals_(a);g=globals_(a,2);skin=g@np.linalg.inv(b);ids={j['name']:i for i,j in enumerate(a['joints'])};rows=[]
for s in ['L','R']:
 inv=np.linalg.inv(g[ids[s+'_wrist']]);p=[];selected=[]
 for v in a['vertices']:
  bi=max(v['weights'],key=lambda w:w[1])[0];name=a['joints'][bi]['name'];selected.append(name.startswith(s+'_') and not name.endswith('forearm'));p.append((inv@skin[bi]@[*v['position'],1])[:3]*HS-(PALM+CENTRE))
 p=np.array(p);tri=np.array([t for t in a['triangles'] if all(selected[i] for i in t)]);q=p[tri,1:];e=np.roll(q,-1,axis=1)-q;den=(e*e).sum(2);u=np.clip((-q*e).sum(2)/np.maximum(den,1e-18),0,1);d=np.linalg.norm(q+e*u[:,:,None],axis=2).min(1);c=e[:,:,0]*(-q[:,:,1])-e[:,:,1]*(-q[:,:,0]);area=e[:,0,0]*e[:,1,1]-e[:,0,1]*e[:,1,0];inside=((c>=0).all(1)|(c<=0).all(1))&(abs(area)>1e-14);d[inside]=0;radius=float(d.min());rows.append(dict(side=s,grasp_clear_diameter_u=radius*2,triangles_tested=len(tri),method='minimum distance between each hand skin triangle and the infinite grasp X axis in GRIP, with hand/fingers uniformly rescaled',within_1_to_1_4=1<=radius*2<=1.4))
(D/'GRASP.json').write_text(json.dumps(rows,indent=2));print(rows);assert all(r['within_1_to_1_4'] for r in rows)
