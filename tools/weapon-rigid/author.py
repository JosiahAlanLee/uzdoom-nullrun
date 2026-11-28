"""Fixed-length FK, joint-local grip fitting and one-bone rigid limb geometry."""
import os,sys,json,copy,resource
from pathlib import Path
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from scipy.spatial.transform import Rotation
from scipy.optimize import least_squares
from iqm_tools import globals_,matrix
from rig_math import *
from fit_fingers import fit
from ergonomic import build
O=Path(sys.argv[1]);B=O.parent/'mace-r3';profiles=json.loads((O.parent/'weapons-r2/GRIP-DERIVATION.json').read_text());U=18.;F=12.9599965858463;SUB=4
S={s:np.array([-14 if s=='L' else 14,15.,-30.]) for s in ['L','R']};allreports=[]
base_mace=json.loads((B/'mace-combined.json').read_text());mids={q['name']:i for i,q in enumerate(base_mace['joints'])};mh=next(x['first_frame'] for x in base_mace['animations'] if x['name']=='HOLD');mg=globals_(base_mace,mh)
for kind in (sys.argv[2:] or ['mace','original','model74','ergonomic']):
 rawkind='model74' if kind=='ergonomic' else kind;a=json.loads((B/(rawkind+'-combined.json')).read_text());profile=next(x for x in profiles if x['weapon']==rawkind);C=np.eye(4)
 if kind!='mace':C[:3,:3]*=8;C[:3,3]=[0,35.2,-15.2]
 ci=np.linalg.inv(C);old=copy.deepcopy(a);ids={j['name']:i for i,j in enumerate(a['joints'])};oldbg=np.array([normmat(x) for x in C@globals_(old)]);hold=next(x['first_frame'] for x in a['animations'] if x['name']=='HOLD');oldhold=np.array([normmat(x) for x in C@globals_(old,hold)]);wv=np.array([(C@[*v['position'],1])[:3] for v in a['vertices']]);ergo_meta=None
 if kind=='ergonomic':a,ergo_meta=build(O,a)
 # Per-hand immutable local bone translations; only rotations are animated.
 handlocal={}
 for i,j in enumerate(old['joints']):
  if j['name'].startswith(('L_','R_')) and j['name'].split('_')[1] not in ['shoulder','forearm']:
   handlocal[i]=np.linalg.inv(oldhold[j['parent']])@oldhold[i]
 # One canonical hand rig, including a small fixed knuckle seating correction.
 for bi,m in handlocal.items():
  name=old['joints'][bi]['name'];mi=mids[name];mp=base_mace['joints'][mi]['parent'];canonical=np.linalg.inv(mg[mp])@mg[mi];m[:3,3]=canonical[:3,3]
  if any(name.endswith('_d'+str(d)+'_0') for d in range(4)):m[:3,3]+=[0,-.04,.13]
 centres={s:np.array(profile['circle_centres_by_side'][s])*4 for s in ['L','R']};radii={'R':profile['grasp_radius_hud'],'L':profile['secondary_grip_radius_raw']*profile['raw_units_to_hud_units']}
 if kind=='ergonomic':
  centres={s:np.array([0,1.4199983893767918,-.5199985921277086])*4 for s in ['L','R']};radii={'R':ergo_meta['grip_radius_hud_u'],'L':ergo_meta['foregrip_radius_hud_u']}
  # Same GRIP rig; index alone uses the relaxed trigger-line pose.
  for i,m in handlocal.items():
   name=old['joints'][i]['name'];side=name[0]
   if '_d' in name and not name.startswith('R_d0_'):
    bi=mids[name];par=base_mace['joints'][bi]['parent'];saved=handlocal[i][:3,3].copy();handlocal[i]=np.linalg.inv(mg[par])@mg[bi];handlocal[i][:3,3]=saved
 corrections={};fingerreports=[]
 for side in ['L','R']:
  targethold=oldhold.copy()
  for i in handlocal:
   name=old['joints'][i]['name']
   if name.startswith(side+'_'):
    par=old['joints'][i]['parent'];local=np.linalg.inv(oldhold[par])@oldhold[i]
    if kind=='ergonomic' and '_d' in name and not name.startswith('R_d0_'):local[:3,:3]=handlocal[i][:3,:3]
    local[:3,3]=handlocal[i][:3,3];targethold[i]=targethold[par]@local
  cache=O/('finger-cache-'+kind+'.json')
  if cache.exists() and all(x.get('fit_version')==3 for x in json.loads(cache.read_text())):
   rr=[x for x in json.loads(cache.read_text()) if x['side']==side];corr={}
   for row in rr:
    for k in range(3):corr[ids[f'{side}_d{row["digit"]}_{k}']]=Rotation.from_euler('xz',[row['delta_degrees'][k],row['delta_degrees'][3] if k==0 else 0],degrees=True).as_matrix()
  else:corr,rr=fit(old,oldbg,targethold,side,centres[side],radii[side],wv,keep_index=kind!='mace')
  corrections.update(corr);fingerreports+=rr
 # Root motion belongs to the weapon driver; pelvis/torso remain a proper anchored chain.
 joints=copy.deepcopy(a['joints']);driver=len(joints);joints.append(dict(name='NR_WeaponMotion',parent=0,trs=[0,0,0,0,0,0,1,1,1,1]));pelvis=len(joints);joints.append(dict(name='NR_Pelvis',parent=0,trs=[]));torso=len(joints);joints.append(dict(name='NR_Torso',parent=pelvis,trs=[]))
 for i,j in enumerate(joints[:driver]):
  if j['parent']==0 and not j['name'].startswith(('L_','R_','NR_')):j['parent']=driver
 for side in ['L','R']:
  joints[ids[side+'_shoulder']]['parent']=torso;joints[ids[side+'_forearm']]['parent']=ids[side+'_shoulder'];joints[ids[side+'_wrist']]['parent']=ids[side+'_forearm']
  joints[ids['NR_Sleeve'+side]]['parent']=ids[side+'_shoulder'];joints[ids['NR_SleeveElbow'+side]]['parent']=ids[side+'_forearm']
 bodybones={}
 for side in ['L','R']:
  bodybones[side]=len(joints);joints.append(dict(name='NR_Body'+side,parent=torso,trs=[]))
 for label in ['Service_shell','Repair_tin']:
  if label in ids:joints[ids[label]]['parent']=ids['L_palm']
 # Mechanical socket helpers follow the actual pump; they are not anatomical limb offsets.
 if kind!='mace' and 'Foregrip_Pump' in ids:joints[ids['Att_Foregrip']]['parent']=ids['Foregrip_Pump']
 if kind=='ergonomic':
  for label in ['Att_Muzzle','Att_Sight']:
   ids[label]=len(joints);joints.append(dict(name=label,parent=ids['Transit_body'],trs=[]))
 tags={}
 for side in ['L','R']:
  tags[side]={}
  for typ,parent in [('Centre',ids[side+'_palm']),('Axis',ids['Att_Foregrip' if side=='L' else 'Att_Grip']),('Free',0)]:
   tags[side][typ]=len(joints);joints.append(dict(name='NR_Grip'+typ+side,parent=parent,trs=[]))
 wall_tuck=len(joints);joints.append(dict(name='NR_WallTuck',parent=0,trs=[]));joints[driver]['parent']=wall_tuck
 root=oldbg[0].copy();old_anchor=oldhold[ids.get('Transit_body',ids.get('Haft_Body',0))];newframes=[];animations=[];max_shift=0.;pole_last={};fit_rows=[];solve_cache={}
 def sample(fi,fj,t):
  f=np.array(old['frames'][fi]);b=np.array(old['frames'][fj]);q=f[:,3:7].copy();qq=b[:,3:7].copy();dot=(q*qq).sum(1);qq[dot<0]*=-1;dot=np.abs(dot).clip(-1,1);th=np.arccos(dot);st=np.sin(th);weight=np.where(st>1e-6,np.sin((1-t)*th)/np.maximum(st,1e-12),1-t);wb=np.where(st>1e-6,np.sin(t*th)/np.maximum(st,1e-12),t);qt=q*weight[:,None]+qq*wb[:,None];qt/=np.maximum(np.linalg.norm(qt,axis=1)[:,None],1e-12);ff=f*(1-t)+b*t;ff[:,3:7]=qt
  g=[]
  for i,j in enumerate(old['joints']):m=matrix(ff[i]);g.append(m if j['parent']<0 else g[j['parent']]@m)
  return np.array([normmat(x) for x in C@np.array(g)])
 def desired(g,label):
  g=g.copy();hands={s:g[ids[s+'_palm']].copy() for s in ['L','R']}
  if kind=='ergonomic':
   T=np.array(a['ergo_T']);motion=g[ids['Transit_body']]@np.linalg.inv(old_anchor);body=motion@T
   for name,rawp in a['ergo_sockets'].items():
    socket=(body@[*rawp,1])[:3]
    if name=='Att_Foregrip':socket=(g[ids['Foregrip_Pump']]@np.linalg.inv(oldhold[ids['Foregrip_Pump']])@T@[*rawp,1])[:3]
    if name in ['Att_Grip','Att_Foregrip']:
     side='R' if name=='Att_Grip' else 'L';ax=np.array(a['ergo_grip_axis' if side=='R' else 'ergo_foregrip_axis']);x=unit(body[:3,:3]@ax)*(1 if side=='L' else -1);y=unit(body[:3,:3]@np.array([1.,0,0]));xx=unit(x);yy=unit(y-xx*np.dot(xx,y));R=np.column_stack([xx,yy,np.cross(xx,yy)]);hands[side]=rigid(R,socket-R@centres[side])
   # Props keep original service trajectory; free-hand work remains a functional pose.
   if label in ['GRAB','REPAIR','SERVICE']:
    hands['L']=g[ids['L_palm']].copy()
  hand0={s:h.copy() for s,h in hands.items()};saddles={s:(h@[*centres[s],1])[:3] for s,h in hands.items()}
  def rolled(x):
   hs={}
   for ii,side in enumerate(['L','R']):
    R=hand0[side][:3,:3]@Rotation.from_rotvec([x[3+ii],0,0]).as_matrix();hs[side]=rigid(R,saddles[side]-R@centres[side])
   wr={s:(hs[s][:3,:3]@np.linalg.inv(handlocal[ids[s+'_palm']][:3,:3])) for s in ['L','R']};ww={s:hs[s][:3,3]-wr[s]@handlocal[ids[s+'_palm']][:3,3] for s in ['L','R']};return hs,wr,ww
  def residual(x):
   hs,wr,ww=rolled(x);out=list(x[:3]*.025)+list(x[3:]*.08)
   for side in ['L','R']:
    if side=='L' and label in ['GRAB','REPAIR','SERVICE']:continue
    angle,d=min_flex(S[side],ww[side]+x[:3],hs[side][:3,1],U,F);out.extend([max(0,d-(U+F-.08))*100,max(0,(U-F+.08)-d)*100,max(0,angle-51)*5])
   return out
  limits=[np.radians(85 if kind=='mace' else 40),np.radians(85 if kind=='mace' else .0001)]
  if label in ['GRAB','REPAIR','SERVICE']:limits=[.000001,.000001]
  zero=np.zeros(5);rr=np.array(residual(zero))[5:]
  sol=zero if max(rr)<.00001 else least_squares(residual,solve_cache.get(label,zero),bounds=([-200]*3+[-x for x in limits],[200]*3+limits),max_nfev=160,ftol=1e-8).x
  solve_cache[label]=sol.copy();hs,wr,ww=rolled(sol);shift=sol[:3].copy()
  # Project any residual numerical reach error without scaling a segment.
  for _ in range(64):
   worst=0.
   for side in ['L','R']:
    if side=='L' and label in ['GRAB','REPAIR','SERVICE']:continue
    v=ww[side]+shift-S[side];d=np.linalg.norm(v);delta=np.clip(d,abs(U-F)+.01,U+F-.01)-d;shift+=unit(v)*delta;worst=max(worst,abs(delta))
   if worst<1e-7:break
  return hs,wr,ww,shift

 def pose(g,label):
  nonlocal_dummy=0
  hands,wr,ww,shift=desired(g,label);gg=list(g.copy());gg[0]=root.copy();gg.extend([g[0].copy(),rigid(np.eye(3),[0,15,-90]),rigid(np.eye(3),[0,15,-30])]);gg[driver][:3,3]+=shift
  for i in range(1,driver):
   if not old['joints'][i]['name'].startswith(('L_','R_','NR_')):gg[i][:3,3]+=shift
  if kind=='ergonomic':
   T=np.array(a['ergo_T']);motion=g[ids['Transit_body']]@np.linalg.inv(old_anchor);body=motion@T
   for name,rawp in a['ergo_sockets'].items():
    p=(body@[*rawp,1])[:3]+shift
    if name=='Att_Foregrip':p=(g[ids['Foregrip_Pump']]@np.linalg.inv(oldhold[ids['Foregrip_Pump']])@T@[*rawp,1])[:3]+shift
    if name in ['Att_Grip','Att_Foregrip']:gg[ids[name]]=rigid(g[ids['Foregrip_Pump' if name=='Att_Foregrip' else 'Transit_body'],:3,:3],p)
   # New helpers are appended after body proxies below.
  elif kind!='mace' and 'Foregrip_Pump' in ids:
   gg[ids['Att_Foregrip']]=g[ids['Foregrip_Pump']]@np.linalg.inv(oldhold[ids['Foregrip_Pump']])@oldhold[ids['Att_Foregrip']];gg[ids['Att_Foregrip']][:3,3]+=shift
  for side in ['L','R']:
   ei=ids[side+'_forearm'];wi=ids[side+'_wrist'];pi=ids[side+'_palm'];h=hands[side];w=ww[side]+shift
   free=side=='L' and label in ['GRAB','REPAIR','SERVICE']
   if free:
    v=w-S[side];w=S[side]+unit(v)*np.clip(np.linalg.norm(v),abs(U-F)+.08,U+F-.08)
   e,ur,fr,angle,d=arm(S[side],w,h[:3,1],h[:3,0],g[ei,:3,3],U,F)
   if free and angle>55:
    axis=np.cross(h[:3,1],fr[:,1])
    if np.linalg.norm(axis)<1e-7:axis=h[:3,0]
    h[:3,:3]=Rotation.from_rotvec(unit(axis)*np.radians(angle-55)) .as_matrix()@h[:3,:3]
    wr[side]=h[:3,:3]@np.linalg.inv(handlocal[pi][:3,:3]);e,ur,fr,angle,d=arm(S[side],w,h[:3,1],h[:3,0],g[ei,:3,3],U,F)
   if d>U+F+.001 or d<abs(U-F)-.001:raise ValueError((kind,label,'unreachable',d,shift))
   gg[ids[side+'_shoulder']]=rigid(ur,S[side]);gg[ei]=rigid(fr,e);gg[wi]=rigid(wr[side],w)
   for bi in handlocal:
    name=old['joints'][bi]['name']
    if not name.startswith(side+'_') or name==side+'_wrist':continue
    par=old['joints'][bi]['parent'];local=np.linalg.inv(g[par])@g[bi];R=local[:3,:3]
    if kind=='ergonomic' and '_d' in name and label not in ['GRAB','REPAIR','SERVICE']:R=handlocal[bi][:3,:3]
    if bi in corrections and (kind=='mace' or label not in ['GRAB','REPAIR','SERVICE']):R=R@corrections[bi]
    gg[bi]=gg[par]@rigid(R,handlocal[bi][:3,3])
   gg[ids['NR_Sleeve'+side]]=gg[ids[side+'_shoulder']].copy();gg[ids['NR_SleeveElbow'+side]]=gg[ei].copy()
  # Props are rigidly carried by the new left hand, preserving their local source trajectory.
  for name in ['Service_shell','Repair_tin']:
   if name in ids:
    i=ids[name];palm=ids['L_palm'];gg[i]=gg[palm]@np.linalg.inv(g[palm])@g[i]
  for side in ['L','R']:gg.append(rigid(np.eye(3),S[side]))
  if kind=='ergonomic':
   body=g[ids['Transit_body']]@np.linalg.inv(old_anchor)@np.array(a['ergo_T'])
   for label2 in ['Att_Muzzle','Att_Sight']:gg.append(rigid(np.eye(3),(body@[*a['ergo_sockets'][label2],1])[:3]+shift))
  for side in ['L','R']:
   socket=ids['Att_Foregrip' if side=='L' else 'Att_Grip'];pa=ids[side+'_palm'];rr=gg[socket][:3,:3]
   if kind=='ergonomic':
    ax=np.array(a['ergo_foregrip_axis' if side=='L' else 'ergo_grip_axis'])*(1 if side=='L' else -1);desired_axis=unit(np.array(a['ergo_T'])[:3,:3]@ax);reference=oldhold[ids['Foregrip_Pump' if side=='L' else 'Transit_body'],:3,:3]
   else:desired_axis=oldhold[pa,:3,0];reference=oldhold[socket,:3,:3]
   axis=rr@reference.T@desired_axis
   gg.append(gg[pa]@rigid(np.eye(3),centres[side]));gg.append(rigid(rr,gg[socket][:3,3]+axis));free=rigid(np.eye(3),root[:3,3]);free[:3,:3]*=1 if side=='L' and label in ['GRAB','REPAIR','SERVICE'] else 0;gg.append(free)
  gg.append(rigid(np.eye(3),root[:3,3]))
  return np.array(gg),float(np.linalg.norm(shift))
 # Bind uses the corrected held pose. All meshes retain their bone-local shape.
 bind,sh=pose(oldhold,'HOLD')
 for side in ['L','R']:bind[tags[side]['Free']][:3,:3]=np.eye(3)
 bind_shift=desired(oldhold,'HOLD')[3];max_shift=sh
 for anim in old['animations']:
  first=len(newframes);n=anim['num_frames'];clip_shifts=[]
  for k in range((n-1)*SUB+1):
   x=k/SUB;fi=anim['first_frame']+int(x);fj=min(fi+1,anim['first_frame']+n-1);g=sample(fi,fj,x-int(x));gg,sh=pose(g,anim['name']);max_shift=max(max_shift,sh);clip_shifts.append(sh);newframes.append(gg)
  fit_rows.append(dict(action=anim['name'],maximum_reach_correction_u=max(clip_shifts)));animations.append(dict(name=anim['name'],first_frame=first,num_frames=len(newframes)-first,fps=anim['fps']*SUB,loop=anim['loop']))
 # Explicit ergonomic inspect: rigid weapon/hand roll, same constrained skeleton.
 if kind=='ergonomic':
  first=len(newframes)
  for k in range(113):
   t=k/112;angle=-22*np.sin(np.pi*t);M=rigid(Rotation.from_euler('y',angle,degrees=True).as_matrix(),[0,0,0]);g=oldhold.copy();anchor=oldhold[ids['Transit_body'],:3,3]
   for i in range(len(g)):g[i]=rigid(M[:3,:3]@g[i,:3,:3],anchor+M[:3,:3]@(g[i,:3,3]-anchor))
   gg,sh=pose(g,'INSPECT');newframes.append(gg)
  animations.append(dict(name='INSPECT',first_frame=first,num_frames=113,fps=140,loop=False))
 # Remove r3's stretchy two-end sleeves. Existing anatomical parts remain rigid single-bone meshes.
 keep=[i for i,v in enumerate(old['vertices']) if not old['joints'][v['weights'][0][0]]['name'].startswith('NR_Sleeve') and (kind!='ergonomic' or v['material']!='weapon')];remap={v:i for i,v in enumerate(keep)};verts=[]
 for vi in keep:
  v=copy.deepcopy(old['vertices'][vi]);bi=v['weights'][0][0]
  if bi==0 and v['material']!='hands':bi=driver
  oldbi=v['weights'][0][0];m=bind[bi]@np.linalg.inv(oldbg[oldbi]);v['position']=(m@[*wv[vi],1])[:3].tolist();v['normal']=unit(m[:3,:3]@v['normal']).tolist();v['weights']=[[bi,1.]];verts.append(v)
 tri=[[remap[x] for x in t] for t in old['triangles'] if all(x in remap for x in t)]
 if kind=='ergonomic':
  T=np.array(a['ergo_T']);rawverts=a['ergo_raw_vertices'];base=len(verts);rootbi=ids['Transit_body'];pump=ids['Foregrip_Pump']
  for v in rawverts:
   q=copy.deepcopy(v);p=np.array(q['position']);q['position']=((T@[*p,1])[:3]+bind_shift).tolist();q['normal']=unit(T[:3,:3]@q['normal']).tolist();q['weights']=[[pump if q['pump'] else rootbi,1.]];verts.append(q)
  tri.extend([[base+i for i in t] for t in a['ergo_raw_triangles']])
 # UVs stay inside an existing forearm chart.
 uvs=[np.array([old['vertices'][i]['uv'] for i in t]) for t in old['triangles'] if all(old['vertices'][i]['weights'][0][0]==ids['L_forearm'] for i in t)];uvtri=max(uvs,key=lambda t:abs(np.linalg.det(np.array([t[1]-t[0],t[2]-t[0]]))));uv0=uvtri.mean(0)
 roots={}
 def geom(bi,pts,norms,faces,axis='y'):
  st=len(verts)
  vv=np.array(pts);ai=1 if axis=='y' else 2;lo,hi=vv[:,ai].min(),vv[:,ai].max()
  for pp,n in zip(pts,norms):
   uu=np.arctan2(n[2] if axis=='y' else n[1],n[0])/(2*np.pi);v=(pp[ai]-lo)/max(1e-6,hi-lo)-.5;uv=uv0+.1*uu*(uvtri[1]-uvtri[0])+.1*v*(uvtri[2]-uvtri[0]);verts.append(dict(position=(bind[bi]@[*pp,1])[:3].tolist(),normal=unit(bind[bi,:3,:3]@n).tolist(),uv=uv.tolist(),weights=[[bi,1.]],material='hands'))
  tri.extend([[st+i for i in t] for t in faces]);return st
 def tube(bi,lo,hi,r):
  pts=[];nn=[];tt=[]
  for yy in [lo,hi]:
   for k in range(16):x,z=np.cos(k*np.pi/8),np.sin(k*np.pi/8);pts.append([r*x,yy,r*z]);nn.append([x,0,z])
  for k in range(16):n=(k+1)%16;tt.extend([[k,16+k,16+n],[k,16+n,n]])
  return geom(bi,pts,nn,tt)
 def ball(bi,r):
  pts=[];nn=[];tt=[]
  for j in range(9):
   th=np.pi*j/8
   for k in range(16):p=np.array([np.sin(th)*np.cos(k*np.pi/8),np.cos(th),np.sin(th)*np.sin(k*np.pi/8)]);pts.append((p*r).tolist());nn.append(p)
  for j in range(8):
   for k in range(16):n=(k+1)%16;i=j*16+k;tt.extend([[i,(j+1)*16+k,(j+1)*16+n],[i,(j+1)*16+n,j*16+n]])
  geom(bi,pts,nn,tt)
 for side in ['L','R']:
  tube(ids['NR_Sleeve'+side],0,U,2.55);ball(ids['NR_SleeveElbow'+side],2.6);ball(ids[side+'_wrist'],1.25)
  # A rigid torso sleeve covers the shoulder socket; its sole cut is far below view.
  bi=bodybones[side];pts=[];nn=[];tt=[]
  for z in [-60,0]:
   for k in range(16):x,y=np.cos(k*np.pi/8),np.sin(k*np.pi/8);pts.append([3.2*x,3.2*y,z]);nn.append([x,y,0])
  for k in range(16):n=(k+1)%16;tt.extend([[k,n,16+n],[k,16+n,16+k]])
  st=geom(bi,pts,nn,tt,axis='z');roots[side]=list(range(st,st+16))
 # Topological order after adding the anchored torso.
 order=[];remaining=set(range(len(joints)))
 while remaining:
  ready=sorted(i for i in remaining if joints[i]['parent']<0 or joints[i]['parent'] in order)
  if not ready:raise ValueError('skeleton cycle')
  order+=ready;remaining-=set(ready)
 ix={old:new for new,old in enumerate(order)}
 def localize(g):
  gm=np.array([normmat(ci@m) for m in g]);return [trs(gm[i] if joints[i]['parent']<0 else np.linalg.inv(gm[joints[i]['parent']])@gm[i]) for i in order]
 outj=[dict(name=joints[i]['name'],parent=ix[joints[i]['parent']] if joints[i]['parent']>=0 else -1,trs=localize(bind)[oi]) for oi,i in enumerate(order)]
 frames=[localize(g) for g in newframes]
 # Child anatomical translations are fixed to rest exactly; never interpolated as moving endpoints.
 for f in frames:
  for i,j in enumerate(outj):
   if j['name'].startswith(('L_','R_','Old_L_forearm','Legacy_L_forearm','NR_Pelvis','NR_Torso','NR_Body','NR_Sleeve')):f[i][:3]=j['trs'][:3].copy();f[i][7:]=[1.,1.,1.]
 for v in verts:
  v['position']=(ci@[*v['position'],1])[:3].tolist();v['weights']=[[ix[b],w] for b,w in v['weights']]
 out=dict(vertices=verts,triangles=tri,joints=outj,frames=frames,animations=animations,materials=['hands','steel','brass','rubber','props'] if kind=='ergonomic' else ['hands','weapon','props'])
 (O/(kind+'-combined.json')).write_text(json.dumps(out));meta=dict(weapon=kind,upper_length_u=U,forearm_length_u=F,roots=roots,max_weapon_reach_adjust_u=max_shift,finger_fits=fingerreports,ergo=ergo_meta,shared_knuckle_rest_offset=[0,-.04,.13],wall_tuck_bone='NR_WallTuck',root_bind_matrix=root.tolist(),subframes_per_original_key=SUB,frames=len(frames),clip_reach_corrections=fit_rows,bind_shift=bind_shift.tolist(),hand_centres={s:v.tolist() for s,v in centres.items()},radii=radii,held_sockets={n:bind[ids[n],:3,3].tolist() for n in ['Att_Grip','Att_Foregrip']+(['Att_Muzzle','Att_Sight'] if kind=='ergonomic' else [])})
 (O/('finger-cache-'+kind+'.json')).write_text(json.dumps(fingerreports));allreports.append(meta);print(kind,len(verts),len(frames),'reach correction',max_shift,flush=True)
previous=json.loads((O/'RIG-FIT.json').read_text()) if (O/'RIG-FIT.json').exists() else []
merged={r['weapon']:r for r in previous};merged.update({r['weapon']:r for r in allreports});(O/'RIG-FIT.json').write_text(json.dumps(list(merged.values()),indent=2))
