"""Default display/live route; controlled rejected packets never change game state."""
from pathlib import Path
import os,sys,time,json,re,resource,socket,fcntl,threading,statistics,csv,subprocess,hashlib
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,12*1024**3))
O=Path('/home/echevarian/dev/shared/codex/nullrun-combined-20261104/demo-v1-7-rc2');T=O/'trial';mode=sys.argv[1];assert mode in ['baseline','candidate'];H=O/'tests/mobs'
# Observe first swap during process startup, without adding engine code.
p=H/'capture_run.py';s=p.read_text();needle="self.launch_started=time.monotonic();self.p="
if 'def observe_first_swap' not in s:
 s=s.replace(needle,"self.launch_started=time.monotonic();self.first_swap_host=None\n  def observe_first_swap():\n   path=self.root/'frame'\n   while time.monotonic()-self.launch_started<600:\n    try:\n     with path.open('rb') as f:hdr=f.read(64)\n     if len(hdr)==64 and struct.unpack_from('<Q',hdr,24)[0]>0:self.first_swap_host=time.monotonic();return\n    except OSError:pass\n    time.sleep(.01)\n  threading.Thread(target=observe_first_swap,daemon=True).start()\n  self.p=")
 p.write_text(s)
sys.path.insert(0,str(H));from capture_run import Session
with open('/home/echevarian/dev/shared/GPU-HEAVY.lock','a') as lock:
 while True:
  while Path('/home/echevarian/dev/shared/PLAYTEST-IN-PROGRESS').exists():time.sleep(30)
  fcntl.flock(lock,fcntl.LOCK_EX)
  if not Path('/home/echevarian/dev/shared/PLAYTEST-IN-PROGRESS').exists():break
  fcntl.flock(lock,fcntl.LOCK_UN)
 target=O/(mode+'-binary');dest=T/'fork-runtime/uzdoom';q=dest.with_name(dest.name+'.stage');q.write_bytes(target.read_bytes());q.chmod(0o755);os.replace(q,dest)
 os.environ.update(OSC_GPU_LOCK_FD=str(lock.fileno()),V41_CANDIDATE=str(T),V11_TITLE='1',V92_USE_LAUNCHER='1',NR_V14_LIVE='1',NR9_FORK='1',NR_LIVE_TEST='1',NR_CAPTURE_SIZE='1920x1080',NR_CAPTURE_SEED='20261107',V6_TEST_CVARS='bind f8 "nr_osc_debug 1";bind f9 "nr_osc_debug 0"')
 for k in ['NR9_MAP','NR_X','V92_MAP','C71_TIC_LOCK','C71_FAST_SAMPLE']:os.environ.pop(k,None)
 if mode=='baseline':os.environ['V111_STILLS_ONLY']='1'
 else:os.environ.pop('V111_STILLS_ONLY',None)
 s=Session('osc-'+mode+'-'+str(time.time_ns()),20,audio=True)
 def text(p):return p.read_text(errors='replace') if p.exists() else ''
 def wait(fn,seconds=180):
  end=time.monotonic()+seconds
  while not fn():s.sleep(.1);assert time.monotonic()<end,'Timed out '+str(s.root)
 try:
  wait(lambda:'Live soundtrack ready' in text(s.root/'engine.log'))
  live=Path(re.search(r'Session: (.*)',text(s.root/'engine.log'))[1].strip());cmd=json.loads((live/'game-command.json').read_text());port=int(cmd[cmd.index('+nr_osc_port')+1]);stages=[json.loads(x) for x in (live/'startup-stages.jsonl').read_text().splitlines()];game=next(x for x in stages if x['stage']=='spawn game');limits=Path(f'/proc/{game["pid"]}/limits').read_text();assert '12884901888          12884901888' in limits
  s.command('snap title');s.key(13)
  def inmap():return re.search(r'C71_FRAME tic=(\d+) map=46 ',text(s.root/'log-proof.txt')) is not None
  wait(inmap)
  sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);sock.bind(('127.0.0.1',0))
  def string(x):b=x.encode()+b'\0';return b+b'\0'*(-len(b)%4)
  def inject():sock.sendto(string('/nr/rc2_probe')+string(','),('127.0.0.1',port));sock.sendto(b'not-an-osc-packet',('127.0.0.1',port))
  s.command('snap before');start=time.monotonic();first=len(s.rows);logat=len(text(s.root/'log-proof.txt'));screenat=len(text(s.root/'engine.log'));sent=0;snapped=set()
  while time.monotonic()-start<60:
   elapsed=time.monotonic()-start
   if elapsed>=sent*2:inject();sent+=1
   for t in [5,20,40,58]:
    if elapsed>=t and t not in snapped:s.command('snap '+str(t)+'s');snapped.add(t)
   s.sleep(.03)
  end=time.monotonic();last=len(s.rows);log=text(s.root/'log-proof.txt')[logat:];screen=text(s.root/'engine.log')[screenat:];warning=lambda x:re.findall(r'^NR_OSC: (?:rejected|dropped malformed packet).*$',x,re.M)
  rec=dict(mode=mode,root=str(s.root),live_root=str(live),start=start,end=end,first_frame=first,last_frame=last,duration=end-start,log_warnings=len(warning(log)),screen_warning_output=len(warning(screen)),all_screen_osc_lines=len(re.findall(r'^NR_OSC:.*$',screen,re.M)),controlled_rejections_sent=sent,controlled_malformed_sent=sent,limits=limits,cold_launcher_to_first_swap=s.first_swap_host-s.launch_started,cold_engine_to_first_swap=s.first_swap_host-game['host'],binary_sha256=hashlib.file_digest(target.open('rb'),'sha256').hexdigest())
  rec['all_log_osc_lines_in_60s']=len(re.findall(r'^NR_OSC:.*$',log,re.M))
  rec['cold_start_screen_osc_lines']=len(re.findall(r'^NR_OSC:.*$',text(s.root/'engine.log'),re.M))
  rec['cold_start_log_osc_lines']=len(re.findall(r'^NR_OSC:.*$',text(s.root/'log-proof.txt'),re.M))
  (s.root/'60s-log-warnings.txt').write_text('\n'.join(warning(log))+'\n');(s.root/'60s-screen-osc.txt').write_text('\n'.join(re.findall(r'^NR_OSC:.*$',screen,re.M))+'\n')
  if mode=='candidate':
   s.sleep(1);s.key(1073741889);debugat=len(text(s.root/'engine.log'));debuglog=len(text(s.root/'log-proof.txt'));debugstart=time.monotonic();shots=set()
   while time.monotonic()-debugstart<6:
    inject();s.sleep(.15);age=int(time.monotonic()-debugstart)
    if age not in shots:s.command('snap debug-'+str(age));shots.add(age)
   d=text(s.root/'engine.log')[debugat:];rec['debug_screen_warnings']=len(warning(d));rec['debug_log_warnings']=len(warning(text(s.root/'log-proof.txt')[debuglog:]));s.key(1073741890)
  sock.close()
 finally:s.close()
 times=[]
 with (s.root/'render-times.csv').open() as f:
  for r in csv.DictReader(f):
   t=int(r['stamp_ns'])/1e9;dt=int(r['dt_ns'])/1e9;frames=int(r['seq_delta'])
   if start+2<=t<=end and dt>0:times.append((t,frames,dt))
 fps=[n/d for t,n,d in times];bins={}
 for t,n,d in times:
  k=int(t-start);a,b=bins.get(k,(0,0.));bins[k]=(a+n,b+d)
 windows=[n/d for k,(n,d) in bins.items() if 3<=k<=58 and d>=.8];assert windows
 rec['fps']=dict(median=statistics.median(fps),p05=sorted(fps)[int(.05*(len(fps)-1))],minimum_interval=min(fps),minimum_one_second=min(windows),median_one_second=statistics.median(windows),seconds=len(windows),default_cap=60)
 (O/(mode.upper()+'-LIVE.json')).write_text(json.dumps(rec,indent=2));print(rec,flush=True)
 if mode=='candidate':
  R=O/'review';R.mkdir(exist_ok=True);movie=R/'rc2-live-score-60s.mp4';q=R/'rc2-live-score-60s.stage.mp4';subprocess.run(['ffmpeg','-v','error','-y','-ss',str(first/20),'-i',str(s.root/'with-audio.mp4'),'-t','60','-c:v','libx264','-preset','fast','-threads','2','-crf','18','-pix_fmt','yuv420p','-c:a','aac','-movflags','+faststart',str(q)],check=True);os.replace(q,movie)
  r=subprocess.run([sys.executable,'-I','/home/echevarian/dev/shared/claude/tools/demo-gate/clip-music-check.py',str(movie)],text=True,capture_output=True);(R/'clip-music-check.txt').write_text(r.stdout+r.stderr);print(r.stdout);assert r.returncode==0
