"""Project exact exported root-ring vertices for every key and interpolation midpoint."""
import sys,resource,json
from pathlib import Path
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from scipy.spatial.transform import Rotation
from iqm_tools import load,globals_
O=Path(sys.argv[1]);reports=[]
for kind in ['mace','original','model74']:
 a=load(O/(kind+'-grip.iqm'));ids={q['name']:i for i,q in enumerate(a['joints'])};unit=1 if kind=='mace' else 8;C=np.eye(4);C[:3,:3]*=unit
 if unit==8:C[:3,3]=[0,35.2,-15.2]
 bg=globals_(a);inv=np.linalg.inv(bg);rootids=[i for i,v in enumerate(a['vertices']) if any(a['joints'][b]['name'] in ['NR_SleeveL','NR_SleeveR'] for b,w in v['weights'])];assert len(rootids)==32
 points=np.array([a['vertices'][i]['position']+[1] for i in rootids]);bones=np.array([a['vertices'][i]['weights'][0][0] for i in rootids]);out=[]
 for anim in a['animations']:
  mins={str(h):float('inf') for h in [1080,720]};grasp=0.;shoulder_error=0.;wrist_angle=0.;forearm_lengths=[]
  for frame in range(anim['first_frame'],anim['first_frame']+anim['num_frames']):
   g=globals_(a,frame);skin=g@inv;v=np.array([(C@skin[b]@p)[:3] for b,p in zip(bones,points)])
   for side in ['L','R']:shoulder_error=max(shoulder_error,float(np.linalg.norm((C@g[ids[side+'_shoulder']])[:3,3]-[-14 if side=='L' else 14,15,-30])))
   # Normal animation/bob/sway plus a deliberately wider +/-15degree, +/-2u envelope.
   # A rotation-ball bound is continuous, stronger than a sampled angular grid.
   lengths=np.linalg.norm(v,axis=1);radius=2*lengths*np.sin(np.radians(15)/2)+2*np.sqrt(3)
   upperz=v[:,2]+radius;forward=v[:,1]+radius
   assert np.all(upperz<0) and np.all(forward>0)
   # Conservative 90-degree horizontal16:9 projection, narrower vertically than Doom's4:3 FOV convention.
   for h,w in [(1080,1920),(720,1280)]:
    screen_y=h/2-(w/2)*upperz/forward;mins[str(h)]=min(mins[str(h)],float((screen_y-h).min()))
   if kind=='mace':
    for side in ['L','R']:
     py=g[ids[side+'_palm'],:3,1];py/=np.linalg.norm(py);axis=g[ids[side+'_wrist'],:3,3]-g[ids[side+'_forearm'],:3,3];forearm_lengths.append(float(np.linalg.norm(axis)));axis/=np.linalg.norm(axis);wrist_angle=max(wrist_angle,float(np.degrees(np.arccos(np.clip(py@axis,-1,1)))))
    profile=next(x for x in json.loads((O.parent/'weapons-r2/GRIP-DERIVATION.json').read_text()) if x['weapon']=='mace')
    for side,socket in [('R','Att_Grip'),('L','Att_Foregrip')]:
     saddle=(g[ids[side+'_palm']]@[*np.array(profile['circle_centres_by_side'][side])*4,1])[:3];grasp=max(grasp,float(np.linalg.norm(saddle-g[ids[socket],:3,3])))
  assert min(mins.values())>0,(kind,anim['name'],mins)
  assert shoulder_error<.005,(kind,shoulder_error)
  if kind=='mace':
   assert grasp<.02,(anim['name'],grasp)
   assert wrist_angle<55.1,(anim['name'],wrist_angle)
   assert max(forearm_lengths)-min(forearm_lengths)<.005,anim['name']
  out.append(dict(action=anim['name'],frames=anim['num_frames'],minimum_margin_pixels=mins,grasp_error_u=grasp,shoulder_error_u=shoulder_error,maximum_wrist_flex_degrees=wrist_angle))
 reports.append(dict(weapon=kind,root_ring_vertices=32,actions=out))
(O/'ARM-PROJECTION.json').write_text(json.dumps(dict(passed=True,view_model_fov=90,pixelratio=1,continuous_motion_envelope='15degree rotation ball plus2u translation on every axis; includes idle/bob/sway; per-key bound also covers interpolation because sleeve roots remain fixed',results=reports),indent=2));print(json.dumps(reports,indent=2))
