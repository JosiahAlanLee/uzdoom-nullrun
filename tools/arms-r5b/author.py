"""Re-proportion original v3 skin, bounded anatomical chains, no new geometry."""
from pathlib import Path
import copy,json,sys,resource,math
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from scipy.spatial.transform import Rotation,Slerp
from rig import *
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'weapon-rigid'))
from iqm_tools import globals_,matrix
from rig_math import trs
O=Path(sys.argv[1]);D=O/'r5b';V=json.loads((D/'input/v3.json').read_text());VB=globals_(V);VI={j['name']:i for i,j in enumerate(V['joints'])};fits=json.loads((D/'FIT.json').read_text())
ROOT={}
for side in ['L','R']:
 bi=VI[side+'_forearm'];inv=np.linalg.inv(VB[bi]);ps=np.array([(inv@[*v['position'],1])[:3]*FS for v in V['vertices'] if max(v['weights'],key=lambda w:w[1])[0]==bi]);ROOT[side]=ps[ps[:,1]<ps[:,1].min()+.25]
def smooth(t):return (lambda x:x*x*(3-2*x))(np.clip(t,0,1))
def rootmargin(side,p):
 pts=ROOT[side]@p['forearm'][:3,:3].T+p['forearm'][:3,3];vis=pts[(pts+OFFSET)[:,1]>.05]
 return float((project(vis)[:,1]-1).min()*1080) if len(vis) else 1e6
CACHE={}
PHOTO=False
def photo_cost(side,ar):
 if not PHOTO or side!='R':return 0.
 up=ar['forearm'][:3,3]-ar['shoulder'][:3,3];abd=np.degrees(np.arctan2(up[0],-up[2]));return (max(0,45-abd)+max(0,abd-80))*100

def seek(side,target,WR,offset,pole=0):
 key=(kind,PHOTO,side,*np.round(np.r_[target,WR.ravel(),offset,pole],6))
 if key in CACHE:return copy.deepcopy(CACHE[key])
 best=None
 for roll in [0,-15,15,-30,30,-60,60,-90,90,180]:
  ww=WR@r('x',roll)
  for pol in [pole,pole-20,pole+20,pole-45,pole+45,pole-90,pole+90,pole+180]:
   arm,di=solve(side,target,ww,pol,offset);margin=rootmargin(side,arm);cost=di['reach_error']*100+max(0,abs(di['flex'])-69.5)*100+max(0,abs(di['deviation'])-24.5)*100+max(0,8-margin)*.1+abs(roll)*.01+abs(pol-pole)*.002+photo_cost(side,arm)
   if best is None or cost<best[0]:best=cost,arm,di,pol,roll,margin
   if cost<.2:break
  if best[0]<.2:break
 if abs(best[2]['flex'])>69.5 or abs(best[2]['deviation'])>24.5:
  for roll in range(-180,181,30):
   ww=WR@r('x',roll)
   for pol in range(-180,180,15):
    ar,dd=solve(side,target,ww,pol,offset);mm=rootmargin(side,ar);cost=dd['reach_error']*100+max(0,abs(dd['flex'])-69.5)*100+max(0,abs(dd['deviation'])-24.5)*100+max(0,8-mm)*.1+abs(roll)*.01+abs(pol-pole)*.002+photo_cost(side,ar)
    if cost<best[0]:best=cost,ar,dd,pol,roll,mm
 _,arm,di,pol,roll,margin=best
 # Joint limits are hard. If this breaks surface contact, record the error;
 # never stretch the limb or claim the contact passed.
 SR=arm['shoulder'][:3,:3];FR=SR@r('x',180-di['inside'])@r('y',di['pronation']);W=arm['forearm'][:3,3]+FR[:,1]*F;wr=FR@r('x',np.clip(di['flex'],-69.5,69.5))@r('z',np.clip(di['deviation'],-24.5,24.5));arm['forearm'][:3,:3]=FR;arm['wrist']=rigid(wr,W);arm['palm']=rigid(wr,W+wr@PALM)
 di.update(flex=float(np.clip(di['flex'],-69.5,69.5)),deviation=float(np.clip(di['deviation'],-24.5,24.5)),pole=pol,grip_error=float(np.linalg.norm(W+wr@(PALM+CENTRE)-target)),root_margin=rootmargin(side,arm))
 CACHE[key]=copy.deepcopy((arm,di));return arm,di

