"""Preserve r2 grips; author batter trajectories and closed-root sleeve geometry."""
import os,sys,json,copy,resource
from pathlib import Path
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from scipy.spatial.transform import Rotation,Slerp
from iqm_tools import globals_,matrix,load
O=Path(sys.argv[1]);B=O.parent/'weapons-r2';P=json.loads((B/'GRIP-DERIVATION.json').read_text())
def trs(m):
 s=np.linalg.norm(m[:3,:3],axis=0);return [*m[:3,3],*(Rotation.from_matrix(m[:3,:3]/s).as_quat() if min(s)>1e-9 else [0,0,0,1]),*s]
def aim(a,b):
 a=np.array(a,float);a/=np.linalg.norm(a);b=np.array(b,float);b/=np.linalg.norm(b);v=np.cross(a,b);c=np.dot(a,b)
 return np.eye(3) if np.linalg.norm(v)<1e-9 else Rotation.from_rotvec(v/np.linalg.norm(v)*np.arctan2(np.linalg.norm(v),c)).as_matrix()
def smooth(t):return t*t*(3-2*t)
def rigid(R,p):
 m=np.eye(4);m[:3,:3]=R;m[:3,3]=p;return m
rows=[]
for kind in ['mace','original','model74']:
 a=json.loads((B/(kind+'-combined.json')).read_text());j=a['joints'];ids={q['name']:i for i,q in enumerate(j)};profile=next(x for x in P if x['weapon']==kind);C=np.eye(4)
 if kind!='mace':C[:3,:3]*=8;C[:3,3]=[0,35.2,-15.2]
 ci=np.linalg.inv(C);bg=C@globals_(a);fg=[C@globals_(a,f) for f in range(len(a['frames']))];hold=next(x['first_frame'] for x in a['animations'] if x['name']=='HOLD');ref=fg[hold]
 for side in ['L','R']:assert np.linalg.norm(ref[ids[side+'_shoulder'],:3,3]-[-14 if side=='L' else 14,15,-30])<.001
 if kind=='mace':
  mid=(ref[ids['Att_Grip'],:3,3]+ref[ids['Att_Foregrip'],:3,3])/2;axis=ref[ids['Att_Foregrip'],:3,3]-ref[ids['Att_Grip'],:3,3];axis/=np.linalg.norm(axis)
  for label,plane in [('BAT_OVERHAND',0),('BAT_LEVEL_L',1),('BAT_LEVEL_R',2)]:
   # Keys are hand midpoints and haft directions, in HUD world units (+Y forward,+Z up).
   if plane==0:keys=[(mid,axis),([18,31,6],[.05,-.4,.915]),([2,55,-5],[-.20,.975,-.09]),([-19,35,-22],[-.86,.26,-.44]),([-10,34,-25],[-.25,.8,.54]),(mid,axis)]
   elif plane==1:keys=[(mid,axis),([-19,32,-10],[-.94,-.25,.23]),([1,56,-5],[.32,.94,.10]),([20,35,-16],[.95,.28,.12]),([12,34,-25],[.25,.8,.54]),(mid,axis)]
   else:keys=[(mid,axis),([19,32,-10],[.94,-.25,.23]),([-1,56,-5],[-.32,.94,.10]),([-20,35,-16],[-.95,.28,.12]),([-12,34,-25],[-.25,.8,.54]),(mid,axis)]
   rots=[Rotation.from_matrix(aim(axis,d)) for p,d in keys];times=[0,11,15,27,35,43];first=len(fg)
   for t in range(44):
    seg=min(next((i for i in range(5) if t<=times[i+1]),4),4);u=(t-times[seg])/(times[seg+1]-times[seg]);v=smooth(u);pu=v
    # Hands lead the launch; angular acceleration makes the far head last/fastest.
    ru=u*u*u if seg==1 else v
    R=Slerp([0,1],Rotation.from_quat([rots[seg].as_quat(),rots[seg+1].as_quat()]))([ru]).as_matrix()[0]
    p=np.array(keys[seg][0])*(1-pu)+np.array(keys[seg+1][0])*pu
    if t in [15,16]:p=np.array(keys[2][0]);R=rots[2].as_matrix()
    M=rigid(R,p-R@mid);g=M@ref
    # Fixed shoulder origins, torso/upper-arm turn leads hand acceleration.
    lead=(smooth(min(1,t/9)) if t<15 else max(0,1-(t-15)/28))*([1,-1,1][plane]);sr=Rotation.from_euler('y',-18*lead,degrees=True).as_matrix()
    for side in ['L','R']:
     si=ids[side+'_shoulder'];g[si]=rigid(sr,ref[si,:3,3]);ei=ids[side+'_forearm'];wi=ids[side+'_wrist'];pi=ids[side+'_palm']
     wrist=g[wi,:3,3];elbow0=ref[ei,:3,3]+np.array([3*lead,-2*lead,-2*abs(lead)])
     # Same r2 forearm length, hands remain exactly welded to grip sockets.
     direction=wrist-elbow0;direction/=np.linalg.norm(direction);length=np.linalg.norm(ref[wi,:3,3]-ref[ei,:3,3])
     py=g[pi,:3,1]/np.linalg.norm(g[pi,:3,1]);angle=np.arccos(np.clip(direction@py,-1,1))
     if angle>np.radians(55):
      tangent=direction-py*(direction@py);tangent/=np.linalg.norm(tangent);direction=py*np.cos(np.radians(55))+tangent*np.sin(np.radians(55))
     elbow=wrist-direction*length
     r=aim(ref[wi,:3,3]-ref[ei,:3,3],direction)@ref[ei,:3,:3];g[ei]=rigid(r,elbow)
    fg.append(g)
   a['animations'].append(dict(name=label,first_frame=first,num_frames=44,fps=35,loop=False))
 # Add continuous fabric/tendon sleeve from each existing forearm to fixed below-view shoulder.
 # All original mesh positions/weights and finger keys are retained verbatim.
 roots={};sleeve_ids=[]
 for side in ['L','R']:
  ei=ids[side+'_forearm'];uv_candidates=[t for t in a['triangles'] if all(a['vertices'][v]['material']=='hands' and a['vertices'][v]['weights'][0][0]==ei for v in t)];uv_tri=max((np.array([a['vertices'][v]['uv'] for v in t]) for t in uv_candidates),key=lambda q:abs(np.linalg.det(np.array([q[1]-q[0],q[2]-q[0]]))));uv_mid=uv_tri.mean(0)
  si=ids[side+'_shoulder'];ei=ids[side+'_forearm'];root=bg[si,:3,3]+[0,0,-20];elbow=bg[ei,:3,3];axis2=elbow-root;axis2/=np.linalg.norm(axis2);basis=aim([0,0,1],axis2);start=len(a['vertices']);rootindices=[]
  # Independent sleeve toggle bones reproduce exact original geometry when disabled.
  bi=len(j);j.append(dict(name='NR_Sleeve'+side,parent=-1,trs=trs(ci@bg[si])));sleeve_ids.append(bi)
  for g in [bg,*fg]:pass
  # Vertex skin uses sleeve root for lower ring; child elbow bone for upper ring.
  topbi=len(j);rel=np.linalg.inv(bg[si])@bg[ei];j.append(dict(name='NR_SleeveElbow'+side,parent=ei,trs=trs(np.eye(4))))
  for ring,(centre,radius,bone) in enumerate([(root,3.6,bi),(elbow,2.95,topbi)]):
   for k in range(16):
    angle=k*np.pi/8;n=basis@np.array([np.cos(angle),np.sin(angle),0]);pos=centre+n*radius
    uv=(uv_mid+.08*np.cos(angle)*(uv_tri[1]-uv_tri[0])+.08*np.sin(angle)*(uv_tri[2]-uv_tri[0])).tolist()
    a['vertices'].append(dict(position=(ci@[*pos,1])[:3].tolist(),normal=(ci[:3,:3]@n/np.linalg.norm(ci[:3,:3]@n)).tolist(),uv=uv,weights=[[bone,1.]],material='hands'))
    if ring==0:rootindices.append(len(a['vertices'])-1)
  for k in range(16):
   n=(k+1)%16;a['triangles'] += [[start+k,start+n,start+16+n],[start+k,start+16+n,start+16+k]]
  roots[side]=rootindices
 # Recompute locals for original + new frames. New sleeve bones follow shoulders/elbows.
 frames=[]
 for g0 in fg:
  g=list(ci@g0)
  for side in ['L','R']:
   si=ids[side+'_shoulder'];ei=ids[side+'_forearm'];g.extend([(ci@bg[si]).copy(),g[ei].copy()])
  frames.append([trs(g[i] if q['parent']<0 else np.linalg.inv(g[q['parent']])@g[i]) for i,q in enumerate(j)])
 a['frames']=frames
 # Correct sleeve binds to the model-unit basis (original shoulder/forearm transforms).
 for side,bi in zip(['L','R'],sleeve_ids):j[bi]['trs']=trs(ci@bg[ids[side+'_shoulder']]);j[bi+1]['trs']=trs(np.eye(4))
 (O/(kind+'-combined.json')).write_text(json.dumps(a));rows.append(dict(weapon=kind,roots=roots,shoulders=profile['shoulder_origins'],unit=1 if kind=='mace' else 8,legacy_frames=hold,source_factor=profile['factor_vs_r1']))
(O/'ROOT-VERTICES.json').write_text(json.dumps(rows,indent=2));print('Authored',[(r['weapon'],len(r['roots']['L'])) for r in rows])
