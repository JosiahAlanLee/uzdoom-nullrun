"""Independently measure packed IQMs, not authoring solver diagnostics."""
from pathlib import Path
import sys,json,resource,math,hashlib
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from scipy.spatial.transform import Rotation
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'weapon-rigid'));from iqm_tools import load,globals_
O=Path(sys.argv[1]);rows=[];frame_rows=[]
for kind in ['mace','model74','ergonomic','original']:
 p=O/(kind+'-grip.iqm');a=load(p);ids={j['name']:i for i,j in enumerate(a['joints'])};bind=globals_(a);hold=next(x['first_frame'] for x in a['animations'] if x['name']=='HOLD');ready=globals_(a,hold);roots={}
 for side in ['L','R']:
  bi=ids[side+'_forearm'];points=np.array([(np.linalg.inv(bind[bi])@[*v['position'],1])[:3] for v in a['vertices'] if max(v['weights'],key=lambda w:w[1])[0]==bi]);roots[side]=points[points[:,1]<points[:,1].min()+.4]
 row=dict(weapon=kind,sha256=hashlib.sha256(p.read_bytes()).hexdigest(),driver_old_ik_present='NR_WeaponMotion' in ids,added_arm_geometry_bones_present=[n for n in ids if n.startswith(('NR_Sleeve','NR_Body'))],ready={},actions={},worst_shoulder_displacement=0,worst_segment_fraction=0,root_margin_1080=1e10,root_margin_720=1e10)
 for anim in a['animations']:
  vals=[]
  for fi in range(anim['first_frame'],anim['first_frame']+anim['num_frames']):
   g=globals_(a,fi)
   for side in ['L','R']:
    si,ei,wi,pi=[ids[side+n] for n in ['_shoulder','_forearm','_wrist','_palm']];up=g[ei,:3,3]-g[si,:3,3];fw=g[wi,:3,3]-g[ei,:3,3];inside=np.degrees(np.arccos(np.clip(-(up@fw)/(np.linalg.norm(up)*np.linalg.norm(fw)),-1,1)));rel=np.linalg.inv(g[si])@g[ei];direction=rel[:3,:3]@[0,1,0];sideways=np.degrees(np.arcsin(np.clip(direction[0],-1,1)));wr=np.linalg.inv(g[ei,:3,:3])@g[wi,:3,:3];pronation,flex,deviation=Rotation.from_matrix(wr).as_euler('YXZ',degrees=True)
    row['worst_shoulder_displacement']=max(row['worst_shoulder_displacement'],float(np.linalg.norm(g[si,:3,3]-ready[si,:3,3])));length_errors=[]
    for bi,j in enumerate(a['joints']):
     if not j['name'].startswith(side+'_') or j['parent']<0:continue
     rest=np.linalg.norm(bind[bi,:3,3]-bind[j['parent'],:3,3]);dist=np.linalg.norm(g[bi,:3,3]-g[j['parent'],:3,3]);length_errors.append(abs(dist/rest-1) if rest>1e-6 else 0)
    fraction=max(length_errors);row['worst_segment_fraction']=max(row['worst_segment_fraction'],fraction);margin=1e10
    for pitch in ([0] if kind=='mace' else [-60,0,10]):
     M=Rotation.from_euler('x',pitch,degrees=True).as_matrix();origin=np.array([0,-2,-8]);points=roots[side]@g[ei,:3,:3].T+g[ei,:3,3];points=(points-origin)@M.T+origin;points=points[points[:,1]>.05]
     if len(points):margin=min(margin,float((-540-960*points[:,2]/points[:,1]).min()))
    row['root_margin_1080']=min(row['root_margin_1080'],margin);row['root_margin_720']=row['root_margin_1080']*2/3
    rec=dict(weapon=kind,action=anim['name'],frame=fi-anim['first_frame'],side=side,inside_elbow=float(inside),elbow_flexion=180-float(inside),elbow_sideways=float(sideways),wrist_flexion=float(flex),wrist_deviation=float(deviation),wrist_axial=float(pronation),hand_distance=float(np.linalg.norm(g[pi,:3,3]-g[si,:3,3])),upper_length=float(np.linalg.norm(up)),forearm_length=float(np.linalg.norm(fw)),segment_fraction=float(fraction),root_margin_1080=float(margin));vals.append(rec);frame_rows.append(rec)
    if fi==hold:row['ready'][side]=rec
  row['actions'][anim['name']]=dict(elbow_inside_range=[min(v['inside_elbow'] for v in vals),max(v['inside_elbow'] for v in vals)],worst_flexion=max(abs(v['wrist_flexion']) for v in vals),worst_deviation=max(abs(v['wrist_deviation']) for v in vals),worst_sideways=max(abs(v['elbow_sideways']) for v in vals),min_root_margin_1080=min(v['root_margin_1080'] for v in vals))
 row['joint_limit_failures']=[r for r in frame_rows if r['weapon']==kind and (r['elbow_flexion']<-.02 or r['elbow_flexion']>150.02 or abs(r['elbow_sideways'])>20.02 or abs(r['wrist_flexion'])>70.02 or abs(r['wrist_deviation'])>25.02 or r['segment_fraction']>.01)];rows.append(row);print(kind,'joint failures',len(row['joint_limit_failures']),'root',row['root_margin_1080'],flush=True)
(O/'RIG-AUDIT.json').write_text(json.dumps(rows,indent=2));(O/'PER-FRAME-ANGLES.json').write_text(json.dumps(frame_rows,indent=2));assert not any(r['joint_limit_failures'] for r in rows);assert all(r['root_margin_1080']>0 and r['worst_shoulder_displacement']<.001 for r in rows)
