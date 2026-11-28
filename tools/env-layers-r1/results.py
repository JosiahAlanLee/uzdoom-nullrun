from pathlib import Path
import json,csv,re,bisect,statistics,shutil,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/env-layers-r1');rec=json.loads((O/'NATIVE-REVIEW.json').read_text());root=Path(rec['root']);frames=json.loads((root/'frames.json').read_text());log=(root/'log-proof.txt').read_text();assert 'VM execution aborted' not in log
stages=[(int(t),int(stage)) for stage,t in re.findall(r'ENV_TEST stage=(\d+)[^\n]*tic=(\d+)',log)];assert len(stages)==20,stages
# Read capture start monotonic anchor from provenance stored by Session wrapper.
started=json.loads((root/'host-clock.json').read_text())['started'];times=[started+r['host'] for r in frames];ticks=[r['tic'] for r in frames];starts=[s[0] for s in stages];samples=[[] for _ in stages]
for row in csv.DictReader((root/'native-swaps.csv').open()):
 j=bisect.bisect_right(times,int(row['stamp_ns'])/1e9)-1
 if j<0:continue
 tic=ticks[j];k=bisect.bisect_right(starts,tic)-1
 if k<0 or tic-starts[k]<70:continue
 dt=int(row['dt_ns']);
 if dt>0:samples[k].append(1e9/dt)
report=[]
for i,v in enumerate(rec['views']):
 row=dict(room=v['room'],template=v['template'])
 for j,name in enumerate(['off','lamps','growth','both']):
  a=sorted(samples[i*4+j]);assert len(a)>100;row[name]=dict(median=statistics.median(a),p05=a[int(.05*(len(a)-1))],samples=len(a));row[name]['gate']=row[name]['median']>=200 and row[name]['p05']>=120
 report.append(row)
R=O/'review';R.mkdir(exist_ok=True)
for p in root.glob('room*.png'):shutil.copyfile(p,R/p.name)
lamps=re.findall(r'ENV_LAMP map=(\d+) tid=(\d+) type=(\d+) state=(\d+)',log)
result=dict(rooms=report,pass_=all(r['both']['gate'] for r in report),native_lamps=len(lamps),types=sorted({int(l[2]) for l in lamps}),states=sorted({int(l[3]) for l in lamps}),method='every native GL swap including passive readback; first2s of each7s state excluded',resolution=rec['resolution'])
(O/'RESULTS.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
