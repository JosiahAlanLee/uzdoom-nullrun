from pathlib import Path
import os,shutil,zipfile,json,hashlib
R=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104');B=R/'demo-v1-7-rc2';O=R/'demo-v1-7-rc3'
O.mkdir(exist_ok=True)
for name in ['trial','live']:
 if not (O/name).exists():shutil.copytree(B/name,O/name,copy_function=os.link,symlinks=True)
for root in [O/'trial',O/'live']:
 for p in root.rglob('*'):
  if p.is_file() and not p.is_symlink() and p.suffix in ['.py','.sh']:
   old=p.read_bytes();new=old.replace(str(B).encode(),str(O).encode())
   if new!=old:
    q=p.with_name(p.name+'.stage');q.write_bytes(new);q.chmod(p.stat().st_mode);os.replace(q,p)
p=O/'trial/interstitials.pk3';q=p.with_suffix('.stage');links=p.stat().st_nlink
with zipfile.ZipFile(B/'trial/interstitials.pk3') as src,zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED) as dst:
 for item in src.infolist():
  data=src.read(item.filename)
  if item.filename=='CVARINFO':data+=b'\nserver bool nr_occluder_valve = false;\n'
  if item.filename=='loop.zs':
   s=data.decode();old=" if(!Valve){Valve=NRWeakValve(Spawn('NRWeakValve',Pos,ALLOW_REPLACE));if(Valve)Valve.OwnerMob=self;}"
   new="  // Cosmetic only: weak windows, rear-hit rules and servo tells belong to LoopMob.\n  bool showValve=CVar.GetCVar('nr_occluder_valve').GetBool();\n  if(!showValve&&Valve){Valve.Destroy();Valve=null;}\n  if(showValve&&!Valve){Valve=NRWeakValve(Spawn('NRWeakValve',Pos,ALLOW_REPLACE));if(Valve)Valve.OwnerMob=self;}"
   assert s.count(old)==1;s=s.replace(old,new);data=s.encode()
  dst.writestr(item,data)
os.replace(q,p)
changed=[]
with zipfile.ZipFile(B/'trial/interstitials.pk3') as a,zipfile.ZipFile(p) as b:
 assert a.namelist()==b.namelist()
 changed=[n for n in a.namelist() if a.read(n)!=b.read(n)]
assert changed==['loop.zs','CVARINFO'] or set(changed)=={'loop.zs','CVARINFO'}
(O/'PREPARE.json').write_text(json.dumps(dict(previous_links=links,changed_members=changed,base=str(B)),indent=2))
print('Prepared',O)
