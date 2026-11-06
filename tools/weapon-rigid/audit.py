"""Audit packed IQM joint lengths, weight zones, root cuts and shaft triangles."""
import sys,json,resource
from pathlib import Path
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from iqm_tools import load,globals_,matrix
O=Path(sys.argv[1]);rows=[]
for kind in ['mace','original','model74','ergonomic','armature','visitor','occluder']:
 a=load(O/(kind+'-grip.iqm'));bg=globals_(a);ids={j['name']:i for i,j in enumerate(a['joints'])};f=np.array(a['frames']);limbs={};bad=[]
 for i,j in enumerate(a['joints']):
  if j['parent']<0:continue
  if kind in ['mace','original','model74','ergonomic'] and not j['name'].startswith(('L_','R_','NR_Pelvis','NR_Torso')):continue
  rest=np.linalg.norm(j['trs'][:3]);length=np.linalg.norm(f[:,i,:3],axis=1);err=float(np.max(abs(length-rest))/max(rest,1e-3));scale=float(abs(f[:,i,7:]-1).max())
  limbs[j['name']]=dict(rest=float(rest),worst_fraction=err,scale_error=scale)
  if err>.01 or scale>.0001:bad.append(j['name'])
 weightbad=[];blends=0
 for vi,v in enumerate(a['vertices']):
  ws=sorted(v['weights'],key=lambda x:-x[1])
  if len(ws)<2:continue
  blends+=1;b0,b1=ws[0][0],ws[1][0];adj=a['joints'][b0]['parent']==b1 or a['joints'][b1]['parent']==b0;child=b0 if a['joints'][b0]['parent']==b1 else b1
  incident=[np.linalg.norm(bg[k,:3,3]-bg[child,:3,3]) for k,q in enumerate(a['joints']) if q['parent']==child];par=a['joints'][child]['parent']
  if par>=0:incident.append(np.linalg.norm(bg[child,:3,3]-bg[par,:3,3]))
  zone=max(.25,min(2.,min(incident or [8])*.12));near=np.linalg.norm(np.array(v['position'])-bg[child,:3,3])<=zone+.0001
  if len(ws)>2 or not adj or (not near and ws[0][1]<.95):weightbad.append(vi)
 roots={};body_frame_checks=0
 if kind in ['mace','original','model74','ergonomic']:
  C=np.eye(4)
  if kind!='mace':C[:3,:3]*=8;C[:3,3]=[0,35.2,-15.2]
  # Exhaustively establish the cut-ring transform for every packed frame.
  # The sole native overrides affect the weapon driver or anatomical children,
  # never this pelvis/torso/body ancestry. Identical ancestry also proves all
  # interpolated frames have the same cut projection.
  body_frame_checks=0
  for side in ['L','R']:
   bi=ids['NR_Body'+side];chain=[];current=bi
   while current>=0:chain.append(current);current=a['joints'][current]['parent']
   for fi in range(len(a['frames'])):
    gm=np.eye(4)
    for joint in reversed(chain):gm=gm@matrix(a['frames'][fi][joint])
    assert np.max(abs(gm-bg[bi]))<.0001,(kind,side,fi,'cut ancestry moved')
    body_frame_checks+=1
  for anim in a['animations']:
   margin={str(h):float('inf') for h in [1080,720]}
   # Torso and root-ring transforms have no animation channels. Include maximum feel envelope by analytic rigid world transform.
   for side in ['L','R']:
    bi=ids['NR_Body'+side];vv=[v for v in a['vertices'] if v['weights'][0][0]==bi];pp=np.array([v['position']+[1] for v in vv]);local=(pp@np.linalg.inv(bg[bi]).T)[:,:3];mask=local[:,2]<local[:,2].min()+.001;ring=pp[mask];world=(ring@C.T)[:,:3]
    # Native HUD90 uses Doom's4:3 FOV ratio, square pixels. Root translations/sway bounds: 6u sideways, 12u front, 12u up; 12deg pitch.
    from scipy.spatial.transform import Rotation
    worst=1e9
    for pitch in [-12,0,12]:
     q=world@Rotation.from_euler('x',pitch,degrees=True).as_matrix().T+np.array([0,12,12]);assert np.all(q[:,1]>0)
     for h in [1080,720]:
      vh=h*.75;screen=vh/2-q[:,2]/q[:,1]*(vh/2*1.3333333333333333);margin[str(h)]=min(margin[str(h)],float((screen-h).min()))
   roots[anim['name']]=margin
 rows.append(dict(kind=kind,frames=len(f),limbs=limbs,length_failures=bad,weight_failures=weightbad,retained_joint_blends=blends,root_margin_px=roots,per_frame_cut_ring_checks=body_frame_checks))
# Exact projection of every finger triangle against the infinite shaft cylinder (conservative at shaft ends).
a=load(O/'mace-grip.iqm');ids={j['name']:i for i,j in enumerate(a['joints'])};hold=next(x['first_frame'] for x in a['animations'] if x['name']=='HOLD');g=globals_(a,hold);bg=globals_(a);skin=g@np.linalg.inv(bg);pts=[]
for v in a['vertices']:pts.append(sum(((skin[bi]@[*v['position'],1])[:3]*w for bi,w in v['weights']),np.zeros(3)))
pts=np.array(pts);report=[]
for side in ['L','R']:
 c=g[ids['NR_GripCentre'+side],:3,3];axis=g[ids['NR_GripAxis'+side],:3,3]-g[ids['Att_Foregrip' if side=='L' else 'Att_Grip'],:3,3];axis/=np.linalg.norm(axis);x=np.cross(axis,[0,0,1]);x/=np.linalg.norm(x);y=np.cross(axis,x);p=(pts-c)@np.array([x,y]).T
 for digit in range(5):
  bones={ids[f'{side}_d{digit}_{k}'] for k in range(3)};dist=1e9
  for tri in a['triangles']:
   if not all(a['vertices'][i]['weights'][0][0] in bones for i in tri):continue
   q=p[tri];nxt=np.roll(q,-1,axis=0);cross=q[:,0]*nxt[:,1]-q[:,1]*nxt[:,0];inside=np.all(cross>=0) or np.all(cross<=0)
   if inside:dist=0;break
   for aa,bb in zip(q,np.roll(q,-1,axis=0)):
    dd=bb-aa;t=np.clip(-aa@dd/max(1e-20,dd@dd),0,1);dist=min(dist,float(np.linalg.norm(aa+t*dd)))
  report.append(dict(side=side,digit=digit,triangle_clearance_u=dist-1.5417939761164106))
result=dict(rigs=rows,mace_finger_triangle_clearance=report,root_envelope='HUD90 Doom4:3 FOV ratio; conservative75percent-height viewport including status bar; square pixels; maximum +/-12deg pitch, +12u upward and forward common rigid root movement',pass_lengths=all(not r['length_failures'] for r in rows),pass_weights=all(not r['weight_failures'] for r in rows),pass_roots=all(v>0 for r in rows for m in r['root_margin_px'].values() for v in m.values()),pass_mace_fingers=all(r['triangle_clearance_u']>=-.001 for r in report))
(O/'SKELETON-AUDIT.json').write_text(json.dumps(result,indent=2));print({k:v for k,v in result.items() if k.startswith('pass')});print(report)
assert all(v for k,v in result.items() if k.startswith('pass'))
