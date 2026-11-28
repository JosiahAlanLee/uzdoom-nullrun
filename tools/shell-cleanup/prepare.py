from pathlib import Path
import os,shutil,zipfile,json
R=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104');O=R/'shells-zfight-r1';O.mkdir(exist_ok=True);B=R/'shells-r5'
for sub in ['before','after','audit-tools','builder','review','evidence']:(O/sub).mkdir(exist_ok=True)
for name in ['coplanar.py','classify_overlaps.py','iqm_tools.py']:shutil.copy2(Path('/home/echevarian/dev/shared/claude/tools/demo-gate')/name,O/'audit-tools'/name)
source=Path('/home/echevarian/dev/shared/claude/builds/shells-r5-20261106')
for name in ['build_room_shells.py','verify_room_shells.py','chunk_library.json','room_shells_r5_alternates.py']:shutil.copy2(source/name,O/'builder'/name)
with zipfile.ZipFile(B/'trial/shells.pk3') as z:
 for n in z.namelist():
  if n.endswith('.iqm'):(O/'before'/Path(n).name).write_bytes(z.read(n))
print(O)
