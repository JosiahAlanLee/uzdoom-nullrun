"""Serial native verification; each child honors GPU/playtest protection."""
from pathlib import Path
import subprocess,os,json,resource
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/ai-r1');PY='/home/echevarian/miniconda3/envs/hydrapy/bin/python';env=dict(os.environ,OPENBLAS_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
waiting=os.environ.get('AI_RESUME_FROM')
def run(script,*args,extra=None):
 global waiting
 key=Path(script).stem+':'+','.join(args)
 if waiting and key!=waiting:
  print('SKIP previously completed',key,flush=True);return
 waiting=None
 print('RUN',script,args,flush=True)
 with (O/('RESUME-'+Path(script).stem+('-'+args[0] if args else '')+'.log')).open('w') as f:subprocess.run([PY,script,*args],env=dict(env,**(extra or {})),stdout=f,stderr=subprocess.STDOUT,check=True)
 print('PASS',script,args,flush=True)
run('tools/ai-r1/test.py');run('tools/ai-r1/report.py');assert json.loads((O/'BOT-RESULTS.json').read_text())['passed_assertion_groups']==8
run('tools/ai-r1/controls.py','save');run('tools/ai-r1/controls.py','map48')
run('tools/ai-r1/capture.py');run('tools/ai-r1/report.py')
with (O/'CLIP-MUSIC.log').open('w') as f:subprocess.run([PY,'-I','/home/echevarian/dev/shared/claude/tools/demo-gate/clip-music-check.py',str(O/'review/ai-r1-current-score-90s.mp4')],stdout=f,stderr=subprocess.STDOUT,env=env,check=True)
run('tools/ai-r1/fps.py');run('tools/ai-r1/fps_report.py')
run('tools/ai-r1/plain_audio.py','fork',extra={'NR_SEED':'7'});(O/'SEED-AUDIO.json').write_bytes((O/'PLAIN-AUDIO.json').read_bytes())
run('tools/ai-r1/plain_audio.py','fork','stock')
run('tools/ai-r1/live_proof.py')
print('ALL CHECKS COMPLETE',flush=True)
