"""Summarize independent packed-model audits and compare skin to canonical v3."""
from pathlib import Path
import hashlib, json, resource, sys
resource.setrlimit(resource.RLIMIT_AS, (8 * 1024**3, 12 * 1024**3))
import numpy as np
from scipy.spatial import cKDTree
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'weapon-rigid'))
from iqm_tools import load, globals_

out = Path(sys.argv[1])
audits = json.loads((out / 'RIG-AUDIT.json').read_text())
v3 = json.loads((out / 'input/v3.json').read_text())
bind = globals_(v3)
local = {}
for i, joint in enumerate(v3['joints']):
    points = [(np.linalg.inv(bind[i]) @ [*v['position'], 1])[:3] * 4
              for v in v3['vertices'] if max(v['weights'], key=lambda x: x[1])[0] == i]
    if points:
        local[joint['name']] = cKDTree(points)
skin = []
for row in audits:
    a = load(out / (row['weapon'] + '-grip.iqm'))
    b = globals_(a)
    worst = 0.
    bad = 0
    count = 0
    for mesh in a['meshes']:
        if mesh['name'] != 'hands':
            continue
        for v in a['vertices'][mesh['first_vertex']:mesh['first_vertex'] + mesh['num_vertices']]:
            i, weight = max(v['weights'], key=lambda x: x[1])
            bad += len([w for _, w in v['weights'] if w > .001]) != 1 or weight < .999
            point = (np.linalg.inv(b[i]) @ [*v['position'], 1])[:3]
            worst = max(worst, float(local[a['joints'][i]['name']].query(point)[0]))
            count += 1
    skin.append(dict(weapon=row['weapon'], vertices=count, nonrigid_weights=int(bad),
                     max_distance_from_v3_bone_local_skin_u=worst))
    assert not bad and worst < .001
spreads = {}
for side in ['L', 'R']:
    distance = [a['ready'][side]['hand_distance'] for a in audits]
    angle = [a['ready'][side]['inside_elbow'] for a in audits]
    spreads[side] = dict(hand_distance_max_over_min_percent=(max(distance)/min(distance)-1)*100,
                         elbow_inside_spread_deg=max(angle)-min(angle),
                         common_hand_distance_u=(max(distance)+min(distance))/2,
                         maximum_distance_deviation_percent=100*(max(distance)-min(distance))/(max(distance)+min(distance)),
                         common_elbow_inside_deg=(max(angle)+min(angle))/2,
                         maximum_elbow_deviation_deg=(max(angle)-min(angle))/2)
assert all(s['maximum_distance_deviation_percent'] <= 10.002 and s['maximum_elbow_deviation_deg'] <= 15.002 for s in spreads.values()), spreads
summary = dict(shoulders_u=dict(L=[-6,-2,-8], R=[6,-2,-8]),
               upper_length_u=audits[0]['ready']['L']['upper_length'],
               forearm_length_u=audits[0]['ready']['L']['forearm_length'],
               spreads=spreads, canonical_skin=skin,
               reference_elbow_interpretation='Each elbow within +/-15 of one common value permits a 30-degree span; packed quantization tolerance .002 degrees.',
               fit=json.loads((out / 'FIT.json').read_text()))
(out / 'METRICS.json').write_text(json.dumps(summary, indent=2))
lines = ['# Arms r4 packed-model measurements', '',
         'Elbow angles are inside angles (180° straight); wrists are flexion/deviation.',
         'Root margin uses the proximal v3 forearm ring, HFOV 90°, all animation frames,',
         'and the authored HUD rocking extrema. It does not measure a nonexistent upper-arm cut.', '',
         '| Weapon | Ready L/R elbow | Ready L/R shoulder–palm u | Root 1080 / 720 px |',
         '|---|---|---|---|']
for a in audits:
    l, r = a['ready']['L'], a['ready']['R']
    lines.append(f"| {a['weapon']} | {l['inside_elbow']:.2f}/{r['inside_elbow']:.2f} | "
                 f"{l['hand_distance']:.3f}/{r['hand_distance']:.3f} | "
                 f"{a['root_margin_1080']:.2f}/{a['root_margin_720']:.2f} |")
lines += ['', '| Weapon / action | Elbow inside min–max | Wrist flex max | Wrist dev max | Root 1080 px |',
          '|---|---|---|---|---|']
for a in audits:
    for name, action in a['actions'].items():
        lo, hi = action['elbow_inside_range']
        lines.append(f"| {a['weapon']} / {name} | {lo:.2f}–{hi:.2f} | "
                     f"{action['worst_flexion']:.2f} | {action['worst_deviation']:.2f} | "
                     f"{action['min_root_margin_1080']:.2f} |")
lines += ['', 'Full per-frame measurements: PER-FRAME-ANGLES.json. Skin comparison: METRICS.json.',
          'No extra tubes or upper-arm skin. All packed anatomical skin vertices have one bone influence.',
          f"Worst segment relative error: {max(a['worst_segment_fraction'] for a in audits):.3g}.",
          '', '## Fit limitations', '']
for f in summary['fit']:
    lines.append(f"- {f['weapon']}: socket–grasp residual L/R "
                 f"{f['fit_errors_u']['L']:.4f}/{f['fit_errors_u']['R']:.4f} u; "
                 f"socket spacing {f['socket_gap_u']:.3f} u. No arm segment resized to close this error.")
lines += ['', 'Stock-pocket, cheek contact and support-hand 60–65% placement are not certified by this audit.',
          'The muzzle-down constraint is 15–30°. Mace load target angles and neutral wrists need visual review.',
          'The inherited mechanism fist and sprite fallback have no 3D arm rig and remain unchanged.']
(out / 'MEASUREMENTS.md').write_text('\n'.join(lines) + '\n')
print(json.dumps(dict(spreads=spreads, skin=skin), indent=2))
