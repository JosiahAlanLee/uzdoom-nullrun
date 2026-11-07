from pathlib import Path
import os,shutil,json,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
R=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104');B=R/'demo-v1-7-rc1';O=R/'demo-v1-7-rc2'
for n in ['trial','live']:
 assert not (O/n).exists();shutil.copytree(B/n,O/n,copy_function=os.link,symlinks=True)
rebased=[]
for root in [O/'trial',O/'live']:
 for p in root.rglob('*'):
  if p.is_symlink() or not p.is_file() or p.suffix not in ['.py','.sh']:continue
  b=p.read_bytes();s=b.replace(str(B).encode(),str(O).encode())
  if b!=s:
   q=p.with_name(p.name+'.stage');q.write_bytes(s);q.chmod(p.stat().st_mode);os.replace(q,p);rebased.append(str(p.relative_to(O)))
(O/'evidence').mkdir(exist_ok=True);H=O/'tests/mobs';H.mkdir(parents=True)
for n in ['capture_run.py','observer-only.pk3']:shutil.copyfile(B/'tests/mobs'/n,H/n)
shutil.copyfile(B/'safeio.py',O/'safeio.py')
p=H/'capture_run.py';s=p.read_text().replace("cmd=['prlimit','--as=12884901888:12884901888','--']+cmd;self.p=", "cmd=['prlimit','--as=12884901888:12884901888','--']+cmd;self.launch_started=time.monotonic();self.p=")
p.write_text(s)
(O/'PATH-REBASE.json').write_text(json.dumps(rebased,indent=2));print('Cloned rc1 trial/live; private path-only rebases; gameplay/configs unchanged')
