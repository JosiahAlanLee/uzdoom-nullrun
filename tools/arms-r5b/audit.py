"""Independent packed IQM audit, including scale, contacts and common camera."""
from pathlib import Path
import sys,json,resource,hashlib
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from scipy.spatial.transform import Rotation
from rig import *
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'weapon-rigid'));from iqm_tools import load,globals_
O=Path(sys.argv[1]);D=O/'r5b';rows=[];allframes=[];fits={f['weapon']:f for f in json.loads((D/'FIT.json').read_text())}
for kind in ['mace','model74','ergonomic','original']:
 path=D/(kind+'-grip.iqm');a=load(path);ids={j['name']:i for i,j in enumerate(a['joints'])};bg=globals_(a);inv=np.linalg.inv(bg);hi=next(x['first_frame'] for x in a['animations'] if x['name']=='HOLD');hg=globals_(a,hi);root={};vertex=np.array([v['position']+[1] for v in a['vertices']]);dominant=np.array([max(v['weights'],key=lambda w:w[1])[0] for v in a['vertices']]);hands=[];mat={}
 for m in a['meshes']:
  mat[m['name']]=list(range(m['first_vertex'],m['first_vertex']+m['num_vertices']))
  if m['name']=='hands':hands=mat[m['name']]
 for s in ['L','R']:
  bi=ids[s+'_forearm'];p=vertex[dominant==bi]@inv[bi].T;p=p[:,:3];root[s]=p[p[:,1]<p[:,1].min()+.25]
 row=dict(min_root_offscreen_1080=1e9,held_contact_max=0.,weapon=kind,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),frames=len(a['frames']),actions={},ready={},joint_failures=[],shoulder_failures=[],min_root_1080=1e9,worst_segment_fraction=0.,max_contact_error=0.,camera=dict(fov=FOV,offset=OFFSET.tolist()),scale=fits[kind]['scale'])
 for an in a['animations']:
  data=[]
  for fi in range(an['first_frame'],an['first_frame']+an['num_frames']):
   g=globals_(a,fi)
   for s in ['L','R']:
    si,ei,wi,pi=[ids[s+'_'+n] for n in ['shoulder','forearm','wrist','palm']];sh=g[si,:3,3]-OFFSET;off=sh-S[s];up=g[ei,:3,3]-g[si,:3,3];fw=g[wi,:3,3]-g[ei,:3,3];inside=np.degrees(np.arccos(np.clip(-(up@fw)/(np.linalg.norm(up)*np.linalg.norm(fw)),-1,1)));sr=g[si,:3,:3];fr=g[ei,:3,:3];local=sr.T@fr[:,1];sideways=np.degrees(np.arcsin(np.clip(local[0],-1,1)));py,fx,dv=Rotation.from_matrix(fr.T@g[wi,:3,:3]).as_euler('YXZ',degrees=True);worst=0.
    for i,j in enumerate(a['joints']):
     if not j['name'].startswith(s+'_') or j['name'].endswith('shoulder') or j['parent']<0:continue
     rest=np.linalg.norm(bg[i,:3,3]-bg[j['parent'],:3,3]);now=np.linalg.norm(g[i,:3,3]-g[j['parent'],:3,3]);worst=max(worst,abs(now/rest-1) if rest>1e-6 else 0)
    points=root[s]@fr.T+g[ei,:3,3]-OFFSET;vis=points[(points+OFFSET)[:,1]>.05];margin=float((project(vis)[:,1]-1).min()*1080) if len(vis) else 1e6
    q=project(vis);bblo=q.min(0) if len(q) else np.array([1e6,1e6]);bbhi=q.max(0) if len(q) else np.array([-1e6,-1e6]);offscreen=max(-bbhi[0]*1920,(bblo[0]-1)*1920,-bbhi[1]*1080,(bblo[1]-1)*1080)
    row['min_root_offscreen_1080']=min(row['min_root_offscreen_1080'],float(offscreen))
    target=g[ids['Att_Foregrip' if s=='L' else 'Att_Grip'],:3,3];grasp=g[wi,:3,3]+g[wi,:3,:3]@(PALM+CENTRE);error=float(np.linalg.norm(target-grasp));rec=dict(weapon=kind,action=an['name'],frame=fi-an['first_frame'],side=s,upper_abduction=float(np.degrees(np.arctan2((1 if s=='R' else -1)*up[0],-up[2]))),inside=float(inside),elbow_flexion=float(180-inside),sideways=float(sideways),wrist_flex=float(fx),wrist_deviation=float(dv),upper_u=float(np.linalg.norm(up)),forearm_u=float(np.linalg.norm(fw)),shoulder_offset_u=off.tolist(),segment_fraction=float(worst),root_offscreen_1080=float(offscreen),root_offscreen_720=float(offscreen)*2/3,root_margin_1080=margin,root_margin_720=margin*2/3,contact_error_u=error)
    if not(29.98<=inside<=180.02 and abs(sideways)<20.02 and abs(fx)<70.02 and abs(dv)<25.02 and worst<.01):row['joint_failures'].append(rec)
    allowed=(np.linalg.norm(off)<.002 if kind=='mace' or an['name'] not in ['FIRE','ALTFIRE_OVERPRESSURE','PUMP','SHOULDERED'] else (-.002<=off[0]<=1.502 and -.002<=off[1]<=3.002 and abs(off[2])<.002) if s=='L' else (abs(off[0])<.002 and abs(off[1])<.002 and -.002<=off[2]<=1.002))
    if not allowed:row['shoulder_failures'].append(rec)
    row['min_root_1080']=min(row['min_root_1080'],margin);row['worst_segment_fraction']=max(row['worst_segment_fraction'],worst);row['max_contact_error']=max(row['max_contact_error'],error);
    if an['name'] not in ['SERVICE','RELOAD','GRAB','REPAIR']:row['held_contact_max']=max(row['held_contact_max'],error)
    data.append(rec);allframes.append(rec)
    if fi==hi:row['ready'][s]=rec
  row['actions'][an['name']]=dict(elbow_inside=[min(x['inside'] for x in data),max(x['inside'] for x in data)],wrist_flex_max=max(abs(x['wrist_flex']) for x in data),wrist_deviation_max=max(abs(x['wrist_deviation']) for x in data),root_margin_1080=min(x['root_margin_1080'] for x in data),contact_error_max=max(x['contact_error_u'] for x in data))
 # Skin every ready vertex with its actual quantized IQM weights.
 skin=hg@inv;posed=np.zeros((len(vertex),3))
 for bi in range(len(a['joints'])):
  ids_=np.array([i for i,v in enumerate(a['vertices']) if any(b==bi for b,w in v['weights'])],int)
  if len(ids_):
   weight=np.array([dict(a['vertices'][i]['weights'])[bi] for i in ids_]);posed[ids_]+=(vertex[ids_]@skin[bi].T)[:,:3]*weight[:,None]
 handpoints={}
 for s in ['L','R']:
  selected=[i for i in hands if a['joints'][dominant[i]]['name'].startswith(s+'_') and not a['joints'][dominant[i]]['name'].endswith('forearm')];p=posed[selected]-OFFSET;q=project(p);center=project(np.array([p.mean(0)]))[0];handpoints[s]=dict(center=center.tolist(),bbox=[q.min(0).tolist(),q.max(0).tolist()],visible_vertex_fraction=float(np.mean((q[:,0]>=0)&(q[:,0]<=1)&(q[:,1]>=0)&(q[:,1]<=1)&((p+OFFSET)[:,1]>.05))))
 row['screen_hands']=handpoints
 B=hg[ids['AR4_WeaponMotion']];rear=np.array(fits[kind]['rear']);forward=np.array(fits[kind]['forward']);receiver=(B@[*fits[kind].get('receiver_body',(rear+forward*9).tolist()),1])[:3]-OFFSET;xy=project(np.array([receiver]))[0];row['screen_receiver_roi']=xy.tolist()
 row['screen_target_pass']=bool(all(.03<p['center'][0]<.97 and .03<p['center'][1]<.97 and p['visible_vertex_fraction']>.9 for p in handpoints.values()) and (kind=='mace' or .58<=xy[0]<=.70 and .65<=xy[1]<=.78))
 row['skin_triangles']=sum(m['num_triangles'] for m in a['meshes'] if m['name']=='hands');row['blend_vertices']=sum(len(v['weights'])>1 for v in a['vertices'] if v['material']=='hands') if 'material' in a['vertices'][0] else sum(len(a['vertices'][i]['weights'])>1 for i in hands)
 rows.append(row);print(kind,'screen',row['screen_target_pass'],handpoints,'receiver',xy,'root',row['min_root_1080'],'joint failures',len(row['joint_failures']),'shoulder failures',len(row['shoulder_failures']),'contact',row['max_contact_error'],flush=True)
(D/'AUDIT.json').write_text(json.dumps(rows,indent=2));(D/'PER-FRAME.json').write_text(json.dumps(allframes,indent=2));assert not any(r['joint_failures'] or r['shoulder_failures'] for r in rows)
