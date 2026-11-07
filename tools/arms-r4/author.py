"""Retain only v3 arm skin; author rigid joint chains and shoulder-anchored actions."""
from pathlib import Path
import sys,json,copy,resource,math,os
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from scipy.spatial.transform import Rotation
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'weapon-rigid'))
from iqm_tools import globals_,matrix
from rig_math import trs,unit
from rig import *
O=Path(sys.argv[1]);V=json.loads((O/'input/v3.json').read_text());VB=globals_(V);VG=globals_(V,2);VI={j['name']:i for i,j in enumerate(V['joints'])};fits=json.loads((O/'FIT.json').read_text());reports=[]
ROOT_LOCAL={}
for side in ['L','R']:
 bi=VI[side+'_forearm'];points=np.array([(np.linalg.inv(VB[bi])@[*v['position'],1])[:3]*4 for v in V['vertices'] if max(v['weights'],key=lambda w:w[1])[0]==bi]);ROOT_LOCAL[side]=points[points[:,1]<points[:,1].min()+.4]
def smooth(x):x=np.clip(x,0,1);return x*x*(3-2*x)
def solve_arm(side,target,initial,reference,free_shoulder=False,grasp_centre=CENTRE):
 S=SHOULDERS[side];best=None
 # Rolling a closed grip around its cylinder keeps palm contact. It avoids
 # bending a wrist past its anatomical limit to preserve a decorative hand roll.
 for roll in [0,-10,10,-20,20,-35,35,-50,50,-70,70,-90,90,-120,120,180]:
  WR=initial@r('x',roll);wanted=target-WR@(PALM+grasp_centre);delta=wanted-S;d=np.linalg.norm(delta);dc=np.clip(d,abs(U-F)+.02,U+F-.02);n=unit(delta);reach=abs(d-dc);W=S+n*dc
  aa=(U*U-F*F+dc*dc)/(2*dc);rad=np.sqrt(max(0,U*U-aa*aa));centre=S+n*aa;pole=reference-centre;pole=unit(pole-n*(pole@n))
  for ang in ([0,-5,5,-10,10,-15,15,-20,20,-30,30,-45,45,-60,60,-90,90] if free_shoulder else [0,-5,5,-10,10,-15,15,-20,20]):
   qq=Rotation.from_rotvec(n*np.radians(ang)).apply(pole);E=centre+rad*qq;up=unit(E-S);fw=unit(W-E);z=unit(fw-up*(up@fw));SR=np.column_stack([np.cross(up,z),up,z]);FR=SR@r('x',np.degrees(np.arccos(np.clip(up@fw,-1,1))));py,fx,dv=Rotation.from_matrix(FR.T@WR).as_euler('YXZ',degrees=True);excess=max(0,abs(fx)-69.5)+max(0,abs(dv)-24.5);rr=ROOT_LOCAL[side]@(FR@r('y',py)).T+E;root=0.
   for rock in ROCKS:
    rr2=(rr-np.array([0,-2,-8]))@rock.T+np.array([0,-2,-8]);visible=rr2[rr2[:,1]>.05]
    if len(visible):root=max(root,float((visible[:,2]+.5625*visible[:,1]).max()))
   cost=1000*(excess+reach+root)+abs(roll)*.01+abs(ang)*.005
   if best is None or cost<best[0]:best=(cost,E,SR,FR,py,fx,dv,ang,reach,W,roll)
   if excess<1e-8 and reach<1e-8 and root<1e-8:break
  if best[0]<2:break
 _,E,SR,FR,py,fx,dv,ang,reach,W,roll=best;fx=np.clip(fx,-69.5,69.5);dv=np.clip(dv,-24.5,24.5);FR=FR@r('y',py);WR=FR@r('x',fx)@r('z',dv);inside=180-np.degrees(np.arccos(np.clip(unit(E-S)@unit(W-E),-1,1)))
 if inside<30:
  inside=30;FR=SR@r('x',150)@r('y',py);W=E+FR[:,1]*F;WR=FR@r('x',fx)@r('z',dv)
 return dict(shoulder=rigid(SR,S),forearm=rigid(FR,E),wrist=rigid(WR,W),palm=rigid(WR,W+WR@PALM)),dict(inside=float(inside),flexion=float(fx),deviation=float(dv),pronation=float(py),sideways=0.,shoulder_pole_degrees=float(ang),reach_error=float(reach),cylinder_roll=float(roll))
