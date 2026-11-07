from pathlib import Path
import zipfile,difflib,json,hashlib,os
R=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104');B=R/'demo-v1-7-rc2/trial';O=R/'demo-v1-7-rc3';T=O/'trial'
with zipfile.ZipFile(B/'interstitials.pk3') as a,zipfile.ZipFile(T/'interstitials.pk3') as b:
 assert a.namelist()==b.namelist()
 assert set(n for n in a.namelist() if a.read(n)!=b.read(n))=={'loop.zs','CVARINFO'}
 (O/'PACKAGE.patch').write_text(''.join(''.join(difflib.unified_diff(a.read(n).decode().splitlines(True),b.read(n).decode().splitlines(True),fromfile=n+' rc2',tofile=n+' rc3')) for n in ['loop.zs','CVARINFO']))
changes=[]
for p in B.rglob('*'):
 if not p.is_file() or p.is_symlink():continue
 q=T/p.relative_to(B)
 if p.stat().st_ino==q.stat().st_ino:continue
 if p.suffix in ['.sh','.py']:
  assert p.read_bytes().replace(str(R/'demo-v1-7-rc2').encode(),str(O).encode())==q.read_bytes()
  changes.append(str(p.relative_to(B)))
 elif p.name not in ['SHA256SUMS']:assert p.name=='interstitials.pk3',p
(O/'PRESERVATION.json').write_text(json.dumps(dict(changed_package='interstitials.pk3',changed_members=['loop.zs','CVARINFO'],launcher_changes='private path rebases only',rebased_files=changes,load_order_identical=(T/'load-order.json').read_bytes()==(B/'load-order.json').read_bytes(),features_absent=[]),indent=2))
