from pathlib import Path
import sys,json,resource,hashlib
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path(sys.argv[1]);sys.path[:0]=[str(O/'vendor')];from cleanup import read
import numpy as np
rows=[]
for p in sorted((O/'after').glob('*.iqm')):
 row=dict(file=p.name)
 for state in ['before','after']:
  q=O/state/p.name;b,h,a,m,meshes,tr=read(q);P=a[0].astype(float)[tr];N=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]);S=a[2][tr].mean(1);dot=np.einsum('ij,ij->i',N,S);text=b[h[4]:h[4]+h[3]];materials=[text[mesh[1]:].split(b'\0')[0].decode() for mesh in meshes]
  row[state]=dict(triangles=len(tr),sha256=hashlib.sha256(b).hexdigest(),geometric_opposes_stored_normal=int((dot<0).sum()),geometric_agrees_stored_normal=int((dot>0).sum()),degenerate_or_orthogonal=int((dot==0).sum()),materials=materials)
 assert row['before']['materials']==row['after']['materials'];rows.append(row)
(O/'WINDING.json').write_text(json.dumps(rows,indent=2));print('72 IQMs: winding/material audit',sum(r['before']['geometric_agrees_stored_normal'] for r in rows),sum(r['after']['geometric_agrees_stored_normal'] for r in rows))
