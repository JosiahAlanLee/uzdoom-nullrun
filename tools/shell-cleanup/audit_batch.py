import os,sys,json,resource,time,concurrent.futures
from pathlib import Path
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
O=Path(sys.argv[1]);sys.path[:0]=[str(O/'audit-tools'),str(Path(__file__).resolve().parent)];import iqm_tools as T
from fast_audit import audit

def job(p):
 t=time.monotonic();a=T.load(p);r=audit([v['position'] for v in a['vertices']],a['triangles']);r.pop('pair_indices');r.update(file=p.name,seconds=time.monotonic()-t);return r
if __name__=='__main__':
 rows=[]
 with concurrent.futures.ProcessPoolExecutor(max_workers=2) as pool:
  for row in pool.map(job,sorted((O/sys.argv[2]).glob('*.iqm'))):
   rows.append(row);print(row,flush=True);(O/(sys.argv[2]+'-audit.json')).write_text(json.dumps(rows,indent=2))
