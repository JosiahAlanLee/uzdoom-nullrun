import resource,sys,json,zipfile,struct,os
from pathlib import Path
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from iqm_tools import load,globals_
O=Path(sys.argv[1]);T=O/'trial';models={}
for name in json.loads((T/'load-order.json').read_text())['fork']:
 with zipfile.ZipFile(T/name) as z:
  for n in z.namelist():
   if n.lower().endswith('.iqm'):models[n]=(name,n)
out=[];(O/'audit-inputs').mkdir(exist_ok=True)
for k,(pkg,n) in models.items():
 with zipfile.ZipFile(T/pkg) as z:b=z.read(n)
 h=struct.unpack_from('<16s27I',b)[1:]
 if not h[13]:continue
 p=O/'audit-inputs'/(str(len(out))+'.iqm');p.write_bytes(b);a=load(p);bg=globals_(a);rest=np.array([np.linalg.norm(bg[i,:3,3]-bg[j['parent'],:3,3]) if j['parent']>=0 else 0 for i,j in enumerate(a['joints'])]);worst=np.zeros(len(rest))
 for f in range(len(a['frames'])):
  g=globals_(a,f);lengths=np.array([np.linalg.norm(g[i,:3,3]-g[j['parent'],:3,3]) if j['parent']>=0 else 0 for i,j in enumerate(a['joints'])]);worst=np.maximum(worst,np.abs(lengths-rest)/np.maximum(rest,1e-5))
 row=dict(package=pkg,model=n,file=str(p),vertices=len(a['vertices']),frames=len(a['frames']),joints=[j['name'] for j in a['joints']],failures=[dict(bone=j['name'],parent=a['joints'][j['parent']]['name'],rest=float(rest[i]),worst_percent=float(worst[i]*100)) for i,j in enumerate(a['joints']) if rest[i]>1e-4 and worst[i]>.01]);out.append(row);print(pkg,n,len(a['frames']),len(a['joints']),len(row['failures']),flush=True)
(O/'BEFORE-SKELETON-INVENTORY.json').write_text(json.dumps(out,indent=2))
