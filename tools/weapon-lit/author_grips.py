from pathlib import Path
import os,sys,json,copy,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,resource.RLIM_INFINITY));import numpy as np
from scipy.spatial.transform import Rotation,Slerp
O=Path(__file__).resolve().parent;sys.path.insert(0,str(O));from iqm_tools import load,matrix,globals_
A=load('/home/echevarian/dev/shared/codex/player-arms-20261103/v3/hands.iqm');AG=globals_(A,2);AB=globals_(A);AS=np.array(AG)@np.linalg.inv(AB);names={j['name']:i for i,j in enumerate(A['joints'])}
def trs(m):
 s=np.linalg.norm(m[:3,:3],axis=0);q=Rotation.from_matrix(m[:3,:3]/np.maximum(s,1e-20)).as_quat() if min(s)>1e-8 else np.array([0.,0.,0.,1.]);return list(m[:3,3])+list(q)+list(s)
def basis(z,y=np.array([0.,1.,0.])):
 z=np.array(z,float);z/=np.linalg.norm(z);y=y-z*np.dot(z,y);y/=np.linalg.norm(y);return np.column_stack((np.cross(y,z),y,z))
def posepts(a,g):
 inv=np.linalg.inv(globals_(a));tt=g@inv;p=np.array([v['position']+[1] for v in a['vertices']]);out=np.zeros((len(p),3))
 for b in range(len(g)):
  ids=np.array([i for i,v in enumerate(a['vertices']) if v['weights'][0][0]==b],int)
  if len(ids):out[ids]=(p[ids]@tt[b].T)[:,:3]
 return out
