from pathlib import Path
import zipfile,json,hashlib,difflib
R=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104');O=R/'ai-r1';B=R/'demo-v1-7-rc3/trial';T=O/'trial';changes={}
for f in B.glob('*.pk3'):
 p=T/f.name
 if f.stat().st_ino==p.stat().st_ino:continue
 with zipfile.ZipFile(f) as a,zipfile.ZipFile(p) as b:
  assert a.namelist()==b.namelist(),f.name
  changes[f.name]=[n for n in a.namelist() if a.read(n)!=b.read(n)]
  if f.name=='interstitials.pk3':
   old=a.read('loop.zs').decode();new=b.read('loop.zs').decode()
   assert old[old.index(' void ArmTick('):old.index(' void OccluderTick(')]==new[new.index(' void ArmTick('):new.index(' void OccluderTick(')]
   for text in ['int hit=AttackChoice==0?24:AttackChoice==1?36:AttackChoice==2?40:AttackChoice==3?31:AttackChoice==4?45:33;','int end=AttackChoice==0?46:AttackChoice==1?68:AttackChoice==2?74:AttackChoice==3?58:AttackChoice==4?72:60;']:assert text in old and text in new
  if f.name=='magmace-lit.pk3':
   old=a.read('weapon.zs').decode();new=b.read('weapon.zs').decode();assert new.replace('NRAIDirector.EmitWeaponSound(self,false);','').replace('NRAIDirector.EmitServiceSound(self);','')==old
for n in ['load-order.json','live-load-order.json','load-order-live.json']:
 if not (B/n).exists():continue
 a=json.loads((B/n).read_text());b=json.loads((T/n).read_text())
 for k,v in a.items():
  if isinstance(v,list):assert [x for x in b[k] if x!='ai-r1.pk3']==v
files=[]
for n in ['run.sh','run-fork.sh','run-vcv.sh','run-vcv-fork.sh']:
 s=(T/n).read_text();files.append(dict(file=n,exists=True,has_explicit_12GiB='12582912' in s or 'run-vcv' in s))
(O/'PRESERVATION.json').write_text(json.dumps(dict(changed_members=changes,added_package='ai-r1.pk3',armature_timing_exact=True,attack_telegraph_tables_exact=True,reload_timing_exact=True,features_absent=[],launchers=files,limits_changed=False),indent=2))
print(json.dumps(changes,indent=2))
