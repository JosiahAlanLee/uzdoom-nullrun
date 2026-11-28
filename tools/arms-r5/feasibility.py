"""Read-only scale/reach gate before authoring. Never stretch a rig to fit.

Reuse r4's normalized body-frame convention and IQM reader. Source models are
always demo-v1-6-rc2, never the rejected r4 trial. All output uses own folders.
"""
from pathlib import Path
import hashlib, json, math, resource, sys, zipfile
resource.setrlimit(resource.RLIMIT_AS, (8*1024**3, 12*1024**3))
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'weapon-rigid'))
from iqm_tools import load, globals_
O=Path(sys.argv[1]); O.mkdir(parents=True, exist_ok=True)
B=O.parent/'demo-v1-6-rc2/trial'
V=Path('/home/echevarian/dev/shared/codex/player-arms-20261103/v3/hands.iqm')
a=load(V); g=globals_(a); ids={j['name']:i for i,j in enumerate(a['joints'])}
body=[]
for side in ['L','R']:
    wrist=g[ids[side+'_wrist']]; points=[]
    for v in a['vertices']:
        bone=max(v['weights'],key=lambda x:x[1])[0]; name=a['joints'][bone]['name']
        if name.startswith(side+'_') and name!=side+'_forearm':
            points.append((np.linalg.inv(wrist)@[*v['position'],1])[:3])
    # Bind pose fingers extend along wrist +Y. Measure wrist to furthest skin,
    # not hand bounding-box diagonal or the open thumb's lateral spread.
    hand=float(np.array(points)[:,1].max())
    fore=float(np.linalg.norm(g[ids[side+'_wrist'],:3,3]-g[ids[side+'_forearm'],:3,3]))
    sf=8.6/fore; sh=6.1/hand
    body.append(dict(side=side,source_forearm_u=fore,source_hand_length_u=hand,
                     scale_for_forearm=sf,scale_for_hand=sh,
                     hand_if_forearm_target_u=hand*sf,forearm_if_hand_target_u=fore*sh,
                     compatible_single_uniform_scale=abs(sf/sh-1)<.01))
# Strong impossibility bound: grant the ENTIRE 6.1u hand as additional reach,
# unrestricted elbow/wrist rotations and the most favorable 3-degree aim yaw.
# Actual grasp is closer to the wrist, so this overestimates available reach.
fwd=11+14; yaw=math.radians(3)
minimum=math.sqrt(fwd*fwd+12.8**2-2*fwd*12.8*math.sin(yaw))
reach=dict(upper_u=10.6,forearm_u=8.6,generous_hand_extension_u=6.1,
           maximum_grasp_reach_u=25.3,min_butt_to_forend_forward_u=fwd,
           shoulder_separation_u=12.8,allowed_aim_yaw_degrees=3,
           minimum_support_shoulder_to_forend_u=minimum,
           best_case_margin_u=25.3-minimum,
           note='Stock at right shoulder; a 0..1u forward pocket offset only worsens this bound. No camera offset/FOV changes physical distances.')