reports=[]
for kind in ['mace','model74','original']:
 if kind=='original':
  W=load(O/'original-transit.iqm');keep=range(W['meshes'][1]['first_vertex'],len(W['vertices']));first=min(keep);W['vertices']=W['vertices'][first:];W['triangles']=[[i-first for i in t] for t in W['triangles'][W['meshes'][1]['first_triangle']:]]
  # Keep prop/weapon rig; original hand bones remain animation parents, renamed.
  for j in W['joints']:
   if j['name'].startswith(('L_','R_')):j['name']='Legacy_'+j['name']
  raw_sockets={'Att_Grip':np.array([1.5,1.7,-.55]),'Att_Foregrip':np.array([-1.5,1.7,-.55])};unit=8.;targetmid=np.array([0.,48.8,-19.6]);direction=np.array([-1.,0,0]);length=24.;sides=[('R',0),('L',1)];shaft=np.array([1.,0,0]);contact=np.array([0.,1.26,-.38,1.]);rootname='VM_root'
 else:
  W=json.loads((O/(kind+'-raw.json')).read_text());unit=32.;raw_sockets={k:np.array(v) for k,v in W['sockets'].items()}
  if kind=='mace':raw_sockets.update(Att_Grip=np.array([0,0,-.258]),Att_Foregrip=np.array([0,0,.100]));targetmid=np.array([3.,28.,-3.5]);direction=np.array([.55,.20,.811]);sides=[('L',0),('R',1)]
  else:targetmid=np.array([3.,32.,-4.]);direction=np.array([-.28,.93,.23]);sides=[('R',0),('L',1)]
  direction/=np.linalg.norm(direction);length=np.linalg.norm(raw_sockets['Att_Foregrip']-raw_sockets['Att_Grip'])*unit;shaft=direction if kind=='mace' else np.array([0.,0.,1.]);contact=np.array([0.,1.26,-.38,1.]);rootname='Haft_Body' if kind=='mace' else 'Root'
 WG=globals_(W);hold=next(a['first_frame'] for a in W['animations'] if a['name']=='HOLD');HG=globals_(W,hold);wi={j['name']:i for i,j in enumerate(W['joints'])};attach=wi.get('Haft_Body',wi.get('Root',0));axis0=[(HG[attach]@np.linalg.inv(WG[attach])@[*raw_sockets[k],1])[:3] for k in ['Att_Grip','Att_Foregrip']]
 # Authored hand-root keys, with actual decoded palm transforms and closed digit keys.
 targets=[targetmid-direction*length/2,targetmid+direction*length/2];hand={};palm_report={}
 for side,which in sides:
  pi=names[side+'_palm'];sgn=1 if side=='L' else -1
  if kind=='original':B=np.eye(3)
  else:
   grasp_axis=direction if kind=='model74' and side=='L' else shaft
   x=grasp_axis*sgn
   desired_y=[0.,.65,1.] if kind=='mace' and side=='R' else [1.,.3,.6] if kind=='model74' and side=='L' else [0.,1.,0.]
   y=np.array(desired_y);y-=x*np.dot(x,y);y/=np.linalg.norm(y);B=np.column_stack((x,y,np.cross(x,y)))
  H=np.eye(4);H[:3,:3]=4*B@AG[pi,:3,:3].T;H[:3,3]=targets[which]-(H@AG[pi]@contact)[:3];hand[side]=H
  palm_report[side]=dict(source_palm_iqm=AG[pi,:3,3].tolist(),authored_palm_u=(H@AG[pi])[:3,3].tolist(),saddle_u=(H@AG[pi]@contact)[:3].tolist(),matrix=H.tolist())
 # Fit the weapon to those authored hands, with no guessed palm coordinates.
 t0=np.array(palm_report[sides[0][0]]['saddle_u']);t1=np.array(palm_report[sides[1][0]]['saddle_u']);srcvec=axis0[1]-axis0[0];dstvec=t1-t0;R=basis(dstvec)@basis(srcvec).T;T=np.eye(4);T[:3,:3]=R*unit;T[:3,3]=t0-R@axis0[0]*unit
 def convert_globals(g):
  out=[]
  for m in g:
   n=T@m;n[:3,:3]/=unit;out.append(n)
  return np.array(out)
 BG=convert_globals(WG);FG=[convert_globals(globals_(W,f)) for f in range(len(W['frames']))];joints=[]
 for i,j in enumerate(W['joints']):
  name=j['name'];name='VM_root' if i==0 else 'Transit_body' if kind=='model74' and name=='Receiver_Body' else name
  joints.append(dict(name=name,parent=j['parent'],trs=trs(BG[i] if j['parent']<0 else np.linalg.inv(BG[j['parent']])@BG[i])))
 vertices=[]
 for v in W['vertices']:
  vv=copy.deepcopy(v);vv['position']=(T@[*v['position'],1])[:3].tolist();vv['normal']=(R@v['normal']).tolist();vv['material']='weapon';vertices.append(vv)
 frames=[]
 for g in FG:frames.append([trs(g[i] if j['parent']<0 else np.linalg.inv(g[j['parent']])@g[i]) for i,j in enumerate(W['joints'])])
 # Attach each complete hand rig to the weapon motion root, not just a floating palm.
 anchor=wi.get(rootname,0);anchors={side:wi.get('Legacy_'+side+'_forearm',anchor) if kind=='original' else anchor for side in ['L','R']};deltas={side:BG[anchors[side]]@np.linalg.inv(FG[hold][anchors[side]]) for side in ['L','R']};offset=len(joints);handBind=[]
 for i,j in enumerate(A['joints']):
  side=j['name'][0];H=hand[side];pa=anchors[side];m=deltas[side]@H@AG[i];m[:3,:3]/=4;handBind.append(m);parent=j['parent']+offset if j['parent']>=0 else pa
  loc=np.linalg.inv(handBind[j['parent']])@m if j['parent']>=0 else np.linalg.inv(BG[pa])@m
  joints.append(dict(name=j['name'],parent=parent,trs=trs(loc)))
 for v in A['vertices']:
  side=A['joints'][v['weights'][0][0]]['name'][0];H=hand[side];skin=sum(AS[i]*w for i,w in v['weights']);q=deltas[side]@H@skin;vv=copy.deepcopy(v);vv['position']=(q@[*v['position'],1])[:3].tolist();n=np.linalg.inv(q[:3,:3]).T@v['normal'];vv['normal']=(n/np.linalg.norm(n)).tolist();vv['weights']=[[i+offset,w] for i,w in v['weights']];vv['material']='hands';vertices.append(vv)
 tri=W['triangles']+[[i+len(W['vertices']) for i in t] for t in A['triangles']]
 for fi,f in enumerate(frames):
  f.extend(j['trs'] for j in joints[offset:])
  if kind=='model74':
   for side,ref in [('R','Receiver_Body'),('L','Foregrip_Pump')]:
    ai=names[side+'_forearm'];desired=FG[fi][wi[ref]]@np.linalg.inv(FG[hold][wi[ref]])@hand[side]@AG[ai];desired[:3,:3]/=4;f[offset+ai]=trs(np.linalg.inv(FG[fi][anchor])@desired)
  if kind=='original':
   label=next(q['name'] for q in W['animations'] if q['first_frame']<=fi<q['first_frame']+q['num_frames'])
   if label!='HOLD':
    for ai,aj in enumerate(A['joints']):
     if aj['parent']>=0:
      old=matrix(W['frames'][fi][wi['Legacy_'+aj['name']]]);old[:3,3]*=4;f[offset+ai]=trs(old)
  if kind=='mace':
   q=next(q for q in W['animations'] if q['name']=='SCRAPE')
   if q['first_frame']<=fi<q['first_frame']+q['num_frames']:
    ai=names['R_forearm'];ref=wi['Collar_Scraper'];desired=FG[fi][ref]@np.linalg.inv(FG[hold][ref])@hand['R']@AG[ai];desired[:3,:3]/=4;f[offset+ai]=trs(np.linalg.inv(FG[fi][anchor])@desired)
 # Finger GRIP channels are retained as authored keys in every held action.
 anims=copy.deepcopy(W['animations']);
 if kind=='mace':
  for q in anims:q['fps']=35
 anims.append(dict(name='GRIP',first_frame=hold,num_frames=1,fps=24,loop=False))
 if kind=='model74':
  for label,source in [('SERVICE','RELOAD')]:
   q=copy.deepcopy(next(q for q in anims if q['name']==source));q['name']=label;anims.append(q)
  for label,pose in [('GRAB',4),('REPAIR',5)]:
   gp=globals_(A,pose);f=copy.deepcopy(frames[hold])
   for ai,aj in enumerate(A['joints']):
    side=aj['name'][0];m=hand[side]@gp[ai];m[:3,:3]/=4
    if aj['parent']<0:loc=np.linalg.inv(FG[hold][anchor])@m
    else:
     parent=hand[side]@gp[aj['parent']];parent[:3,:3]/=4;loc=np.linalg.inv(parent)@m
    f[offset+ai]=trs(loc)
   anims.append(dict(name=label,first_frame=len(frames),num_frames=1,fps=24,loop=False));frames.append(f)
  # Retain the base repair tin and individual service shell as visible tools.
  old=load(O/'original-transit.iqm');ob=globals_(old);oi={q['name']:i for i,q in enumerate(old['joints'])}
  for name,oldpose in [('Repair_tin',3),('Service_shell',4)]:
   gp=globals_(old,oldpose);bi=oi[name];skin=gp[bi]@np.linalg.inv(ob[bi]);ids=[i for i,v in enumerate(old['vertices']) if v['weights'][0][0]==bi];pp=np.array([(skin@[*old['vertices'][i]['position'],1])[:3]*8+[0,35.2,-15.2] for i in ids]);centre=(pp.min(0)+pp.max(0))/2
   if name=='Service_shell':
    pa=offset+names['L_forearm'];ready=hand['L']@AG[names['L_forearm']];ready[:3,:3]/=4;bind=handBind[names['L_forearm']];target=np.array(palm_report['L']['saddle_u']);delta=bind@np.linalg.inv(ready)
   else:pa=0;ready=FG[hold][0];bind=BG[0];target=np.array([4.,23.,-8.]);delta=bind@np.linalg.inv(ready)
   mm=np.eye(4);mm[:3,3]=target;local=np.linalg.inv(ready)@mm;newbi=len(joints);joints.append(dict(name=name,parent=pa,trs=trs(local)))
   for f in frames:f.append(trs(local))
   remap={}
   for idx,point in zip(ids,pp):
    v=copy.deepcopy(old['vertices'][idx]);v['position']=(delta@[*list(point-centre+target),1])[:3].tolist();v['weights']=[[newbi,1.]];v['material']='props';remap[idx]=len(vertices);vertices.append(v)
   tri.extend([[remap[i] for i in t] for t in old['triangles'] if all(i in remap for i in t)])
 # Add sockets at the real palm-joint origins; preserve separate shaft-axis anchors.
 for label,side in [('Att_Grip',sides[0][0]),('Att_Foregrip',sides[1][0])]:
  pi=names[side+'_palm']+offset;local=np.eye(4);joints.append(dict(name=label,parent=pi,trs=trs(local)));[f.append(joints[-1]['trs']) for f in frames]
 # Preserve the original Transit's per-unit feel transforms and MODELDEF scale/offset.
 if kind in ['original','model74']:
  C=np.eye(4);C[:3,:3]/=8;C[:3,3]=[0,-4.4,1.9]
  for v in vertices:v['position']=(C@[*v['position'],1])[:3].tolist()
  for i,j in enumerate(joints):
   m=matrix(j['trs']);m[:3,3]/=8
   if j['parent']<0:m[:3,3]+=C[:3,3]
   j['trs']=trs(m)
   for f in frames:
    m=matrix(f[i]);m[:3,3]/=8
    if j['parent']<0:m[:3,3]+=C[:3,3]
    f[i]=trs(m)
 out=dict(vertices=vertices,triangles=tri,joints=joints,frames=frames,animations=anims)
 (O/(kind+'-combined.json')).write_text(json.dumps(out));proxy={}
 if kind=='model74':
  for key,bone in [('Att_Muzzle','Barrel_Recuperator'),('Att_PilotLamp','Receiver_Body')]:
   point=HG[wi[bone]]@np.linalg.inv(WG[wi[bone]])@[*raw_sockets[key],1];world=(T@point)[:3];proxy[key]=((world-[0,35.2,-15.2])/8).tolist()
 reports.append(dict(weapon=kind,proxy_points_model_units=proxy,palms=palm_report,raw_shaft_sockets={k:v.tolist() for k,v in raw_sockets.items() if k in ['Att_Grip','Att_Foregrip']},weapon_matrix=T.tolist(),axis_fit_error_u=max(np.linalg.norm((T@[*axis0[i],1])[:3]-targets[i]) for i in range(2)),hands_scale=4,pose_key='GRIP decoded frame2',socket_note='Att_Grip/Att_Foregrip follow palm-joint origins; original shaft axes retained in report; saddle offset is measured rig local (0,1.26,-.38)'))
 print(kind,len(vertices),len(joints),len(frames),flush=True)
(O/'GRIP-DERIVATION.json').write_text(json.dumps(reports,indent=2))
