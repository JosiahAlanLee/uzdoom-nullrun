"""Resolve the overhand contact's elbow-pole branch without moving shoulders.

The ordinary authoring search considers +/-90 degrees around the wrist ray.
Near contact, some frames require the opposite shoulder-pole branch. Search the
full circle there; this changes joint rotations, never skin or bone lengths.
"""
from pathlib import Path
import json, sys
source = Path(__file__).with_name('author.py')
header = source.read_text().split('\nfor fit in fits:', 1)[0]
header = header.replace('60,-90,90] if free_shoulder', '60,-90,90,-120,120,-150,150,180] if free_shoulder')
header = header.replace('.5625*visible[:,1]', '.575*visible[:,1]')
scope = {'__file__': str(source)}
exec(compile(header, str(source), 'exec'), scope)
np, globals_, getarm, trs = [scope[n] for n in ['np', 'globals_', 'getarm', 'trs']]
O = Path(sys.argv[1])
scope['ROCKS'] = [np.eye(3)]
a = json.loads((O / 'mace-combined.json').read_text())
ids = {j['name']: i for i,j in enumerate(a['joints'])}
fit = next(x for x in scope['fits'] if x['weapon']=='mace')
records=[]
for anim in a['animations']:
    if not anim['name'].startswith('BAT_'):
        continue
    for fi in range(anim['first_frame'], anim['first_frame'] + anim['num_frames']):
        g=globals_(a,fi)
        for side in ['L','R']:
            ei=ids[side+'_forearm']
            pose=dict(forearm=g[ei])
            if scope['root_margin'](side,pose)>=8:
                continue
            B=g[ids['AR4_WeaponMotion']]
            target=(B @ [*fit['socket_body'][side],1])[:3]
            wrist=g[ids[side+'_wrist']]
            previous=globals_(a,max(anim['first_frame'],fi-1))
            arm,diag=getarm(side,target,wrist[:3,:3],previous[ei,:3,3],True)
            margin=scope['root_margin'](side,arm)
            assert margin>0, (anim['name'],fi,margin)
            updated={ids[side+'_'+name]: arm[name] for name in ['shoulder','forearm','wrist','palm']}
            for bi in sorted(updated):
                parent=a['joints'][bi]['parent']
                parent_global=updated.get(parent,g[parent])
                ff=trs(np.linalg.inv(parent_global)@updated[bi])
                ff[:3]=a['joints'][bi]['trs'][:3]
                ff[7:]=[1,1,1]
                a['frames'][fi][bi]=ff
            actual=arm['palm'][:3,3]+arm['palm'][:3,:3]@scope['CENTRE']
            records.append(dict(action=anim['name'],frame=fi-anim['first_frame'],side=side,
                                root_margin_1080=margin,grip_error_u=float(np.linalg.norm(actual-target)),
                                diagnostic=diag))
stage=O/'mace-combined.stage'
stage.write_text(json.dumps(a));stage.replace(O/'mace-combined.json')
(O/'MACE-CUT-REPAIR.json').write_text(json.dumps(records,indent=2))
print('MACE CONTACT POLE REPAIR',records,flush=True)
