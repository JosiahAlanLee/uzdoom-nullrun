from pathlib import Path
import os,sys,time,json,resource,subprocess,fcntl,signal,re,zipfile,threading
resource.setrlimit(resource.RLIMIT_AS,(8*1024**3,resource.getrlimit(resource.RLIMIT_AS)[1]))
O=Path(os.environ.get("NR_CAP_ROOT",str(Path(__file__).resolve().parent)));sys.path.insert(0,str(O));from safe_artifacts import atomic_text
PLAY=Path('/home/echevarian/dev/shared/PLAYTEST-IN-PROGRESS');CAP=12*1024**3
zs='''version "4.15.1"
class CapObserver:StaticEventHandler {override void WorldTick(){if(level.time%35!=0)return;let p=players[0].mo;let cv=CVar.GetCVar("nr_chladni");if(p)Console.PrintfEx(PRINT_LOG|PRINT_NONOTIFY,"CAP_TIC tic=%d map=%d hp=%d x=%.2f y=%.2f screens=%d",level.time,level.levelnum,p.health,p.Pos.X,p.Pos.Y,cv?cv.GetBool():false);}}
'''
fixture=O/'cap-observer.pk3'
if not fixture.exists():
 with zipfile.ZipFile(fixture,'x',zipfile.ZIP_DEFLATED) as z:z.writestr('ZSCRIPT',zs);z.writestr('MAPINFO','GameInfo{AddEventHandlers="CapObserver"}')
cases=[('screens','live',0,46,30),('screens','live',1,46,30),('screens','live',0,61,180),('screens','live',1,61,180),('screens','plain',0,61,180),('screens','plain',1,61,180),('mace','live',0,61,180),('mace','plain',0,61,180)]
if '--probe' in sys.argv:cases=cases[:1]
rows=[]
def procs(pid):
 out=[pid]
 try:
  for child in Path(f'/proc/{pid}/task/{pid}/children').read_text().split():out+=procs(int(child))
 except (FileNotFoundError,ProcessLookupError):pass
 return out
def fields(pid):
 s=Path(f'/proc/{pid}/status').read_text();d={}
 for k in ['VmPeak','VmSize','VmHWM','VmRSS']:
  m=re.search(r'^'+k+r':\s*(\d+) kB',s,re.M)
  if m:d[k]=int(m[1])*1024
 return d
def aslimit(pid):
 s=Path(f'/proc/{pid}/limits').read_text();l=next(l for l in s.splitlines() if l.startswith('Max address space'));p=l.split();return dict(soft=p[-3],hard=p[-2],units=p[-1])
