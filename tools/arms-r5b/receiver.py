"""Define receiver ROI on actual weapon triangles, not a point on the stock axis."""
from pathlib import Path
import sys,json,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'weapon-rigid'));from iqm_tools import globals_
O=Path(sys.argv[1]);D=O/'r5b';fits=json.loads((D/'FIT.json').read_text())
for f in fits:
 k=f['weapon']
 if k=='mace':continue
 a=json.loads((D/'input'/(k+'.json')).read_text());hi=next(x['first_frame'] for x in a['animations'] if x['name']=='HOLD');C=np.array(f['source_transform']);inv=np.linalg.inv(np.array(f['body_bind']));sk=C@globals_(a,hi)@np.linalg.inv(globals_(a));p=np.zeros((len(a['vertices']),3));allowed=[]
 for i,v in enumerate(a['vertices']):
  bi=max(v['weights'],key=lambda x:x[1])[0];p[i]=(inv@sk[bi]@[*v['position'],1])[:3]*f['scale'];allowed.append(v['material'] not in ['hands','props'])
 fw=np.array(f['forward']);up=np.array(f['up']);x=np.cross(fw,up);x/=np.linalg.norm(x);up=np.cross(x,fw);basis=np.column_stack([x,fw,up]);q=p@basis;grip=np.array(f['sockets']['R'])@basis;polys=[]
 for tri in a['triangles']:
  if not all(allowed[i] for i in tri):continue
  poly=list(q[tri])
  for axis,bound,sign in [(1,grip[1]-1,1),(1,grip[1]+7,-1),(2,grip[2]+.75,1),(2,grip[2]+7,-1)]:
   if not poly:break
   result=[]
   for j,P in enumerate(poly):
    Q=poly[(j+1)%len(poly)];dp=sign*(P[axis]-bound);dq=sign*(Q[axis]-bound)
    if dp>=0:result.append(P)
    if (dp>=0)!=(dq>=0):result.append(P+(Q-P)*(dp/(dp-dq)))
   poly=result
  if len(poly)>=3:polys.extend(poly)
 points=np.array(polys);centre=(points.min(0)+points.max(0))/2;f['receiver_body']=(basis@centre).tolist();f['receiver_definition']='bbox centre of actual triangles clipped from grip-1 to grip+7u along bore and .75..7u above grip; source region recorded, excludes hands/props';f['receiver_roi_bounds']=dict(min=points.min(0).tolist(),max=points.max(0).tolist())
 print(k,f['receiver_body'])
(D/'FIT.json').write_text(json.dumps(fits,indent=2))
