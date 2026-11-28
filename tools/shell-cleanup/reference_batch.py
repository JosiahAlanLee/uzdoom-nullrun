from pathlib import Path
import os,sys,subprocess,resource,time,json,re,concurrent.futures,hashlib
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path(sys.argv[1]);phase=sys.argv[2]
def job(p):
 source_sha256=hashlib.sha256(p.read_bytes()).hexdigest();log=O/(phase+'-reference')/(p.stem+'.log');start=time.monotonic();r=subprocess.run([sys.executable,'-I','coplanar.py',str(p),'.5'],cwd=O/'audit-tools',env=dict(os.environ,OPENBLAS_NUM_THREADS='1'),text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,check=True);log.write_text(r.stdout);m=re.search(r'pairs (\d+) \(opposite-facing (\d+)\), overlap area ([\d.]+)',r.stdout);pairs,opp,area=m.groups();assert hashlib.sha256(p.read_bytes()).hexdigest()==source_sha256;return dict(file=p.name,sha256=source_sha256,same=int(pairs)-int(opp),opposite=int(opp),overlap_area_rounded=float(area),seconds=time.monotonic()-start)
if __name__=='__main__':
 (O/(phase+'-reference')).mkdir(exist_ok=True);rows={r['file']:r for r in json.loads((O/(phase+'-reference.json')).read_text())} if len(sys.argv)>3 else {}
 files=[O/phase/n for n in sys.argv[3:]] if len(sys.argv)>3 else sorted((O/phase).glob('*.iqm'))
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
  for row in pool.map(job,files):rows[row['file']]=row;print(row,flush=True);(O/(phase+'-reference.json')).write_text(json.dumps(sorted(rows.values(),key=lambda r:r['file']),indent=2))
