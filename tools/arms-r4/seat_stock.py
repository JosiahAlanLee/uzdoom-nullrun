"""Seat the unscaled gun's rear envelope at the fixed shoulder pocket.

Never move a hand or resize an arm to hide an incompatible weapon. Record the
remaining socket errors explicitly. The original side-handle gun has a rear
envelope rather than a conventional stock; that limitation remains visible.
"""
from pathlib import Path
import json, resource, sys
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'weapon-rigid'))
from iqm_tools import globals_, matrix
from rig_math import trs
from rig import SHOULDERS,U,F,PALM

out=Path(sys.argv[1]);fits=json.loads((out/'FIT.json').read_text());records=[]
for fit in fits:
    kind=fit['weapon']
    if kind=='mace':
        continue
    path=out/(kind+'-combined.json');a=json.loads(path.read_text())
    ids={j['name']:i for i,j in enumerate(a['joints'])}
    bind=globals_(a)
    hi=next(x['first_frame'] for x in a['animations'] if x['name']=='HOLD')
    hold=globals_(a,hi);driver=ids['AR4_WeaponMotion']
    B=hold[driver];forward=B[:3,:3]@np.array(fit['forward_body'])
    weapon_bones=set()
    for i,j in enumerate(a['joints']):
        n=i
        while n>=0 and n!=driver:
            n=a['joints'][n]['parent']
        if n==driver:
            weapon_bones.add(i)
    points=[]
    for v in a['vertices']:
        bi=max(v['weights'],key=lambda x:x[1])[0]
        if bi in weapon_bones:
            points.append((hold[bi]@np.linalg.inv(bind[bi])@[*v['position'],1])[:3])
    points=np.array(points);distance=points@forward
    rear=points[distance<=np.percentile(distance,2)].mean(0)
    pocket=SHOULDERS['R']+np.array([0.,1.,1.])
    delta=pocket-rear
    M=np.eye(4);M[:3,3]=delta
    # The driver is parented to the fixed torso. Its children keep their local
    # mechanical actions; service props are parented to the palm and untouched.
    parent=a['joints'][driver]['parent']
    a['joints'][driver]['trs']=trs(np.linalg.inv(bind[parent])@M@bind[driver])
    for v in a['vertices']:
        if max(v['weights'],key=lambda x:x[1])[0] in weapon_bones:
            v['position']=(np.array(v['position'])+delta).tolist()
    previous_shift=np.array(fit.get('stock_seating_translation_u',[0.,0.,0.]))
    for fi,ff in enumerate(a['frames']):
        rotation=globals_(a,fi)[driver,:3,:3]@B[:3,:3].T
        move=rotation@delta
        if not fit.get('stock_motion_corrected',False):move+=(rotation-np.eye(3))@previous_shift
        ff[driver][:3]=(np.array(ff[driver][:3])+move).tolist()
    fit['stock_motion_corrected']=True
    newhold=globals_(a,hi)
    errors={};reach={}
    for side,socket in [('L','Att_Foregrip'),('R','Att_Grip')]:
        p=newhold[ids[side+'_palm']]
        grasp=(p@[*fit['hand_centres'][side],1])[:3]
        errors[side]=float(np.linalg.norm(newhold[ids[socket],:3,3]-grasp))
        distance=float(np.linalg.norm(newhold[ids[socket],:3,3]-SHOULDERS[side]));extension=float(np.linalg.norm(PALM+np.array(fit['hand_centres'][side])));maximum=U+F+extension
        ready_wrist=np.sqrt(U*U+F*F-2*U*F*np.cos(np.radians(fit['inside_angles'][side])))
        reach[side]=dict(shoulder_to_socket_u=distance,maximum_grasp_reach_u=maximum,maximum_at_ready_elbow_u=float(ready_wrist+extension),beyond_maximum_reach=bool(distance>maximum))
    records.append(dict(weapon=kind,rear_before_u=rear.tolist(),pocket_u=pocket.tolist(),
                        translation_u=(np.array(fit.get('stock_seating_translation_u',[0,0,0]))+B[:3,3]+delta-np.array(fit['weapon_matrix'])[:3,3]).tolist(),applied_this_pass_u=delta.tolist(),socket_errors_u=errors,reach=reach,
                        hands_moved=False,weapon_scaled=False,
                        rear_is_conventional_stock=kind!='original'))
    fit['pre_stock_fit_errors_u']=fit['fit_errors_u']
    fit['fit_errors_u']=errors
    fit['weapon_matrix']=(M@B).tolist()
    fit['stock_seating_translation_u']=records[-1]['translation_u']
    stage=path.with_suffix('.stage');stage.write_text(json.dumps(a));stage.replace(path)
(out/'STOCK-FIT.json').write_text(json.dumps(records,indent=2))
(out/'FIT.json').write_text(json.dumps(fits,indent=2))
print(json.dumps(records,indent=2))
