from pathlib import Path
import os,sys,resource,time,subprocess,signal,zipfile,json,csv,statistics
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3));O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/heavy-score-r1');T=O/'trial';P=Path(__file__).parent
sys.path.insert(0,str(O/'tests/mobs'));from capture_run import Session
sys.path.insert(0,str(P));from guard import install
install(Session)
mode=sys.argv[1] if len(sys.argv)>1 else 'clip'
os.environ.update(V41_CANDIDATE=str(T),NR9_FORK='1',NR9_MAP='61',NR_CAPTURE_SIZE='1920x1080',NR_NATIVE_MUSIC='1')
if mode=='fps':
 os.environ['V111_STILLS_ONLY']='1';shim=O/'swap-counter.so';subprocess.run(['g++','-shared','-fPIC','-O2',str(P.parent/'ai-r1/swap_counter.cpp'),'-o',str(shim),'-ldl'],check=True);original=subprocess.Popen
 class Observed(original):
  def __init__(self,cmd,*a,**kw):
   e=kw.get('env')
   if e and e.get('NULLRUN_FRAME'):kw['env']=dict(e,LD_PRELOAD=str(shim)+':'+e.get('LD_PRELOAD',''),NRAI_SWAP_LOG=str(Path(e['NULLRUN_FRAME']).parent/'native-swaps.csv'))
   super().__init__(cmd,*a,**kw)
 subprocess.Popen=Observed
 os.environ['V6_TEST_CVARS']='vid_maxfps 0;cl_capfps false;nr_music_mode stems;bind f3 "nr_music_mode heavy";bind f4 "nr_music_mode stems"'
else:
 os.environ.pop('V111_STILLS_ONLY',None);os.environ['V6_TEST_CVARS']='vid_maxfps 120;cl_capfps false'
s=Session(mode+'-'+str(time.time_ns()),20,audio=True);intervals=[]
try:
 if mode=='fps':
  for n,key in [('stems1',None),('heavy',1073741884),('stems2',1073741885)]:
   if key:s.key(key)
   a=time.monotonic();s.sleep(15);b=time.monotonic();s.command('snap '+n);intervals.append([n,a+3,b])
 else:
  s.command('mark walk');s.command('down w');s.sleep(2);s.command('up w');s.sleep(5);s.command('fire .3');s.sleep(8);s.command('mouse 160');s.command('down w');s.sleep(2);s.command('up w');s.sleep(13)
finally:
 try:s.close()
 finally:
  if s.p.poll() is None:os.killpg(s.p.pid,signal.SIGKILL);s.p.wait()
rec=dict(root=str(s.root),intervals=intervals)
if mode=='fps':
 rows={n:[] for n,a,b in intervals}
 for r in csv.DictReader((s.root/'native-swaps.csv').open()):
  t=int(r['stamp_ns'])/1e9;dt=int(r['dt_ns'])
  if dt<=0:continue
  for n,a,b in intervals:
   if a<=t<=b:rows[n].append(1e9/dt)
 rec['fps']={}
 for n,a in rows.items():
  a.sort();assert len(a)>100;rec['fps'][n]=dict(median=statistics.median(a),p05=a[int(.05*(len(a)-1))],samples=len(a))
 rec['relative_median_change']=rec['fps']['heavy']['median']/statistics.mean([rec['fps']['stems1']['median'],rec['fps']['stems2']['median']])-1
 log=(s.root/'log-proof.txt').read_text();assert 'NR_HEAVY_START ok=1' in log and 'NRSCORE' in log;rec['engine_audio_active']=True
else:rec['clip']=str(s.root/'with-audio.mp4')
(O/(mode.upper()+'.json')).write_text(json.dumps(rec,indent=2));print(rec)
