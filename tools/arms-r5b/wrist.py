"""Keep v3 wrist volume: neutral forearm bind plus short quaternion bridge.

No topology or texture changes. Three zero-length helper joints per wrist
approximate quaternion skinning inside the existing .7u joint band. Outside
that band every segment retains its single rigid influence.
"""
from pathlib import Path
import copy,json,resource,sys
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from scipy.spatial.transform import Rotation
from rig import *
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'weapon-rigid'));from iqm_tools import globals_
from rig_math import trs
O=Path(sys.argv[1]);D=O/'r5b';V=json.loads((D/'input/v3.json').read_text());VB=globals_(V);VI={j['name']:i for i,j in enumerate(V['joints'])};IV=np.linalg.inv(VB);records=[]
def lerp_rotation(A,B,t):
 q=Rotation.from_matrix(A).as_quat();r_=Rotation.from_matrix(B).as_quat()
 if q@r_<0:r_=-r_
 return Rotation.from_quat(q*(1-t)+r_*t).as_matrix()
def smooth(t):t=np.clip(t,0,1);return t*t*(3-2*t)
for kind in ['mace','model74','ergonomic','original']:
 p=D/(kind+'-combined.json');a=json.loads(p.read_text())
 if a.get('wrist_bridge'):continue
 ids={j['name']:i for i,j in enumerate(a['joints'])};hi=next(x['first_frame'] for x in a['animations'] if x['name']=='HOLD')
 # Bind all three anatomical wrist-chain orientations to the actual HOLD
 # rotations. Previously the forearm bind omitted authored pronation.
 for s in ['L','R']:
  for part in ['forearm','wrist','palm']:
   bi=ids[s+'_'+part];a['joints'][bi]['trs'][3:7]=a['frames'][hi][bi][3:7]
 bg=globals_(a);old_n=len(a['joints']);helpers={}
 for s in ['L','R']:
  fi,wi=ids[s+'_forearm'],ids[s+'_wrist'];helpers[s]=[]
  for percent in [25,50,75]:
   frac=percent/100;R=lerp_rotation(bg[fi,:3,:3],bg[wi,:3,:3],frac);M=rigid(R,bg[wi,:3,3]);bi=len(a['joints']);helpers[s].append(bi);a['joints'].append(dict(name=s+'_wrist_q'+str(percent),parent=wi,trs=trs(np.linalg.inv(bg[wi])@M)))
 for ff in a['frames']:
  temp=dict(joints=a['joints'][:old_n],frames=[ff]);gg=globals_(temp,0)
  for s in ['L','R']:
   fi,wi=ids[s+'_forearm'],ids[s+'_wrist']
   for percent in [25,50,75]:
    R=lerp_rotation(gg[fi,:3,:3],gg[wi,:3,:3],percent/100);ff.append(trs(np.linalg.inv(gg[wi])@rigid(R,gg[wi,:3,3])))
 cache={};changed=0
 for i,v in enumerate(V['vertices']):
  vi=max(v['weights'],key=lambda x:x[1])[0];n=V['joints'][vi]['name'];s=n[0]
  if not n.endswith(('forearm','wrist')):continue
  fi,wi=ids[s+'_forearm'],ids[s+'_wrist'];fore=n.endswith('forearm');local=(IV[vi]@[*v['position'],1])[:3]
  if fore:
   d=local[1]*FS-F;alpha=.5*smooth((d+.7)/.7);rad=HS+(FS-HS)*(1-smooth((local[1]*FS-(F-1.2))/1.2));q=np.array([local[0]*rad,d,local[2]*rad])
  else:
   d=local[1]*HS;alpha=.5+.5*smooth(max(0,d)/.7);rad=HS;q=local*HS
  key=(s,round(float(alpha),7))
  if key not in cache:cache[key]=lerp_rotation(bg[fi,:3,:3],bg[wi,:3,:3],alpha)
  R=cache[key];pos=bg[wi,:3,3]+R@q;normal=unit(R@IV[vi,:3,:3]@v['normal']/np.array([rad,FS if fore else HS,rad]));a['vertices'][i]['position']=pos.tolist();a['vertices'][i]['normal']=normal.tolist()
  # Neighboring bridge palettes differ by at most a quarter joint rotation.
  knots=[fi,*helpers[s],wi];z=float(alpha)*4;j=min(3,int(z));u=z-j;a['vertices'][i]['weights']=[[knots[j],1-u],[knots[j+1],u]] if 1e-7<u<1-1e-7 else [[knots[j] if u<.5 else knots[j+1],1.]];changed+=alpha>0 and alpha<1
 a['wrist_bridge']=True;q=p.with_suffix('.stage');q.write_text(json.dumps(a));q.replace(p);records.append(dict(weapon=kind,helper_joints=6,geometry_added=0,joint_band_u=.7,taper_band_u=1.2,bridge_vertices=int(changed),neutral_bind_includes_pronation=True))
if records:(D/'WRIST-BRIDGE.json').write_text(json.dumps(records,indent=2))
print(records)
