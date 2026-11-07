"""Record file-list/launcher preservation and exact overlay scope."""
from pathlib import Path
import difflib, hashlib, json, os, sys, zipfile

out = Path(sys.argv[1])
base = out.parent / 'demo-v1-6-rc2/trial'
trial = out / 'trial'
result = dict(base=str(base), candidate=str(trial), absent=[], changed=[], launchers={}, packages={})
for p in base.glob('*.sh'):
    q = trial / p.name
    if not q.exists():
        result['absent'].append(p.name)
        continue
    before = p.read_text()
    after = q.read_text().replace(str(out), str(base.parent))
    result['launchers'][p.name] = dict(same_after_path_rebase=before == after,
        diff=list(difflib.unified_diff(before.splitlines(), after.splitlines())))
    assert before == after, p
result['settings']={}
for p in base.glob('*.ini'):
    q=trial/p.name;assert q.read_bytes()==p.read_bytes(),p
    result['settings'][p.name]='byte-identical'
result['runtimes_identical']={name:os.path.samefile(base/name,trial/name) for name in ['fork-runtime/uzdoom','runtime-binary/uzdoom']}
assert all(result['runtimes_identical'].values())
assert json.loads((base / 'load-order.json').read_text()) == json.loads((trial / 'load-order.json').read_text())
for p in base.glob('*.pk3'):
    q = trial / p.name
    if not q.exists():
        result['absent'].append(p.name)
        continue
    same_inode=os.path.samefile(p, q)
    result['packages'][p.name] = dict(same_inode=same_inode, link_count=q.stat().st_nlink)
    if not same_inode:
        before=hashlib.file_digest(p.open('rb'),'sha256').hexdigest()
        after=hashlib.file_digest(q.open('rb'),'sha256').hexdigest()
        if before != after:
            result['changed'].append(p.name)
assert result['changed'] == ['magmace-lit.pk3'] and not result['absent']
with zipfile.ZipFile(base / 'magmace-lit.pk3') as a, zipfile.ZipFile(trial / 'magmace-lit.pk3') as b:
    an, bn = set(a.namelist()), set(b.namelist())
    result['overlay_removed_entries'] = sorted(an - bn)
    result['overlay_added_entries'] = sorted(bn - an)
    result['overlay_changed_entries'] = sorted(n for n in an & bn if a.read(n) != b.read(n))
    assert not result['overlay_removed_entries']
    assert b.read('CVARINFO').startswith(a.read('CVARINFO'))
    result['new_default_cvar']=b.read('CVARINFO')[len(a.read('CVARINFO')):].decode().strip()
    assert result['new_default_cvar']=='server bool nr_fixed_arms = true;'
result['base_packages_hardlinked'] = all(os.path.samefile(base/f'game-{n:02}.pk3',trial/f'game-{n:02}.pk3') for n in range(1,9))
result['score_bank_hardlinked'] = all(os.path.samefile(p, trial/'bank'/p.relative_to(base/'bank')) for p in (base/'bank').rglob('*') if p.is_file())
result['occluder_and_score_packages_byte_identical'] = all(os.path.samefile(p,trial/p.name) for p in base.glob('*.pk3') if p.name != 'magmace-lit.pk3')
result['limits_changed'] = False
(out / 'INHERITANCE.json').write_text(json.dumps(result,indent=2))
print('INHERITANCE PASS: same load orders, launchers and cvars; only weapon overlay differs')
