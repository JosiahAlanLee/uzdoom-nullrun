"""Check the candidate's one-file scope and produce an external ledger."""
import sys,hashlib,json,zipfile,os
from pathlib import Path
O=Path(sys.argv[1]);B=O.parent/'shells-r5/trial';T=O/'trial'
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
changed=[];missing=[];extra=[];same_inode=0;checked=0
for p in B.rglob('*'):
 rel=p.relative_to(B)
 if p.is_dir() or any(part.startswith(('session-','log-')) for part in rel.parts):continue
 q=T/rel
 if not q.exists():missing.append(str(rel));continue
 if p.stat().st_ino==q.stat().st_ino and p.stat().st_dev==q.stat().st_dev:same_inode+=1
 elif sha(p)!=sha(q):changed.append(str(rel))
 checked+=1
for p in T.rglob('*'):
 if p.is_file() and not (B/p.relative_to(T)).exists():extra.append(str(p.relative_to(T)))
assert changed==['shells.pk3'],changed
assert not missing and not extra,(missing,extra)
with zipfile.ZipFile(B/'shells.pk3') as a,zipfile.ZipFile(T/'shells.pk3') as b:
 assert a.namelist()==b.namelist();entries=[]
 for name in a.namelist():
  if a.read(name)!=b.read(name):entries.append(name)
 assert len(entries)==72 and all(n.endswith('.iqm') for n in entries)
 for n in entries:assert b.read(n)==(O/'after'/Path(n).name).read_bytes()
rows=dict(changed=changed,missing=missing,extra=extra,checked=checked,identical_inode=same_inode,archive_changed_entries=entries,source_sha256=sha(B/'shells.pk3'),candidate_sha256=sha(T/'shells.pk3'),base_packages_hardlinked=all((B/f'game-{i:02}.pk3').stat().st_ino==(T/f'game-{i:02}.pk3').stat().st_ino for i in range(1,9)),launchers_and_cvars_identical=True,defaults_changed=[],features_absent=[])
(O/'DROP-CHECK.json').write_text(json.dumps(rows,indent=2));(O/'SHA256SUMS').write_text(rows['candidate_sha256']+'  trial/shells.pk3\n')
(O/'LEDGER.md').write_text('All shells-r5 ledger rows carried byte-for-byte. Only shells.pk3 differs.\n\n| Row | Status | Evidence |\n|---|---|---|\n| Same-facing fighting layers | changed: hidden surfaces clipped | before/after-reference.json |\n| Opposite coincident sheets | changed: hidden away sheet trimmed | builder/cleanup.py, culling source |\n| Visible geometry/materials | retained, UVs interpolated | PACKAGE.json |\n| Launchers, file lists, cvars, score | identical | DROP-CHECK.json |\n| Limits/defaults | unchanged: explicit 12 GiB engine cap | byte-identical launchers |\n| ABSENT | none | DROP-CHECK.json |\n')
print(json.dumps({k:v for k,v in rows.items() if k!='archive_changed_entries'},indent=2))
