"""Check that tube removal did not remove any weapon/material faces."""
from pathlib import Path
from collections import Counter
import json, resource, sys
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
out=Path(sys.argv[1]);rows=[]
for kind in ['mace','model74','ergonomic','original']:
    before=json.loads((out/'input'/(kind+'.json')).read_text())
    after=json.loads((out/(kind+'-combined.json')).read_text())
    old=Counter()
    for m in before['meshes']:
        old[m['name']]+=m['num_triangles']
    new=Counter(after['vertices'][tri[0]]['material'] for tri in after['triangles'])
    assert {m:n for m,n in old.items() if m!='hands'}=={m:n for m,n in new.items() if m!='hands'}
    assert new['hands']==29892
    rows.append(dict(weapon=kind,material_triangles_before=dict(old),material_triangles_after=dict(new),
                     removed_arm_triangles=old['hands']-new['hands'],weapon_faces_removed=0))
(out/'GEOMETRY-PRESERVATION.json').write_text(json.dumps(rows,indent=2))
print('GEOMETRY PASS: only added arm faces removed; all weapon/material face counts retained')
