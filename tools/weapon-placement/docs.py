"""Append the inherited feature ledger and local review instructions atomically."""
from pathlib import Path
import sys,os,json,hashlib
O=Path(sys.argv[1]);T=O/'trial';B=O.parent/'mace-r3b/trial';writes=[]
def text(p,s):
 writes.append(dict(path=str(p),old_nlink=p.stat().st_nlink if p.exists() else 0));q=p.with_name(p.name+'.r3c-stage');q.write_text(s);os.replace(q,p)
ledger=(B/'DEMO-FEATURES-V15.md').read_text()+'''

## Mace r3c / visible held assemblies

| Feature | Status | Evidence |
|---|---|---|
| All mace-r3b/v1.5 packages, launchers, score, screens, creatures, maps and sounds | present | ../DROP-CHECK.json; load-order unchanged |
| Rigid18u upper arms,12.96u forearms, accepted shoulder origins | present | ../IMMUTABLE-ANATOMY.json; ../SKELETON-AUDIT.json |
| Mace batter cycle, alternating plane, retained shove/contact timing | present | magmace.zs/state files byte-identical; review phase stills |
| Model74 starting gun; original1/ergonomic3/sprites selectable | present | original controls/cvars/state code retained |
| r2 camera framing / both hands visible | changed | ../PLACEMENT-AND-MATERIAL.json; ../review/*-r2-vs-r3c.jpg |
| Ergonomic steel/brass/neoprene skins, sector/lamp lighting | changed | explicit skin paths/SurfaceSkin; ../PLACEMENT-AND-MATERIAL.json |
| Previous r3b rig placement | present behind nr_weapon_placement0 | models/weaponlit/r3b/*; old muzzle mounts retained |
| nr_weapon_placement defaulttrue | new | sole new default; Model74 remains2 |
| Explicit game12GiB/live-host8GiB caps | present, unchanged | inherited launchers and live/chain.py |
'''
text(T/'DEMO-FEATURES-V15.md',ledger)
readme=(B/'README.md').read_text().replace(str(O.parent/'mace-r3b'),str(O))+'''

MACE R3C: use the inherited run-fork.sh / run.sh / run-vcv* entry points.
Model74 remains the starting gun. nr_transit_model1/2/3 and the mace sprite
comparison remain available. nr_weapon_placement0 compares the old r3b
placement; the default is1. nr_rigid_skeletons retains its previous meaning.
The weapon/hand assemblies are reframed independently of the torso. Shoulders,
18/12.96u anatomical segments and the off-screen body sleeves are preserved.
The support contact slides0.714u along Model74's existing pump, within its bounds.
No weapon scale, attack state duration, damage, map, screen or score is removed.
The game12GiB and host8GiB limits are unchanged. The three ergonomic skins are
lit flat colours with the inherited normal/specular material maps, not emissive.

Review: ../review/ has native1920x1080 ready/held stills, r2 comparisons, four
mace phases and15s MP4s with sound. The lab routes the retained native/loop-v3.wav
score explicitly; no shipped map music/director changes are made. No safety or
video/global luminance check was run. The requested ergonomic material-pixel
threshold is recorded separately in ../PLACEMENT-AND-MATERIAL.json.
'''
text(T/'README.md',readme);(O/'DOC-WRITES.json').write_text(json.dumps(writes,indent=2));print('DOCS atomic, ledger prefix retained')
