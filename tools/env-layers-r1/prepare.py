from pathlib import Path
import os,shutil,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/env-layers-r1');B=O.parent/'zfight-r2';A=Path('/home/echevarian/dev/shared/argon/20261107-065440-argon-lamps-growth-r1')
def clone(src,dst):
 dst.mkdir(parents=True,exist_ok=True)
 for p in src.iterdir():
  if p.name.startswith(('session-','log-')) or p.name in ['__pycache__','SHA256SUMS']:continue
  q=dst/p.name
  if q.exists() or q.is_symlink():continue
  if p.is_symlink():q.symlink_to(p.resolve(),target_is_directory=p.is_dir())
  elif p.is_dir():clone(p,q)
  else:os.link(p,q)
for n in ['trial','live']:clone(B/n,O/n)
for root in [O/'trial',O/'live']:
 for p in root.rglob('*'):
  if p.is_symlink() or not p.is_file() or p.suffix not in ['.py','.sh','.json','.md','.vcv','.pd']:continue
  old=p.read_bytes();new=old.replace(str(B).encode(),str(O).encode())
  if new!=old:
   q=p.with_name(p.name+'.stage');q.write_bytes(new);q.chmod(p.stat().st_mode&0o777);os.replace(q,p)
S=O/'inputs';S.mkdir(exist_ok=True)
for n in ['facility_state.py','lamps.json','growth_bake.py','growth.fp','NOTES.md','LAMPS.md']:shutil.copyfile(A/n,S/n)
shutil.copyfile('/home/echevarian/dev/shared/claude/builds/shells-r5-20261106/chunk_library.json',S/'chunk_library.json')
for n in ['capture_run.py','observer-only.pk3']:
 d=O/'tests/mobs';d.mkdir(parents=True,exist_ok=True);shutil.copyfile(B/'tests/mobs'/n,d/n)
shutil.copyfile(B/'safeio.py',O/'safeio.py');(O/'evidence').mkdir(exist_ok=True)
print(O)
