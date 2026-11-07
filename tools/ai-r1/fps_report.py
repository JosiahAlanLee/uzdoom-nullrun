from pathlib import Path
import json,csv,bisect,statistics
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/ai-r1');rec=json.loads((O/'FPS-RUN.json').read_text());root=Path(rec['root']);assert rec['resolution']==[1920,1080];frames=json.loads((root/'frames.json').read_text());times=[rec['started']+f['host'] for f in frames];samples=[[],[],[]]
assert (root/'native-swaps.csv').exists(),'No every-swap timing; image capture cadence is not engine FPS'
for row in csv.DictReader((root/'native-swaps.csv').open()):
 idx=bisect.bisect_right(times,int(row['stamp_ns'])/1e9)-1
 if idx<0:continue
 tic=frames[idx]['tic'];age=tic-40;phase=(age//525)%3;within=age%525
 if age<0 or within<70 or within>490:continue
 dt=int(row['dt_ns'])/1e9
 if dt>0:samples[phase].append(1/dt)
result=[]
for label,data in zip(['tidal hub','valve hall','gallery'],samples):
 assert data;data.sort();r=dict(room=label,median=statistics.median(data),p05=data[int(.05*(len(data)-1))],samples=len(data));r['gate']=r['median']>=200 and r['p05']>=120;result.append(r)
(O/'FPS-RESULTS.json').write_text(json.dumps(dict(method='every native SDL GL swap including passive readback overhead; 2s phase warmup excluded',resolution=rec['resolution'],rooms=result,pass_=all(x['gate'] for x in result)),indent=2));print(result)
