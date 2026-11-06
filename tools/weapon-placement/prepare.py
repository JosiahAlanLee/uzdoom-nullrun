import os,sys,shutil,json
from pathlib import Path
R=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104');B=R/'mace-r3b';O=R/'mace-r3c';O.mkdir(exist_ok=True)
def clone(src,dst):
 dst.mkdir(exist_ok=True,parents=True)
 for p in src.iterdir():
  if p.name.startswith(('session-','log-','__pycache__')):continue
  if p.is_symlink() and not p.exists():
   q=dst/p.name
   if not os.path.lexists(q):q.symlink_to(os.readlink(p))
   continue
  q=dst/p.name
  if q.exists() or q.is_symlink():continue
  if p.is_dir():clone(p,q)
  else:os.link(p.resolve(),q)
for n in ['trial','live']:clone(B/n,O/n)
for n in ['evidence','review','tests/mobs']: (O/n).mkdir(exist_ok=True,parents=True)
for n in ['prepare-capture.py','safeio.py','safe_artifacts.py','swing-lab.pk3']:
 shutil.copy2(B/n,O/n)
for p in (B/'tests/mobs').iterdir():
 if p.is_file():shutil.copy2(p,O/'tests/mobs'/p.name)
shutil.copy2(Path(__file__).resolve().parent/'reference-fit.json',O/'FIT.json')
for k in ['armature','visitor','occluder']:
 os.link(B/(k+'-grip.iqm'),O/(k+'-grip.iqm')) if not (O/(k+'-grip.iqm')).exists() else None
# Preserve launcher bytes except absolute paths pointing at the old live chain.
changes=[]
for folder in [O/'trial',O/'live']:
 for p in folder.rglob('*'):
  if p.is_file() and (p.suffix in ['.sh','.py','.json','.ini','.md'] or p.name in ['run','chain']):
   try:s=p.read_text()
   except (UnicodeError,OSError):continue
   ss=s.replace(str(B),str(O))
   if ss!=s:
    changes.append({'file':str(p.relative_to(O)),'old_links':p.stat().st_nlink});q=p.with_name(p.name+'.r3c-stage');q.write_text(ss);shutil.copymode(p,q);os.replace(q,p)
(O/'PATH-REBASE.json').write_text(json.dumps(changes,indent=2))
print(O)
