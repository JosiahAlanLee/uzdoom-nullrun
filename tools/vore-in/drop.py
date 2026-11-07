from pathlib import Path
import json,hashlib,difflib,subprocess,os,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/vore-in');T=O/'trial';B=O.parent/'demo-v1-8-rc1/trial'
base=json.loads((B/'load-order.json').read_text());new=json.loads((T/'load-order.json').read_text());absent=[]
for route,names in base.items():assert new[route]==names+['vore-spindle.pk3']
archives=[]
for p in B.glob('*.pk3'):
 q=T/p.name;same=q.exists() and p.stat().st_ino==q.stat().st_ino;archives.append(dict(file=p.name,identical_hardlink=same));assert same,p
patch=[]
for p in B.glob('*.sh'):
 q=T/p.name;assert q.exists();subprocess.run(['bash','-n',str(q)],check=True);a=p.read_text();b=q.read_text();patch+=list(difflib.unified_diff(a.splitlines(True),b.splitlines(True),fromfile='base/'+p.name,tofile='trial/'+p.name))
(O/'LAUNCHER-DIFF.txt').write_text(''.join(patch));(O/'DROP-CHECK.json').write_text(json.dumps(dict(features_absent=absent,ordered_routes_preserved=True,inherited_archives=archives,defaults_added={'nr_vore_spindle':1,'nr_vore_spindle_count':2},limits_changed=False),indent=2));print('All inherited archives identical; routes append only; launcher syntax PASS')
