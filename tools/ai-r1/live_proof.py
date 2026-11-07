"""Actual owned Rack/Pd launcher route; inspect only its private local state API."""
from pathlib import Path
import os,sys,resource,time,re,json,signal,urllib.request
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/ai-r1');H=O/'tests/mobs';sys.path.insert(0,str(H));from capture_run import Session
from guard import install
install(Session)
os.environ.update(V41_CANDIDATE=str(O/'trial'),NR9_FORK='1',NR9_MAP='61',NR_CAPTURE_SIZE='1920x1080',V111_STILLS_ONLY='1',V92_USE_LAUNCHER='1',NR_V14_LIVE='1',NR_LIVE_TEST='1',NR_CAPTURE_CHILD_ONLY='1',V6_TEST_CVARS='vid_maxfps 60;cl_capfps false');os.environ.pop('NR_NATIVE_MUSIC',None)
s=Session('live-ai-'+str(time.time_ns()),20,extra=O/'control-only.pk3');record=dict(root=str(s.root));snapshots=[]
try:
 deadline=time.monotonic()+180
 while True:
  text=(s.root/'engine.log').read_text(errors='replace');matches=re.findall(r'Session: (.*)',text)
  if matches:
   live=Path(matches[-1].strip());assert str(live).startswith(str(O));ready=live/'ready.json'
   if ready.exists():break
  s.sleep(.1);assert time.monotonic()<deadline,'Live audio readiness timeout'
 data=json.loads(ready.read_text());url=data['state_url']+'/state';start=time.monotonic()
 while time.monotonic()-start<35:
  with urllib.request.urlopen(url,timeout=3) as r:d=json.load(r)
  snapshots.append({k:d.get(k) for k in ['tic','map','threat','score_state','paused']});s.sleep(.2)
 s.command('snap live-score')
 text=(s.root/'log-proof.txt').read_text(errors='replace');ai=re.findall(r'NR_AI_LIVE tic=(\d+) mood=(\d+) threat=(\d+) menace=([\d.]+)',text);assert ai,'No native AI compatibility telemetry'
 layer=[json.loads(l) for l in (live/'music/events.jsonl').read_text().splitlines() if '"layers"' in l];assert len(layer)>=2,layer
 limits=Path('/proc')/str(data['game_pid'])/'limits';record.update(live_root=str(live),native_ai_states=sorted({int(x[1]) for x in ai}),host_score_states=sorted({x['score_state'] for x in snapshots if x['score_state']}),layer_changes=len(layer),audio_ready=json.loads((live/'rack-audio-ready.json').read_text())['input_peak']>1e-6,limits=limits.read_text());assert record['audio_ready'];assert '12884901888          12884901888' in record['limits']
finally:
 try:s.close()
 finally:
  if s.p.poll() is None:os.killpg(s.p.pid,signal.SIGTERM);s.p.wait(timeout=20)
record['exit_code']=s.p.returncode;(O/'LIVE-AI-PROOF.json').write_text(json.dumps(record,indent=2));print({k:v for k,v in record.items() if k!='limits'})
