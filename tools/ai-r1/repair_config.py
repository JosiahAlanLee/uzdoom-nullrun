"""Restore the verified pre-job bytes after an accidental engine config save.

One-time incident recovery: every path must still share the identified inode;
all links must be accounted for inside the allowed output root. Each replacement
uses stage+rename. No write goes through the damaged shared inode.
"""
from pathlib import Path
import json,hashlib,os,difflib
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/ai-r1');record=json.loads((O/'CONFIG-ORIGINALS.json').read_text());paths=json.loads((O/'CONFIG-LINKS.json').read_text());source=Path(record['originals'][0]);good=source.read_bytes();assert hashlib.sha256(good).hexdigest()==record['expected'];files=[Path(p) for p in paths['matches']];s=files[0].stat();assert s.st_nlink==len(files)==paths['original_link_count'];assert all(p.stat().st_ino==s.st_ino and str(p).startswith('/home/echevarian/dev/shared/codex/') for p in files)
bad=files[0].read_bytes();(O/'CONFIG-INCIDENT-mutated.ini').write_bytes(bad);(O/'CONFIG-INCIDENT.patch').write_text(''.join(difflib.unified_diff(good.decode().splitlines(True),bad.decode().splitlines(True),fromfile='verified original',tofile='unintended compiler save')))
for p in files:
 q=p.with_name(p.name+'.ai-repair-stage');q.write_bytes(good);q.chmod(p.stat().st_mode);os.replace(q,p);assert hashlib.file_digest(p.open('rb'),'sha256').hexdigest()==record['expected'];assert p.stat().st_nlink==1
(O/'CONFIG-INCIDENT.json').write_text(json.dumps(dict(repaired=True,affected_link_count=len(files),all_links_accounted_for=True,all_links_in_codex_outputs=True,no_play_copy_link=True,original_sha256=record['expected'],unintended_sha256=hashlib.sha256(bad).hexdigest(),restored_paths=[str(p) for p in files],replacement='staged copy plus rename per path',cause='compile.py supplied shared trial fork.ini to -norun; UZDoom saves config on exit',prevention='compile.py now uses a fresh private copy; trial config is detached'),indent=2))
print('Restored all',len(files),'config paths to verified pre-job bytes; no external link existed')
