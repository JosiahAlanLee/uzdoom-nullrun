from pathlib import Path
import os,shutil,zipfile,json,hashlib,resource,re
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
R=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104');B=R/'arms-argon-r2';O=R/'arms-eye';T=O/'trial'
assert not T.exists()
for n in ['trial','live']:shutil.copytree(B/n,O/n,copy_function=os.link,symlinks=True)
rebased=[]
for root in [T,O/'live']:
 for p in root.rglob('*'):
  if p.is_symlink() or not p.is_file() or p.suffix not in ['.sh','.py']:continue
  b=p.read_bytes();s=b.replace(str(B).encode(),str(O).encode())
  if b!=s:
   q=p.with_name(p.name+'.stage');q.write_bytes(s);q.chmod(p.stat().st_mode);os.replace(q,p);rebased.append(str(p.relative_to(O)))
p=T/'magmace-lit.pk3';links=p.stat().st_nlink;q=p.with_name(p.name+'.stage')
with zipfile.ZipFile(p) as a,zipfile.ZipFile(q,'w') as b:
 text=a.read('MODELDEF').decode();assert text.count('Offset 0 0 0')==3
 changed=text.replace('Offset 0 0 0','Offset 0 -16 -3')
 for i in a.infolist():b.writestr(i,changed.encode() if i.filename=='MODELDEF' else a.read(i.filename))
with zipfile.ZipFile(p) as a,zipfile.ZipFile(q) as b:
 assert a.namelist()==b.namelist()
 assert [n for n in a.namelist() if a.read(n)!=b.read(n)]==['MODELDEF']
 assert b.read('MODELDEF').replace(b'Offset 0 -16 -3',b'Offset 0 0 0')==a.read('MODELDEF')
os.replace(q,p)
report=dict(base=str(B/'trial'),links_before=links,links_after=p.stat().st_nlink,changed_members=['MODELDEF'],offset='0 -16 -3 on three guns only',iqms_unchanged=True,weapon_zs_unchanged=True,mace_unchanged=True,rebased=rebased)
for name in ['load-order.json','fork.ini','player.ini']:assert (T/name).read_bytes()==(B/'trial'/name).read_bytes()
for x in (B/'trial').glob('*.pk3'):
 if x.name!='magmace-lit.pk3':assert os.path.samefile(x,T/x.name)
assert all(os.path.samefile(x,T/x.relative_to(B/'trial')) for x in (B/'trial/bank').rglob('*') if x.is_file())
for x in (B/'trial').glob('*.sh'):assert (T/x.name).read_text().replace(str(O),str(B))==x.read_text()
(O/'INTEGRATION.json').write_text(json.dumps(report,indent=2));print('PASS only MODELDEF three identical offsets changed; no IQM/pose/cvar/route changes')
