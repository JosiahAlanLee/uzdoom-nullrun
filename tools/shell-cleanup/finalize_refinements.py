"""Refresh the independent audits after the last coincident-sheet passes."""
from pathlib import Path
import sys,json,subprocess,resource,concurrent.futures,os
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path(sys.argv[1]);S=Path(__file__).resolve().parent
names=[r['file'] for r in json.loads((O/'OPPOSITE-REFINEMENTS.json').read_text())]
subprocess.run([sys.executable,'-B',str(S/'reference_batch.py'),str(O),'after',*names],check=True)
sys.argv=[sys.argv[0],str(O),'after'];import verify_geometry as V;import runtime_geometry as R;import opposite_check as C
for module,dest in [(V,'ARGON-GEOMETRY-after.json'),(R,'RUNTIME-GEOMETRY.json'),(C,'OPPOSITE.json')]:
 old={r['file']:r for r in json.loads((O/dest).read_text())}
 with concurrent.futures.ProcessPoolExecutor(max_workers=2) as pool:
  for row in pool.map(module.job if hasattr(module,'job') else module.run,[O/'after'/n for n in names]):old[row['file']]=row;print(dest,row,flush=True)
 (O/dest).write_text(json.dumps(sorted(old.values(),key=lambda r:r['file']),indent=2))
