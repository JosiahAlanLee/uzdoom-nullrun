"""Converge physical coincident planes, not cancellation-prone origin distances."""
from pathlib import Path
import sys,json,resource,concurrent.futures
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path(sys.argv[1]);sys.path[:0]=[str(O/'vendor')];from cleanup import clean_until_clear
TM={t['id']:t for t in json.loads((O/'builder/chunk_library.json').read_text())['templates']}
def job(p):return dict(file=p.name,**clean_until_clear(p,TM[p.name.split('_seed')[0]]))
if __name__=='__main__':
 rows=json.loads((O/'ROBUST-REFINEMENTS.json').read_text()) if (O/'ROBUST-REFINEMENTS.json').exists() else []
 done={r['file'] for r in rows};files=[p for p in sorted((O/'after').glob('*.iqm')) if p.name not in done]
 with concurrent.futures.ProcessPoolExecutor(max_workers=4) as pool:
  for r in pool.map(job,files):rows.append(r);print(r,flush=True);(O/'ROBUST-REFINEMENTS.json').write_text(json.dumps(rows,indent=2))