def interp(A,B,t):
 R=Slerp([0,1],Rotation.from_matrix([A[:3,:3],B[:3,:3]]))([t]).as_matrix()[0];return rigid(R,A[:3,3]*(1-t)+B[:3,3]*t)
for fit in fits:
 kind=fit['weapon']
 if len(sys.argv)>2 and kind not in sys.argv[2:]:continue
 old=json.loads((D/'input'/(kind+'.json')).read_text());ids={j['name']:i for i,j in enumerate(old['joints'])};C=np.array(fit['source_transform']);scale=fit['scale'];body=ids['Haft_Body' if kind=='mace' else 'Transit_body'];hold=next(x['first_frame'] for x in old['animations'] if x['name']=='HOLD')
 def world(frame=None):
  g=C@globals_(old,frame)
  for m in g:m[:3,:3]/=np.maximum(np.linalg.norm(m[:3,:3],axis=0),1e-20)
  return g
 oldbind=world();oldhold=world(hold);oldgeom=C@globals_(old);newhold=np.array(fit['poses']['ready']['matrix']);sockets={s:np.array(v) for s,v in fit['sockets'].items()};forward=np.array(fit['forward'])
 ready={s:{n:np.array(m) for n,m in p.items()} for s,p in fit['poses']['ready']['arms'].items()};readyoffset={s:np.array(v) for s,v in fit['poses']['ready']['shoulder_offsets'].items()}
 for pp in fit['poses'].values():
  for side,ar in pp['arms'].items():
   dd=pp['diagnostics'][side]
   if abs(dd['flex'])>69.4 or abs(dd['deviation'])>24.4:
    fr=np.array(ar['forearm']);wr=fr[:3,:3]@r('y',dd['pronation'])@r('x',np.clip(dd['flex'],-69.4,69.4))@r('z',np.clip(dd['deviation'],-24.4,24.4));W=np.array(ar['wrist'])[:3,3];ar['wrist']=rigid(wr,W).tolist();ar['palm']=rigid(wr,W+wr@PALM).tolist();dd['flex']=float(np.clip(dd['flex'],-69.4,69.4));dd['deviation']=float(np.clip(dd['deviation'],-24.4,24.4))
 ready={s:{n:np.array(m) for n,m in pp.items()} for s,pp in fit['poses']['ready']['arms'].items()}
 joints=[dict(name='VM_root',parent=-1,trs=trs(rigid(np.eye(3),OFFSET))),dict(name='AR4_Torso',parent=0,trs=trs(np.eye(4))),dict(name='AR4_WeaponMotion',parent=1,trs=[])];names={j['name']:i for i,j in enumerate(joints)}
 for s in ['L','R']:names[s+'_shoulder']=len(joints);joints.append(dict(name=s+'_shoulder',parent=1,trs=[]))
 for j in V['joints']:
  n=j['name'];names[n]=len(joints);parent=names[n[0]+'_shoulder'] if j['parent']<0 else names[V['joints'][j['parent']]['name']];joints.append(dict(name=n,parent=parent,trs=[]))
 weaponids=[]
 for i,j in enumerate(old['joints']):
  if j['name'].startswith(('L_','R_','NR_','VM_root')):continue
  names[j['name']]=len(joints);joints.append(dict(name=j['name'],parent=names['L_palm'] if j['name'] in ['Service_shell','Repair_tin'] else 2,trs=[]));weaponids.append(i)
 def pose(B,arms,og,ss,stroke=0,bindpose=False):
  gg=[np.eye(4) for _ in joints];gg[0]=rigid(np.eye(3),OFFSET);gg[1]=np.eye(4);gg[2]=B
  for s in ['L','R']:
   for n in ['shoulder','forearm','wrist','palm']:gg[names[s+'_'+n]]=arms[s][n]
  for i,j in enumerate(V['joints']):
   if j['name'].endswith(('forearm','wrist','palm')):continue
   parent=names[V['joints'][j['parent']]['name']];base=3 if kind!='mace' and j['name'].startswith('L_') else 2;m=matrix(V['joints'][i]['trs'] if bindpose else V['frames'][base][i]);m[:3,3]=np.array(j['trs'][:3])*HS
   # Preserve source finger action deltas on the new common-size skin.
   if not bindpose and j['name'] in ids:
    oi=ids[j['name']];op=old['joints'][oi]['parent'];orig=np.linalg.inv(oldhold[op])@oldhold[oi];now=np.linalg.inv(og[op])@og[oi];m[:3,:3]=m[:3,:3]@orig[:3,:3].T@now[:3,:3]
   gg[names[j['name']]]=gg[parent]@m
  for i in weaponids:
   n=old['joints'][i]['name'];local=np.linalg.inv(og[body])@og[i];local[:3,3]*=scale;gg[names[n]]=B@local
   if n in ['Service_shell','Repair_tin']:
    loc=np.linalg.inv(oldhold[ids['L_palm']])@og[i];loc[:3,3]*=HS/4;gg[names[n]]=arms['L']['palm']@loc
   if n=='Foregrip_Pump':
    local=np.linalg.inv(oldhold[body])@oldhold[i];local[:3,3]*=scale;gg[names[n]]=B@local;gg[names[n]][:3,3]-=B[:3,:3]@forward*stroke
  for s,n in [('L','Att_Foregrip'),('R','Att_Grip')]:
   if n in names:gg[names[n]]=rigid(B[:3,:3],(B@[*ss[s],1])[:3]-(B[:3,:3]@forward*stroke if s=='L' else 0))
  return [rigid(np.eye(3),OFFSET)@m if i>0 else gg[0] for i,m in enumerate(gg)]
 # Bind skin in straight fingers so the anatomical hand length is measurable.
 bind=pose(newhold,ready,oldhold,sockets,bindpose=True)
 for i,j in enumerate(joints):j['trs']=trs(bind[i] if j['parent']<0 else np.linalg.inv(bind[j['parent']])@bind[i])
 vertices=[]
 for v in V['vertices']:
  bi=max(v['weights'],key=lambda w:w[1])[0];n=V['joints'][bi]['name'];local=(np.linalg.inv(VB[bi])@[*v['position'],1])[:3];isfore=n.endswith('forearm');radial=HS+(FS-HS)*(1-smooth((local[1]*FS-(F-1.2))/1.2)) if isfore else HS;factors=np.array([radial,FS if isfore else HS,radial]);p=bind[names[n]]@np.r_[local*factors,1];normal=unit(bind[names[n]][:3,:3]@np.linalg.inv(VB[bi])[:3,:3]@v['normal']/factors);weights=[[names[n],1.]]
  if isfore:
   proximity=smooth((local[1]*FS-(F-.7))/.7)*.5
   if proximity>0:weights=[[names[n],1-proximity],[names[n[0]+'_wrist'],proximity]]
  elif n.endswith('wrist'):
   proximity=.5*(1-smooth(max(0,local[1]*HS)/.7))
   if proximity>0:weights=[[names[n],1-proximity],[names[n[0]+'_forearm'],proximity]]
  vertices.append(dict(position=p[:3].tolist(),normal=normal.tolist(),uv=v['uv'],weights=weights,material='hands'))
 tris=copy.deepcopy(V['triangles']);remap={};invog=np.linalg.inv(oldgeom)
 for vi,v in enumerate(old['vertices']):
  if v['material']=='hands':continue
  bi=max(v['weights'],key=lambda w:w[1])[0];n=old['joints'][bi]['name']
  if n not in names:continue
  # Bone-local mechanical shape, uniform weapon natural-length factor.
  point=(np.linalg.inv(oldbind[bi])@(C@[*v['position'],1]))[:3]*scale;p=bind[names[n]]@np.r_[point,1];normal=unit(bind[names[n]][:3,:3]@oldbind[bi,:3,:3].T@C[:3,:3]@v['normal']);remap[vi]=len(vertices);q=copy.deepcopy(v);q.update(position=p[:3].tolist(),normal=normal.tolist(),weights=[[names[n],1.]]);vertices.append(q)
 tris.extend([[remap[i] for i in t] for t in old['triangles'] if all(i in remap for i in t)])
 frames=[];anims=[];rows=[];source=copy.deepcopy(old['animations'])
 if kind!='mace':source.append(dict(name='SHOULDERED',first_frame=hold,num_frames=1,fps=35.,loop=True,synthetic=True))
 if kind=='original':source.append(dict(name='FIRE',first_frame=hold,num_frames=97,fps=96.,loop=False,synthetic=True))
 for an in source:
  start=len(frames);N=an['num_frames'];label=an['name']
  for k in range(N):
   PHOTO=kind!='mace' and label in ['FIRE','ALTFIRE_OVERPRESSURE','PUMP']
   t=k/max(1,N-1);og=world(an['first_frame'] if an.get('synthetic') else an['first_frame']+k);B=newhold.copy();offsets=copy.deepcopy(readyoffset);ss=copy.deepcopy(sockets);stroke=0.;arms=copy.deepcopy(ready)
   if kind=='mace' and label.startswith('BAT_'):
    knots=[0,.3/1.23,.42/1.23,.46/1.23,.76/1.23,1];dirs=[unit(newhold[:3,:3]@forward),unit([.3,-.6,.85]),unit([-.3,.85,.15]),unit([-.6,.5,-.5]),unit([-.8,.1,-.6]),unit(newhold[:3,:3]@forward)];poses=[(newhold@[*ss['R'],1])[:3],[6,6,-7],[4,8,-4],[3,8,-6],[-3,4,-13],(newhold@[*ss['R'],1])[:3]]
    if label!='BAT_OVERHAND':
     sign=-1 if label.endswith('_L') else 1;dirs=[dirs[0],unit([sign,.2,.2]),unit([-.3*sign,.8,0]),unit([-sign,.4,-.1]),unit([-sign,.2,-.3]),dirs[-1]];poses[1]=[sign*5,4,-6];poses[4]=[-sign*5,5,-8]
    j=min(4,max(0,np.searchsorted(knots,t,side='right')-1));u=smooth((t-knots[j])/(knots[j+1]-knots[j]));direction=unit(dirs[j]*(1-u)+dirs[j+1]*u);grip=np.array(poses[j])*(1-u)+np.array(poses[j+1])*u;rot=Rotation.align_vectors([direction],[newhold[:3,:3]@forward])[0].as_matrix()@newhold[:3,:3];B=rigid(rot,grip-rot@ss['R']);gap=12.5-9*smooth(min(t/(.3/1.23),1))*(1-smooth((t-.3/1.23)/(.12/1.23)));ss['L']=ss['R']+forward*gap
   elif kind!='mace' and label in ['FIRE','ALTFIRE_OVERPRESSURE','PUMP','SHOULDERED']:
    sec=k/an['fps'];active=1-smooth((sec-.35)/.25);seat=np.array(fit['poses']['shouldered']['matrix']);B=interp(newhold,seat,active);offsets={s:np.array(fit['poses']['shouldered']['shoulder_offsets'][s])*active for s in ['L','R']};kick=(1-smooth(sec/.3)) if label not in ['PUMP','SHOULDERED'] else 0;rot=r('x',6*kick);pivot=S['R']+offsets['R'];B=rigid(rot,pivot+np.array([0,-2.5*kick,0])-rot@pivot)@B;stroke=4.5*(smooth((sec-.3)/.15)-smooth((sec-.55)/.25)) if label not in ['PUMP','SHOULDERED'] else 4.5*np.sin(np.pi*t)**2
   elif label in ['TUCK','HEAVY_LATCH','LIGHT_SWING','SCRAPE','SLAM','INSPECT']:
    rot=r('x',-10*np.sin(np.pi*t));pivot=(newhold@[*ss['R'],1])[:3];B=rigid(rot,pivot-rot@pivot)@B
   if kind=='mace' and label.startswith('BAT_'):
    # Project the trajectory into the physical two-arm reach intersection.
    for attempt in range(20):
     change=0.;M=B@np.linalg.inv(newhold)
     for side in ['L','R']:
      wr=M[:3,:3]@ready[side]['wrist'][:3,:3];target=(B@[*ss[side],1])[:3];delta=target-wr@(PALM+CENTRE)-S[side];d=np.linalg.norm(delta);wanted=np.clip(d,np.sqrt(U*U+F*F-2*U*F*np.cos(np.radians(30)))+.1,U+F-.2);B[:3,3]+=unit(delta)*(wanted-d);change=max(change,abs(wanted-d))
     if change<1e-6:break
   changing=label not in ['HOLD','GRIP','RELAXED']
   if label=='SHOULDERED':
    arms={s:{n:np.array(m) for n,m in pp.items()} for s,pp in fit['poses']['shouldered']['arms'].items()}
    for s in ['L','R']:
     di=fit['poses']['shouldered']['diagnostics'][s].copy();arms[s]['forearm'][:3,:3]=arms[s]['forearm'][:3,:3]@r('y',di['pronation']);di.update(grip_error=0.,root_margin=rootmargin(s,arms[s]));rows.append(dict(action=label,frame=k,side=s,**di))
   elif changing:
    M=B@np.linalg.inv(newhold)
    for s in ['L','R']:
     target=(B@[*ss[s],1])[:3]-(B[:3,:3]@forward*stroke if s=='L' else 0);WR=M[:3,:3]@ready[s]['wrist'][:3,:3]
     if kind!='mace' and label in ['FIRE','ALTFIRE_OVERPRESSURE','PUMP','SHOULDERED']:
      low=ready[s]['wrist'];high=np.array(fit['poses']['shouldered']['arms'][s]['wrist']);base=interp(low,high,active);bodybase=interp(newhold,np.array(fit['poses']['shouldered']['matrix']),active);WR=B[:3,:3]@bodybase[:3,:3].T@base[:3,:3]
     if s=='L' and label in ['SERVICE','RELOAD','GRAB','REPAIR']:
      delta=np.linalg.inv(oldhold[ids['L_wrist']])@og[ids['L_wrist']];target+=newhold[:3,:3]@delta[:3,3]*(HS/4)*np.sin(np.pi*t)
     arms[s],di=seek(s,target,WR,offsets[s],fit['poses']['ready']['parameters'][7 if s=='L' else 9]);rows.append(dict(action=label,frame=k,side=s,**di))
   else:
    for s in ['L','R']:
     target=(B@[*ss[s],1])[:3];arms[s]=copy.deepcopy(ready[s]);di=fit['poses']['ready']['diagnostics'][s].copy();arms[s]['forearm'][:3,:3]=arms[s]['forearm'][:3,:3]@r('y',di['pronation']);di.update(grip_error=0.,root_margin=rootmargin(s,arms[s]));rows.append(dict(action=label,frame=k,side=s,**di))
   gg=pose(B,arms,og,ss,stroke);ff=[trs(gg[i] if j['parent']<0 else np.linalg.inv(gg[j['parent']])@gg[i]) for i,j in enumerate(joints)]
   for i,j in enumerate(joints):
    if j['name'].startswith(('L_','R_')) and not j['name'].endswith('_shoulder'):ff[i][:3]=j['trs'][:3];ff[i][7:]=[1,1,1]
   frames.append(ff)
  anims.append(dict(an,first_frame=start))
 result=dict(vertices=vertices,triangles=tris,joints=joints,frames=frames,animations=anims,materials=[m['name'] for m in old['meshes']],material_paths={m['name']:m['material'] for m in old['meshes']})
 path=D/(kind+'-combined.json');stage=path.with_suffix('.stage');stage.write_text(json.dumps(result));stage.replace(path);(D/(kind+'-angles.json')).write_text(json.dumps(rows,indent=2));print(kind,len(frames),'grip max',max(x['grip_error'] for x in rows),'min root',min(x['root_margin'] for x in rows),flush=True)
