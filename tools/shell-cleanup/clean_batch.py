import sys,os,json,shutil,concurrent.futures,resource,time
from pathlib import Path
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path(sys.argv[1]);sys.path.insert(0,str(O/'vendor'));from cleanup import cleanup_iqm
TM={t['id']:t for t in json.loads((O/'builder/chunk_library.json').read_text())['templates']}
def job(p):
 dst=O/'after'/p.name;tmp=dst.with_suffix('.copy-stage');shutil.copy2(p,tmp);os.replace(tmp,dst);start=time.monotonic();r=cleanup_iqm(dst,TM[p.name.split('_seed')[0]]);r.update(file=p.name,seconds=time.monotonic()-start);return r
if __name__=='__main__':
 rows=[]
 with concurrent.futures.ProcessPoolExecutor(max_workers=2) as pool:
  for r in pool.map(job,sorted((O/'before').glob('*.iqm'))):rows.append(r);print(r,flush=True);(O/'CLEANUP.json').write_text(json.dumps(rows,indent=2))
