"""Clone without changing any inherited trial file except shells.pk3."""
from pathlib import Path
import sys,os,zipfile,json,shutil
O=Path(sys.argv[1]);B=O.parent/'shells-r5/trial';T=O/'trial'
def clone(src,dst):
 dst.mkdir(exist_ok=True,parents=True)
 for p in src.iterdir():
  if p.name.startswith(('session-','log-')):continue
  q=dst/p.name
  if q.exists() or q.is_symlink():continue
  if p.is_symlink() and not p.exists():q.symlink_to(os.readlink(p))
  elif p.is_dir():clone(p,q)
  else:os.link(p.resolve(),q)
clone(B,T)
p=T/'shells.pk3';links=p.stat().st_nlink
with zipfile.ZipFile(B/'shells.pk3') as z:d={n:z.read(n) for n in z.namelist()}
changed=[]
for n in d:
 if n.endswith('.iqm'):d[n]=(O/'after'/Path(n).name).read_bytes();changed.append(n)
q=p.with_name(p.name+'.zfight-stage')
with zipfile.ZipFile(q,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for n,b in d.items():z.writestr(n,b)
os.replace(q,p)
with zipfile.ZipFile(B/'shells.pk3') as a,zipfile.ZipFile(p) as b:
 assert a.namelist()==b.namelist()
 for n in a.namelist():
  if not n.endswith('.iqm'):assert a.read(n)==b.read(n),n
assert len(changed)==72
for state,src in [('before',B),('after',T)]:
 C=O/('capture-'+state);clone(src,C)
 for ini in ['fork.ini','player.ini']:
  import re
  p=C/ini;s=p.read_text()
  for k,v in [('win_w','1920'),('win_h','1080'),('vid_defwidth','1920'),('vid_defheight','1080'),('vid_preferbackend','0')]:s=re.sub(r'(?m)^'+k+'=.*$',k+'='+v,s)
  q=p.with_name(p.name+'.stage');q.write_text(s);os.replace(q,p)
# Capture tooling is private; no launcher or shader change reaches the trial.
M=O.parent/'mace-r3c'
(O/'tests/mobs').mkdir(exist_ok=True,parents=True);(O/'evidence').mkdir(exist_ok=True)
for n in ['capture_run.py','observer-only.pk3']:shutil.copy2(M/'tests/mobs'/n,O/'tests/mobs'/n)
for n in ['safeio.py','safe_artifacts.py']:shutil.copy2(M/n,O/n)
(O/'PACKAGE.json').write_text(json.dumps(dict(previous_links=links,new_link_count=(T/'shells.pk3').stat().st_nlink,changed_entries=changed,modeldef_and_zscript_identical=True,trial_files_changed=['shells.pk3']),indent=2));print('PACKAGED',len(changed),'IQMs; other trial files untouched')
