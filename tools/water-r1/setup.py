from pathlib import Path
import os,shutil,json,zipfile,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
R=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104');B=R/'arms-argon-r1/trial';O=R/'water-r1';T=O/'trial';assert not T.exists();T.mkdir()
for root,ds,fs in os.walk(B):
 rel=Path(root).relative_to(B);(T/rel).mkdir(exist_ok=True)
 for n in fs:
  src=Path(root)/n;dst=T/rel/n
  if src.is_symlink():dst.symlink_to(os.readlink(src))
  else:os.link(src,dst)
def write(p,b):
 links=p.stat().st_nlink if p.exists() else 0;q=p.with_name(p.name+'.water-stage');q.write_bytes(b if isinstance(b,bytes) else b.encode());q.chmod(p.stat().st_mode if p.exists() else 0o664);os.replace(q,p)
for p in list(T.rglob('*.sh'))+list(T.rglob('*.py')):
 if p.is_symlink():continue
 s=p.read_bytes();b=s.replace(str(B).encode(),str(T).encode())
 if b!=s:write(p,b)
write(T/'levelgen/water_volumes.py',Path(__file__).with_name('volumes.py').read_bytes())
p=T/'levelgen/build_depths.py';s=p.read_text();s=s.replace("from seed_score import emit;emit(target)","from seed_score import emit;emit(target)\n import water_volumes;water_volumes.emit(target)");write(p,s)
# Initial maps are patched in place by staged replacement; no shell/music rebuild.
os.environ['NR_TRIAL_ROOT']=str(T);import sys;sys.path.insert(0,str(T/'levelgen'));import water_volumes;water_volumes.emit(T/'generated-depths.pk3')
