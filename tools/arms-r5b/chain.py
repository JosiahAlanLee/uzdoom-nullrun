"""Make wrist bridge influences adjacent without changing any global pose."""
from pathlib import Path
import json,sys,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'weapon-rigid'))
from iqm_tools import globals_
from rig_math import trs
D=Path(sys.argv[1])/'r5b'
for kind in ['mace','model74','ergonomic','original']:
 p=D/(kind+'-combined.json');a=json.loads(p.read_text())
 if a.get('wrist_bridge_chain'):continue
 joints=a['joints'];ids={j['name']:i for i,j in enumerate(joints)};parents=[j['parent'] for j in joints]
 for s in ['L','R']:
  names=[s+'_forearm',s+'_wrist_q25',s+'_wrist_q50',s+'_wrist_q75',s+'_wrist']
  for x,y in zip(names,names[1:]):parents[ids[y]]=ids[x]
 order=[]
 def add(i):
  if i in order:return
  if parents[i]>=0:add(parents[i])
  order.append(i)
 for i in range(len(joints)):add(i)
 remap={old:new for new,old in enumerate(order)}
 def local(g):return [trs(g[i] if parents[i]<0 else np.linalg.inv(g[parents[i]])@g[i]) for i in order]
 bind=globals_(a);frames=[local(globals_(a,i)) for i in range(len(a['frames']))];rest=local(bind)
 a['joints']=[dict(name=joints[i]['name'],parent=remap[parents[i]] if parents[i]>=0 else -1,trs=rest[k]) for k,i in enumerate(order)];a['frames']=frames
 for v in a['vertices']:v['weights']=[[remap[i],w] for i,w in v['weights']]
 a['wrist_bridge_chain']=True
 assert np.max(np.abs(globals_(a)-bind[order]))<1e-5
 q=p.with_suffix('.stage');q.write_text(json.dumps(a));q.replace(p);print(kind,'adjacent wrist chain; global bind preserved',flush=True)
