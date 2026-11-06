"""Retarget a complete rigid assembly; pin shoulders and retain all segment lengths."""
import sys,json,copy,struct,subprocess,resource
from pathlib import Path
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from scipy.spatial.transform import Rotation
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'weapon-rigid'))
from iqm_tools import globals_,matrix
from rig_math import trs,rigid,unit
O=Path(sys.argv[1]);B=O.parent/'mace-r3b';fits=json.loads((O/'FIT.json').read_text())
for row in fits:
 kind=row['weapon'];
 if len(sys.argv)>2 and kind not in sys.argv[2:]:continue
 a=json.loads((B/(kind+'-combined.json')).read_text());ids={j['name']:i for i,j in enumerate(a['joints'])};C=np.eye(4)
 if kind!='mace':C[:3,:3]*=8;C[:3,3]=[0,35.2,-15.2]
 ci=np.linalg.inv(C);oldbind=globals_(a);pivot=np.array(row['pivot']);rot=Rotation.from_rotvec(row['rotation']).as_matrix();M=rigid(rot,pivot+row['translation']-rot@pivot);Mc=ci@M@C;driver=ids['NR_WeaponMotion'];inputs=[]
 for frame in [[j['trs'] for j in a['joints']]]+a['frames']:
  f=np.array(frame).copy();
  if row.get('foregrip_slide_u'):f[ids['Att_Foregrip'],1]+=row['foregrip_slide_u']/(1 if kind=='mace' else 8)
  g=globals_(dict(joints=a['joints'],frames=[frame]),0);par=a['joints'][driver]['parent'];f[driver]=trs(np.linalg.inv(g[par])@Mc@g[driver])
  for side,angle in zip(['L','R'],row['palm_roll']):
   palm=ids[side+'_palm'];wrist=ids[side+'_wrist'];parent=a['joints'][wrist]['parent'];rr=Rotation.from_rotvec(g[palm,:3,0]*angle).as_matrix();target=rot@rr@g[palm,:3,:3]@np.linalg.inv(matrix(f[palm])[:3,:3]);f[wrist,3:7]=Rotation.from_matrix(np.linalg.inv(g[parent,:3,:3])@target).as_quat()
  inputs.append(f)
 # Bind is also a physically seated grip, although its comparison/free tags
 # are restored after solving so they retain their original semantics.
 bind_free={ids['NR_GripFree'+side]:inputs[0][ids['NR_GripFree'+side],7:10].copy() for side in ['L','R']}
 for bi in bind_free:inputs[0][bi,7:10]=0
 ar=[]
 for side in ['L','R']:ar.extend(ids[n] for n in [side+'_shoulder',side+'_forearm',side+'_wrist',side+'_palm','NR_GripCentre'+side,'Att_Foregrip' if side=='L' else 'Att_Grip','NR_GripAxis'+side,'NR_GripFree'+side])
 inp=O/(kind+'-input.bin');out=O/(kind+'-solved.bin')
 with inp.open('wb') as f:f.write(struct.pack('<'+str(19+len(ids))+'i',len(ids),len(inputs),driver,*ar,*[j['parent'] for j in a['joints']]));f.write(np.array(inputs,dtype='<f8').tobytes())
 subprocess.run([str(O/'solve'),str(inp),str(out)],check=True);solved=np.fromfile(out,dtype='<f8').reshape(len(inputs),len(ids),10);
 for bi,scale in bind_free.items():solved[0,bi,7:10]=scale
 newbind=globals_(dict(joints=a['joints'],frames=[solved[0].tolist()]),0)
 for v in a['vertices']:
  b=v['weights'][0][0];m=newbind[b]@np.linalg.inv(oldbind[b]);v['position']=(m@[*v['position'],1])[:3].tolist();v['normal']=unit(m[:3,:3]@v['normal']).tolist()
 for i,j in enumerate(a['joints']):j['trs']=solved[0,i].tolist()
 a['frames']=solved[1:].tolist();a['material_paths']={m:'models/weaponlit/ergonomic/'+{'steel':'steel','brass':'brass','rubber':'rubber'}.get(m,m)+'-albedo.png' for m in ['steel','brass','rubber']} if kind=='ergonomic' else {}
 (O/(kind+'-combined.json')).write_text(json.dumps(a));print('RETARGET',kind,len(solved)-1,flush=True)