ARM_CACHE={}
def getarm(side,target,initial,reference,free_shoulder=False,grasp_centre=CENTRE):
 key=(side,free_shoulder,*(tuple(np.asarray(x).round(8).flat) for x in [target,initial,reference,grasp_centre]),tuple(np.array(ROCKS).round(8).flat))
 if key not in ARM_CACHE:ARM_CACHE[key]=solve_arm(side,target,initial,reference,free_shoulder,grasp_centre)
 return copy.deepcopy(ARM_CACHE[key])
def root_margin(side,pose):
 pts=ROOT_LOCAL[side]@pose['forearm'][:3,:3].T+pose['forearm'][:3,3];result=1e9;origin=np.array([0,-2,-8])
 for rock in ROCKS:
  p=(pts-origin)@rock.T+origin;p=p[p[:,1]>.05]
  if len(p):result=min(result,float((-540-960*p[:,2]/p[:,1]).min()))
 return result

def safe_free_pose(side,desired,ready):
 if root_margin(side,desired)>=8:return desired,1.
 sr0=ready['shoulder'][:3,:3];sr1=desired['shoulder'][:3,:3];q0=Rotation.from_matrix(sr0);delta=(q0.inv()*Rotation.from_matrix(sr1)).as_rotvec();values=[]
 for p in [ready,desired]:
  er=p['shoulder'][:3,:3].T@p['forearm'][:3,:3];v=er[:,1];theta=np.degrees(np.arctan2(v[2],v[1]));axial=r('x',-theta)@er;prone=np.degrees(np.arctan2(axial[0,2],axial[0,0]));_,fx,dv=Rotation.from_matrix(p['forearm'][:3,:3].T@p['wrist'][:3,:3]).as_euler('YXZ',degrees=True);values.append(np.array([theta,prone,fx,dv]))
 for alpha in np.linspace(.95,0,20):
  sr=(q0*Rotation.from_rotvec(delta*alpha)).as_matrix();v=values[0]*(1-alpha)+values[1]*alpha;E=SHOULDERS[side]+sr[:,1]*U;fr=sr@r('x',v[0])@r('y',v[1]);W=E+fr[:,1]*F;wr=fr@r('x',v[2])@r('z',v[3]);p=dict(shoulder=rigid(sr,SHOULDERS[side]),forearm=rigid(fr,E),wrist=rigid(wr,W),palm=rigid(wr,W+wr@PALM))
  if root_margin(side,p)>=8:return p,float(alpha)
 return ready,0.

