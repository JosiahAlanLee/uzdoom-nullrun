"""Check immutable anatomy, bone-local mesh shapes and complete inherited actions."""
import sys,json,resource
from pathlib import Path
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'weapon-rigid'));from iqm_tools import globals_
O=Path(sys.argv[1]);B=O.parent/'mace-r3b';rows=[]
for k in ['mace','original','model74','ergonomic']:
 a=json.loads((B/(k+'-combined.json')).read_text());b=json.loads((O/(k+'-combined.json')).read_text());assert a['animations']==b['animations'] and a['triangles']==b['triangles'];ga=globals_(a);gb=globals_(b);ia=np.linalg.inv(ga);ib=np.linalg.inv(gb);shape=0.;normal=0.
 for va,vb in zip(a['vertices'],b['vertices']):
  assert va['weights']==vb['weights'] and va['uv']==vb['uv'] and va['material']==vb['material'];bone=va['weights'][0][0];p=ia[bone]@[*va['position'],1];q=ib[bone]@[*vb['position'],1];shape=max(shape,float(np.linalg.norm(p-q)))
 assert shape<1e-8
 ids={j['name']:i for i,j in enumerate(b['joints'])};C=np.eye(4)
 if k!='mace':C[:3,:3]*=8;C[:3,3]=[0,35.2,-15.2]
 shoulders={s:(C@gb[ids[s+'_shoulder']])[:3,3].tolist() for s in ['L','R']};assert np.max(abs(np.array(list(shoulders.values()))-np.array([[-14,15,-30],[14,15,-30]])))<1e-7
 for side in ['L','R']:assert np.max(abs(ga[ids['NR_Body'+side]]-gb[ids['NR_Body'+side]]))<1e-7
 row=dict(weapon=k,bone_local_mesh_error=shape,shoulders_hud_u=shoulders,animations_unchanged=len(a['animations']),vertices=len(a['vertices']),body_extension_and_cut_unchanged=True);rows.append(row);print(row)
(O/'IMMUTABLE-ANATOMY.json').write_text(json.dumps(rows,indent=2))
