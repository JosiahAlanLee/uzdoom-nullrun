from pathlib import Path
import json,csv,statistics,re,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/vore-in');out={}
for p in O.glob('review-*.json'):
 r=json.loads(p.read_text());root=Path(r['root']);s=(root/'log-proof.txt').read_text();assert 'VM execution aborted' not in s
 spawn=re.findall(r'VORE_SPAWN map=(\d+) room=(\d+)[^\n]*',s);tells=[int(v) for v in re.findall(r'VORE_LAUNCH tic=\d+ tell=(\d+)',s)];out[p.stem]=dict(root=str(root),spawns=spawn,tell_tics=tells,all_tells_fair=bool(tells) and min(tells)>=21,script_error='Script error' in s)
for p in O.glob('projectile-*.json'):
 root=Path(json.loads(p.read_text())['root']);s=(root/'log-proof.txt').read_text();out[p.stem]=dict(root=str(root),outrun='VORE_OUTRUN pass=1' in s,corner='VORE_CORNER pass=1' in s and any(int(t)>=160 for t in re.findall(r'VORE_SPORE_STOP tic=(\d+)',s)),lines=[l for l in s.splitlines() if 'VORE_' in l])
fps=[]
for p in O.glob('FPS-RUNS-*.json'):
 for row in json.loads(p.read_text()):
  samples={n:[] for n,a,b in row['intervals']}
  for r in csv.DictReader((Path(row['root'])/'native-swaps.csv').open()):
   ts=int(r['stamp_ns'])/1e9;dt=int(r['dt_ns'])
   if dt<=0:continue
   for n,a,b in row['intervals']:
    if a<=ts<=b:samples[n].append(1e9/dt)
  r=dict(room=row['room'],root=row['root'])
  for n,a in samples.items():
   a.sort();assert len(a)>100;r[n]=dict(median=statistics.median(a),p05=a[int(.05*(len(a)-1))],samples=len(a))
  r['gate']=r['on']['median']>=200 and r['on']['p05']>=120;fps.append(r)
out['fps']=fps;(O/'RESULTS.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