for fit in fits:
 kind=fit['weapon'];ROCKS=[r('x',v) for v in ([0] if kind=='mace' else [-60,0,10])]
 if len(sys.argv)>2 and kind not in sys.argv[2:]:continue
 old=json.loads((O/'input'/(kind+'.json')).read_text());ids={j['name']:i for i,j in enumerate(old['joints'])};hold=next(x['first_frame'] for x in old['animations'] if x['name']=='HOLD');C=np.eye(4)
 if kind!='mace':C[:3,:3]*=8;C[:3,3]=[0,35.2,-15.2]
 def world(frame=None):
  g=C@globals_(old,frame)
  for m in g:m[:3,:3]/=np.maximum(np.linalg.norm(m[:3,:3],axis=0),1e-20)
  return g
 oldbind=world();oldhold=world(hold);body=ids['Haft_Body' if kind=='mace' else 'Transit_body'];NB=np.array(fit['weapon_matrix']);IB=np.linalg.inv(oldhold[body]);inside=fit['inside_angles'];ready={s:arm(s,inside[s],**{}) for s in ['L','R']}
 centres={s:np.array(fit.get('hand_centres',{}).get(s,CENTRE)) for s in ['L','R']}
 for i,s in enumerate(['L','R']):ready[s]=arm(s,inside[s],*fit['parameters'][6+i*3:9+i*3],centre=centres[s],grasp_axis=1 if kind=='model74' and s=='L' else 0)
 FORWARD=np.array(fit.get('forward_body',[0,1,0]));sockets={s:np.array(fit['socket_body'][s]) for s in ['L','R']};axes={s:np.array(fit['axis_body'][s]) for s in ['L','R']}
 # No profile trigger for the old per-weapon inverse solver: the new profile is
 # authored FK, and uses the same immutable anchors in every model.
 joints=[dict(name='VM_root',parent=-1,trs=trs(np.eye(4))),dict(name='AR4_Torso',parent=0,trs=trs(rigid(np.eye(3),[0,-2,-8]))),dict(name='AR4_WeaponMotion',parent=1,trs=[])];names={j['name']:i for i,j in enumerate(joints)}
 for s in ['L','R']:names[s+'_shoulder']=len(joints);joints.append(dict(name=s+'_shoulder',parent=1,trs=[]))
 for j in V['joints']:
  name=j['name'];names[name]=len(joints);parent=names[name[0]+'_shoulder'] if j['parent']<0 else names[V['joints'][j['parent']]['name']];joints.append(dict(name=name,parent=parent,trs=[]))
 weaponids=[]
 for i,j in enumerate(old['joints']):
  if j['name'].startswith(('L_','R_','NR_','VM_root')):continue
  names[j['name']]=len(joints);joints.append(dict(name=j['name'],parent=names['L_palm'] if j['name'] in ['Service_shell','Repair_tin'] else 2,trs=[]));weaponids.append(i)
 for s in ['L','R']:
  name='Att_Foregrip' if s=='L' else 'Att_Grip'
  if name not in names:names[name]=len(joints);joints.append(dict(name=name,parent=2,trs=[]))
 def pose(B,arms,og,stroke=0):
  gg=[np.eye(4) for _ in joints];gg[1]=rigid(np.eye(3),[0,-2,-8]);gg[2]=B
  for s in ['L','R']:
   gg[names[s+'_shoulder']]=arms[s]['shoulder'];gg[names[s+'_forearm']]=arms[s]['forearm'];gg[names[s+'_wrist']]=arms[s]['wrist'];gg[names[s+'_palm']]=arms[s]['palm']
  for i,j in enumerate(V['joints']):
   if j['name'].endswith(('forearm','wrist','palm')):continue
   parent=names[V['joints'][j['parent']]['name']];m=matrix(V['frames'][3 if kind=='model74' and j['name'].startswith('L_') else 2][i]);
   if j['name'] in ids and not (kind=='model74' and j['name'].startswith('L_')):
    oi=ids[j['name']];op=old['joints'][oi]['parent'];m[:3,:3]=(np.linalg.inv(og[op])@og[oi])[:3,:3]
   m[:3,3]=np.array(V['joints'][i]['trs'][:3])*4;m[:3,:3]/=np.linalg.norm(m[:3,:3],axis=0);gg[names[j['name']]]=gg[parent]@m
  for i in weaponids:
   name=old['joints'][i]['name'];gg[names[name]]=B@np.linalg.inv(og[body])@og[i]
   if name in ['Service_shell','Repair_tin']:gg[names[name]]=arms['L']['palm']@np.linalg.inv(og[ids['L_palm']])@og[i]
  if kind!='mace' and 'Foregrip_Pump' in names:
   gg[names['Foregrip_Pump']]=B@IB@oldhold[ids['Foregrip_Pump']];gg[names['Foregrip_Pump']][:3,3]-=B[:3,:3]@FORWARD*stroke
  for s in ['L','R']:
   name='Att_Foregrip' if s=='L' else 'Att_Grip';gg[names[name]]=rigid(B[:3,:3],(B@[*sockets[s],1])[:3]-(B[:3,:3]@FORWARD*stroke if s=='L' else 0))
  return gg
 bind=pose(NB,ready,oldhold)
 for i,j in enumerate(joints):j['trs']=trs(bind[i] if j['parent']<0 else np.linalg.inv(bind[j['parent']])@bind[i])
 vertices=[];tri=[]
 # Canonical v3 geometry only; each rigid segment has exactly one bone influence.
 for v in V['vertices']:
  bi=max(v['weights'],key=lambda w:w[1])[0];name=V['joints'][bi]['name'];m=bind[names[name]]@np.linalg.inv(VB[bi]);m[:3,:3]*=4
  # Scaling applies to bone-local points, not the global translation.
  local=np.linalg.inv(VB[bi])@[*v['position'],1];p=bind[names[name]]@np.r_[local[:3]*4,1];n=unit(bind[names[name]][:3,:3]@np.linalg.inv(VB[bi])[:3,:3]@v['normal']);vertices.append(dict(position=p[:3].tolist(),normal=n.tolist(),uv=v['uv'],weights=[[names[name],1.]],material='hands'))
 tri.extend(V['triangles']);remap={}
 for vi,v in enumerate(old['vertices']):
  if v['material']=='hands':continue
  bi=max(v['weights'],key=lambda w:w[1])[0];name=old['joints'][bi]['name']
  if name not in names:continue
  m=bind[names[name]]@np.linalg.inv(oldbind[bi]);q=copy.deepcopy(v);q['position']=(m@(C@[*v['position'],1]))[:3].tolist();q['normal']=unit(m[:3,:3]@C[:3,:3]@v['normal']).tolist();q['weights']=[[names[name],1.]];remap[vi]=len(vertices);vertices.append(q)
 tri.extend([[remap[i] for i in t] for t in old['triangles'] if all(i in remap for i in t)])
 frames=[];anims=[];arows=[];last={s:ready[s]['forearm'][:3,3].copy() for s in ['L','R']}
 source_anims=copy.deepcopy(old['animations'])
 if os.environ.get('AR4_READY_ONLY'):source_anims=[an for an in source_anims if an['name'] in ['HOLD','GRIP','RELAXED']]
 if kind=='original' and not os.environ.get('AR4_READY_ONLY'):source_anims.append(dict(name='FIRE',first_frame=hold,num_frames=97,fps=96.,loop=False,synthetic=True))
 for anim in source_anims:
  start=len(frames);N=anim['num_frames'];label=anim['name']
  for k in range(N):
   t=k/max(1,N-1);og=world(anim['first_frame'] if anim.get('synthetic') else anim['first_frame']+k);B=NB.copy();stroke=0.;desired=copy.deepcopy(ready)
   if kind=='mace' and label.startswith('BAT_'):
    # Distinct load / launch / contact / follow-through / lower recovery loop.
    knots=[0,.3/1.23,.42/1.23,.46/1.23,.76/1.23,1];moves=[[0,0,0],[3,-2,3],[0,2,1],[-1,1.5,0],[-2,0,-4],[0,0,0]];angles=[0,45,-20,-30,-65,0]
    if label=='BAT_LEVEL_L':angles=[0,-35,15,25,50,0];moves=[[ -m[0],m[1],m[2]*.2] for m in moves]
    if label=='BAT_LEVEL_R':angles=[0,35,-15,-25,-50,0];moves=[[m[0],m[1],m[2]*.2] for m in moves]
    q=min(4,max(0,np.searchsorted(knots,t,side='right')-1));u=smooth((t-knots[q])/(knots[q+1]-knots[q]));move=np.array(moves[q])*(1-u)+np.array(moves[q+1])*u;angle=angles[q]*(1-u)+angles[q+1]*u;rot=r('y',angle);pivot=(ready['L']['centre']+ready['R']['centre'])/2;M=rigid(rot,pivot+move-rot@pivot);B=M@NB
   elif label in ['FIRE','ALTFIRE_OVERPRESSURE']:
    sec=k/anim['fps'];kick=1-smooth(sec/.3);stroke=4.5*(smooth((sec-.3)/.15)-smooth((sec-.55)/.25));rot=r('x',6*kick);pivot=SHOULDERS['R'];B=rigid(rot,pivot+np.array([0,-2.5*kick,0])-rot@pivot)@NB
   elif label=='PUMP':stroke=4.5*np.sin(np.pi*t)**2
   elif label in ['TUCK','HEAVY_LATCH','LIGHT_SWING','SCRAPE','SLAM','INSPECT']:
    # Re-author the visual gesture on the fixed shoulders; mechanics/state clocks stay.
    amount=np.sin(np.pi*t);rot=r('x',(-12 if kind=='mace' else -8)*amount);pivot=np.array([0,-2,-8]);B=rigid(rot,pivot-rot@pivot)@NB
   if label not in ['HOLD','GRIP','RELAXED']:
    # Project the weapon trajectory into the intersection of the two rigid-arm
    # reach volumes. This moves the weapon, never stretches an arm or a hand.
    if kind=='mace':
     for attempt in range(20):
      change=0.;M=B@np.linalg.inv(NB)
      for ss in ['L','R']:
       wr=M[:3,:3]@ready[ss]['wrist'][:3,:3];target=(B@[*sockets[ss],1])[:3];delta=target-wr@(PALM+CENTRE)-SHOULDERS[ss];d=np.linalg.norm(delta);maxd=U+F-.25;mind=np.sqrt(U*U+F*F-2*U*F*np.cos(np.radians(30)))+.1;dd=np.clip(d,mind,maxd)-d;B[:3,3]+=unit(delta)*dd;change=max(change,abs(dd))
      if change<1e-6:break
    M=B@np.linalg.inv(NB)
    for s in ['L','R']:
     WR=M[:3,:3]@ready[s]['wrist'][:3,:3];target=(B@[*sockets[s],1])[:3]-(B[:3,:3]@FORWARD*stroke if s=='L' else 0)
     if s=='L' and label in ['SERVICE','RELOAD','GRAB','REPAIR']:
      change=np.linalg.inv(oldhold[ids['L_wrist']])@og[ids['L_wrist']];free=M@ready[s]['wrist']@change;WR=free[:3,:3];target=free[:3,3]+WR@(PALM+centres[s])
     W=target-WR@(PALM+centres[s]);desired[s],row=getarm(s,target,WR,ready[s]['forearm'][:3,3],True,centres[s]);last[s]=desired[s]['forearm'][:3,3]
     row.update(action=label,frame=k,side=s,grip_error=float(np.linalg.norm(desired[s]['palm'][:3,3]+desired[s]['palm'][:3,:3]@centres[s]-target)));arows.append(row)
   else:
    for i,s in enumerate(['L','R']):arows.append(dict(action=label,frame=k,side=s,inside=inside[s],flexion=fit['parameters'][7+3*i],deviation=fit['parameters'][8+3*i],pronation=fit['parameters'][6+3*i],sideways=0,reach_error=0,grip_error=fit['fit_errors_u'][s]))
   if kind=='mace' and label not in ['HOLD','GRIP','RELAXED']:
    for attempt in range(12):
     correction=[];newrows=[];M=B@np.linalg.inv(NB)
     for ss in ['L','R']:
      wr=M[:3,:3]@ready[ss]['wrist'][:3,:3];target=(B@[*sockets[ss],1])[:3];desired[ss],rr=getarm(ss,target,wr,ready[ss]['forearm'][:3,3],True);actual=desired[ss]['palm'][:3,3]+desired[ss]['palm'][:3,:3]@CENTRE;correction.append(actual-target);newrows.append(rr)
     if max(np.linalg.norm(v) for v in correction)<.025:break
     B[:3,3]+=.8*np.mean(correction,axis=0)
    # Refresh the diagnostic rows to describe the actual final authored pose.
    for index,ss in enumerate(['L','R']):
     target=(B@[*sockets[ss],1])[:3];actual=desired[ss]['palm'][:3,3]+desired[ss]['palm'][:3,:3]@CENTRE;rr=newrows[index];rr.update(action=label,frame=k,side=ss,grip_error=float(np.linalg.norm(actual-target)));arows[-2+index]=rr
   if label in ['SERVICE','RELOAD','GRAB','REPAIR']:
    for index,ss in enumerate(['L','R']):
     desired[ss],fraction=safe_free_pose(ss,desired[ss],ready[ss]);arows[-2+index]['free_hand_pose']=True;arows[-2+index]['gesture_fraction']=fraction
   gg=pose(B,desired,og,stroke);ff=[trs(gg[i] if j['parent']<0 else np.linalg.inv(gg[j['parent']])@gg[i]) for i,j in enumerate(joints)]
   # Every child offset in the anatomical chain is immutable; positions change
   # only through shoulder/elbow/wrist joint rotations.
   for i,j in enumerate(joints):
    if j['name'].startswith(('L_','R_')):ff[i][:3]=j['trs'][:3];ff[i][7:]=[1,1,1]
   frames.append(ff)
  anims.append(dict(anim,first_frame=start))
 out=dict(vertices=vertices,triangles=tri,joints=joints,frames=frames,animations=anims,materials=[m['name'] for m in old['meshes']],material_paths={m['name']:m['material'] for m in old['meshes']})
 p=O/(kind+'-combined.json');q=p.with_suffix('.stage');q.write_text(json.dumps(out));q.replace(p);(O/(kind+'-angles.json')).write_text(json.dumps(arows,indent=2));reports.append(dict(weapon=kind,skin_vertices=len(V['vertices']),skin_triangles=len(V['triangles']),frames=len(frames),joints=len(joints),max_grip_error=max(x['grip_error'] for x in arows),max_reach_error=max(x['reach_error'] for x in arows)));print(reports[-1],flush=True);(O/('AUTHOR-'+kind+'.json')).write_text(json.dumps(reports[-1],indent=2))
