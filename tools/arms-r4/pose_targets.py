"""Measure reference poses and recoil/pump motion from the packed assets."""
from pathlib import Path
import json, resource, sys
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
import numpy as np
from scipy.spatial.transform import Rotation
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'weapon-rigid'))
from iqm_tools import load, globals_
from rig import SHOULDERS

out=Path(sys.argv[1]);rows=[]
angles=json.loads((out/'PER-FRAME-ANGLES.json').read_text())
for fit in json.loads((out/'FIT.json').read_text()):
    kind=fit['weapon'];a=load(out/(kind+'-grip.iqm'))
    ids={j['name']:i for i,j in enumerate(a['joints'])}
    animations={x['name']:x for x in a['animations']}
    hold=globals_(a,animations['HOLD']['first_frame']);driver=ids['AR4_WeaponMotion']
    B=hold[driver];row=dict(weapon=kind)
    row['ready']={s:next(x for x in angles if x['weapon']==kind and x['action']=='HOLD' and x['frame']==0 and x['side']==s) for s in ['L','R']}
    if kind=='mace':
        anim=animations['BAT_OVERHAND'];index=round((anim['num_frames']-1)*.3/1.23)
        row['batter_load']={s:next(x for x in angles if x['weapon']==kind and x['action']=='BAT_OVERHAND' and x['frame']==index and x['side']==s) for s in ['L','R']}
        row['state_phase_seconds']=[11/35,4/35,2/35,10/35,16/35]
        row['state_contact_tic']=15
    else:
        anim=animations['FIRE'];motion=[];forward=np.array(fit['forward_body'])
        for k in range(anim['num_frames']):
            g=globals_(a,anim['first_frame']+k);F=g[driver];R=F[:3,:3]@B[:3,:3].T
            impulse=F[:3,3]-(SHOULDERS['R']+R@(B[:3,3]-SHOULDERS['R']))
            stroke=None
            if 'Foregrip_Pump' in ids:
                p=(np.linalg.inv(F)@g[ids['Foregrip_Pump']])[:3,3]
                ph=(np.linalg.inv(B)@hold[ids['Foregrip_Pump']])[:3,3]
                stroke=float(-(p-ph)@forward)
            motion.append(dict(frame=k,seconds=k/anim['fps'],impulse_u=impulse.tolist(),
                               muzzle_rotation_deg=float(np.linalg.norm(Rotation.from_matrix(R).as_rotvec())*180/np.pi),
                               stroke_u=stroke))
        row['firing_peak']=motion[0]
        row['recoil_return_seconds']=next(x['seconds'] for x in motion if np.linalg.norm(x['impulse_u'])<.002 and x['muzzle_rotation_deg']<.002)
        if motion[0]['stroke_u'] is not None:
            peak=max(motion,key=lambda x:x['stroke_u'])
            row['pump_peak']=peak
            row['support_elbow_at_pump_peak']=next(x['inside_elbow'] for x in angles if x['weapon']==kind and x['action']=='FIRE' and x['frame']==peak['frame'] and x['side']=='L')
        row['ready_muzzle_down_deg']=float(-np.degrees(np.arcsin((B[:3,:3]@forward)[2])))
    rows.append(row)
(out/'POSE-TARGETS.json').write_text(json.dumps(rows,indent=2))
lines=['# Pose reference comparison','',
       'Inside elbow angle: 180° straight. Wrist values: flexion / deviation. All units are degrees.',
       'Targets are the requester’s POSE-REFERENCE.md; this table reports misses as well as matches.','',
       '| Weapon | Ready L/R elbow | Ready wrist L; R | Muzzle down |',
       '|---|---|---|---|']
for row in rows:
    l,r=row['ready']['L'],row['ready']['R']
    lines.append(f"| {row['weapon']} | {l['inside_elbow']:.2f}/{r['inside_elbow']:.2f} | "
                 f"{l['wrist_flexion']:.2f}/{l['wrist_deviation']:.2f}; {r['wrist_flexion']:.2f}/{r['wrist_deviation']:.2f} | "
                 f"{row.get('ready_muzzle_down_deg',0):.2f} |")
lines+=['','Shotgun target: L150–165/R60–80; ready muzzle down15–30. Mace target: both90–120, neutral wrists.',
        'Common upper-arm ready directions are fixed across weapons; right upper-arm horizontal azimuth45°.',
        '', '| Weapon | Back impulse at firing u | Muzzle rise | Return s | Pump u | Support elbow at pump peak |',
        '|---|---|---|---|---|---|']
for row in rows:
    if row['weapon']=='mace':
        l,r=row['batter_load']['L'],row['batter_load']['R']
        lines += ['',f"Mace load L/R inside angles: {l['inside_elbow']:.2f}/{r['inside_elbow']:.2f}; target L90–110/R70–90.",
                  'Batter state phases retained: .3143/.1143/.0571/.2857/.4571 s; contact at tic15.']
        continue
    peak=row['firing_peak'];pump=row.get('pump_peak',{})
    lines.append(f"| {row['weapon']} | {peak['impulse_u']} | {peak['muzzle_rotation_deg']:.3f} | "
                 f"{row['recoil_return_seconds']:.3f} | {pump.get('stroke_u','no pump bone')} | "
                 f"{row.get('support_elbow_at_pump_peak','not measured')} |")
lines += ['', 'Targets: back2–3u, rise5–8°, return.25–.35s, pump4–6u, support elbow110–130.',
          'Raise14tics=.400s; lower uses10.5tics (~.314s at 35Hz); bob amplitude1.5x with75ms phase lag.',
          'Stock is a derived rear-envelope anchor, not a certified anatomical cheek/comb contact.',
          'The grip gaps in STOCK-FIT.json remain defects; the motion measurements do not certify a proper hold.']
(out/'POSE-TARGETS.md').write_text('\n'.join(lines)+'\n')
print('POSE TARGETS WRITTEN')
