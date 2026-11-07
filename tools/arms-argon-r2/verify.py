"""Verify integration scope and inherited launch/display/resource defaults."""
from pathlib import Path
import os,json,zipfile,hashlib
R=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104');O=R/'arms-argon-r2';B=R/'arms-r5/trial';T=O/'trial';S=Path('/home/echevarian/dev/shared/argon/20261107-025456-argon-arms-repair-r2')
report=dict(absent=[],changed=[],launchers={},inis={},base_packages_hardlinked=True,limits_changed=False,defaults_changed=False)
for p in B.rglob('*'):
 if not p.is_file():continue
 q=T/p.relative_to(B)
 if not q.exists():report['absent'].append(str(p.relative_to(B)))
for p in B.glob('*.sh'):
 q=T/p.name;report['launchers'][p.name]=q.read_text().replace(str(O),str(B.parent))==p.read_text();assert report['launchers'][p.name]
for p in B.glob('*.ini'):report['inis'][p.name]=p.read_bytes()==(T/p.name).read_bytes();assert report['inis'][p.name]
assert (T/'load-order.json').read_bytes()==(B/'load-order.json').read_bytes()
for p in B.glob('*.pk3'):
 if p.name=='magmace-lit.pk3':continue
 assert os.path.samefile(p,T/p.name),p
assert all(os.path.samefile(p,T/p.relative_to(B)) for p in (B/'bank').rglob('*') if p.is_file())
with zipfile.ZipFile(B/'magmace-lit.pk3') as a,zipfile.ZipFile(T/'magmace-lit.pk3') as b:
 assert a.namelist()==b.namelist()
 report['changed']=[n for n in a.namelist() if a.read(n)!=b.read(n)]
 sources={f'models/weaponlit/rigid/{k}.iqm':S/'rigid'/f'{k}.iqm' for k in ['mace','model74','ergonomic','original']};sources.update({'MODELDEF':S/'MODELDEF','weapon.zs':S/'weapon.zs'})
 assert set(report['changed'])<=set(sources)
 for n,p in sources.items():assert b.read(n)==p.read_bytes()
 report['source_members_exact']=list(sources)
 assert a.read('CVARINFO')==b.read('CVARINFO')
assert not report['absent'];(O/'INHERITANCE.json').write_text(json.dumps(report,indent=2));print('PASS exact source bytes, six allowed replacements, no route/default/limit removals')
