from pathlib import Path
import hashlib,json,os,shutil,sys,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
O=Path(sys.argv[1]);D=O/'r5b';D.mkdir(exist_ok=True);(D/'input').mkdir(exist_ok=True)
R=O.parent/'arms-r4'
for k in ['mace','model74','ergonomic','original']:
 assert (O/'inputs'/(k+'.iqm')).read_bytes()==(R/'input'/(k+'.iqm')).read_bytes()
 shutil.copyfile(R/'input'/(k+'.json'),D/'input'/(k+'.json'))
shutil.copyfile(R/'input/v3.json',D/'input/v3.json')
for n in ['safeio.py','safe_artifacts.py']:shutil.copyfile(R/n,O/n)
(O/'tests/mobs').mkdir(parents=True,exist_ok=True)
for n in ['capture_run.py','observer-only.pk3']:shutil.copyfile(R/'tests/mobs'/n,O/'tests/mobs'/n)
# Archive own previous stop reports; no external trial changes.
old=O/'r5-stop';old.mkdir(exist_ok=True)
for n in ['PLAYTEST.md','OPEN.md','REVIEW.md','MEASUREMENTS.md','FEASIBILITY.json','INHERITANCE.json','PLAIN-AUDIO.json']:
 if (O/n).exists() and not (old/n).exists():shutil.copyfile(O/n,old/n)
print(D)
