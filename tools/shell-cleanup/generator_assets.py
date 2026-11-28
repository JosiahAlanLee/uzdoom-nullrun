"""Provide a clean source root without changing inherited launchers/generator files."""
from pathlib import Path
import os,sys,json,hashlib,shutil
O=Path(sys.argv[1]);B=O.parent/'shells-r5/trial/shell-assets';D=O/'clean-shell-assets'
def atomic(p,b):
 links=p.stat().st_nlink if p.exists() else 0;q=p.with_name(p.name+'.stage');q.write_bytes(b);os.replace(q,p);return links
for p in B.rglob('*'):
 q=D/p.relative_to(B)
 if p.is_dir():q.mkdir(parents=True,exist_ok=True)
 elif not q.exists():q.parent.mkdir(parents=True,exist_ok=True);os.link(p.resolve(),q)
audits={r['file']:r for r in json.loads((O/'RUNTIME-GEOMETRY.json').read_text())};assert len(audits)==72 and all(r['passed'] for r in audits.values())
for p in (O/'after').glob('*.iqm'):atomic(D/'exports'/p.name,p.read_bytes())
for p in (D/'exports').glob('*_fit.json'):
 d=json.loads(p.read_text());name=p.name.replace('_fit.json','.iqm');d['fitted_sha256']=hashlib.sha256((D/'exports'/name).read_bytes()).hexdigest();d['audit']=audits[name];d['cleanup']='Exact hidden footprint subtraction; no moved surfaces; original full-height Argon doorway test separately fails inherited headers.';atomic(p,json.dumps(d,indent=2).encode())
# A post-fit hook is needed too: the inherited fitter's inset can collapse raw
# export layers. Keep this patched integration copy outside the one-file trial.
G=O/'generator';G.mkdir(exist_ok=True)
for n in ['room_shells.py','room_screens.py','shell_geometry.py']:shutil.copy2(O.parent/'shells-r5/trial/levelgen'/n,G/n)
p=G/'shell_geometry.py';s=p.read_text();s=s.replace(' return new,dict(margin_u=MARGIN', ''' # Final cleanup follows all fitting displacement/clipping, never precedes it.
 import tempfile,os
 sys.path.insert(0,str(Path(__file__).resolve().parent.parent/'builder'))
 from cleanup import clean_until_clear
 with tempfile.TemporaryDirectory(prefix='post-fit-',dir=Path(__file__).resolve().parent) as scratch:
  path=Path(scratch)/(t['id']+'_seed101.iqm');path.write_bytes(new)
  cleanup=clean_until_clear(path,t);new=path.read_bytes()
 return new,dict(margin_u=MARGIN''');s=s.replace('output_triangles=len(triangles),displaced_vertices=', 'output_triangles=struct.unpack_from("<27I",new,16)[10],cleanup=cleanup,displaced_vertices=');atomic(p,s.encode());print(D,G)
