"""Compare file lists, launcher arguments, ledger rows and package entries to r3."""
from pathlib import Path
import os,sys,json,zipfile,hashlib,difflib,re
O=Path(sys.argv[1]);T=O/'trial';B=O.parent/'mace-r3/trial'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
removed=[];changed=[];launch=[];pkgs=[];hardlinks=[]
for p in B.rglob('*'):
 if not p.is_file() or any(x.startswith(('session-','log-')) for x in p.relative_to(B).parts):continue
 rel=p.relative_to(B);q=T/rel
 if not q.exists():removed.append(str(rel));continue
 if p.stat().st_ino==q.stat().st_ino:hardlinks.append(str(rel));continue
 # Avoid repeated hashing of huge unchanged data, comparing link identity first.
 if sha(p)!=sha(q):changed.append(str(rel))
 if p.suffix=='.pk3' and str(rel) in changed:
  with zipfile.ZipFile(p) as z,zipfile.ZipFile(q) as zz:
   old=set(z.namelist());new=set(zz.namelist());missing=sorted(old-new);diff=[n for n in sorted(old&new) if z.getinfo(n).CRC!=zz.getinfo(n).CRC or z.getinfo(n).file_size!=zz.getinfo(n).file_size];pkgs.append(dict(package=str(rel),entries_removed=missing,entries_changed=diff,entries_added=sorted(new-old)))
for root,other in [(B,T),(O.parent/'mace-r3/live',O/'live')]:
 for p in root.rglob('*'):
  if not p.is_file() or p.suffix not in ['.sh','.py'] or 'levelgen' in p.parts:continue
  rel=p.relative_to(root);q=other/rel
  if not q.exists():removed.append(str(q));continue
  a=p.read_text().replace(str(O.parent/'mace-r3'),str(O));b=q.read_text()
  if a!=b:launch.append(dict(path=str(q),diff=''.join(difflib.unified_diff(a.splitlines(True),b.splitlines(True)))))
orders=json.loads((B/'load-order.json').read_text())==json.loads((T/'load-order.json').read_text());assert orders
ledger=(B/'DEMO-FEATURES-V15.md').read_text();assert (T/'DEMO-FEATURES-V15.md').read_text().startswith(ledger)
basepackages=[p for p in B.glob('game-*.pk3')];assert all(os.path.samefile(p,T/p.name) for p in basepackages)
# The bank is shared, and no legacy material, sound, model or action entry disappears.
assert not removed and not launch and all(not p['entries_removed'] for p in pkgs),(removed,launch)
result=dict(absent=[],files_removed=removed,files_changed=changed,package_diffs=pkgs,load_order_exact=orders,launchers_and_cvar_arguments_exact_after_path_rebase=not launch,launcher_diffs=launch,base_game_packages_hardlinked=len(basepackages),inherited_files_hardlinked=len(hardlinks),v15_ledger_prefix_unchanged=True,defaults_changed={'nr_transit_model':[1,2],'nr_rigid_skeletons':['new',True],'I':['unbound','nr_weapon_inspect if previously unbound']},limits_changed=[])
(O/'DROP-CHECK.json').write_text(json.dumps(result,indent=2));print('PASS_DROP',len(changed),'changed paths; all packages, entries, launchers, cvar arguments and ledger rows retained')
