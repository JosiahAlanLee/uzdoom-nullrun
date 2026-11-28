"""Set one camera profile, shoulder-line rocking pivot, existing haft grip size."""
from pathlib import Path
import json,sys,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from rig import *
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'weapon-rigid'));from iqm_tools import globals_,matrix
from rig_math import trs
O=Path(sys.argv[1]);D=O/'r5b';records=[]
for kind in sys.argv[2:] or ['mace','model74','ergonomic','original']:
 p=D/(kind+'-combined.json');a=json.loads(p.read_text());shift=OFFSET-np.array(a['joints'][0]['trs'][:3]);
 if np.linalg.norm(shift)>1e-8:
  a['joints'][0]['trs'][:3]=OFFSET.tolist()
  for ff in a['frames']:ff[0][:3]=OFFSET.tolist()
  for v in a['vertices']:v['position']=(np.array(v['position'])+shift).tolist()
 if not a.get('grip_opening_degrees'):
  for ff in a['frames']:
   for i,j in enumerate(a['joints']):
    n=j['name']
    if n.startswith(('L_d','R_d')) and '_d4_' not in n and (kind=='mace' or n.startswith('R_')):
     m=matrix(ff[i]);m[:3,:3]=m[:3,:3]@r('x',10);ff[i]=trs(m)
  a['grip_opening_degrees']=10
 ids={j['name']:i for i,j in enumerate(a['joints'])};pivot=np.array([0.,-2.5,-7.]);torso=ids['AR4_Torso'];old=np.array(a['joints'][torso]['trs'][:3]);delta=pivot-old
 if np.linalg.norm(delta)>1e-8:
  a['joints'][torso]['trs'][:3]=pivot.tolist()
  for j in a['joints']:
   if j['parent']==torso:j['trs'][:3]=(np.array(j['trs'][:3])-delta).tolist()
  for ff in a['frames']:
   ff[torso][:3]=pivot.tolist()
   for i,j in enumerate(a['joints']):
    if j['parent']==torso:ff[i][:3]=(np.array(ff[i][:3])-delta).tolist()
 if kind=='mace' and not a.get('grip_radius_corrected'):
  fit=next(f for f in json.loads((D/'FIT.json').read_text()) if f['weapon']==kind);g=globals_(a);B=g[ids['AR4_WeaponMotion']];inv=np.linalg.inv(B);axis=np.array(fit['forward']);origin=np.array(fit['sockets']['R']);top=float(np.linalg.norm(np.array(fit['sockets']['L'])-origin));ps=[]
  for v in a['vertices']:
   if max(v['weights'],key=lambda w:w[1])[0]==ids['Haft_Body']:
    local=(inv@[*v['position'],1])[:3]-origin;t=local@axis;rad=np.linalg.norm(local-axis*t)
    if 0<t<top:ps.append(rad)
  radius=float(np.median(ps));factor=.52/radius
  for v in a['vertices']:
   if max(v['weights'],key=lambda w:w[1])[0]!=ids['Haft_Body']:continue
   local=(inv@[*v['position'],1])[:3]-origin;t=local@axis;amount=1.;k=1+(factor-1)*amount;radial=local-axis*t;q=origin+axis*t+radial*k;v['position']=(B@[*q,1])[:3].tolist()
  a['grip_radius_corrected']=True;records.append(dict(weapon=kind,source_scaled_haft_radius_u=radius,grip_radius_u=.52,radial_factor=factor,grip_band_u=top,geometry_added=False))
 stage=p.with_suffix('.stage');stage.write_text(json.dumps(a));stage.replace(p)
if records:(D/'GRIP-RADIUS.json').write_text(json.dumps(records,indent=2))
