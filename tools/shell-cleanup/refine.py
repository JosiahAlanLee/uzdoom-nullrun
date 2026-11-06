from pathlib import Path
import sys,json,resource,concurrent.futures,time
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path(sys.argv[1]);sys.path[:0]=[str(O/'vendor'),str(O/'audit-tools')];from cleanup import cleanup_iqm,read
from fast_audit import audit
TM={t['id']:t for t in json.loads((O/'builder/chunk_library.json').read_text())['templates']}
def job(row):
 p=O/'after'/row['file'];reports=[]
 import shutil,os
 tmp=p.with_suffix('.copy-stage');shutil.copy2(O/'before'/row['file'],tmp);os.replace(tmp,p)
 for iteration in range(5):
  reports.append(cleanup_iqm(p,TM[p.name.split('_seed')[0]]));b,h,a,m,mesh,tr=read(p);r=audit(a[0],tr);r.pop('pair_indices');print(p.name,iteration,r,flush=True)
  if not r['same']:break
 return dict(file=p.name,passes=reports,audit=r)
if __name__=='__main__':
 bad=[r for r in json.loads((O/'after-audit.json').read_text()) if r['same']];rows=[]
 with concurrent.futures.ProcessPoolExecutor(max_workers=2) as pool:
  for r in pool.map(job,bad):rows.append(r);(O/'REFINEMENTS.json').write_text(json.dumps(rows,indent=2))
