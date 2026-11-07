from pathlib import Path
import os,sys,resource,zipfile,json,time,signal,subprocess
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/ai-r1');H=O/'tests/mobs';sys.path.insert(0,str(H));from capture_run import Session
from guard import install
install(Session)
# Count every actual swap; the picture bridge only updates its image at~60Hz.
shim=O/'native-swap-counter.so'
subprocess.run(['g++','-shared','-fPIC','-O2',str(Path(__file__).with_name('swap_counter.cpp')),'-o',str(shim),'-ldl'],check=True)
original_popen=subprocess.Popen
class SwapObserved(original_popen):
 def __init__(self,cmd,*args,**kwargs):
  env=kwargs.get('env')
  if env and env.get('NULLRUN_FRAME'):
   kwargs['env']=dict(env,LD_PRELOAD=str(shim)+':'+env.get('LD_PRELOAD',''),NRAI_SWAP_LOG=str(Path(env['NULLRUN_FRAME']).parent/'native-swaps.csv'))
  super().__init__(cmd,*args,**kwargs)
subprocess.Popen=SwapObserved
p=O/'fps-only.pk3'
zscript='''version "4.15.1"
class NRAIFPS:EventHandler {int Start;override void WorldTick(){if(level.time<40)return;let p=players[0].mo;if(!p)return;if(Start==0)Start=level.time;int phase=((level.time-Start)/525)%3;p.bINVULNERABLE=true;p.SetOrigin(phase==0?(16,16,0):phase==1?(-1056,-944,0):(-672,-192,0),false);p.Angle=phase==0?0:90;p.Pitch=0;p.Vel=(0,0,0);if(level.time%35==0)Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"AI_FPS phase=%d tic=%d",phase,level.time);}}
'''
with zipfile.ZipFile(p.with_suffix('.stage'),'w',zipfile.ZIP_DEFLATED) as z:z.writestr('ZSCRIPT',zscript);z.writestr('MAPINFO','GameInfo{AddEventHandlers="NRAIFPS"}')
os.replace(p.with_suffix('.stage'),p)
os.environ.update(V41_CANDIDATE=str(O/'trial'),NR9_FORK='1',NR9_MAP='61',NR_CAPTURE_SIZE='1920x1080',V111_STILLS_ONLY='1',NR_NATIVE_MUSIC='1',V6_TEST_CVARS='vid_maxfps 0;cl_capfps false')
s=Session('fps-'+str(time.time_ns()),20,extra=p)
try:
 first=s.tic;s.sleep(46)
finally:
 try:s.close()
 finally:
  if s.p.poll() is None:os.killpg(s.p.pid,signal.SIGKILL);s.p.wait()
(O/'FPS-RUN.json').write_text(json.dumps(dict(root=str(s.root),first_tic=first,started=s.started,resolution=[s.w,s.h]),indent=2));print(s.root)
