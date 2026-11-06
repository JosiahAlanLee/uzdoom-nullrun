"""Measure remaining detector pairs' plane separation, not just facing count."""
from pathlib import Path
import sys,json,resource,concurrent.futures,collections
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path(sys.argv[1]);sys.path[:0]=[str(O/'vendor')];from cleanup import read
from fast_audit import audit
import numpy as np
def job(p):
 b,h,a,m,meshes,tr=read(p);P=a[0].astype(float);r=audit(P,tr);pairs=r.pop('pair_indices');tp=P[tr];N=np.cross(tp[:,1]-tp[:,0],tp[:,2]-tp[:,0]);N/=np.maximum(np.linalg.norm(N,axis=1)[:,None],1e-30);sg=np.sign(N[np.arange(len(N)),abs(N).argmax(1)]);sg[sg==0]=1;Nc=N*sg[:,None];D=np.einsum('ij,ij->i',Nc,tp[:,0]);dist=[float(abs(D[i]-D[j])) for i,j in pairs if N[i]@N[j]<0];coincident=sum(N[i]@N[j]<-.999999 and max(abs((tp[j]-tp[i,0])@N[i]).max(),abs((tp[i]-tp[j,0])@N[j]).max())<=1e-4 for i,j in pairs);return dict(file=p.name,opposite=len(dist),exact_coincident_pairs=int(coincident),min_plane_separation_u=min(dist,default=None),max_plane_separation_u=max(dist,default=None))
if __name__=='__main__':
 rows=[]
 with concurrent.futures.ProcessPoolExecutor(max_workers=4) as pool:
  for r in pool.map(job,sorted((O/'after').glob('*.iqm'))):rows.append(r);print(r,flush=True);(O/'OPPOSITE.json').write_text(json.dumps(rows,indent=2))
