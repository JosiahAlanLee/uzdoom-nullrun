from pathlib import Path
import os,shutil,resource,json
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
R=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104');B=R/'water-r1';O=R/'water-r2';O.mkdir(exist_ok=True)
def write(p,b):
 q=p.with_name(p.name+'.stage');q.write_bytes(b);q.chmod(p.stat().st_mode);os.replace(q,p)
for name in ['trial','live']:
 if (O/name).exists():continue
 shutil.copytree(B/name,O/name,copy_function=os.link,symlinks=True)
for folder in [O/'trial',O/'live']:
 for p in folder.rglob('*'):
  if p.is_symlink() or not p.is_file() or p.suffix not in ['.sh','.py']:continue
  data=p.read_bytes();new=data.replace(str(B).encode(),str(O).encode())
  if new!=data:write(p,new)
# Metadata records keep original provenance; launch paths and private support are rebased.
for name in ['probe.py','compare.py']:
 s=(Path('tools/water-r1')/name).read_text().replace("nullrun-combined-20261104/water-r1","nullrun-combined-20261104/water-r2")
 if name=='compare.py':
  s=s.replace("'engine OFF'","'R1 SSR (water remains ON)'").replace("'engine ON'","'R2 planar reflection'")
 if name=='probe.py':
  # A/B isolates only the reflection, with the R1 water transport active in both.
  s=s.replace('f4 "nr_water false";bind f5 "nr_water true"','f4 "gl_water_planar_reflect false";bind f5 "gl_water_planar_reflect true"')
 (O/name).write_text(s)
s=Path('tools/water-r1/install.py').read_text().replace("nullrun-combined-20261104/water-r1","nullrun-combined-20261104/water-r2").replace("B=O/'engine/build'","B=R1_BUILD")
s=s.replace("from pathlib import Path","from pathlib import Path\nR1_BUILD=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/water-r1/engine/build')")
(O/'install.py').write_text(s)
print(O)
