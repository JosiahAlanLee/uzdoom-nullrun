from pathlib import Path
import os,sys,zipfile,shutil,resource,json,time
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/ai-r1');B=O.parent/'demo-v1-7-rc3';H=O/'tests/mobs';H.mkdir(parents=True,exist_ok=True)
for n in ['capture_run.py','observer-only.pk3']:shutil.copyfile(B/'tests/mobs'/n,H/n)
shutil.copyfile(B/'safeio.py',O/'safeio.py');(O/'evidence').mkdir(exist_ok=True)
p=O/'bot-only.pk3'
zs=(Path(__file__).parent/os.environ.get('AI_PROBE','accept.zs')).read_text();firstcase=int(os.environ.get('AI_CASE_START','1'));lastcase=int(os.environ.get('AI_CASE_END','8'));zs=zs.replace('Which=1;Clear();',f'Which={firstcase};Clear();').replace('if(Which==9)',f'if(Which=={lastcase+1})')
with zipfile.ZipFile(p.with_suffix('.stage'),'w',zipfile.ZIP_DEFLATED) as z:z.writestr('ZSCRIPT',zs);z.writestr('MAPINFO','GameInfo{AddEventHandlers="NRAIBot"}')
os.replace(p.with_suffix('.stage'),p)
os.environ.update(V41_CANDIDATE=str(O/'trial'),NR9_FORK='1',NR9_MAP='61',NR_CAPTURE_SEED='20261107',NR_CAPTURE_SIZE='1920x1080',V111_STILLS_ONLY='1',NR_NATIVE_MUSIC='1',V6_TEST_CVARS='vid_maxfps 0;cl_capfps false')
sys.path.insert(0,str(H));from capture_run import Session
from guard import install
install(Session)
s=Session('bot-'+str(time.time_ns()),35,extra=p)
try:
 deadline=time.monotonic()+1000
 while 'AI_BOT_DONE' not in (s.root/'log-proof.txt').read_text(errors='replace'):
  s.sleep(.5)
  if s.p.poll() is not None or time.monotonic()>deadline:raise RuntimeError('bot failed or timeout')
  if 'VM execution aborted' in (s.root/'log-proof.txt').read_text(errors='replace'):raise RuntimeError('VM abort')
 s.command('snap bot-final')
finally:
 try:s.close()
 finally:
  if s.p.poll() is None:
   import signal
   os.killpg(s.p.pid,signal.SIGKILL);s.p.wait()
(O/('BOT-RUN.json' if firstcase==1 and lastcase==8 else 'BOT-PACK-RUN.json')).write_text(json.dumps(dict(root=str(s.root)),indent=2));print(s.root)