for product,kind,api,num,seconds in cases:
 name=f'{product}-{kind}-{api}-{num}';prior=O/'cap-results'/name/'result.json'
 if prior.exists() and json.loads(prior.read_text()).get('pass'):rows.append(json.loads(prior.read_text()));continue
 T=(O if product=='screens' else O.parent/'magmace-lit-r1')/'trial';root=O/'cap-results'/name;root.mkdir(parents=True,exist_ok=True)
 with (os.fdopen(os.dup(int(os.environ['OSC_GPU_LOCK_FD'])),'a') if os.environ.get('OSC_GPU_LOCK_FD') else Path('/home/echevarian/dev/shared/GPU-HEAVY.lock').open('a')) as lock:
  while True:
   while PLAY.exists():fcntl.flock(lock,fcntl.LOCK_UN);time.sleep(60)
   fcntl.flock(lock,fcntl.LOCK_EX)
   if not PLAY.exists():break
   fcntl.flock(lock,fcntl.LOCK_UN)
  home=root/'home';home.mkdir(exist_ok=True);wav=root/'native.wav'
  for suffix in ['.control.json','.ready']:
   sidecar=Path(str(wav)+suffix)
   if sidecar.exists():sidecar.rename(root/('previous-audio-'+str(time.time_ns())+suffix))
  atomic_text(home/'.alsoftrc',f'[general]\ndrivers=wave\n[wave]\nfile={wav}\n');atomic_text(root/'alsoft.conf',(home/'.alsoftrc').read_text())
  env=dict(os.environ,HOME=str(home),XDG_CONFIG_HOME=str(root/'config'),XDG_CACHE_HOME=str(root/'cache'),OSC_GPU_LOCK_FD=str(lock.fileno()),NR_LIVE_TEST='1',OPENBLAS_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1',ALSOFT_DRIVERS='wave',ALSOFT_CONF=str(root/'alsoft.conf'),PULSE_SERVER='unix:/nonexistent',ALSA_CONFIG_PATH='/nonexistent',LD_PRELOAD='/lib/x86_64-linux-gnu/libasound.so.2:/lib/x86_64-linux-gnu/libdbus-1.so.3:/lib/x86_64-linux-gnu/libglib-2.0.so.0:/home/echevarian/dev/shared/codex/nullrun-fork-integration-20261102/capture-fixed.so',NULLRUN_FRAME=str(root/'frame'),NULLRUN_NO_CAPTURE='1',NULLRUN_INPUT='1',NR_X=str(num))
  if num==61:env['NR_SEED']='7'
  if api==0:env['SDL_VIDEODRIVER']='offscreen'
  else:env.pop('SDL_VIDEODRIVER',None)
  cmd=[str(T/('run-vcv-fork.sh' if kind=='live' else 'run-fork.sh'))]
  if kind=='live':cmd+=['--verify','--seconds',str(seconds+120)]
  cmd+=['-stdout','-errorlog',str(root/'errors.txt'),'-window','-file',str(fixture),'+vid_preferbackend',str(api),'+vid_activeinbackground','true','+vid_lowerinbackground','false','+i_pauseinbackground','false','+i_soundinbackground','true','+logfile','cap-'+name]
  native=T/('log-cap-'+name+'.txt')
  if native.exists():native.rename(root/('previous-native-'+str(time.time_ns())+'.log'))
  atomic_text(root/'command.json',json.dumps(cmd,indent=2));print('START',name,flush=True)
  log=(root/'launcher.log').open('w');p=subprocess.Popen(cmd,env=env,cwd=root,stdout=log,stderr=subprocess.STDOUT,stdin=subprocess.PIPE,text=True,start_new_session=True,pass_fds=(lock.fileno(),));engine=None;ready=None;peak={};samples=[];hostlimit=None;error=None;start=time.monotonic();lastprint=0;firsttic=None;lasttic=None;fired=False
  try:
   while True:
    if PLAY.exists():raise RuntimeError('Playtest appeared; own test interrupted')
    if engine is None:
     for pid in procs(p.pid):
      try:
       if Path(f'/proc/{pid}/comm').read_text().strip()=='uzdoom':engine=pid;break
      except (FileNotFoundError,ProcessLookupError):pass
    if engine:
     try:
      d=fields(engine);lim=aslimit(engine);assert int(lim['soft'])==CAP==int(lim['hard']),lim
      for k,v in d.items():peak[k]=max(peak.get(k,0),v)
      samples.append(dict(t=time.monotonic()-start,**d))
      if not (root/'engine-limits.txt').exists():atomic_text(root/'engine-limits.txt',Path(f'/proc/{engine}/limits').read_text());atomic_text(root/'engine-maps.txt',Path(f'/proc/{engine}/maps').read_text())
     except FileNotFoundError:pass
    if kind=='live' and hostlimit is None:
     try:hostlimit=aslimit(p.pid);assert int(hostlimit['soft'])==8*1024**3,hostlimit
     except (FileNotFoundError,ValueError):pass
    text=native.read_text(errors='replace') if native.exists() else ''
    if any(x in text for x in ['VM execution aborted','Script error','Execution could not continue']):raise RuntimeError('Native script failure')
    ticks=re.findall(r'CAP_TIC tic=(\d+) map=(\d+) hp=(-?\d+)',text)
    if ticks:
     firsttic=firsttic if firsttic is not None else int(ticks[0][0]);lasttic=int(ticks[-1][0])
     if ready is None and engine is not None and lasttic>=35:
      firsttic=lasttic;ready=time.monotonic();atomic_text(root/'ready-maps.txt',Path(f'/proc/{engine}/maps').read_text());print('READY',name,'engine',engine,'VmPeak GiB',round(peak.get('VmPeak',0)/1024**3,3),flush=True)
    if ready and not fired and time.monotonic()-ready>=seconds-10:
     p.stdin.write('KEY 1 1073742048\n');p.stdin.flush();time.sleep(.25);p.stdin.write('KEY 0 1073742048\n');p.stdin.flush();fired=True
    if ready and time.monotonic()-ready>=seconds and lasttic-firsttic>=(seconds-1)*35:break
    if ready and time.monotonic()-ready>seconds+120:raise RuntimeError('Native tics did not advance for the requested duration')
    if p.poll() is not None:raise RuntimeError(f'Launcher exited early {p.returncode}')
    if not ready and time.monotonic()-start>180:raise RuntimeError('No advancing map tics within 180s')
    if ready and time.monotonic()-lastprint>45:print('RUN',name,'seconds',round(time.monotonic()-ready),'peak GiB',round(peak.get('VmPeak',0)/1024**3,3),flush=True);lastprint=time.monotonic()
    time.sleep(.25)
  except Exception as e:error=str(e)
  finally:
   if engine:
    try:atomic_text(root/'final-maps.txt',Path(f'/proc/{engine}/maps').read_text())
    except FileNotFoundError:pass
   if p.poll() is None:
    try:p.stdin.write('QUIT\n');p.stdin.flush();p.wait(timeout=25)
    except (BrokenPipeError,subprocess.TimeoutExpired):
     os.killpg(p.pid,signal.SIGTERM)
     try:p.wait(timeout=10)
     except subprocess.TimeoutExpired:os.killpg(p.pid,signal.SIGKILL);p.wait()
   log.close()
  text=native.read_text(errors='replace') if native.exists() else '';atomic_text(root/'native.log',text)
  rendered=(('GL_RENDERER: NVIDIA' if api==0 else 'Vulkan device: NVIDIA') in (text+(root/'launcher.log').read_text(errors='replace')))
  result=dict(product=product,kind=kind,api=['GL','Vulkan'][api],map=num,seed=7 if num==61 else None,seconds_requested=seconds,seconds_observed=time.monotonic()-ready if ready else 0,engine_pid=engine,engine_soft_hard_bytes=CAP,host_limit=hostlimit,peak=peak,first_tic=firsttic,last_tic=lasttic,renderer_verified=rendered,exit=p.returncode,error=error,pass_=error is None and p.returncode==0 and rendered and firsttic is not None and lasttic-firsttic>=max(0,(seconds-3)*35))
  result['pass']=result.pop('pass_');atomic_text(root/'result.json',json.dumps(result,indent=2));atomic_text(root/'samples.json',json.dumps(samples));rows.append(result);atomic_text(O/'CAP-RESULTS.json',json.dumps(rows,indent=2));print('RESULT',json.dumps(result),flush=True)
  if not result['pass']:print('FAILURE EVIDENCE',root,flush=True)
 time.sleep(.5)

atomic_text(O/'CAP-RESULTS.json',json.dumps(rows,indent=2))
raise SystemExit(0 if all(row['pass'] for row in rows) else 1)