# The left elbow target further shortens available wrist reach.
reach['maximum_at_165_degree_elbow_including_entire_hand_u']=math.sqrt(10.6**2+8.6**2-2*10.6*8.6*math.cos(math.radians(165)))+6.1
source_fit=json.loads((O.parent/'arms-r4/FIT.json').read_text())
fits={r['weapon']:r for r in source_fit}; rows=[]
I=O/'inputs'; I.mkdir(exist_ok=True)
with zipfile.ZipFile(B/'magmace-lit.pk3') as z:
    for kind in ['mace','model74','ergonomic','original']:
        data=z.read('models/weaponlit/rigid/'+kind+'.iqm'); path=I/(kind+'.iqm');path.write_bytes(data)
        a=load(path); ids={j['name']:i for i,j in enumerate(a['joints'])}
        hold=next(x['first_frame'] for x in a['animations'] if x['name']=='HOLD')
        C=np.eye(4)
        if kind!='mace': C[:3,:3]*=8; C[:3,3]=[0,35.2,-15.2]
        gg=C@globals_(a,hold); bind=globals_(a)
        bodyid=ids['Haft_Body' if kind=='mace' else 'Transit_body']
        W=gg[bodyid].copy(); W[:3,:3]/=np.linalg.norm(W[:3,:3],axis=0)
        inv=np.linalg.inv(W); skin=gg@np.linalg.inv(bind); points=[]; haft_points=[]
        for m in a['meshes']:
            if m['name'] in ['hands','props']:continue
            for v in a['vertices'][m['first_vertex']:m['first_vertex']+m['num_vertices']]:
                bi=max(v['weights'],key=lambda x:x[1])[0]
                point=(inv@skin[bi]@[*v['position'],1])[:3]
                points.append(point)
                if kind=='mace' and bi==bodyid:haft_points.append(point)
        points=np.array(points)
        sockets={s:(inv@gg[ids[n]])[:3,3] for s,n in [('L','Att_Foregrip'),('R','Att_Grip')]}
        forward=np.array(fits[kind]['forward_body'])
        if kind=='mace':
            forward=sockets['L']-sockets['R'];forward/=np.linalg.norm(forward)
        proj=points@forward
        length=float(np.ptp(np.array(haft_points)@forward)) if kind=='mace' else float(np.ptp(proj))
        target=26.5 if kind=='mace' else 32.
        factor=target/length
        gap=float(np.linalg.norm(sockets['L']-sockets['R']))*factor
        # Rearmost surface, not a percentile mean: avoids shrinking the reported LOP.
        trigger=float(sockets['R']@forward-proj.min())*factor
        forend=float((sockets['L']-sockets['R'])@forward)*factor
        ranges=[dict(measure='haft' if kind=='mace' else 'overall',scale_interval=[(24 if kind=='mace' else 30)/length,(29 if kind=='mace' else 34)/length])]
        if kind=='mace':
            spacing=float(np.linalg.norm(sockets['L']-sockets['R']))
            ranges.append(dict(measure='hand spacing',scale_interval=[11/spacing,14/spacing]))
        else:
            for measure,current,low,high in [('length of pull',trigger/factor,11,11.5),('trigger to forend',forend/factor,14,19)]:
                ranges.append(dict(measure=measure,scale_interval=[low/current,high/current] if current>1e-5 else None))
        feasible=all(r['scale_interval'] for r in ranges)
        if feasible:feasible=max(r['scale_interval'][0] for r in ranges)<=min(r['scale_interval'][1] for r in ranges)
        rows.append(dict(weapon=kind,input_sha256=hashlib.sha256(data).hexdigest(),
                         source_longitudinal_extent_u=length,
                         target_longitudinal_extent_u=target,
                         uniform_weapon_scale_vs_base=factor,
                         scaled_socket_spacing_u=gap,
                         scaled_rear_to_grip_forward_u=trigger,
                         scaled_grip_to_support_forward_u=forend,
                         natural_socket_targets_pass=(11<=trigger<=11.5 and 14<=forend<=19) if kind!='mace' else 11<=gap<=14,
                         scale_requirements=ranges,all_natural_dimensions_possible_with_uniform_scale=feasible,
                         length_measure='Haft_Body skin axial extent' if kind=='mace' else 'all non-hand/non-prop skin axial extent',
                         scaled_geometry_written=False,
                         status='STOP: no uniform body scale satisfies both mandatory body lengths' ))
result=dict(body=body,gun_reach_bound=reach,weapons=rows,
            v3_sha256=hashlib.sha256(V.read_bytes()).hexdigest(),
            source_trial=str(B),rig_modified=False,viewmodel_camera_selected=False,
            source_r4_fit_metadata_used_only_for_forward_axis=True)
(O/'FEASIBILITY.json').write_text(json.dumps(result,indent=2))
assert not any(r['compatible_single_uniform_scale'] for r in body)
assert reach['best_case_margin_u']<0
assert not any(r['all_natural_dimensions_possible_with_uniform_scale'] for r in rows)
print(json.dumps(result,indent=2))
