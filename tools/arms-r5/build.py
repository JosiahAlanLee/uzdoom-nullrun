"""Deliver the required base-derived trial without silently selecting bad scales.

Only own launcher paths and review documents change. No r5 asset is promoted
past the dimensional gate. Before every text write inspect link count, then
stage+rename; inherited package payloads always remain hardlinks.
"""
from pathlib import Path
import difflib, hashlib, json, os, shutil, sys
O=Path(sys.argv[1]); B=O.parent/'demo-v1-6-rc2';T=O/'trial'; changes=[]
def clone(src,dst):
    dst.mkdir(parents=True,exist_ok=True)
    for p in src.iterdir():
        if p.name.startswith(('session-','log-','__pycache__')):continue
        q=dst/p.name
        if q.exists() or q.is_symlink():continue
        if p.is_dir():clone(p,q)
        elif p.is_symlink() and not p.exists():q.symlink_to(os.readlink(p))
        else:os.link(p.resolve(),q)
def replace(path,text):
    links=path.stat().st_nlink if path.exists() else 0
    stage=path.with_name(path.name+'.r5-stage');stage.write_text(text)
    if path.exists():shutil.copymode(path,stage)
    os.replace(stage,path);changes.append(dict(file=str(path.relative_to(O)),previous_link_count=links))
clone(B/'trial',T)
if (B/'live').exists():clone(B/'live',O/'live')
for root in [T,O/'live']:
    if not root.exists():continue
    for p in root.rglob('*'):
        if p.is_file() and p.suffix in ['.sh','.py']:
            before=p.read_text(errors='replace');after=before.replace(str(B),str(O))
            if after!=before:replace(p,after)
report=dict(base=str(B/'trial'),candidate=str(T),launchers={},packages={},absent=[],defaults_changed=[],resource_limits_changed=False)
for p in (B/'trial').glob('*.sh'):
    q=T/p.name;before=p.read_text();after=q.read_text().replace(str(O),str(B))
    report['launchers'][p.name]=dict(equal_after_own_path_rebase=before==after,diff=list(difflib.unified_diff(before.splitlines(),after.splitlines())))
    assert before==after
for p in (B/'trial').glob('*.pk3'):
    report['packages'][p.name]=dict(same_inode=os.path.samefile(p,T/p.name),link_count=(T/p.name).stat().st_nlink)
assert all(r['same_inode'] for r in report['packages'].values())
assert (T/'load-order.json').read_bytes()==(B/'trial/load-order.json').read_bytes()
for p in (B/'trial').glob('*.ini'):assert p.read_bytes()==(T/p.name).read_bytes()
report['all_base_files_present']=all((T/p.relative_to(B/'trial')).exists() for p in (B/'trial').rglob('*') if p.is_file() and not any(x.startswith(('session-','log-','__pycache__')) for x in p.relative_to(B/'trial').parts))
assert report['all_base_files_present']
report['binary_hardlinks']={n:os.path.samefile(B/'trial'/n,T/n) for n in ['runtime-binary/uzdoom','fork-runtime/uzdoom']}
report['bank_hardlinks']=all(os.path.samefile(p,T/'bank'/p.relative_to(B/'trial/bank')) for p in (B/'trial/bank').rglob('*') if p.is_file())
assert all(report['binary_hardlinks'].values()) and report['bank_hardlinks']
(O/'INHERITANCE.json').write_text(json.dumps(report,indent=2));(O/'WRITES.json').write_text(json.dumps(changes,indent=2))
print('BASE TRIAL AVAILABLE; no r5 model changes, all inherited assets preserved')
