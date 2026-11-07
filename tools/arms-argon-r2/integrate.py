"""Integrate six Argon files byte-for-byte; never author or fit models."""
from pathlib import Path
import os,json,zipfile,hashlib,resource,shutil
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
R=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104');B=R/'arms-r5/trial';O=R/'arms-argon-r2';T=O/'trial';S=Path('/home/echevarian/dev/shared/argon/20261107-025456-argon-arms-repair-r2')
T.mkdir(parents=True,exist_ok=True)
for root,ds,fs in os.walk(B):
 rel=Path(root).relative_to(B);(T/rel).mkdir(exist_ok=True)
 for name in fs:
  src=Path(root)/name;dst=T/rel/name
  if src.is_symlink() and not dst.exists():dst.symlink_to(os.readlink(src))
  elif not dst.exists():os.link(src,dst)
if not (O/'live').exists():shutil.copytree(B.parent/'live',O/'live',copy_function=os.link,symlinks=True)
rebased=[]
for p in list(T.rglob('*.sh'))+list(T.rglob('*.py'))+list((O/'live').rglob('*.py'))+list((O/'live').rglob('*.sh')):
 if p.is_symlink():continue
 data=p.read_bytes();new=data.replace(str(B.parent).encode(),str(O).encode())
 if new!=data:
  q=p.with_name(p.name+'.stage');q.write_bytes(new);q.chmod(p.stat().st_mode);os.replace(q,p);rebased.append(str(p.relative_to(O)))
replacement={f'models/weaponlit/rigid/{k}.iqm':S/'rigid'/f'{k}.iqm' for k in ['mace','model74','ergonomic','original']};replacement.update({'MODELDEF':S/'MODELDEF','weapon.zs':S/'weapon.zs'})
p=T/'magmace-lit.pk3';links=p.stat().st_nlink;q=p.with_suffix('.stage');changes=[]
with zipfile.ZipFile(p) as old,zipfile.ZipFile(q,'w') as new:
 assert set(replacement)<=set(old.namelist())
 for info in old.infolist():
  data=replacement[info.filename].read_bytes() if info.filename in replacement else old.read(info.filename);new.writestr(info,data)
with zipfile.ZipFile(p) as old,zipfile.ZipFile(q) as new:
 assert old.namelist()==new.namelist()
 for n in old.namelist():
  if old.read(n)!=new.read(n):changes.append(n)
  if n in replacement:assert new.read(n)==replacement[n].read_bytes()
  else:assert new.read(n)==old.read(n)
assert set(changes)<=set(replacement);os.replace(q,p)
(O/'INTEGRATION.json').write_text(json.dumps(dict(base=str(B),source=str(S),changed_members=changes,links_before=links,links_after=p.stat().st_nlink,rebased=rebased,source_sha256={n:hashlib.sha256(s.read_bytes()).hexdigest() for n,s in replacement.items()},package_sha256=hashlib.sha256(p.read_bytes()).hexdigest()),indent=2))
print('Integrated six exact source files; all other package members unchanged')
