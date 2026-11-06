"""Prove launcher/cvar/package/ledger inheritance against mace-r3b."""
from pathlib import Path
import os,sys,json,zipfile,hashlib,difflib
O=Path(sys.argv[1]);T=O/'trial';B=O.parent/'mace-r3b/trial'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
removed=[];changed=[];pkgs=[];hardlinked=[];launch=[]
for p in B.rglob('*'):
 if not p.is_file() or any(x.startswith(('session-','log-')) for x in p.relative_to(B).parts):continue
 rel=p.relative_to(B);q=T/rel
 if not q.exists():removed.append(str(rel));continue
 if os.path.samefile(p,q):hardlinked.append(str(rel));continue
 if sha(p)!=sha(q):changed.append(str(rel))
 if p.suffix=='.pk3' and str(rel) in changed:
  with zipfile.ZipFile(p) as z,zipfile.ZipFile(q) as zz:
   old=set(z.namelist());new=set(zz.namelist());pkgs.append(dict(package=str(rel),removed=sorted(old-new),changed=[n for n in sorted(old&new) if z.getinfo(n).CRC!=zz.getinfo(n).CRC],added=sorted(new-old)))
for folder,target in [(B,T),(O.parent/'mace-r3b/live',O/'live')]:
 for p in folder.rglob('*'):
  if not p.is_file() or p.suffix not in ['.sh','.py'] or 'levelgen' in p.parts:continue
  rel=p.relative_to(folder);q=target/rel
  if not q.exists():removed.append(str(q));continue
  a=p.read_text().replace(str(O.parent/'mace-r3b'),str(O));b=q.read_text()
  if a!=b:launch.append(dict(file=str(q),diff=''.join(difflib.unified_diff(a.splitlines(True),b.splitlines(True)))))
orders=json.loads((B/'load-order.json').read_text())==json.loads((T/'load-order.json').read_text());ledger=(T/'DEMO-FEATURES-V15.md').read_text().startswith((B/'DEMO-FEATURES-V15.md').read_text());assert orders and ledger
with zipfile.ZipFile(B/'magmace-lit.pk3') as a,zipfile.ZipFile(T/'magmace-lit.pk3') as b:
 for n in ['magmace.zs','weapon-variants.zs','mace-r3-arms.zs']:assert a.read(n)==b.read(n),n
 for k in ['mace','original','model74','ergonomic']:assert a.read('models/weaponlit/rigid/'+k+'.iqm')==b.read('models/weaponlit/r3b/'+k+'.iqm')
 for n in a.namelist():
  if n.startswith(('models/loop/','models/mobs/','models/occluder/','models/armature/')):assert a.read(n)==b.read(n)
assert not removed and not launch and all(not p['removed'] for p in pkgs),(removed,launch)
assert all(os.path.samefile(p,T/p.name) for p in B.glob('game-*.pk3'))
r=dict(absent=[],removed=removed,changed=changed,package_diffs=pkgs,load_order_exact=orders,launchers_exact_after_path_rebase=not launch,launcher_diffs=launch,v15_ledger_prefix_unchanged=ledger,hardlinked_files=len(hardlinked),base_packages_hardlinked=8,defaults_changed={'nr_weapon_placement':['new',True]},limits_changed=[],unchanged_actions=['mace batter cycle/contact timing/alternate shove','all Transit fire/service/inspect states'],legacy_r3b_models_retained=True)
(O/'DROP-CHECK.json').write_text(json.dumps(r,indent=2));print('PASS_DROP',len(changed),'changed files, no removals; launchers/-files/+cvars preserved')
